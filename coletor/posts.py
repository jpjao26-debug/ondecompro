"""Posts prontos para as redes sociais (gerados a cada coleta).

Tipos (decididos com o João Pedro):
- "ranking": compra do mês da semana — só às segundas;
- "ofertas": OFERTAS DO DIA — o que está mais barato num mercado que nos outros (visual novo desde 05/12) — todo dia;
- "produto": QUAL É MAIS BARATO? — um produto do dia a dia com o preço em cada mercado (um por dia) — todo dia.
O desenho dos dois está em coletor/posts_visual.py.

Para cada post: imagem de post (1080x1350, JPEG — o Instagram só aceita JPEG), imagem vertical
(1080x1920, para TikTok, Status e Canal do WhatsApp), imagem de Stories (1080x1920 com o topo e o pé
livres, para os Stories do Instagram e do Facebook) e a legenda. Ficam em site/compartilhar/posts/
e a página site/postar.html junta tudo com botões de baixar, copiar e compartilhar no celular.
A lista do dia vai em dados/posts_hoje.json, que o coletor.postar usa para publicar no Facebook e Instagram.
"""
import html
import json
import re
import shutil
import subprocess
from datetime import datetime

from PIL import Image, ImageDraw

from .comum import DADOS, ler_json, log, salvar_json
from .imagem_semana import AZUL, AZUL2, CINZA, FUNDO, LINHA, OURO, VERDE, VERDE_CLARO, _fonte, _qr, _reais

# produtos que entram no "produto do dia" (um por dia, em rodízio)
DO_DIA = ["cafe", "arroz", "leite", "oleo-de-soja", "feijao", "acucar", "papel-higienico", "carne-moida",
          "sabao-em-po", "frango", "cerveja", "ovos", "detergente", "macarrao", "fralda", "refrigerante",
          "manteiga", "creme-dental", "queijo", "amaciante", "biscoito", "achocolatado", "banana", "racao-cachorro"]
TAGS = "#Ubatuba #UbatubaSP #supermercado #economia #ofertas #precos"
CANAL_WHATSAPP = "https://whatsapp.com/channel/0029VbDZMHl7z4keyl5nVn3A"
CANAL_TXT = f"📲 Receba as ofertas no WhatsApp: {CANAL_WHATSAPP}\n\n"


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


def _base(w, h, titulo, subtitulo, cidade, desce=0):
    """desce: empurra o cabeçalho para baixo (nos Stories o topo fica coberto pela barra do perfil)"""
    img = Image.new("RGB", (w, h), FUNDO)
    d = ImageDraw.Draw(img)
    story = h > 1500
    topo = (330 if story else 280) + desce
    for y in range(topo):
        t = y / topo
        d.line([(0, y), (w, y)], fill=tuple(int(AZUL[i] + (AZUL2[i] - AZUL[i]) * t) for i in range(3)))
    y0 = (110 if story else 50) + desce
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


def _rodape(img, d, w, h, url, sobe=0):
    """sobe: levanta o rodapé (nos Stories o pé fica coberto pela caixa de resposta)"""
    story = h > 1500
    qr = 200 if story else 170
    base = h - (300 if story else 220) - sobe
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


# área livre dos Stories (Instagram/Facebook cobrem ~250 px no topo e ~250 px no pé da tela)
STORY_DESCE, STORY_SOBE = 150, 190


