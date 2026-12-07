"""Visual novo dos posts do Instagram e Facebook (aprovado pelo João Pedro em 05/12/2026).

- "ofertas": OFERTAS DO DIA, 6 cartões com foto, mercado, preço e quanto custa a menos que no
  mercado seguinte. Escolha: produto vendido em 3 ou mais mercados, até R$ 60, mais barato num
  mercado que nos outros, de preferência coisa básica do dia a dia, sem bebida alcoólica.
- "produto": QUAL É MAIS BARATO?, um produto com foto e o preço em cada mercado (barras).

A arte é feita em 1080x1350; a vertical e a de Stories (1080x1920) usam a mesma arte no meio,
com o topo e o pé livres para os botões do Instagram e do TikTok.
"""
import io
import re
import unicodedata

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AZUL = (8, 38, 82)
AZUL2 = (13, 79, 160)
OURO = (245, 179, 1)
BRANCO = (255, 255, 255)
ESCURO = (17, 24, 39)
CINZA = (100, 112, 128)
VERDE = (22, 140, 79)
CINZA_BARRA = (232, 236, 242)

_FONTES = {
    "forte": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"],
    "estreita": ["/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf", "C:/Windows/Fonts/arialnb.ttf",
                 "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf"],
    "normal": ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"],
}
_CACHE_FONTE = {}


def _f(tam, tipo="forte"):
    k = (tam, tipo)
    if k not in _CACHE_FONTE:
        for caminho in _FONTES[tipo]:
            try:
                _CACHE_FONTE[k] = ImageFont.truetype(caminho, tam)
                break
            except OSError:
                continue
        else:
            _CACHE_FONTE[k] = ImageFont.load_default(tam)
    return _CACHE_FONTE[k]


def _hex(h, padrao=AZUL2):
    try:
        return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    except Exception:
        return padrao


