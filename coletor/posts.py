"""Posts prontos para as redes sociais (gerados a cada coleta).

Tipos (decididos com o João Pedro):
- "ranking": compra do mês da semana — só às segundas;
- "ofertas": o que mais baixou de preço — todo dia;
- "produto": onde está mais barato um produto do dia a dia (um diferente por dia) — todo dia.

Para cada post: imagem de post (1080x1350, JPEG — o Instagram só aceita JPEG), imagem vertical
(1080x1920, para TikTok, Status e Canal do WhatsApp) e a legenda. Ficam em site/compartilhar/posts/
e a página site/postar.html junta tudo com botões de baixar, copiar e compartilhar no celular.
A lista do dia vai em dados/posts_hoje.json, que o coletor.postar usa para publicar no Facebook e Instagram.
"""
import html
import json
import re
from datetime import datetime

from PIL import Image, ImageDraw

from .comum import DADOS, log, salvar_json
from .imagem_semana import AZUL, AZUL2, CINZA, FUNDO, LINHA, OURO, VERDE, VERDE_CLARO, _fonte, _qr, _reais

# produtos que entram no "produto do dia" (um por dia, em rodízio)
DO_DIA = ["cafe", "arroz", "leite", "oleo-de-soja", "feijao", "acucar", "papel-higienico", "carne-moida",
          "sabao-em-po", "frango", "cerveja", "ovos", "detergente", "macarrao", "fralda", "refrigerante",
          "manteiga", "creme-dental", "queijo", "amaciante", "biscoito", "achocolatado", "banana", "racao-cachorro"]
TAGS = "#Ubatuba #UbatubaSP #supermercado #economia #ofertas #precos"


def _quebrar(d, texto, fonte, largura):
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
    return linhas


def _base(w, h, titulo, subtitulo, cidade):
    img = Image.new("RGB", (w, h), FUNDO)
    d = ImageDraw.Draw(img)
    story = h > 1500
    topo = 330 if story else 280
    for y in range(topo):
        t = y / topo
        d.line([(0, y), (w, y)], fill=tuple(int(AZUL[i] + (AZUL2[i] - AZUL[i]) * t) for i in range(3)))
    y0 = 110 if story else 50
    m = _fonte(50, True)
    w1, w2 = d.textlength("OndeCompro", font=m), d.textlength("?", font=m)
    x = (w - w1 - w2) / 2
    d.text((x, y0), "OndeCompro", font=m, fill="white")
    d.text((x + w1, y0), "?", font=m, fill=OURO)
    ft = _fonte(46, True)
    linhas = _quebrar(d, titulo, ft, w - 120)[:2]
    if len(linhas) > 1:  # título em 2 linhas: o topo azul cresce
        topo += 56
        for y in range(topo - 56, topo):
            d.line([(0, y), (w, y)], fill=AZUL2)
    for i, l in enumerate(linhas):
        d.text(((w - d.textlength(l, font=ft)) / 2, y0 + 78 + i * 56), l, font=ft, fill="white")
    fs = _fonte(28)
    d.text(((w - d.textlength(subtitulo, font=fs)) / 2, topo - 52), subtitulo, font=fs, fill=(205, 220, 240))
    return img, d, topo


def _rodape(img, d, w, h, url):
    story = h > 1500
    qr = 200 if story else 170
    base = h - (300 if story else 220)
    d.line([(70, base - 26), (w - 70, base - 26)], fill=LINHA, width=2)
    img.paste(_qr(url, qr), (70, base))
    tx = 70 + qr + 36
    d.text((tx, base + 12), "Todos os preços, grátis:", font=_fonte(30, True), fill=AZUL)
    site = url.split("//")[-1].split("/")[0]  # o QR code leva para a página certa; no texto, só o site
    f = _fonte(34, True)
    d.text((tx, base + 60), site, font=f, fill=AZUL2)
    d.text((tx, base + 112), "Preços dos sites dos mercados", font=_fonte(24), fill=CINZA)