def _desenhar(tipo, dados, w, h, cidade, url, stories=False):
    if dados.get("visual"):  # visual novo (com foto) — coletor/posts_visual.py
        from . import posts_visual
        return posts_visual.desenhar(dados, w, h, dados["nomes"], dados["cores"])
    desce, sobe = (STORY_DESCE, STORY_SOBE) if stories else (0, 0)
    img, d, topo = _base(w, h, dados["titulo"], dados["sub"], cidade, desce)
    story = h > 1500
    y = topo + (70 if story else 40)
    fim = h - (360 if story else 270) - sobe + (10 if stories else 0)
    alt = (165 if stories else 190) if story else 118
    _cartoes(d, w, y, dados["cartoes"], alt, fim, (1.12 if stories else 1.22) if story else 1.0)
    _rodape(img, d, w, h, url, sobe)
    return img


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def _video(imagem, saida, segundos=10):
    """Vídeo curto (imagem parada, sem som) para postar no TikTok pelo PC: o site do TikTok só aceita vídeo."""
    exe = _ffmpeg()
    if not exe:
        return False
    cmd = [exe, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(segundos), "-i", str(imagem),
           "-f", "lavfi", "-t", str(segundos), "-i", "anullsrc=r=44100:cl=stereo",
           "-vf", "format=yuv420p,fade=t=in:st=0:d=0.4", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
           "-tune", "stillimage", "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", str(saida)]
    try:
        subprocess.run(cmd, check=True, timeout=180)
        return saida.exists() and saida.stat().st_size > 1000
    except Exception as e:
        log(f"Posts: não consegui gerar o vídeo do TikTok ({e})")
        return False


def _limpo(n, tam=48):
    n = re.sub(r"\s+", " ", n or "").strip()
    return n if len(n) <= tam else n[: tam - 1].rstrip() + "…"


def _ofertas_uteis(itens, nomes, usados=frozenset()):
    """Ofertas do dia no visual novo: o que está mais barato num mercado que nos outros (decisão do João, 05/12)."""
    from . import posts_visual
    try:
        lista = posts_visual.escolher_ofertas(itens, excluir=usados)
    except Exception as e:
        log(f"Posts: escolha das ofertas falhou ({e})")
        return None
    if len(lista) < 4:
        return None
    lista = lista[:6] if len(lista) >= 6 else lista[:4]
    melhor = lista[0]  # a melhor oferta da lista (a primeira escolhida)
    curto = posts_visual.nome_curto(melhor["n"])
    while len(curto) > 42 and " " in curto:
        curto = curto.rsplit(" ", 1)[0]  # corta na palavra, sem reticências
    legenda = ("🔥 Ofertas do dia em Ubatuba!\n\n"
               f"Destaque: {curto} por {_reais(melhor['p'])} no "
               f"{nomes.get(melhor['m'], melhor['m'])}.\n\n"
               "Compare qualquer produto grátis: link na bio\n" + CANAL_TXT + TAGS)
    return {"titulo": "Ofertas do dia", "visual": "ofertas", "ofertas": lista, "legenda": legenda,
            "link": "https://ondecomproubatuba.com.br/"}


def _ofertas(itens_mapa, feed, nomes):
    lista = _lista_ofertas(itens_mapa, feed)
    if len(lista) < 3:
        return None
    return _ofertas_dados(lista, nomes)


def _lista_ofertas(itens_mapa, feed, limite=6):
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
        if len(lista) == limite:
            break
    return lista


def _ofertas_dados(lista, nomes):
    cartoes = [(_limpo(it["n"]), f"{nomes.get(b['m'], b['m'])} · de {_reais(b['de'])} (-{b['pct']}%)", _reais(b["por"]), True)
               for it, b in lista]
    legenda = ("🔥 Baixou de preço hoje nos mercados de Ubatuba\n\n"
               + "\n".join(f"• {_limpo(it['n'], 60)}: de {_reais(b['de'])} por {_reais(b['por'])} no {nomes.get(b['m'], b['m'])}"
                           for it, b in lista)
               + "\n\nCompare qualquer produto no OndeCompro? (link na bio): ondecomproubatuba.com.br\n" + CANAL_TXT + TAGS)
    return {"titulo": "Baixou de preço hoje", "cartoes": cartoes, "legenda": legenda, "link": "https://ondecomproubatuba.com.br/"}