def _reais(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _norm(s):
    return unicodedata.normalize("NFD", (s or "").lower()).encode("ascii", "ignore").decode()


# ---------------------------------------------------------------- fotos

_FOTOS = {}


def foto(url, w, h):
    """Foto do produto em fundo branco, cabendo em w x h. None se não der para baixar."""
    if not url:
        return None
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
        im = base.convert("RGB")
        k = min(w / im.width, h / im.height)
        return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    except Exception:
        _FOTOS.pop(url, None)
        return None


# ---------------------------------------------------------------- escolha das ofertas

ALCOOL = re.compile(r"\b(cerveja|chopp|vodka|gin|whisky|whiskey|vinho|cachaca|licor|rum|tequila|espumante|"
                    r"aperitivo|sake|conhaque|bebida mista|drink pronto|skol beats|ice)\b")
CATEGORIAS = {"Alimentos", "Mercearia", "Frios e Laticínios", "Açougue e Peixaria", "Hortifrúti", "Limpeza",
              "Higiene e Beleza", "Bebidas", "Padaria", "Congelados", "Bebê", "Doces e Bomboniere", "Pet"}
BASICOS = re.compile(
    r"\b(arroz|feijao|cafe|oleo|leite|acucar|farinha|macarrao|ovos|frango|carne|patinho|acem|alcatra|picanha|"
    r"linguica|queijo|presunto|mussarela|manteiga|margarina|requeijao|iogurte|pao|biscoito|bolacha|molho|extrato|"
    r"sardinha|atum|papel higienico|sabao|detergente|amaciante|desinfetante|agua sanitaria|creme dental|sabonete|"
    r"shampoo|desodorante|fralda|refrigerante|suco|achocolatado|cereal|aveia|azeite|banana|batata|tomate|cebola|"
    r"racao)\b")


def escolher_ofertas(itens, limite=6, checar_foto=True):
    """Lista de ofertas úteis: [{n, f, m, p, m2, p2}] (m2/p2 = o mercado seguinte mais barato)."""
    cands = []
    for it in itens:
        n = _norm(it.get("n"))
        if it.get("c") not in CATEGORIAS or ALCOOL.search(n) or not it.get("f"):
            continue
        ofs = sorted((o["p"], m) for m, o in it["o"].items() if o.get("p"))
        if len(ofs) < 3:
            continue
        p, m = ofs[0]
        p2, m2 = ofs[1]
        if p < 2 or p > 60 or ofs[-1][0] / p > 2.0:  # muito barato, caro, ou diferença grande demais (erro de cadastro)
            continue
        eco = p2 - p
        if eco < 1.0 or eco / p2 < 0.12:
            continue
        basico = bool(BASICOS.search(n))
        nota = (eco / p2 * 100) * (1 + 0.3 * (len(ofs) - 3)) * (2 if basico else 1)
        cands.append((nota, it, m, p, m2, p2))
    cands.sort(key=lambda x: -x[0])
    lista, por_cat, por_mercado = [], {}, {}
    for _, it, m, p, m2, p2 in cands:
        if por_cat.get(it["c"], 0) >= 2 or por_mercado.get(m, 0) >= 3:
            continue
        if checar_foto and foto(it["f"], 170, 170) is None:  # sem foto não entra (no post)
            continue
        lista.append({"k": it["k"], "n": it["n"], "f": it["f"], "m": m, "p": p, "m2": m2, "p2": p2})
        por_cat[it["c"]] = por_cat.get(it["c"], 0) + 1
        por_mercado[m] = por_mercado.get(m, 0) + 1
        if len(lista) == limite:
            break
    return lista


def escolher_produto(achados):
    """O produto de destaque do 'qual é mais barato': mais mercados, maior diferença, com foto."""
    bons = [it for it in achados if len(it["o"]) >= 3 and it.get("f")] or [it for it in achados if len(it["o"]) >= 2 and it.get("f")]

    def chave(it):
        ps = [o["p"] for o in it["o"].values()]
        return (-len(ps), -(max(ps) - min(ps)))
    for it in sorted(bons, key=chave)[:8]:
        ps = [o["p"] for o in it["o"].values()]
        if max(ps) / max(0.01, min(ps)) > 2.0:
            continue
        if foto(it["f"], 300, 300) is not None:
            return it
    return None


# ---------------------------------------------------------------- desenho

def _quebrar(d, texto, fonte, largura, n=2):
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        t = (atual + " " + p).strip()
        if d.textlength(t, font=fonte) <= largura:
            atual = t
        else:
            if atual:
                linhas.append(atual)
            atual = p
            if len(linhas) == n:
                break
    if len(linhas) < n and atual:
        linhas.append(atual)
    linhas = linhas[:n] or [""]
    if " ".join(linhas) != texto:
        while linhas[-1] and d.textlength(linhas[-1] + "…", font=fonte) > largura:
            linhas[-1] = linhas[-1][:-1]
        linhas[-1] = linhas[-1].rstrip() + "…"
    return linhas


_SOBRA = re.compile(r"\b(Antitranspirante|Anticárie|com Flúor|Matinal|Torrado e Moído|Tipo [ÚU]nico|Tipo 1|"
                    r"Descartável|Tradicional|Original|Refrigerante|Líquido|Concentrado|Pacote|Caixa|Garrafa|Frasco|"
                    r"Pote|Pouch|Lata|Sachê|Bisnaga|Bandeja|Embalagem Econômica)\b", re.I)


def nome_curto(n):
    n = re.sub(r"\s*-\s*(?=\d)", " ", n or "")
    n = _SOBRA.sub(" ", n)
    return re.sub(r"\s+", " ", n).strip(" -·")


def _fundo(w, h, dy=0, total=None, bolhas_on=True):
    """Fundo azul em degradê. dy/total: pedaço de uma tela maior (para a arte colada na vertical sem emenda)."""
    total = total or h
    im = Image.new("RGB", (w, h), AZUL)
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = (y + dy) / total * 0.8
        d.line([(0, y), (w, y)], fill=tuple(int(AZUL[i] + (AZUL2[i] - AZUL[i]) * t) for i in range(3)))
    bolhas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    b = ImageDraw.Draw(bolhas)
    b.ellipse([w - 380, -200, w + 180, 360], fill=(255, 255, 255, 18))
    b.ellipse([-260, h - 420, 260, h + 100], fill=OURO + (22,))
    if bolhas_on:
        im.paste(bolhas, (0, 0), bolhas)
    return im


def _topo(im, titulo, sub, data):
    d = ImageDraw.Draw(im)
    w = im.width
    f = _f(40)
    d.text((60, 52), "OndeCompro", font=f, fill=BRANCO)
    d.text((60 + d.textlength("OndeCompro", font=f), 52), "?", font=f, fill=OURO)
    fd = _f(26)
    tw = d.textlength(data, font=fd)
    d.rounded_rectangle([w - 60 - tw - 36, 50, w - 60, 98], 24, fill=AZUL, outline=BRANCO, width=2)
    d.text((w - 60 - tw - 18, 60), data, font=fd, fill=BRANCO)
    tam = 86
    while tam > 50 and d.textlength(titulo, font=_f(tam, "estreita")) > w - 120:
        tam -= 4
    d.text((60, 118 + (86 - tam) // 2), titulo, font=_f(tam, "estreita"), fill=OURO)
    d.text((62, 222), sub, font=_f(32, "normal"), fill=(220, 230, 245))


def _rodape(im, y, link):
    d = ImageDraw.Draw(im)
    w = im.width
    d.rounded_rectangle([60, y, w - 60, y + 88], 44, fill=OURO)
    d.text((100, y + 12), "Compare qualquer produto, grátis:", font=_f(23, "normal"), fill=AZUL)
    d.text((100, y + 40), link, font=_f(32), fill=AZUL)
    seta = "link na bio ➜"
    d.text((w - 100 - d.textlength(seta, font=_f(28)), y + 28), seta, font=_f(28), fill=AZUL)


def _sombra(im, caixa, raio):
    s = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle([caixa[0], caixa[1] + 10, caixa[2], caixa[3] + 10], raio, fill=(0, 0, 0, 90))
    s = s.filter(ImageFilter.GaussianBlur(14))
    im.paste(s, (0, 0), s)


def _arte_ofertas(dados, nomes, cores, w=1080, h=1350, fundo=None):
    im = fundo or _fundo(w, h)
    _topo(im, "OFERTAS DO DIA", "Mesmo produto, mais barato em Ubatuba hoje", dados["data_curta"])
    d = ImageDraw.Draw(im)
    lista = dados["ofertas"][:6]
    cw, ch, gx, gy, y0 = (w - 120 - 24) // 2, 296, 24, 20, 284
    if len(lista) <= 4:  # 4 ofertas: cartões mais altos
        ch, y0 = 450, 290
    for idx, x in enumerate(lista):
        c, r = idx % 2, idx // 2
        X, Y = 60 + c * (cw + gx), y0 + r * (ch + gy)
        extra = ch - 296
        _sombra(im, (X, Y, X + cw, Y + ch), 30)
        d.rounded_rectangle([X, Y, X + cw, Y + ch], 30, fill=BRANCO)
        tf = 170 + extra // 2
        ft = foto(x["f"], tf, tf)
        if ft:
            im.paste(ft, (X + 20 + (tf - ft.width) // 2, Y + 24 + (tf - ft.height) // 2))
        pct = round((x["p2"] - x["p"]) / x["p2"] * 100)
        d.ellipse([X + cw - 112, Y - 22, X + cw - 6, Y + 84], fill=OURO)
        s, fs = f"-{pct}%", _f(32, "estreita")
        d.text((X + cw - 59 - d.textlength(s, font=fs) / 2, Y + 12), s, font=fs, fill=AZUL)
        tx = X + tf + 35
        tw = cw - tf - 35 - 20
        ty = Y + 92 + extra // 3
        mn = nomes.get(x["m"], x["m"]).upper()
        fm = _f(22)
        d.rounded_rectangle([tx, ty, tx + d.textlength(mn, font=fm) + 28, ty + 36], 18, fill=_hex(cores.get(x["m"])))
        d.text((tx + 14, ty + 5), mn, font=fm, fill=BRANCO)
        fn = _f(24, "estreita")
        for i, linha in enumerate(_quebrar(d, nome_curto(x["n"]), fn, tw, 2)):
            d.text((tx, ty + 46 + i * 29), linha, font=fn, fill=ESCURO)
        d.text((X + 22, Y + 198 + extra), _reais(x["p"]), font=_f(52, "estreita"), fill=VERDE)
        e = f"{_reais(x['p2'] - x['p'])} a menos que no {nomes.get(x['m2'], x['m2'])}"
        fe = _f(21, "normal")
        d.text((X + 24, Y + 258 + extra), _quebrar(d, e, fe, cw - 44, 1)[0], font=fe, fill=CINZA)
    _rodape(im, h - 112, "ondecomproubatuba.com.br")
    return im


def _arte_produto(dados, nomes, cores, w=1080, h=1350, fundo=None):
    it = dados["destaque"]
    im = fundo or _fundo(w, h)
    _topo(im, "QUAL É MAIS BARATO?", "O mesmo produto nos mercados de Ubatuba", dados["data_curta"])
    d = ImageDraw.Draw(im)
    ofs = sorted(((m, o["p"]) for m, o in it["o"].items()), key=lambda x: x[1])[:5]
    bh = 100 if len(ofs) <= 4 else 84
    X, Y, W = 60, 290, w - 120
    H = 380 + len(ofs) * (bh + 18) + 60
    _sombra(im, (X, Y, X + W, Y + H), 36)
    d.rounded_rectangle([X, Y, X + W, Y + H], 36, fill=BRANCO)
    ft = foto(it.get("f"), 300, 300)
    if ft:
        im.paste(ft, (X + 30 + (300 - ft.width) // 2, Y + 30 + (300 - ft.height) // 2))
    fn = _f(40, "estreita")
    for i, linha in enumerate(_quebrar(d, nome_curto(it["n"]), fn, W - 380, 3)):
        d.text((X + 350, Y + 60 + i * 50), linha, font=fn, fill=ESCURO)
    menor, maior = ofs[0][1], ofs[-1][1]
    if maior - menor >= 0.01:
        d.text((X + 350, Y + 230), f"Economia de até {_reais(maior - menor)}", font=_f(30), fill=VERDE)
    by = Y + 380
    fb, fpv = _f(32), _f(48 if bh >= 100 else 42, "estreita")
    for i, (m, p) in enumerate(ofs):
        yy = by + i * (bh + 18)
        melhor = p <= menor + 0.005
        larg = int((W - 60) * (0.55 + 0.45 * (p / maior)))
        d.rounded_rectangle([X + 30, yy, X + 30 + larg, yy + bh], 22, fill=_hex(cores.get(m)) if melhor else CINZA_BARRA)
        cor_txt = BRANCO if melhor else ESCURO
        d.text((X + 54, yy + (14 if melhor else (bh - 36) // 2)), nomes.get(m, m), font=fb, fill=cor_txt)
        pv = _reais(p)
        d.text((X + 30 + larg - 24 - d.textlength(pv, font=fpv), yy + (bh - 60) // 2 + 2), pv, font=fpv, fill=cor_txt)
        if melhor:
            tag, ft2 = "MAIS BARATO", _f(20)
            d.rounded_rectangle([X + 52, yy + bh - 44, X + 74 + d.textlength(tag, font=ft2), yy + bh - 12], 16, fill=OURO)
            d.text((X + 63, yy + bh - 40), tag, font=ft2, fill=AZUL)
    d.text((X + 30, by + len(ofs) * (bh + 18) + 10), f"Preços dos sites dos mercados · {dados['data_curta']}",
           font=_f(22, "normal"), fill=CINZA)
    _rodape(im, h - 112, "ondecomproubatuba.com.br")
    return im


def desenhar(dados, w, h, nomes, cores):
    """Arte no tamanho pedido (1080x1350 ou 1080x1920)."""
    fazer = _arte_ofertas if dados["visual"] == "ofertas" else _arte_produto
    if h <= 1350:
        arte = fazer(dados, nomes, cores)
        return arte.resize((w, h), Image.LANCZOS) if (w, h) != arte.size else arte
    dy = (h - 1350) // 2
    tela = _fundo(w, h)
    arte = fazer(dados, nomes, cores, fundo=_fundo(1080, 1350, dy, h, bolhas_on=False))
    # cola só o que não é fundo: a tela de trás já tem o degradê (e as bolhas) no tamanho certo
    mascara = Image.new("L", arte.size, 0)
    ref = _fundo(1080, 1350, dy, h, bolhas_on=False)
    from PIL import ImageChops
    dif = ImageChops.difference(arte, ref).convert("L").point(lambda v: 255 if v > 6 else 0)
    mascara.paste(dif, (0, 0))
    mascara = mascara.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1))
    tela.paste(arte, ((w - 1080) // 2, dy), mascara)
    return tela