def _caber(d, texto, fonte, largura):
    if d.textlength(texto, font=fonte) <= largura:
        return texto
    while texto and d.textlength(texto + "…", font=fonte) > largura:
        texto = texto[:-1]
    return texto.rstrip(" -·,") + "…"


def _cartoes(d, w, y, linhas, alt, fim, k=1.0):
    """linhas: (titulo, detalhe, valor, destaque); k = escala das letras (maior no formato vertical)"""
    for tit, det, val, dest in linhas:
        if y + alt > fim:
            break
        d.rounded_rectangle([70, y, w - 70, y + alt - 18], radius=22, fill=VERDE_CLARO if dest else "white",
                            outline=VERDE if dest else LINHA, width=3 if dest else 2)
        fv = _fonte(int(40 * k), True)
        vw = d.textlength(val, font=fv)
        livre = w - 100 - vw - 30 - 100
        ftit, fdet = _fonte(int(30 * k), True), _fonte(int(25 * k), True)
        meio = y + (alt - 18) / 2
        d.text((100, meio - 46 * k), _caber(d, tit, ftit, livre), font=ftit, fill=AZUL)
        d.text((100, meio + 4 * k), _caber(d, det, fdet, livre), font=fdet, fill=VERDE if dest else CINZA)
        d.text((w - 100 - vw, meio - 26 * k), val, font=fv, fill=VERDE if dest else AZUL)
        y += alt
    return y


def _desenhar(tipo, dados, w, h, cidade, url):
    img, d, topo = _base(w, h, dados["titulo"], dados["sub"], cidade)
    story = h > 1500
    y = topo + (70 if story else 40)
    fim = h - (360 if story else 270)
    alt = 190 if story else 118
    _cartoes(d, w, y, dados["cartoes"], alt, fim, 1.22 if story else 1.0)
    _rodape(img, d, w, h, url)
    return img


def _limpo(n, tam=48):
    n = re.sub(r"\s+", " ", n or "").strip()
    return n if len(n) <= tam else n[: tam - 1].rstrip() + "…"


def _ofertas(itens_mapa, feed, nomes):
    vistos, lista, por_mercado = set(), [], {}
    fontes = (feed.get("baixaram") or []) + (feed.get("promocoes") or [])
    # primeiro os produtos vendidos em mais de um mercado (os mais comuns), depois o maior desconto
    fontes = sorted(fontes, key=lambda b: (-(len((itens_mapa.get(b.get("k")) or {}).get("o", {})) >= 2), -b.get("pct", 0)))
    for b in fontes:
        it = itens_mapa.get(b.get("k"))
        if not it or b["k"] in vistos or not b.get("de") or not b.get("por"):
            continue
        if b["de"] < 3 or not (5 <= b.get("pct", 0) <= 70):
            continue  # muito barato ou desconto estranho (pode ser erro do site)
        if por_mercado.get(b["m"], 0) >= 3:
            continue  # no máximo 3 do mesmo mercado
        vistos.add(b["k"])
        por_mercado[b["m"]] = por_mercado.get(b["m"], 0) + 1
        lista.append((it, b))
        if len(lista) == 6:
            break
    if len(lista) < 3:
        return None
    cartoes = [(_limpo(it["n"]), f"{nomes.get(b['m'], b['m'])} · de {_reais(b['de'])} (-{b['pct']}%)", _reais(b["por"]), True)
               for it, b in lista]
    legenda = ("🔥 Baixou de preço hoje nos mercados de Ubatuba\n\n"
               + "\n".join(f"• {_limpo(it['n'], 60)}: de {_reais(b['de'])} por {_reais(b['por'])} no {nomes.get(b['m'], b['m'])}"
                           for it, b in lista)
               + "\n\nCompare qualquer produto no OndeCompro? (link na bio): ondecomproubatuba.com.br\n\n" + TAGS)
    return {"titulo": "Baixou de preço hoje", "cartoes": cartoes, "legenda": legenda, "link": "https://ondecomproubatuba.com.br/"}