def _produto(itens, feed, nomes, ordem, P, excluir=frozenset()):
    """Primeiro produto da lista 'ordem' (os menos usados nos últimos dias primeiro) que dá post."""
    from . import precos_seo
    termos = {t[0]: t for t in precos_seo.TERMOS}
    for slug in [s for s in ordem if s in termos]:
        _, nome, grupo, padrao, proib = termos[slug]
        achados = [it for it in precos_seo._escolher(itens, padrao, proib, P._norm, pet=grupo == "Pet")
                   if len(it["o"]) >= 2 and it["k"] not in excluir]
        if len(achados) < 3:
            continue
        try:  # visual novo: um produto com foto e o preço em cada mercado
            from . import posts_visual
            dest = posts_visual.escolher_produto(achados)
        except Exception as e:
            log(f"Posts: produto de destaque falhou ({e})")
            dest = None
        if dest:
            ofs = sorted(dest["o"].items(), key=lambda x: x[1]["p"])
            m0, o0 = ofs[0]
            legenda = (f"🛒 Onde está o {nome.lower()} mais barato em Ubatuba hoje?\n\n"
                       f"✅ {nomes.get(m0, m0)}: {_reais(o0['p'])}\n\n"
                       "Todos os preços: link na bio\n" + CANAL_TXT + TAGS)
            return {"titulo": "Qual é mais barato?", "visual": "produto", "destaque": dest, "legenda": legenda,
                    "link": f"https://ondecomproubatuba.com.br/preco-{slug}.html", "slug": slug}
        sel = achados[:5]
        cartoes = []
        for it in sel:
            m, o = min(it["o"].items(), key=lambda x: x[1]["p"])
            cartoes.append((_limpo(it["n"]), f"mais barato no {nomes.get(m, m)}", _reais(o["p"]), True))
        legenda = (f"🛒 Onde está o {nome.lower()} mais barato hoje em Ubatuba?\n\n"
                   + "\n".join(f"• {_limpo(it['n'], 60)}: {_reais(min(o['p'] for o in it['o'].values()))} no "
                               f"{nomes.get(min(it['o'].items(), key=lambda x: x[1]['p'])[0], '')}" for it in sel)
                   + f"\n\nTodos os preços de {nome.lower()} (link na bio): ondecomproubatuba.com.br/preco-{slug}.html\n" + CANAL_TXT + TAGS)
        return {"titulo": f"Onde está o {nome.lower()} mais barato hoje?", "cartoes": cartoes, "legenda": legenda,
                "link": f"https://ondecomproubatuba.com.br/preco-{slug}.html", "slug": slug}
    return None


def _produto_video(itens, dia, P):
    """Produto do dia para o vídeo do TikTok: o item com mais mercados e com foto."""
    from . import precos_seo
    termos = {t[0]: t for t in precos_seo.TERMOS}
    ordem = [s for s in DO_DIA if s in termos]
    for tentativa in range(len(ordem)):
        slug = ordem[(dia + tentativa) % len(ordem)]
        if slug == "cerveja":  # sem bebida alcoólica no vídeo do TikTok
            continue
        _, nome, grupo, padrao, proib = termos[slug]
        achados = [it for it in precos_seo._escolher(itens, padrao, proib, P._norm, pet=grupo == "Pet")
                   if len(it["o"]) >= 3 and it.get("f")]
        if achados:
            achados.sort(key=lambda it: -len(it["o"]))
            return achados[0], nome, slug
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
    legenda = (f"🛒 Compra do mês em Ubatuba: o {nomes.get(ordem[0], ordem[0])} saiu mais barato esta semana "
               f"({_reais(menor)}).\n\n"
               f"Os mesmos {len(snap['linhas'])} produtos custam até {_reais(t[ordem[-1]] - menor)} a mais em outro mercado.\n\n"
               "Veja a lista: link na bio\n" + CANAL_TXT + TAGS)
    return {"titulo": "Compra do mês: onde saiu mais barato", "cartoes": cartoes, "legenda": legenda,
            "link": "https://ondecomproubatuba.com.br/resumo.html"}


