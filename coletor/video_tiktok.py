"""Vídeo do TikTok do dia (gerado a cada coleta).

Formato escolhido pelo João Pedro a partir de um vídeo de "achados" que viralizou (telas no fundo branco,
título grande, grade de produtos, tela final de "como usar"), com mais retenção (regra dos 3 segundos):

0,0–3,6 s  GANCHO: o maior desconto do dia logo no primeiro quadro ("CAIU 63%"), preço batendo na tela
           e a promessa do fim ("no final: onde o café tá mais barato") — abre a curiosidade.
3,6–9,6 s  GRADE: mais 4 que baixaram, cada cartão entrando um depois do outro.
9,6–16,2 s COMPARAÇÃO: o produto do dia em cada mercado, do mais caro para o mais barato (suspense);
           o mais barato entra por último, em verde, com o carimbo "MAIS BARATO" (empate: os dois).
16,2–21,0 s COMO USAR: o endereço sendo digitado na barra, a seta se desenhando e "LINK NA BIO" pulsando.

Algo muda na tela a cada ~0,8 s (ritmo calmo, pedido dele) e a câmera nunca fica parada (zoom lento e "soco" no começo de cada tela).
Sem música (decisão dele): o som é escolhido no TikTok na hora de postar. Sem famosos, sem bebida alcoólica.
Fotos dos produtos: as mesmas que o app mostra (dos sites dos mercados).
O conteúdo importante fica entre y=170 e y=1530 e longe da borda direita (botões e legenda do TikTok).
"""
import io
import math
import re
import subprocess
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from .comum import log
from .imagem_semana import AZUL, AZUL2, CINZA, VERDE, VERDE_CLARO, _qr, _reais

W, H, FPS = 1080, 1920, 30
PRETO = (17, 17, 17)
BRANCO = (255, 255, 255)
VERMELHO = (214, 32, 39)
AMARELO = (255, 214, 0)
DOMINIO = "ondecomproubatuba.com.br"
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
CENAS = [(0.0, 3.6), (3.6, 9.6), (9.6, 16.2), (16.2, 21.0)]
DURACAO = CENAS[-1][1]

# bebida alcoólica fica fora do vídeo (o TikTok limita o alcance de conteúdo com álcool)
ALCOOL = re.compile(r"\b(gin|vodka|whisk\w*|cerveja|chopp|vinho|espumante|cacha[cç]a|licor|rum|tequila|sak[eê]|"
                    r"aperitivo|conhaque|campari|skol|brahma|heineken|budweiser|amstel|spaten|alco[oó]lic\w*)\b", re.I)

_FORTES = ["/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
           "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
_NORMAIS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]


def _f(tam, forte=True):
    for c in (_FORTES if forte else _NORMAIS):
        if Path(c).exists():
            return ImageFont.truetype(c, tam)
    return ImageFont.load_default(tam)


def _cor(hexa, padrao=AZUL2):
    try:
        hexa = hexa.lstrip("#")
        return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return padrao


_RASCUNHO = ImageDraw.Draw(Image.new("RGB", (10, 10)))


def _caber(d, texto, fonte, largura):
    if d.textlength(texto, font=fonte) <= largura:
        return texto
    while texto and d.textlength(texto + "…", font=fonte) > largura:
        texto = texto[:-1]
    return texto.rstrip(" -·,") + "…"


def _quebrar(d, texto, fonte, largura, max_linhas=2):
    linhas, atual = [], ""
    for p in texto.split():
        t = (atual + " " + p).strip()
        if d.textlength(t, font=fonte) <= largura:
            atual = t
        else:
            if atual:
                linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
        linhas[-1] = _caber(d, linhas[-1] + " …", fonte, largura)
    return linhas


# ---------- peças (imagens RGBA prontas) ----------

