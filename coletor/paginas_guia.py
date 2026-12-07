"""Páginas para o Google achar o OndeCompro? (pedidas pelo João Pedro em 05/12/2026):

- mercado-mais-barato-ubatuba.html — qual mercado está mais barato (compra do mês + produto a produto);
- ofertas-<mercado>-ubatuba.html — as ofertas de hoje de cada mercado;
- encartes-ubatuba.html — os encartes (folhetos) que estão valendo;
- guia-mercados-ubatuba.html — guia dos mercados para quem está de férias (só com o que os dados mostram).

Tudo é refeito a cada coleta, com os preços do dia. Devolve {arquivo: html} para o paginas.py gravar.
"""
import re

SLUG_MERCADO = {"tenda": "tenda", "shibata": "shibata", "semar": "semar", "pao": "pao-de-acucar", "maximo": "maximo"}
ALCOOL = re.compile(r"\b(cerveja|chopp|vodka|gin|whisky|vinho|cachaca|licor|rum|tequila|espumante|conhaque)\b")
MAX_OFERTAS = 40


def _vitorias(itens, nomes):
    """Em quantos produtos (vendidos em 2+ mercados) cada mercado tem o menor preço."""
    vit, total = {m: 0 for m in nomes}, 0
    for it in itens:
        ps = {m: o["p"] for m, o in it["o"].items() if o.get("p")}
        if len(ps) < 2:
            continue
        total += 1
        menor = min(ps.values())
        for m, p in ps.items():
            if p <= menor + 0.001 and m in vit:
                vit[m] += 1
    return vit, total


def _link_app(P, it):
    return "./?p=" + it["k"].replace("&", "%26")


def _outras(P, it, m):
    outras = {mm: o["p"] for mm, o in it["o"].items() if mm != m and o.get("p")}
    if not outras:
        return "–"
    mm = min(outras, key=outras.get)
    return f"{P.reais(outras[mm])} no {P.esc(P._nome_mercado(mm))}"


def _rodape_links(P, atual, nomes):
    links = [("mercado-mais-barato-ubatuba.html", "Mercado mais barato de Ubatuba"),
             ("encartes-ubatuba.html", "Encartes dos mercados"),
             ("guia-mercados-ubatuba.html", "Guia dos mercados para turistas")]
    links += [(f"ofertas-{SLUG_MERCADO[m]}-ubatuba.html", f"Ofertas do {nomes[m]}") for m in nomes if m in SLUG_MERCADO]
    lis = "".join(f'<li><a href="{a}">{P.esc(n)}</a></li>' for a, n in links if a != atual)
    return f'<h2>Veja também</h2><ul class="lista-precos">{lis}<li><a href="precos.html">Preço por produto</a></li></ul>'