# grade do dia (decidida pelo João em 07/12/2026): hora a partir da qual cada post pode ir para o Facebook/Instagram
HORAS = {"ranking": 9, "ofertas": 9, "produto": 11, "mercado": 13, "produto2": 15, "tema": 18, "produto3": 20}
MERCADOS_ROD = ["tenda", "shibata", "semar", "pao"]   # "Ofertas do <mercado>", um por dia, em rodízio
TEMAS = ["atacado", "descontos", "cesta"]               # tema das 18h, em rodízio
DIAS_SEM_REPETIR = 7
HISTORICO = DADOS / "posts_historico.json"


def _historico(hoje):
    """{data: {"itens": [...], "slugs": [...], "mercado": m, "tema": t}} dos últimos 30 dias, sem o dia de hoje."""
    h = ler_json(HISTORICO, {})
    lim = datetime.strptime(hoje, "%Y-%m-%d").toordinal() - 30
    return {d: v for d, v in h.items() if d != hoje and datetime.strptime(d, "%Y-%m-%d").toordinal() >= lim}


def _recentes(hist, hoje, dias=DIAS_SEM_REPETIR):
    lim = datetime.strptime(hoje, "%Y-%m-%d").toordinal() - dias
    return {k for d, v in hist.items() if datetime.strptime(d, "%Y-%m-%d").toordinal() >= lim for k in v.get("itens", [])}


def _por_uso(lista, hist, campo):
    """A lista em ordem: nunca usados primeiro, depois do uso mais antigo para o mais recente."""
    ultimo = {}
    for d in sorted(hist):
        v = hist[d].get(campo)
        for x in (v if isinstance(v, list) else [v]):
            if x:
                ultimo[x] = d
    return sorted(lista, key=lambda x: (ultimo.get(x, ""), lista.index(x)))


def _post_lista(lista, titulo_arte, sub_arte, legenda, link, nomes):
    if not lista or len(lista) < 4:
        return None
    lista = lista[:6] if len(lista) >= 6 else lista[:4]
    return {"titulo": titulo_arte.title(), "visual": "ofertas", "ofertas": lista, "titulo_arte": titulo_arte,
            "sub_arte": sub_arte, "legenda": legenda, "link": link}


def _curto(n, tam=42):
    from . import posts_visual
    c = posts_visual.nome_curto(n)
    while len(c) > tam and " " in c:
        c = c.rsplit(" ", 1)[0]
    return c


def _mercado_post(itens, nomes, ordem, usados):
    from . import posts_visual
    for m in ordem:
        if m not in nomes:
            continue
        lista = posts_visual.escolher_ofertas(itens, excluir=usados, mercado=m)
        if len(lista) >= 4:
            x = lista[0]
            legenda = (f"🏷️ Ofertas do {nomes[m]} hoje: o que está mais barato lá do que nos outros mercados de Ubatuba.\n\n"
                       f"Destaque: {_curto(x['n'])} por {_reais(x['p'])}.\n\n"
                       "Compare qualquer produto grátis: link na bio\n" + CANAL_TXT + TAGS)
            d = _post_lista(lista, f"OFERTAS DO {nomes[m].upper()}", "Mais barato aqui do que nos outros mercados hoje",
                            legenda, "https://ondecomproubatuba.com.br/ofertas-" + {"pao": "pao-de-acucar"}.get(m, m) + "-ubatuba.html", nomes)
            if d:
                d["mercado"] = m
                return d
    return None