def _produto(itens, feed, nomes, dia, P):
    from . import precos_seo
    termos = {t[0]: t for t in precos_seo.TERMOS}
    ordem = [s for s in DO_DIA if s in termos]
    for tentativa in range(len(ordem)):
        slug = ordem[(dia + tentativa) % len(ordem)]
        _, nome, grupo, padrao, proib = termos[slug]
        achados = [it for it in precos_seo._escolher(itens, padrao, proib, P._norm, pet=grupo == "Pet") if len(it["o"]) >= 2]
        if len(achados) < 3:
            continue
        sel = achados[:5]
        cartoes = []
        for it in sel:
            m, o = min(it["o"].items(), key=lambda x: x[1]["p"])
            cartoes.append((_limpo(it["n"]), f"mais barato no {nomes.get(m, m)}", _reais(o["p"]), True))
        legenda = (f"🛒 Onde está o {nome.lower()} mais barato hoje em Ubatuba?\n\n"
                   + "\n".join(f"• {_limpo(it['n'], 60)}: {_reais(min(o['p'] for o in it['o'].values()))} no "
                               f"{nomes.get(min(it['o'].items(), key=lambda x: x[1]['p'])[0], '')}" for it in sel)
                   + f"\n\nTodos os preços de {nome.lower()} (link na bio): ondecomproubatuba.com.br/preco-{slug}.html\n\n" + TAGS)
        return {"titulo": f"Onde está o {nome.lower()} mais barato hoje?", "cartoes": cartoes, "legenda": legenda,
                "link": f"https://ondecomproubatuba.com.br/preco-{slug}.html", "slug": slug}
    return None


def _ranking(snap, nomes):
    if not snap or not snap.get("linhas"):
        return None
    t = snap["totais"]
    ordem = sorted(t, key=t.get)
    menor = t[ordem[0]]
    cartoes = [(nomes.get(m, m), "MAIS BARATO" if t[m] <= menor + 0.005 else f"+ {_reais(t[m] - menor)}", _reais(t[m]),
                t[m] <= menor + 0.005) for m in ordem]
    pos = ["🥇", "2º", "3º", "4º", "5º", "6º"]
    legenda = (f"🛒 Compra do mês em Ubatuba — semana de {snap['data'][8:10]}/{snap['data'][5:7]}\n\n"
               f"Somamos os mesmos {len(snap['linhas'])} produtos básicos (mesma marca e tamanho) em cada mercado:\n\n"
               + "\n".join(f"{pos[i]} {nomes.get(m, m)}: {_reais(t[m])}" for i, m in enumerate(ordem))
               + f"\n\nDiferença de {_reais(t[ordem[-1]] - menor)} na mesma compra.\n"
               "Produto por produto (link na bio): ondecomproubatuba.com.br/resumo.html\n\n" + TAGS)
    return {"titulo": "Compra do mês: onde saiu mais barato", "cartoes": cartoes, "legenda": legenda,
            "link": "https://ondecomproubatuba.com.br/resumo.html"}


def gerar(itens, feed, snap, P):
    """Gera as imagens, a página postar.html e dados/posts_hoje.json."""
    nomes = {m: v.get("nome", m) for m, v in (feed.get("mercados") or {}).items()}
    hoje = feed["data"]
    dia = datetime.strptime(hoje, "%Y-%m-%d").toordinal()
    segunda = datetime.strptime(hoje, "%Y-%m-%d").weekday() == 0
    mapa = {i["k"]: i for i in itens}
    pasta = P.SITE / "compartilhar" / "posts"
    pasta.mkdir(parents=True, exist_ok=True)
    for f in pasta.glob("*"):
        if not f.name.startswith(hoje):
            f.unlink()  # só ficam os posts do dia
    candidatos = []
    if segunda:
        candidatos.append(("ranking", _ranking(snap, nomes)))
    candidatos.append(("ofertas", _ofertas(mapa, feed, nomes)))
    candidatos.append(("produto", _produto(itens, feed, nomes, dia, P)))
    posts = []
    for tipo, dados in candidatos:
        if not dados:
            continue
        dados["sub"] = f"Preços de {hoje[8:10]}/{hoje[5:7]}/{hoje[:4]} · Ubatuba"
        base = f"{hoje}-{tipo}"
        for sufixo, (w, h) in (("", (1080, 1350)), ("-vertical", (1080, 1920))):
            img = _desenhar(tipo, dados, w, h, "Ubatuba", dados["link"])
            img.save(pasta / f"{base}{sufixo}.jpg", "JPEG", quality=90, optimize=True)
        posts.append({"id": base, "tipo": tipo, "legenda": dados["legenda"], "link": dados["link"],
                      "imagem": f"compartilhar/posts/{base}.jpg", "vertical": f"compartilhar/posts/{base}-vertical.jpg"})
    salvar_json(DADOS / "posts_hoje.json", {"data": hoje, "posts": posts})
    _pagina(posts, hoje, P)
    log(f"Posts do dia: {', '.join(p['tipo'] for p in posts) or 'nenhum'}")
    return posts