def _pagina_mais_barato(itens, feed, snap, nomes, P):
    arq = "mercado-mais-barato-ubatuba.html"
    data = P._ddmm(feed["data"])
    vit, total = _vitorias(itens, nomes)
    ordem_v = sorted((m for m in vit if vit[m] and m != "maximo"), key=lambda m: -vit[m])  # Máximo: só encarte
    partes = []
    if snap and snap.get("linhas"):
        t = snap["totais"]
        ordem = sorted(t, key=t.get)
        partes.append(
            f"<p>Na <b>compra do mês</b> desta semana ({len(snap['linhas'])} produtos básicos, exatamente iguais em "
            f"todos os mercados), o mais barato foi o <b>{P.esc(nomes.get(ordem[0], ordem[0]))}</b>: "
            f"<b>{P.reais(t[ordem[0]])}</b>. A mesma compra custou {P.reais(t[ordem[-1]])} no "
            f"{P.esc(nomes.get(ordem[-1], ordem[-1]))}, {P.reais(t[ordem[-1]] - t[ordem[0]])} a mais.</p>")
        linhas = "".join(f'<tr><td><b>{i}º {P.esc(nomes.get(m, m))}</b></td><td class="num{" melhor" if i == 1 else ""}">'
                         f'{P.reais(t[m])}</td></tr>' for i, m in enumerate(ordem, 1))
        partes.append(f'<div class="tabela"><table class="precos"><thead><tr><th>Mercado</th><th class="num">Compra do mês</th>'
                      f'</tr></thead><tbody>{linhas}</tbody></table></div>'
                      '<p><a href="resumo.html">Ver a compra do mês produto por produto</a></p>')
    if ordem_v:
        partes.append(
            f"<h2>Produto a produto</h2><p>Comparamos hoje ({data}) <b>{total} produtos</b> que estão à venda em mais de "
            f"um mercado de Ubatuba. Veja em quantos deles cada mercado tem o menor preço:</p>")
        linhas = "".join(f'<tr><td><b>{P.esc(nomes[m])}</b></td><td class="num">{vit[m]}</td>'
                         f'<td class="num">{round(vit[m] / total * 100)}%</td></tr>' for m in ordem_v)
        partes.append(f'<div class="tabela"><table class="precos"><thead><tr><th>Mercado</th><th class="num">Menor preço em</th>'
                      f'<th class="num">%</th></tr></thead><tbody>{linhas}</tbody></table></div>'
                      '<p class="nota">Um produto pode ter o menor preço em mais de um mercado (empate). '
                      "O mais barato muda de produto para produto: por isso vale comparar a sua lista.</p>")
    partes.append('<p><a class="botao" href="./">Montar minha lista e ver onde sai mais barato</a></p>')
    partes.append(_rodape_links(P, arq, nomes))
    titulo = "Qual o mercado mais barato de Ubatuba?"
    desc = f"Qual supermercado está mais barato em Ubatuba hoje: compra do mês e {total} produtos comparados em {data}."
    corpo = (f'    <p class="migalha"><a href="./">Início</a> › Mercado mais barato</p>\n    <h1>{P.esc(titulo)}</h1>\n    '
             + "\n    ".join(partes) + "\n")
    return arq, P.moldura(arq, titulo, desc, corpo)


