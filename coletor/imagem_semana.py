"""Imagens para compartilhar a "compra do mês" da semana (post e Status/Stories).

Gera, a cada coleta, site/compartilhar/compra-do-mes.png (1080x1350, post) e
site/compartilhar/compra-do-mes-story.png (1080x1920, Status do WhatsApp e Stories),
com o ranking da mesma lista de produtos somada em cada mercado.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

AZUL = (8, 38, 82)
AZUL2 = (13, 79, 160)
OURO = (245, 179, 1)
VERDE = (22, 121, 79)
VERDE_CLARO = (226, 244, 234)
CINZA = (107, 119, 133)
LINHA = (227, 232, 239)
FUNDO = (244, 247, 251)

_FONTES = {
    True: ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
           "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"],
    False: ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"],
}


def _fonte(tam, negrito=False):
    for f in _FONTES[negrito]:
        if Path(f).exists():
            return ImageFont.truetype(f, tam)
    return ImageFont.load_default(tam)


def _reais(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _qr(texto, tam):
    """QR code desenhado direto com o Pillow (sem depender de outro programa)."""
    import segno
    q = segno.make(texto, error="m")
    matriz = [list(l) for l in q.matrix]
    n = len(matriz) + 4
    img = Image.new("RGB", (n, n), "white")
    px = img.load()
    for y, linha in enumerate(matriz):
        for x, v in enumerate(linha):
            if v:
                px[x + 2, y + 2] = AZUL
    return img.resize((tam, tam), Image.NEAREST)


def _texto_centro(d, cx, y, txt, fonte, cor):
    w = d.textlength(txt, font=fonte)
    d.text((cx - w / 2, y), txt, font=fonte, fill=cor)


def _desenhar(largura, altura, snap, nomes, cidade, dominio, mercados):
    totais = snap["totais"]
    ordem = sorted(mercados, key=lambda m: totais[m])
    menor, maior = totais[ordem[0]], totais[ordem[-1]]
    story = altura > 1500
    img = Image.new("RGB", (largura, altura), FUNDO)
    d = ImageDraw.Draw(img)

    # topo azul
    topo = 330 if story else 290
    for y in range(topo):
        t = y / topo
        cor = tuple(int(AZUL[i] + (AZUL2[i] - AZUL[i]) * t) for i in range(3))
        d.line([(0, y), (largura, y)], fill=cor)
    y0 = 120 if story else 60
    marca = _fonte(62, True)
    w1 = d.textlength("OndeCompro", font=marca)
    w2 = d.textlength("?", font=marca)
    x = (largura - w1 - w2) / 2
    d.text((x, y0), "OndeCompro", font=marca, fill="white")
    d.text((x + w1, y0), "?", font=marca, fill=OURO)
    _texto_centro(d, largura / 2, y0 + 92, f"Compra do mês em {cidade}", _fonte(46, True), "white")
    ini = snap["data"][8:10] + "/" + snap["data"][5:7]
    _texto_centro(d, largura / 2, y0 + 158, f"{len(snap['linhas'])} produtos básicos · mesmos produtos em todos · {ini}",
                  _fonte(28), (205, 220, 240))

    # ranking
    y = topo + (90 if story else 60)
    _texto_centro(d, largura / 2, y, "Onde a mesma lista saiu mais barata", _fonte(36, True), AZUL)
    y += 80 if story else 70
    alt_cartao = 150 if story else 140
    margem = 70
    for i, m in enumerate(ordem):
        empate = totais[m] <= menor + 0.005
        caixa = [margem, y, largura - margem, y + alt_cartao - 22]
        d.rounded_rectangle(caixa, radius=26, fill=VERDE_CLARO if empate else "white",
                            outline=VERDE if empate else LINHA, width=4 if empate else 2)
        d.text((margem + 34, y + 28), f"{i + 1}º", font=_fonte(40, True), fill=VERDE if empate else CINZA)
        nome = nomes.get(m, {}).get("nome", m)
        d.text((margem + 120, y + 18), nome, font=_fonte(42, True), fill=AZUL)
        sub = "MAIS BARATO" if empate else f"+ {_reais(totais[m] - menor)}"
        d.text((margem + 120, y + 70), sub, font=_fonte(26, True), fill=VERDE if empate else CINZA)
        valor = _reais(totais[m])
        fv = _fonte(48, True)
        d.text((largura - margem - 34 - d.textlength(valor, font=fv), y + 30), valor, font=fv, fill=VERDE if empate else AZUL)
        y += alt_cartao

    # diferença
    if maior - menor >= 0.01:
        y += 20 if story else 6
        _texto_centro(d, largura / 2, y, f"Diferença de {_reais(maior - menor)} na mesma compra", _fonte(36, True), VERDE)
        y += 56

    # no formato Status/Stories sobra espaço: mostra o que tem na lista
    if story:
        y += 40
        _texto_centro(d, largura / 2, y, "O que entrou na lista", _fonte(30, True), AZUL)
        y += 58
        itens = [l["item"] for l in snap["linhas"]]
        meio = (len(itens) + 1) // 2
        f = _fonte(28)
        for col, grupo in enumerate((itens[:meio], itens[meio:])):
            for j, nome_item in enumerate(grupo):
                d.text((margem + 40 + col * (largura - 2 * margem) / 2, y + j * 44), "• " + nome_item, font=f, fill=CINZA)

    # rodapé com QR
    qr_tam = 230 if story else 190
    base = altura - (330 if story else 250)
    d.line([(margem, base - 30), (largura - margem, base - 30)], fill=LINHA, width=2)
    img.paste(_qr(dominio, qr_tam), (margem, base))
    tx = margem + qr_tam + 40
    d.text((tx, base + 14), "Compare produto por produto", font=_fonte(34, True), fill=AZUL)
    d.text((tx, base + 64), "e veja as ofertas da semana:", font=_fonte(30), fill=CINZA)
    site = dominio.split("//")[-1]
    d.text((tx, base + 118), site, font=_fonte(36 if len(site) < 26 else 28, True), fill=AZUL2)
    d.text((tx, base + 168), "Grátis · sem cadastro", font=_fonte(26), fill=CINZA)
    return img


def _previa(snap, nomes, cidade, dominio, mercados):
    """Imagem 1200x630 que aparece quando alguém compartilha o link (WhatsApp, Facebook…)."""
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), FUNDO)
    d = ImageDraw.Draw(img)
    for x in range(W):
        t = x / W
        d.line([(x, 0), (x, H)], fill=tuple(int(AZUL[i] + (AZUL2[i] - AZUL[i]) * t) for i in range(3)))
    marca = _fonte(84, True)
    d.text((70, 70), "OndeCompro", font=marca, fill="white")
    d.text((70 + d.textlength("OndeCompro", font=marca), 70), "?", font=marca, fill=OURO)
    d.text((72, 180), f"Preços dos mercados de {cidade}", font=_fonte(44, True), fill="white")
    d.text((72, 240), "Veja onde cada produto está mais barato", font=_fonte(34), fill=(205, 220, 240))
    linhas = snap.get("linhas") if snap else None
    if linhas:
        totais = snap["totais"]
        ordem = sorted(mercados, key=lambda m: totais[m])
        menor = totais[ordem[0]]
        d.rounded_rectangle([70, 330, W - 70, 560], radius=28, fill="white")
        d.text((105, 352), "Compra do mês desta semana", font=_fonte(30, True), fill=CINZA)
        x = 105
        for m in ordem[:4]:
            empate = totais[m] <= menor + 0.005
            nome = nomes.get(m, {}).get("nome", m)
            d.text((x, 410), nome, font=_fonte(30, True), fill=VERDE if empate else AZUL)
            d.text((x, 455), _reais(totais[m]), font=_fonte(40, True), fill=VERDE if empate else AZUL)
            if empate:
                d.text((x, 510), "MAIS BARATO", font=_fonte(22, True), fill=VERDE)
            x += (W - 210) // 4
    else:
        d.text((72, 360), dominio.split("//")[-1], font=_fonte(48, True), fill=OURO)
        d.text((72, 440), "Grátis · sem cadastro · atualizado 3 vezes por dia", font=_fonte(32), fill="white")
    return img


def gerar(snap, nomes, cidade, dominio, mercados, pasta_site):
    """Salva as duas imagens em site/compartilhar/. Devolve a lista de arquivos gerados."""
    pasta = Path(pasta_site) / "compartilhar"
    pasta.mkdir(parents=True, exist_ok=True)
    _previa(snap, nomes, cidade, dominio, mercados).save(pasta / "previa.png", optimize=True)
    saida = ["compartilhar/previa.png"]
    if not snap.get("linhas"):
        return saida
    for nome, (w, h) in {"compra-do-mes.png": (1080, 1350), "compra-do-mes-story.png": (1080, 1920)}.items():
        img = _desenhar(w, h, snap, nomes, cidade, dominio, mercados)
        img.save(pasta / nome, optimize=True)
        saida.append(f"compartilhar/{nome}")
    return saida