def _texto(linhas, tam, cor=PRETO, forte=True, entre=12, largura_max=960):
    """Bloco de texto centralizado, em RGBA; diminui a letra se não couber na largura."""
    if isinstance(linhas, str):
        linhas = [linhas]
    while True:
        f = _f(tam, forte)
        ws = [_RASCUNHO.textlength(l, font=f) for l in linhas]
        if max(ws) <= largura_max or tam <= 24:
            break
        tam -= 4
    w = int(max(ws) + 8)
    alt = tam + entre
    img = Image.new("RGBA", (w, alt * len(linhas) + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(linhas):
        d.text(((w - ws[i]) / 2, i * alt), l, font=f, fill=cor)
    return img


def _etiqueta(texto, cor, tam=34):
    f = _f(tam)
    tw = _RASCUNHO.textlength(texto, font=f)
    img = Image.new("RGBA", (int(tw + 36), tam + 22), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=10, fill=cor)
    d.text((18, 8), texto, font=f, fill=BRANCO)
    return img


_FOTOS = {}


def _foto(url, caixa):
    w, h = caixa
    fundo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if url:
        try:
            if url not in _FOTOS:
                r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
                r.raise_for_status()
                _FOTOS[url] = r.content
            im = Image.open(io.BytesIO(_FOTOS[url]))
            im.load()
            im = im.convert("RGBA")
            base = Image.new("RGBA", im.size, BRANCO + (255,))
            base.alpha_composite(im)
            im = base
            k = min(w / im.width, h / im.height)
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            fundo.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
            return fundo
        except Exception:
            pass
    d = ImageDraw.Draw(fundo)
    cx, cy, s = w // 2, h // 2, min(w, h) // 3
    d.polygon([(cx - s, cy - s // 2), (cx + s, cy - s // 2), (cx + s * 0.8, cy + s // 2), (cx - s * 0.75, cy + s // 2)],
              fill=(220, 226, 234))
    return fundo


def _cartao_oferta(it, b, nome_m, cor_m, w=430, h=540):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=26, fill=BRANCO, outline=(222, 228, 236), width=3)
    fa = _f(30, False)
    antes = f"era {_reais(b['de'])}"
    tw = d.textlength(antes, font=fa)
    ax = 22
    d.text((ax, 20), antes, font=fa, fill=CINZA)
    d.line([(ax + d.textlength('era ', font=fa), 39), (ax + tw, 39)], fill=VERMELHO, width=4)
    sel = _etiqueta(f"-{b['pct']}%", VERMELHO, 30)
    img.alpha_composite(sel, (w - sel.width - 14, 12))
    img.alpha_composite(_foto(it.get("f"), (w - 60, 240)), (30, 70))
    et = _etiqueta(nome_m, cor_m, 30)
    img.alpha_composite(et, ((w - et.width) // 2, 322))
    fp = _f(62)
    p = _reais(b["por"])
    d.text(((w - d.textlength(p, font=fp)) / 2, 382), p, font=fp, fill=VERDE)
    fn = _f(26, False)
    n = _caber(d, it["n"], fn, w - 30)
    d.text(((w - d.textlength(n, font=fn)) / 2, 466), n, font=fn, fill=PRETO)
    return img


def _cartao_mercado(nome_m, cor_m, preco, barato, w=430, h=230):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=24, fill=VERDE_CLARO if barato else BRANCO,
                        outline=VERDE if barato else (215, 222, 232), width=7 if barato else 3)
    et = _etiqueta(nome_m, cor_m, 34)
    img.alpha_composite(et, ((w - et.width) // 2, 26))
    fp = _f(70)
    p = _reais(preco)
    d.text(((w - d.textlength(p, font=fp)) / 2, 104), p, font=fp, fill=VERDE if barato else PRETO)
    return img


def _seta_parcial(progresso, inicio, fim, curva=110, larg=10):
    """Seta curva 'desenhada à mão' até a fração `progresso` (0..1), numa tela transparente."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if progresso <= 0:
        return img
    d = ImageDraw.Draw(img)
    (x0, y0), (x1, y1) = inicio, fim
    cx, cy = (x0 + x1) / 2 - curva, (y0 + y1) / 2
    n = max(2, int(40 * progresso))
    pts = []
    for i in range(n + 1):
        t = progresso * i / n
        pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1,
                    (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t ** 2 * y1))
    d.line(pts, fill=PRETO, width=larg, joint="curve")
    if progresso >= 0.98:
        (ax, ay), (bx, by) = pts[-3], pts[-1]
        ang = math.atan2(by - ay, bx - ax)
        for lado in (-0.5, 0.5):
            d.line([(bx, by), (bx - 50 * math.cos(ang + lado), by - 50 * math.sin(ang + lado))], fill=PRETO, width=larg)
    return img


def _logo(raiz, tam):
    try:
        return Image.open(raiz / "site" / "icones" / "icone-512.png").convert("RGBA").resize((tam, tam), Image.LANCZOS)
    except Exception:
        return None


# ---------- animação ----------

def _suave(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def _pulo(t):
    """0 → passa um pouco de 1 → 1 (efeito de 'pop')."""
    t = min(max(t, 0.0), 1.0)
    c1, c3 = 1.9, 2.9
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


class Peca:
    def __init__(self, img, cx, cy, t0, efeito="pop", dur=0.32, pulsa=False):
        self.img, self.cx, self.cy, self.t0, self.efeito, self.dur, self.pulsa = img, cx, cy, t0, efeito, dur, pulsa
        self._cache = {}

    def desenhar(self, quadro, t):
        if t < self.t0:
            return
        p = (t - self.t0) / self.dur
        if self.efeito == "pop":
            esc, alfa = 0.55 + 0.45 * _pulo(p), min(1.0, 0.6 + _suave(p * 2))
        elif self.efeito == "carimbo":  # entra grande e "bate" na tela; visível desde o 1º quadro
            esc, alfa = 1.0 + 0.35 * (1 - _suave(p)), 1.0
        else:  # "fade" e "sobe"
            esc, alfa = 1.0, _suave(p)
        if self.pulsa and p >= 1:
            esc *= 1 + 0.035 * math.sin((t - self.t0) * 4.5)
        dy = int(60 * (1 - _suave(p))) if self.efeito == "sobe" else 0
        esc = round(esc, 2)
        img = self._cache.get(esc)
        if img is None:
            img = self.img if esc == 1.0 else self.img.resize(
                (max(1, int(self.img.width * esc)), max(1, int(self.img.height * esc))), Image.BILINEAR)
            if len(self._cache) < 80:
                self._cache[esc] = img
        if alfa < 0.99:
            img = img.copy()
            img.putalpha(img.getchannel("A").point(lambda v: int(v * alfa)))
        quadro.alpha_composite(img, (int(self.cx - img.width / 2), int(self.cy - img.height / 2 + dy)))


class Cena:
    def __init__(self, t0, t1, fundo=BRANCO):
        self.t0, self.t1, self.fundo, self.pecas, self.extras = t0, t1, fundo, [], []

    def add(self, *a, **k):
        self.pecas.append(Peca(*a, **k))

    def quadro(self, t):
        q = Image.new("RGBA", (W, H), self.fundo + (255,))
        lt = t - self.t0
        for p in self.pecas:
            p.desenhar(q, lt)
        for fn in self.extras:
            fn(q, lt)
        # câmera: "soco" no começo da cena + zoom lento (nunca fica parada)
        z = 1.0 + 0.04 * (1 - _suave(lt / 0.35)) + 0.03 * (lt / (self.t1 - self.t0))
        if z > 1.001:
            nw, nh = int(W * z), int(H * z)
            x0, y0 = (nw - W) // 2, (nh - H) // 2
            q = q.resize((nw, nh), Image.BILINEAR).crop((x0, y0, x0 + W, y0 + H))
        return q.convert("RGB")


# ---------- as cenas ----------

def _cena_gancho(oferta, nomes, cores, nome_prod, hoje):
    it, b = oferta
    c = Cena(*CENAS[0])
    dt = datetime.strptime(hoje, "%Y-%m-%d")
    c.add(_texto(f"HOJE EM UBATUBA · {DIAS[dt.weekday()].upper()} {hoje[8:10]}/{hoje[5:7]}", 40, AZUL2), W / 2, 215,
          0.0, "fade", 0.15)
    c.add(_texto(["ESSE AQUI", f"CAIU {b['pct']}%"], 118, PRETO), W / 2, 400, 0.0, "carimbo", 0.25)
    c.add(_foto(it.get("f"), (560, 450)), W / 2, 810, 0.0, "pop", 0.35)
    c.add(_etiqueta(nomes.get(b["m"], b["m"]), cores.get(b["m"], AZUL2), 44), W / 2, 1085, 0.4)
    antes = _texto(f"era {_reais(b['de'])}", 54, CINZA, False)
    d = ImageDraw.Draw(antes)
    d.line([(int(antes.width * 0.27), antes.height // 2 - 4), (antes.width - 4, antes.height // 2 - 4)], fill=VERMELHO,
           width=6)
    c.add(antes, W / 2, 1185, 0.7, "fade", 0.3)
    c.add(_texto(_reais(b["por"]), 150, VERDE), W / 2, 1310, 1.1, "carimbo", 0.3)
    txt = _texto(["FICA ATÉ O FINAL:", f"QUAL MERCADO TEM {nome_prod.upper()} MAIS BARATO?"], 40, PRETO,
                 entre=10, largura_max=860)
    faixa = Image.new("RGBA", (900, txt.height + 36), AMARELO + (255,))
    faixa.alpha_composite(txt, ((900 - txt.width) // 2, 22))
    c.add(faixa, W / 2, 1500, 1.8, "sobe", 0.4)
    return c


def _cena_grade(ofertas, nomes, cores):
    c = Cena(*CENAS[1])
    c.add(_texto(["+ 4 QUE BAIXARAM", "DE PREÇO HOJE"], 80), W / 2, 250, 0.0, "carimbo", 0.22)
    xs, ys = [52 + 215, 52 + 430 + 30 + 215], [430 + 270, 430 + 540 + 30 + 270]
    for i, (it, b) in enumerate(ofertas[:4]):
        card = _cartao_oferta(it, b, nomes.get(b["m"], b["m"]), cores.get(b["m"], AZUL2))
        c.add(card, xs[i % 2], ys[i // 2], 0.4 + i * 0.8, "pop", 0.4)
    return c


def _cena_compara(item, nome_prod, nomes, cores):
    c = Cena(*CENAS[2])
    c.add(_texto([nome_prod.upper() + ":", "ONDE TÁ MAIS BARATO?"], 80), W / 2, 250, 0.0, "carimbo", 0.22)
    c.add(_foto(item.get("f"), (420, 300)), W / 2, 570, 0.4, "pop", 0.4)
    linhas = _quebrar(_RASCUNHO, item["n"], _f(36), 860, 2)
    c.add(_texto(linhas, 36, PRETO, entre=8), W / 2, 775, 0.7, "fade", 0.35)
    ofs = sorted(item["o"].items(), key=lambda x: x[1]["p"])[:4]
    menor = ofs[0][1]["p"]
    ordem = list(reversed(ofs))  # do mais caro para o mais barato: o mais barato entra por último
    pos = [(52 + 215, 990), (52 + 430 + 30 + 215, 990), (52 + 215, 1250), (52 + 430 + 30 + 215, 1250)]
    if len(ordem) == 3:
        pos[2] = (W / 2 - 40, 1250)
    for i, (m, o) in enumerate(ordem):
        barato = o["p"] <= menor + 0.001
        t = 1.3 + i * 1.0 + (0.5 if barato else 0)
        cx, cy = pos[i]
        c.add(_cartao_mercado(nomes.get(m, m), cores.get(m, AZUL2), o["p"], barato), cx, cy, t,
              "carimbo" if barato else "pop", 0.4)
        if barato:
            c.add(_etiqueta("MAIS BARATO", VERDE, 34), cx, cy + 128, t + 0.45, "carimbo", 0.3)
    return c


def _cena_cta(raiz):
    c = Cena(*CENAS[3])
    c.add(_texto(["VEJA O PREÇO", "DE TUDO, GRÁTIS"], 86), W / 2, 270, 0.0, "carimbo", 0.22)
    c.add(_texto("Exemplo:", 46), W / 2, 460, 0.3, "fade", 0.3)
    bx0, by0, bx1, by1 = 70, 510, 950, 610
    fb = _f(44)

    def barra(q, lt):
        if lt < 0.4:
            return
        d = ImageDraw.Draw(q)
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=50, fill=BRANCO, outline=AZUL2, width=6)
        d.ellipse([bx0 + 30, by0 + 30, bx0 + 70, by0 + 70], outline=CINZA, width=5)
        d.line([(bx0 + 64, by0 + 64), (bx0 + 82, by0 + 82)], fill=CINZA, width=5)
        n = int(min(1.0, max(0.0, (lt - 0.6) / 1.4)) * len(DOMINIO))  # digitando
        txt = DOMINIO[:n]
        d.text((bx0 + 110, by0 + 24), txt, font=fb, fill=PRETO)
        if n < len(DOMINIO) or int(lt * 3) % 2 == 0:  # cursor piscando
            x = bx0 + 110 + d.textlength(txt, font=fb) + 4
            d.line([(x, by0 + 22), (x, by1 - 22)], fill=AZUL2, width=4)

    c.extras.append(barra)
    setas = [_seta_parcial(k / 10, (bx0 + 70, by1 + 24), (W / 2 - 170, by1 + 330)) for k in range(11)]
    c.extras.append(lambda q, lt: q.alpha_composite(setas[int(min(1, max(0, (lt - 2.1) / 0.6)) * 10)]))
    cartao = Image.new("RGBA", (480, 440), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cartao)
    cd.rounded_rectangle([0, 0, 479, 439], radius=36, fill=(246, 249, 253), outline=(215, 222, 232), width=3)
    logo = _logo(raiz, 150)
    if logo:
        cartao.alpha_composite(logo, (165, 32))
    fx = _f(40)
    for i, t in enumerate(["+ de 28 mil produtos", "5 mercados", "3x por dia"]):
        cd.text(((480 - cd.textlength(t, font=fx)) / 2, 210 + i * 66), t, font=fx, fill=AZUL)
    c.add(cartao, W / 2 + 140, by1 + 400, 2.6, "pop", 0.4)
    c.add(_texto("LINK NA BIO", 84, AZUL2), W / 2, 1300, 3.1, "carimbo", 0.3, pulsa=True)
    c.add(_qr(f"https://{DOMINIO}/", 170).convert("RGBA"), W / 2, 1470, 3.4, "fade", 0.3)
    return c


def gerar(itens, feed, nomes, hoje, dia, pasta, raiz, P, lista_ofertas, escolher_produto):
    """Monta o vídeo do dia. Devolve (caminho do mp4, caminho da capa, legenda) ou None."""
    from .posts import _ffmpeg, TAGS
    exe = _ffmpeg()
    if not exe:
        log("Vídeo do TikTok: sem ffmpeg; pulei")
        return None
    mercados = feed.get("mercados") or {}
    cores = {m: _cor(v.get("cor", "")) for m, v in mercados.items()}
    mapa = {i["k"]: i for i in itens}
    ofertas = [x for x in lista_ofertas(mapa, feed, 40)
               if x[0].get("f") and not ALCOOL.search(x[0].get("n", "")) and not ALCOOL.search(x[0].get("c", "") or "")]
    ofertas = ofertas[:5]
    prod = escolher_produto(itens, dia, P)
    if len(ofertas) < 5 or not prod:
        log("Vídeo do TikTok: poucos dados hoje; pulei")
        return None
    item, nome_prod, slug = prod
    nome_curto = re.sub(r"\s*\(.*?\)", "", nome_prod).strip()
    cenas = [_cena_gancho(ofertas[0], nomes, cores, nome_curto, hoje), _cena_grade(ofertas[1:5], nomes, cores),
             _cena_compara(item, nome_curto, nomes, cores), _cena_cta(raiz)]
    mp4 = pasta / f"{hoje}-tiktok-dia.mp4"
    capa = pasta / f"{hoje}-tiktok-dia.jpg"
    cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-f", "lavfi", "-t", str(DURACAO), "-i", "anullsrc=r=44100:cl=stereo",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "64k", "-t", str(DURACAO), "-movflags", "+faststart", str(mp4)]
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(DURACAO * FPS)):
            t = i / FPS
            cena = next((c for c in cenas if c.t0 <= t < c.t1), cenas[-1])
            q = cena.quadro(t)
            if i == int(2.6 * FPS):
                q.save(capa, "JPEG", quality=88)  # capa: o gancho já completo
            proc.stdin.write(q.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=300) != 0:
            raise RuntimeError("ffmpeg terminou com erro")
    except Exception as e:
        log(f"Vídeo do TikTok: falhou ({e})")
        return None
    it0, b0 = ofertas[0]
    menor_m = min(item["o"].items(), key=lambda x: x[1]["p"])
    legenda = (f"Caiu {b0['pct']}% hoje em Ubatuba 😳 e no final: qual mercado tem {nome_curto.lower()} mais barato\n\n"
               f"🔥 {it0['n'][:50]}: de {_reais(b0['de'])} por {_reais(b0['por'])} no {nomes.get(b0['m'], '')}\n"
               f"✅ {nome_curto}: mais barato no {nomes.get(menor_m[0], menor_m[0])} ({_reais(menor_m[1]['p'])})\n\n"
               f"Preço de tudo, grátis: link na bio\n\n{TAGS} #achados #achadinhos")
    log(f"Vídeo do TikTok do dia pronto ({mp4.name})")
    return mp4, capa, legenda