def _pagina_ofertas(m, itens, feed, nomes, P):
    arq = f"ofertas-{SLUG_MERCADO[m]}-ubatuba.html"
    nome = nomes[m]
    data = P._ddmm(feed["data"])
    linhas = []
    if m == "maximo":  # o Máximo só tem encarte
        for x in feed.get("promos_encarte") or []:
            if x.get("m") != m or not x.get("preco"):
                continue
            nm = " ".join(v for v in (x.get("produto"), x.get("marca") if x.get("marca") and x["marca"] not in (x.get("produto") or "") else None,
                                      x.get("tamanho")) if v)
            linhas.append(f'<tr><td><b>{P.esc(nm)}</b>{f"<small>{P.esc(x["condicao"])}</small>" if x.get("condicao") else ""}</td>'
                          f'<td class="num melhor">{P.reais(x["preco"])}</td></tr>')
        cab = '<th>Produto</th><th class="num">Preço no encarte</th>'
        fim = next((x.get("periodo") for x in feed.get("promos_encarte") or [] if x.get("m") == m and x.get("periodo")), "")
        intro = (f"<p>O {P.esc(nome)} não tem loja online: estas são as ofertas do encarte que está valendo"
                 f"{f' ({P.esc(fim)})' if fim else ''}, lidas da imagem do folheto.</p>")
    else:
        cands = []
        for it in itens:
            o = it["o"].get(m)
            if not o or not o.get("pr") or ALCOOL.search(P._norm(it["n"])):
                continue
            de = o["pr"].get("preco_de") or o.get("a")
            if not de or de <= o["p"]:
                continue
            pct = round((de - o["p"]) / de * 100)
            if not 5 <= pct <= 70:
                continue
            cands.append((len(it["o"]), pct, it, o, de))
        cands.sort(key=lambda x: (-x[0], -x[1]))
        for _, pct, it, o, de in cands[:MAX_OFERTAS]:
            tipo = (o["pr"].get("tipo") or "").split("(")[0].strip()
            if tipo.lower().startswith("descontou"):
                tipo = "Desconto para quem tem cadastro no app do Tenda (CPF no caixa)"
            linhas.append(f'<tr><td><a href="{P.esc(_link_app(P, it))}"><b>{P.esc(it["n"])}</b></a>'
                          f'{f"<small>{P.esc(tipo)}</small>" if tipo and tipo not in ("Oferta", "Ofertas") else ""}</td>'
                          f'<td class="num melhor">{P.reais(o["p"])}<small>de {P.reais(de)} (-{pct}%)</small></td>'
                          f'<td class="num">{_outras(P, it, m)}</td></tr>')
        cab = '<th>Produto</th><th class="num">Preço</th><th class="num">Mais barato em outro mercado</th>'
        intro = (f"<p>As ofertas de hoje ({data}) no site do <b>{P.esc(nome)}</b> em Ubatuba, primeiro os produtos "
                 "mais comuns (vendidos em mais mercados). Ao lado, o menor preço do mesmo produto nos outros mercados, "
                 "para você ver se a oferta vale mesmo.</p>")
    obs = (feed.get("mercados", {}).get(m) or {}).get("obs")
    partes = [intro]
    if obs:
        partes.append(f'<p class="nota">{P.esc(nome)}: {P.esc(obs)}.</p>')
    if linhas:
        partes.append(f'<div class="tabela"><table class="precos"><thead><tr>{cab}</tr></thead>'
                      f'<tbody>{"".join(linhas)}</tbody></table></div>')
    else:
        partes.append("<p>Hoje não encontramos ofertas neste mercado. Volte amanhã: os preços são atualizados três vezes por dia.</p>")
    partes.append('<p class="nota">Preços da loja online do mercado em Ubatuba. Podem mudar e podem ser diferentes na loja física.</p>')
    partes.append('<p><a class="botao" href="./">Comparar qualquer produto no app</a></p>')
    partes.append(_rodape_links(P, arq, nomes))
    titulo = f"Ofertas do {nome} em Ubatuba hoje"
    desc = f"As ofertas de hoje ({data}) do {nome} em Ubatuba, com o preço do mesmo produto nos outros mercados."
    corpo = (f'    <p class="migalha"><a href="./">Início</a> › Ofertas do {P.esc(nome)}</p>\n    <h1>{P.esc(titulo)}</h1>\n    '
             + "\n    ".join(partes) + "\n")
    return arq, P.moldura(arq, titulo, desc, corpo)


def _pagina_encartes(feed, nomes, P):
    arq = "encartes-ubatuba.html"
    partes = ["<p>Os encartes (folhetos de ofertas) dos mercados de Ubatuba que estão valendo agora. "
              "As ofertas dos encartes também aparecem no app, junto com os preços das lojas online.</p>"]
    encs = feed.get("encartes") or []
    for e in encs:
        imgs = "".join(f'<a href="{P.esc(i)}" target="_blank" rel="noopener"><img src="{P.esc(i)}" alt="{P.esc(e.get("titulo") or "")} – página {n}" '
                       f'loading="lazy" style="width:100%;max-width:520px;border-radius:12px;margin:6px 0;display:block"></a>'
                       for n, i in enumerate(e.get("imagens") or [], 1))
        partes.append(f'<h2>{P.esc(nomes.get(e.get("mercado"), e.get("mercado") or ""))}</h2>'
                      f'<p><b>{P.esc(e.get("titulo") or "")}</b>{f" · válido de {P.esc(e["periodo"])}" if e.get("periodo") else ""}</p>{imgs}')
    if not encs:
        partes.append("<p>Hoje não há encarte valendo. Volte amanhã.</p>")
    partes.append('<p><a class="botao" href="./">Ver as ofertas no app</a></p>')
    partes.append(_rodape_links(P, arq, nomes))
    titulo = "Encartes dos mercados de Ubatuba"
    quais = ", ".join(sorted({nomes.get(e.get("mercado"), "") for e in encs if e.get("mercado")})) or "dos mercados"
    desc = f"Encartes e folhetos de ofertas valendo agora em Ubatuba: {quais}."
    corpo = (f'    <p class="migalha"><a href="./">Início</a> › Encartes</p>\n    <h1>{P.esc(titulo)}</h1>\n    '
             + "\n    ".join(partes) + "\n")
    return arq, P.moldura(arq, titulo, desc, corpo)