def _tema_post(itens, nomes, ordem, usados):
    from . import posts_visual
    for tema in ordem:
        if tema == "atacado":
            lista = posts_visual.escolher_atacado(itens, excluir=usados)
            if len(lista) >= 4:
                legenda = ("📦 Atacado que compensa no Tenda: levando a quantidade mínima, estes produtos ficam mais baratos "
                           "do que em qualquer outro mercado de Ubatuba.\n\n"
                           "Faça as contas do atacado: link na bio\n" + CANAL_TXT + TAGS)
                d = _post_lista(lista, "ATACADO QUE COMPENSA", "Tenda: levando a quantidade, fica mais barato que nos outros",
                                legenda, "https://ondecomproubatuba.com.br/atacado-tenda-vale-a-pena.html", nomes)
                if d:
                    d["tema"] = tema
                    return d
        elif tema == "descontos":
            lista = posts_visual.escolher_descontos(itens, excluir=usados)
            if len(lista) >= 4:
                legenda = ("💳 Com cadastro sai mais barato: Descontou do Tenda e clube Semar. Com o desconto, estes produtos "
                           "ficam pelo menor preço de Ubatuba.\n\n"
                           "Veja quanto se economiza: link na bio\n" + CANAL_TXT + TAGS)
                d = _post_lista(lista, "COM CADASTRO SAI MAIS BARATO", "Descontou (Tenda) e clube Semar: o menor preço da cidade",
                                legenda, "https://ondecomproubatuba.com.br/descontos-clube-ubatuba.html", nomes)
                if d:
                    d["tema"] = tema
                    return d
        elif tema == "cesta":
            linhas = posts_visual.escolher_cesta(itens)
            if linhas:
                smin = sum(min(ps.values()) for _, ps in linhas)
                smax = sum(max(ps.values()) for _, ps in linhas)
                legenda = (f"🧺 Cesta básica em Ubatuba hoje: {len(linhas)} produtos iguais saem por {_reais(smin)} comprando "
                           f"cada um onde está mais barato, contra {_reais(smax)} no mais caro.\n\n"
                           "A conta completa: link na bio\n" + CANAL_TXT + TAGS)
                return {"titulo": "Cesta básica hoje", "visual": "cesta", "cesta": linhas, "legenda": legenda,
                        "link": "https://ondecomproubatuba.com.br/cesta-basica-ubatuba.html", "tema": tema}
    return None