def _pagina(posts, hoje, P):
    esc = html.escape
    nomes_tipo = {"ranking": "Ranking da semana", "ofertas": "Ofertas do dia", "produto": "Produto do dia"}
    blocos = ""
    for p in posts:
        blocos += f"""
    <section class="post" data-post>
      <h2>{esc(nomes_tipo.get(p['tipo'], p['tipo']))}</h2>
      <div class="post-imgs">
        <a href="{p['imagem']}" download><img src="{p['imagem']}" alt="Post" loading="lazy"></a>
        <a href="{p['vertical']}" download><img src="{p['vertical']}" alt="Post vertical" loading="lazy"></a>
      </div>
      <textarea readonly rows="7">{esc(p['legenda'])}</textarea>
      <div class="post-botoes">
        <button type="button" data-copiar>Copiar legenda</button>
        <button type="button" data-compartilhar="{p['vertical']}">Compartilhar (WhatsApp / TikTok)</button>
        <button type="button" data-compartilhar="{p['imagem']}">Compartilhar imagem quadrada</button>
      </div>
    </section>"""
    if not blocos:
        blocos = "<p>Ainda não há posts prontos hoje. Volte depois da próxima atualização.</p>"
    corpo = f"""    <h1>Posts do dia</h1>
    <p class="nota">Página de trabalho do OndeCompro? (não aparece no Google). Gerada sozinha a cada atualização, com os preços de {esc(hoje[8:10] + '/' + hoje[5:7])}.
    Facebook e Instagram são postados pelo robô. Para o Canal do WhatsApp e o TikTok: toque em <b>Compartilhar</b>
    (no celular abre a lista de apps) ou baixe a imagem e cole a legenda.</p>
{blocos}
    <script>
    document.addEventListener("click", async (ev) => {{
      const b = ev.target.closest("button");
      if (!b) return;
      const post = b.closest("[data-post]"), texto = post.querySelector("textarea").value;
      if (b.hasAttribute("data-copiar")) {{
        try {{ await navigator.clipboard.writeText(texto); }} catch (e) {{ post.querySelector("textarea").select(); document.execCommand("copy"); }}
        b.textContent = "Legenda copiada ✓";
        return;
      }}
      const url = b.dataset.compartilhar;
      try {{ await navigator.clipboard.writeText(texto); }} catch (e) {{}}
      try {{
        const blob = await (await fetch(url)).blob();
        const arq = new File([blob], url.split("/").pop(), {{ type: "image/jpeg" }});
        if (navigator.canShare && navigator.canShare({{ files: [arq] }})) {{
          await navigator.share({{ files: [arq], text: texto }});
          return;
        }}
      }} catch (e) {{ if (e && e.name === "AbortError") return; }}
      const a = document.createElement("a"); a.href = url; a.download = url.split("/").pop(); a.click();
      b.textContent = "Imagem baixada · legenda copiada ✓";
    }});
    </script>
"""
    h = P.moldura("postar.html", "Posts do dia", "Posts prontos do OndeCompro?.", corpo)
    h = h.replace('<meta name="description"', '<meta name="robots" content="noindex, nofollow">\n  <meta name="description"', 1)
    (P.SITE / "postar.html").write_text(h, encoding="utf-8", newline="\n")