def _pagina_guia(itens, feed, nomes, P):
    arq = "guia-mercados-ubatuba.html"
    vit, total = _vitorias(itens, nomes)
    qtd = feed.get("totais") or {}
    atacado = sum(1 for it in itens if (it["o"].get("tenda") or {}).get("at"))
    clube = sum(1 for it in itens if (it["o"].get("semar") or {}).get("av"))
    descontou = sum(1 for it in itens if "Descontou" in (((it["o"].get("tenda") or {}).get("pr") or {}).get("tipo") or ""))
    blocos = []
    for m in nomes:
        info = (feed.get("mercados", {}).get(m) or {}).get("obs")
        fatos = []
        if m != "maximo" and qtd.get(m):
            fatos.append(f"{qtd[m]:,}".replace(",", ".") + " produtos no site hoje")
        if total and vit.get(m) and m != "maximo":
            fatos.append(f"menor preço em {round(vit[m] / total * 100)}% dos produtos comparados")
        if m == "tenda" and atacado:
            fatos.append(f"preço de atacado (mais barato levando várias unidades) em {atacado} produtos")
        if m == "tenda" and descontou:
            fatos.append(f"{descontou} produtos com desconto extra para quem tem cadastro no app do Tenda e informa o CPF no caixa")
        if m == "semar" and clube:
            fatos.append(f"{clube} produtos com preço especial para clientes do clube do Semar")
        if m == "maximo":
            fatos.append("ofertas pelo encarte (folheto)")
        if info:
            fatos.append(info)
        li = "".join(f"<li>{P.esc(f)}</li>" for f in fatos)
        link = f'<p><a href="ofertas-{SLUG_MERCADO[m]}-ubatuba.html">Ofertas do {P.esc(nomes[m])} hoje</a></p>' if m in SLUG_MERCADO else ""
        blocos.append(f"<h2>{P.esc(nomes[m])}</h2><ul>{li}</ul>{link}")
    dicas = ("<h2>Dicas para economizar nas férias</h2><ul>"
             "<li>Monte a lista no app antes de sair: ele mostra quanto a lista toda custa em cada mercado.</li>"
             "<li>Para muita gente na casa, compare o preço de atacado: levando várias unidades, o preço por unidade cai.</li>"
             "<li>Os preços mudam: o OndeCompro? atualiza três vezes por dia.</li></ul>")
    partes = ["<p>Vai passar uns dias em Ubatuba? Este guia mostra os mercados da cidade que o OndeCompro? acompanha, "
              "com o que os preços de hoje mostram sobre cada um.</p>"] + blocos + [dicas,
              '<p><a class="botao" href="./">Abrir o app e montar a lista</a></p>', _rodape_links(P, arq, nomes)]
    titulo = "Guia dos mercados de Ubatuba para quem está de férias"
    desc = "Mercados de Ubatuba para turistas: onde está mais barato, atacado, clubes de desconto e dicas para economizar."
    corpo = (f'    <p class="migalha"><a href="./">Início</a> › Guia dos mercados</p>\n    <h1>{P.esc(titulo)}</h1>\n    '
             + "\n    ".join(partes) + "\n")
    return arq, P.moldura(arq, titulo, desc, corpo)


def gerar(itens, feed, snap, P):
    nomes = {m: v.get("nome", m) for m, v in (feed.get("mercados") or {}).items()}
    P._nome_mercado = lambda m: nomes.get(m, m)
    paginas = {}
    for fazer in (lambda: _pagina_mais_barato(itens, feed, snap, nomes, P),
                  lambda: _pagina_encartes(feed, nomes, P),
                  lambda: _pagina_guia(itens, feed, nomes, P)):
        arq, html = fazer()
        paginas[arq] = html
    for m in nomes:
        if m in SLUG_MERCADO:
            arq, html = _pagina_ofertas(m, itens, feed, nomes, P)
            paginas[arq] = html
    return paginas