def gerar(itens, feed, snap, P, dia=None):
    """Gera as imagens, a página postar.html e dados/posts_hoje.json.

    Com dia= (a data de amanhã, na coleta da noite), gera os posts de amanhã com os preços de hoje em
    dados/posts_amanha.json: assim os posts da manhã (9h e 11h) saem na hora mesmo que a primeira coleta
    do dia só termine à tarde (decisão do usuário em 30/12/2026). A coleta do dia refaz os posts que faltam."""
    nomes = {m: v.get("nome", m) for m, v in (feed.get("mercados") or {}).items()}
    amanha = dia is not None
    hoje = dia or feed["data"]
    data_precos = feed["data"]
    dia = datetime.strptime(hoje, "%Y-%m-%d").toordinal()
    segunda = datetime.strptime(hoje, "%Y-%m-%d").weekday() == 0
    mapa = {i["k"]: i for i in itens}
    pasta = P.SITE / "compartilhar" / "posts"
    pasta.mkdir(parents=True, exist_ok=True)
    if not amanha:
        for f in pasta.glob("*"):
            if not f.name.startswith(hoje):
                f.unlink()  # só ficam os posts do dia
    # nada se repete por 7 dias: produtos já usados ficam de fora; produtos do dia, mercado e tema em rodízio
    hist = _historico(hoje)
    usados = set(_recentes(hist, hoje))
    # posts deste mesmo dia já gerados numa coleta anterior (alguns já podem ter ido ao ar): os produtos deles
    # também ficam de fora, para os posts que ainda faltam hoje não repetirem os que já saíram
    usados |= set((ler_json(HISTORICO, {}).get(hoje) or {}).get("itens") or [])
    candidatos = []
    if segunda:
        candidatos.append(("ranking", _ranking(snap, nomes)))
    of = _ofertas_uteis(itens, nomes, usados) or _ofertas(mapa, feed, nomes)
    candidatos.append(("ofertas", of))
    for x in (of or {}).get("ofertas", []):
        usados.add(x["k"])
    mp = _mercado_post(itens, nomes, _por_uso(MERCADOS_ROD, hist, "mercado"), usados)
    for x in (mp or {}).get("ofertas", []):
        usados.add(x["k"])
    tm = _tema_post(itens, nomes, _por_uso(TEMAS, hist, "tema"), usados)
    for x in (tm or {}).get("ofertas", []):
        usados.add(x["k"])
    ordem = _por_uso(list(DO_DIA), hist, "slugs")
    prods = []
    for _ in range(3):
        pr = _produto(itens, feed, nomes, [s for s in ordem if s not in {p.get("slug") for p in prods}], P, usados)
        if not pr:
            break
        prods.append(pr)
        if pr.get("destaque"):
            usados.add(pr["destaque"]["k"])
    candidatos.append(("produto", prods[0] if prods else None))
    candidatos.append(("mercado", mp))
    candidatos.append(("produto2", prods[1] if len(prods) > 1 else None))
    candidatos.append(("tema", tm))
    candidatos.append(("produto3", prods[2] if len(prods) > 2 else None))
    hist[hoje] = {"itens": sorted(usados - set(_recentes(hist, hoje))), "slugs": [p.get("slug") for p in prods],
                  "mercado": (mp or {}).get("mercado"), "tema": (tm or {}).get("tema")}
    salvar_json(HISTORICO, hist)
    posts = []
    for tipo, dados in candidatos:
        if not dados:
            continue
        dados["sub"] = f"Preços de {data_precos[8:10]}/{data_precos[5:7]}/{data_precos[:4]} · Ubatuba"
        dados["data_curta"] = f"{data_precos[8:10]}/{data_precos[5:7]}"
        dados["nomes"] = nomes
        dados["cores"] = {m: v.get("cor") for m, v in (feed.get("mercados") or {}).items()}
        base = f"{hoje}-{tipo}"
        for sufixo, (w, h), stories in (("", (1080, 1350), False), ("-vertical", (1080, 1920), False),
                                        ("-story", (1080, 1920), True)):
            img = _desenhar(tipo, dados, w, h, "Ubatuba", dados["link"], stories)
            img.save(pasta / f"{base}{sufixo}.jpg", "JPEG", quality=90, optimize=True)
        post = {"id": base, "tipo": tipo, "hora": HORAS.get(tipo, 12), "legenda": dados["legenda"], "link": dados["link"],
                "imagem": f"compartilhar/posts/{base}.jpg", "vertical": f"compartilhar/posts/{base}-vertical.jpg",
                "story": f"compartilhar/posts/{base}-story.jpg"}
        if not amanha and _video(pasta / f"{base}-story.jpg", pasta / f"{base}-tiktok.mp4"):  # topo e pé livres (botões do TikTok)
            post["video"] = f"compartilhar/posts/{base}-tiktok.mp4"
        posts.append(post)
    if amanha:
        salvar_json(DADOS / "posts_amanha.json", {"data": hoje, "posts": posts})
        try:  # o robô que só posta (postar.yml) lê do site
            salvar_json(P.SITE / "dados" / "posts_amanha.json", {"data": hoje, "posts": posts})
        except Exception as e:
            log(f"Posts de amanhã: não consegui copiar para o site ({e})")
        log(f"Posts de amanhã ({hoje}): {', '.join(p['tipo'] for p in posts) or 'nenhum'}")
        return posts
    try:  # vídeo do TikTok do dia (4 telas); nunca pode derrubar os posts
        from . import video_tiktok
        v = video_tiktok.gerar(itens, feed, nomes, hoje, dia, pasta, P.SITE.parent, P, _lista_ofertas, _produto_video)
        if v:
            mp4, capa, legenda = v
            posts.append({"id": f"{hoje}-tiktok-dia", "tipo": "tiktok", "legenda": legenda, "link": "https://ondecomproubatuba.com.br/",
                          "capa": f"compartilhar/posts/{capa.name}", "video": f"compartilhar/posts/{mp4.name}"})
    except Exception as e:
        log(f"Vídeo do TikTok: erro ({e})")
    salvar_json(DADOS / "posts_hoje.json", {"data": hoje, "posts": posts})
    try:  # cópia no site: o robô que só posta (postar.yml) lê daqui
        salvar_json(P.SITE / "dados" / "posts_hoje.json", {"data": hoje, "posts": posts})
    except Exception as e:
        log(f"Posts: não consegui copiar posts_hoje.json para o site ({e})")
    _pagina(posts, hoje, P)
    log(f"Posts do dia: {', '.join(p['tipo'] for p in posts) or 'nenhum'}")
    return posts


def _pagina(posts, hoje, P):
    esc = html.escape
    nomes_tipo = {"ranking": "Ranking da semana (9h)", "ofertas": "Ofertas do dia (9h)", "produto": "Qual é mais barato? (11h)",
                  "mercado": "Ofertas de um mercado (13h)", "produto2": "Qual é mais barato? (15h)",
                  "tema": "Tema do dia (18h)", "produto3": "Qual é mais barato? (20h)"}
    blocos = ""
    for p in sorted(posts, key=lambda p: p["tipo"] != "tiktok"):
        if p["tipo"] == "tiktok":
            blocos += f"""
    <section class="post" data-post>
      <h2>Vídeo do TikTok do dia</h2>
      <div class="post-imgs">
        <video src="{p['video']}" poster="{p['capa']}" controls muted playsinline preload="none"></video>
      </div>
      <textarea readonly rows="7">{esc(p['legenda'])}</textarea>
      <p class="post-onde">No PC</p>
      <div class="post-botoes">
        <button type="button" class="post-tiktok" data-tiktok-pc="{p['video']}">Postar no TikTok pelo PC</button>
        <button type="button" data-copiar>Copiar legenda</button>
      </div>
      <p class="post-onde">No celular</p>
      <div class="post-botoes">
        <button type="button" data-compartilhar="{p['video']}">Compartilhar vídeo (TikTok)</button>
      </div>
      <p class="nota">Sem música de propósito: escolha um som em alta no TikTok na hora de postar.</p>
    </section>"""
            continue
        blocos += f"""
    <section class="post" data-post>
      <h2>{esc(nomes_tipo.get(p['tipo'], p['tipo']))}</h2>
      <div class="post-imgs">
        <a href="{p['imagem']}" download><img src="{p['imagem']}" alt="Post" loading="lazy"></a>
        <a href="{p['vertical']}" download><img src="{p['vertical']}" alt="Post vertical" loading="lazy"></a>
      </div>
      <textarea readonly rows="7">{esc(p['legenda'])}</textarea>
      <p class="post-onde">No PC</p>
      <div class="post-botoes">
        {f'<button type="button" class="post-tiktok" data-tiktok-pc="{p["video"]}">Postar no TikTok pelo PC</button>' if p.get("video") else ""}
        <button type="button" data-copiar>Copiar legenda</button>
        <button type="button" data-baixar="{p['vertical']}">Baixar imagem em pé</button>
      </div>
      <p class="post-onde">No celular</p>
      <div class="post-botoes">
        <button type="button" data-compartilhar="{p['vertical']}">Compartilhar (WhatsApp / TikTok)</button>
        <button type="button" data-compartilhar="{p['imagem']}">Compartilhar imagem quadrada</button>
      </div>
    </section>"""
    if not blocos:
        blocos = "<p>Ainda não há posts prontos hoje. Volte depois da próxima atualização.</p>"
    # "Mandar tudo pro Canal do WhatsApp": as imagens do dia de uma vez, com a legenda
    fotos = [p["imagem"] for p in posts if p["tipo"] != "tiktok" and p.get("imagem")]
    canal = ""
    if fotos:
        principal = next(p for p in posts if p["tipo"] != "tiktok")
        canal = f"""
    <section class="post post-canal" data-post>
      <h2>Canal do WhatsApp</h2>
      <p class="nota">Manda as {len(fotos)} imagens de hoje de uma vez, com a legenda. No celular, escolha o WhatsApp e depois o canal
      <b>OndeCompro? Ubatuba</b>. Se o canal não aparecer na lista, abra o canal e cole (a legenda já vai copiada).</p>
      <textarea readonly rows="5">{esc(principal['legenda'])}</textarea>
      <div class="post-botoes">
        <button type="button" class="post-zap" data-canal="{esc(json.dumps(fotos))}">Mandar tudo pro Canal do WhatsApp</button>
        <button type="button" data-copiar>Copiar legenda</button>
      </div>
    </section>"""
    corpo = f"""    <h1>Posts do dia</h1>
    <p class="nota">Página de trabalho do OndeCompro? (não aparece no Google). Gerada sozinha a cada atualização, com os preços de {esc(hoje[8:10] + '/' + hoje[5:7])}.
    Facebook e Instagram são postados pelo robô.</p>
    <p class="nota"><b>TikTok pelo PC:</b> clique em <b>Postar no TikTok pelo PC</b>. Ele baixa o vídeo do post, copia a legenda
    e abre o TikTok Studio. Lá, arraste o vídeo (está na pasta Downloads), clique na descrição e cole com <b>Ctrl+V</b>, e clique em <b>Publicar</b>.
    (O site do TikTok só aceita vídeo, por isso o post vem como um vídeo curto da imagem.)<br>
    <b>No celular:</b> toque em <b>Compartilhar</b> e escolha o app; a legenda já vai copiada.</p>
{canal}{blocos}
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
      const baixar = (u) => {{ const a = document.createElement("a"); a.href = u; a.download = u.split("/").pop(); document.body.appendChild(a); a.click(); a.remove(); }};
      if (b.dataset.baixar) {{ baixar(b.dataset.baixar); b.textContent = "Imagem baixada ✓"; return; }}
      if (b.dataset.tiktokPc) {{
        try {{ await navigator.clipboard.writeText(texto); }} catch (e) {{ post.querySelector("textarea").select(); document.execCommand("copy"); }}
        baixar(b.dataset.tiktokPc);
        window.open("https://www.tiktok.com/tiktokstudio/upload", "_blank", "noopener");
        b.textContent = "Vídeo baixado · legenda copiada ✓";
        return;
      }}
      if (b.dataset.canal) {{
        const urls = JSON.parse(b.dataset.canal);
        try {{ await navigator.clipboard.writeText(texto); }} catch (e) {{}}
        try {{
          const arqs = await Promise.all(urls.map(async (u) => new File([await (await fetch(u)).blob()], u.split("/").pop(), {{ type: "image/jpeg" }})));
          if (navigator.canShare && navigator.canShare({{ files: arqs }})) {{
            await navigator.share({{ files: arqs, text: texto }});
            b.textContent = "Enviado ✓";
            return;
          }}
        }} catch (e) {{ if (e && e.name === "AbortError") return; }}
        urls.forEach(baixar);  // no PC: baixa as imagens e abre o canal
        window.open("{CANAL_WHATSAPP}", "_blank", "noopener");
        b.textContent = "Imagens baixadas · legenda copiada ✓";
        return;
      }}
      const url = b.dataset.compartilhar;
      try {{ await navigator.clipboard.writeText(texto); }} catch (e) {{}}
      try {{
        const blob = await (await fetch(url)).blob();
        const arq = new File([blob], url.split("/").pop(), {{ type: url.endsWith(".mp4") ? "video/mp4" : "image/jpeg" }});
        if (navigator.canShare && navigator.canShare({{ files: [arq] }})) {{
          await navigator.share({{ files: [arq], text: texto }});
          return;
        }}
      }} catch (e) {{ if (e && e.name === "AbortError") return; }}
      const a = document.createElement("a"); a.href = url; a.download = url.split("/").pop(); a.click();
      b.textContent = (url.endsWith(".mp4") ? "Vídeo" : "Imagem") + " baixado · legenda copiada ✓";
    }});
    </script>
"""
    h = P.moldura("postar.html", "Posts do dia", "Posts prontos do OndeCompro?.", corpo)
    h = h.replace('<meta name="description"', '<meta name="robots" content="noindex, nofollow">\n  <meta name="description"', 1)
    (P.SITE / "postar.html").write_text(h, encoding="utf-8", newline="\n")
