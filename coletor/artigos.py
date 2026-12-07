"""Textos do OndeCompro? com análise feita sobre os preços coletados (pedidos pelo João Pedro em 07/12/2026,
para o site ter conteúdo próprio além das tabelas):

- cesta-basica-ubatuba.html — quanto custa a cesta básica em Ubatuba, mercado por mercado;
- atacado-tenda-vale-a-pena.html — o preço de atacado do Tenda compensa? (as contas, produto a produto);
- descontos-clube-ubatuba.html — Descontou do Tenda e clube Semar: quanto se economiza.

Também monta o bloco de texto da página inicial (bloco_inicio), que o paginas.py grava no index.html.
Todos os números saem da coleta do dia; nenhum fato de fora entra nos textos.
"""
import re
import statistics

# os mesmos produtos do post da cesta básica para os grupos (marca e tamanho iguais em vários mercados)
CESTA = [
    ("Arroz Camil 5kg", r"^arroz branco camil tipo 1 .*5\s?kg"),
    ("Feijão carioca Kicaldo 1kg", r"^feijao carioca tipo 1 kicaldo .*1\s?kg"),
    ("Açúcar refinado União 1kg", r"^acucar refinado uniao .*1\s?kg"),
    ("Óleo de soja Liza 900ml", r"^oleo de soja tipo 1 liza .*900\s?ml"),
    ("Café Brasileiro 500g", r"^cafe torrado e moido a vacuo tradicional cafe brasileiro .*500\s?g"),
    ("Leite integral Serramar 1L", r"^leite pasteurizado integral serramar .*1\s?l"),
    ("Macarrão espaguete Adria 500g", r"^macarrao de semola com ovos espaguete 8 adria .*500\s?g"),
    ("Farinha de trigo Dona Benta 1kg", r"^farinha de trigo tipo 1 tradicional dona benta .*1\s?kg"),
    ("Margarina Claybom 500g", r"^margarina cremosa com creme de leite e sal claybom .*500\s?g"),
    ("Sal refinado Cisne 1kg", r"^sal refinado tradicional cisne .*1\s?kg"),
    ("Molho de tomate Salsaretti 300g", r"^molho de tomate salsaretti tradicional .*300\s?g"),
    ("Detergente Limpol 500ml", r"^detergente liquido coco bom bril limpol .*500\s?ml"),
]
ALCOOL = re.compile(r"\b(cerveja|chopp|vodka|gin|whisky|vinho|cachaca|licor|rum|tequila|espumante|conhaque|skol beats|ice)\b")
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


def _mes_ano(data_iso):
    return f"{MESES[int(data_iso[5:7]) - 1]} de {data_iso[:4]}"


def _mil(n):
    return f"{n:,}".replace(",", ".")


def _pct(a, b):
    return round((a - b) / a * 100) if a else 0


def _link(it):
    return "./?p=" + it["k"].replace("&", "%26")


def _veja_tambem(P, atual):
    links = [("cesta-basica-ubatuba.html", "Quanto custa a cesta básica em Ubatuba"),
             ("atacado-tenda-vale-a-pena.html", "O preço de atacado do Tenda vale a pena?"),
             ("descontos-clube-ubatuba.html", "Descontou e clube Semar: quanto se economiza"),
             ("mercado-mais-barato-ubatuba.html", "Qual o mercado mais barato de Ubatuba"),
             ("guia-mercados-ubatuba.html", "Guia dos mercados para turistas"),
             ("precos.html", "Preço por produto")]
    lis = "".join(f'<li><a href="{a}">{P.esc(n)}</a></li>' for a, n in links if a != atual)
    return f'<h2>Leia também</h2><ul class="lista-precos">{lis}</ul>'


def _montar(P, arq, titulo, desc, migalha, partes):
    corpo = (f'    <p class="migalha"><a href="./">Início</a> › {P.esc(migalha)}</p>\n    <h1>{P.esc(titulo)}</h1>\n    '
             + "\n    ".join(partes) + "\n")
    return P.moldura(arq, titulo, desc, corpo)


# ---------------------------------------------------------------- cesta básica

def _cesta(itens, P):
    linhas = []
    for rotulo, padrao in CESTA:
        it = next((i for i in itens if re.search(padrao, P._norm(i["n"])) and len(i["o"]) >= 2), None)
        if it:
            linhas.append((rotulo, it, {m: o["p"] for m, o in it["o"].items() if o.get("p")}))
    return linhas


def _pagina_cesta(itens, feed, nomes, resumos, P):
    arq = "cesta-basica-ubatuba.html"
    data = P._ddmm(feed["data"])
    linhas = _cesta(itens, P)
    if len(linhas) < 6:
        return None
    mercados = [m for m in nomes if m != "maximo" and any(m in ps for _, _, ps in linhas)]
    soma_min = sum(min(ps.values()) for _, _, ps in linhas)
    soma_max = sum(max(ps.values()) for _, _, ps in linhas)
    vit = {m: sum(1 for _, _, ps in linhas if m in ps and ps[m] <= min(ps.values()) + 0.001) for m in mercados}
    ordem_vit = sorted((m for m in mercados if vit[m]), key=lambda m: -vit[m])
    maior = max(linhas, key=lambda x: max(x[2].values()) - min(x[2].values()))
    mg, mm = min(maior[2], key=maior[2].get), max(maior[2], key=maior[2].get)
    partes = [
        f"<p>Quanto custa fazer a compra do básico em Ubatuba? Para responder, o OndeCompro? acompanha {len(linhas)} "
        "produtos do dia a dia, sempre da mesma marca e do mesmo tamanho, nos sites dos mercados da cidade. "
        "Comparar o produto idêntico é o que torna a conta justa: arroz de 5 kg de uma marca contra arroz de 5 kg da "
        f"mesma marca, e não \"o arroz mais barato\" de cada lugar. Os preços abaixo são de <b>{data}</b>.</p>",
        f"<h2>O resultado de {P.esc(_mes_ano(feed['data']))}</h2>",
        f"<p>Comprando cada item no mercado onde ele está mais barato, a lista sai por <b>{P.reais(soma_min)}</b>. "
        f"Pagando sempre o preço mais alto encontrado, a mesma lista custaria <b>{P.reais(soma_max)}</b>: uma diferença de "
        f"<b>{P.reais(soma_max - soma_min)}</b> ({_pct(soma_max, soma_min)}%) por produtos exatamente iguais.</p>",
    ]
    if ordem_vit:
        txt = ", ".join(f"{P.esc(nomes[m])} em {vit[m]}" for m in ordem_vit)
        partes.append(f"<p>Nenhum mercado ganha em tudo. O menor preço de cada item ficou assim: {txt} "
                      "(empates contam para os dois).</p>")
    partes.append(f"<p>A maior diferença é no item <b>{P.esc(maior[0])}</b>: {P.reais(maior[2][mg])} no "
                  f"{P.esc(nomes.get(mg, mg))} contra {P.reais(maior[2][mm])} no {P.esc(nomes.get(mm, mm))}.</p>")
    cab = "".join(f'<th class="num">{P.esc(nomes[m])}</th>' for m in mercados)
    corpo = ""
    for rotulo, it, ps in linhas:
        menor = min(ps.values())
        cels = "".join((f'<td class="num{" melhor" if ps[m] <= menor + 0.001 else ""}">{P.reais(ps[m])}</td>'
                        if m in ps else '<td class="num vazio">–</td>') for m in mercados)
        corpo += f'<tr><td><a href="{P.esc(_link(it))}"><b>{P.esc(rotulo)}</b></a></td>{cels}</tr>'
    partes.append(f'<div class="tabela"><table class="precos"><thead><tr><th>Produto</th>{cab}</tr></thead>'
                  f'<tbody>{corpo}</tbody></table></div>'
                  '<p class="nota">Em verde, o menor preço de cada item. “–”: o mercado não vende esse produto na loja online.</p>')
    # evolução da compra do mês (resumo semanal com produtos iguais nos mercados)
    semanas = sorted(resumos.items())[-6:] if resumos else []
    if len(semanas) >= 2:
        linhas_s = ""
        for sem, s in semanas:
            t = s.get("totais") or {}
            if not t:
                continue
            m0 = min(t, key=t.get)
            linhas_s += (f'<tr><td>{P.esc(P._ddmm(s.get("data", sem)))}</td><td>{P.esc(nomes.get(m0, m0))}</td>'
                         f'<td class="num">{P.reais(t[m0])}</td><td class="num">{P.reais(max(t.values()) - t[m0])}</td></tr>')
        if linhas_s:
            partes.append("<h2>Semana a semana</h2><p>Além desta cesta, toda semana fazemos a “compra do mês”: uma lista "
                          "fixa de produtos iguais em todos os mercados. Veja quem saiu mais barato em cada semana e quanto "
                          "a mesma compra custava a mais no mercado mais caro.</p>"
                          '<div class="tabela"><table class="precos"><thead><tr><th>Semana de</th><th>Mais barato</th>'
                          f'<th class="num">Total</th><th class="num">Diferença</th></tr></thead><tbody>{linhas_s}</tbody></table></div>'
                          '<p><a href="resumo.html">Ver a compra do mês desta semana</a></p>')
    partes += [
        "<h2>Como usar isso na prática</h2><ul>"
        "<li><b>Divida a compra só quando compensa.</b> Ir a dois mercados vale a pena quando a diferença paga o "
        "deslocamento. Para poucos itens, fique no mercado que ganha na maior parte da sua lista.</li>"
        "<li><b>Compare pelo preço do quilo ou do litro.</b> Tamanhos diferentes enganam: no app, cada produto mostra "
        "quanto sai o quilo ou o litro.</li>"
        "<li><b>Monte a sua própria lista.</b> A cesta acima é um exemplo. No app você coloca os seus produtos no "
        "carrinho e vê quanto a lista toda custa em cada mercado.</li></ul>",
        "<h2>Como fazemos a conta</h2><p>Os preços vêm das lojas online de cada mercado, na unidade de Ubatuba, "
        "consultadas três vezes por dia. Só entram produtos vendidos em pelo menos dois mercados. O Máximo fica de fora "
        "da tabela porque não tem loja online (só encarte). Os preços podem mudar e podem ser diferentes na loja física.</p>",
        '<p><a class="botao" href="./">Montar minha lista no app</a></p>',
        _veja_tambem(P, arq)]
    titulo = f"Quanto custa a cesta básica em Ubatuba ({_mes_ano(feed['data'])})"
    desc = (f"Cesta com {len(linhas)} produtos iguais nos mercados de Ubatuba: {P.reais(soma_min)} no mais barato e "
            f"{P.reais(soma_max)} no mais caro ({data}).")
    return arq, _montar(P, arq, titulo, desc, "Cesta básica", partes)


# ---------------------------------------------------------------- atacado do Tenda

def _pagina_atacado(itens, feed, nomes, P):
    arq = "atacado-tenda-vale-a-pena.html"
    data = P._ddmm(feed["data"])
    linhas = []
    for it in itens:
        o = it["o"].get("tenda") or {}
        at = o.get("at")
        if not at or not o.get("p") or ALCOOL.search(P._norm(it["n"])):
            continue
        faixa = min(at, key=lambda x: x.get("qtd") or 99)
        if not faixa.get("preco") or faixa["preco"] >= o["p"]:
            continue
        outros = {m: x["p"] for m, x in it["o"].items() if m != "tenda" and x.get("p")}
        linhas.append({"it": it, "p": o["p"], "pa": faixa["preco"], "qtd": faixa.get("qtd") or 0,
                       "desc": _pct(o["p"], faixa["preco"]), "outros": outros})
    if len(linhas) < 10:
        return None
    descs = [x["desc"] for x in linhas]
    med = statistics.median(descs)
    qtds = [x["qtd"] for x in linhas if x["qtd"]]
    qmed = round(statistics.median(qtds)) if qtds else 0
    comp = [x for x in linhas if x["outros"]]
    ganha_atac = [x for x in comp if x["pa"] < min(x["outros"].values()) - 0.001]
    so_atac = [x for x in comp if x["pa"] < min(x["outros"].values()) - 0.001 <= x["p"] - 0.002]
    perde = [x for x in comp if x["pa"] > min(x["outros"].values()) + 0.001]
    partes = [
        "<p>No Tenda, muitos produtos têm dois preços: o normal e o de atacado, que vale quando você leva uma quantidade "
        "mínima da mesma coisa. A pergunta é simples: compensa levar mais unidades para pagar menos em cada uma? "
        f"Fizemos as contas com os preços da loja de Ubatuba em <b>{data}</b>.</p>",
        "<h2>Os números</h2>",
        f"<p>Hoje, <b>{_mil(len(linhas))} produtos</b> têm preço de atacado no site do Tenda em Ubatuba. O desconto típico "
        f"(a mediana) é de <b>{med:.0f}%</b> por unidade, e a quantidade mínima mais comum é de <b>{qmed} unidades</b>. "
        f"Os descontos vão de {min(descs)}% a {max(descs)}%.</p>",
    ]
    if comp:
        partes.append(
            f"<p>Mas atacado não quer dizer mais barato da cidade. Dos {_mil(len(comp))} produtos com atacado que também são "
            f"vendidos em outro mercado, o preço de atacado é o menor de Ubatuba em <b>{_mil(len(ganha_atac))}</b>. Em "
            f"<b>{len(so_atac)}</b> deles, o Tenda só fica mais barato que os outros mercados se você levar a quantidade de "
            f"atacado. E em <b>{len(perde)}</b> casos, mesmo com o desconto, algum outro mercado já vende a unidade por menos.</p>")
    def tabela(lista, titulo_t):
        corpo = ""
        for x in lista:
            outro = (f'{P.reais(min(x["outros"].values()))} no {P.esc(nomes.get(min(x["outros"], key=x["outros"].get), ""))}'
                     if x["outros"] else "–")
            corpo += (f'<tr><td><a href="{P.esc(_link(x["it"]))}"><b>{P.esc(x["it"]["n"])}</b></a></td>'
                      f'<td class="num">{P.reais(x["p"])}</td><td class="num melhor">{P.reais(x["pa"])}'
                      f'<small>a partir de {x["qtd"]} un. (-{x["desc"]}%)</small></td><td class="num">{outro}</td></tr>')
        return (f"<h2>{P.esc(titulo_t)}</h2>"
                '<div class="tabela"><table class="precos"><thead><tr><th>Produto</th><th class="num">Normal</th>'
                '<th class="num">Atacado</th><th class="num">Menor preço em outro mercado</th></tr></thead>'
                f"<tbody>{corpo}</tbody></table></div>")
    base = sorted(comp or linhas, key=lambda x: (-len(x["it"]["o"]), -x["desc"]))
    if ganha_atac:
        partes.append(tabela(sorted(ganha_atac, key=lambda x: (-len(x["it"]["o"]), -x["desc"]))[:15],
                             "Onde o atacado compensa"))
    if perde:
        partes.append(tabela(sorted(perde, key=lambda x: (-len(x["it"]["o"]), -x["desc"]))[:10],
                             "Onde não compensa: outro mercado já é mais barato"))
    if not ganha_atac and not perde:
        partes.append(tabela(base[:15], "Exemplos"))
    partes += [
        "<h2>Quando vale a pena levar a quantidade de atacado</h2><ul>"
        "<li><b>Produtos que não estragam e que você usa sempre:</b> arroz, óleo, papel higiênico, sabão, enlatados. "
        "Comprar de uma vez o que você usaria no mês não é gasto a mais.</li>"
        "<li><b>Casa cheia ou temporada:</b> com mais gente em casa, a quantidade mínima chega rápido.</li>"
        "<li><b>Junte com alguém:</b> dividir as unidades com um vizinho ou parente deixa os dois com o preço menor.</li>"
        "<li><b>Cuidado com perecíveis:</b> levar 6 iogurtes para pagar menos não é economia se metade vencer.</li>"
        "<li><b>Compare antes:</b> como mostra a última tabela, às vezes outro mercado já vende a unidade mais barato, "
        "sem precisar levar várias.</li></ul>",
        "<p class=\"nota\">Preços da loja online do Tenda em Ubatuba e dos outros mercados da cidade, consultados três vezes "
        "por dia. Bebidas alcoólicas ficaram de fora desta análise.</p>",
        '<p><a class="botao" href="./">Comparar no app</a></p>', _veja_tambem(P, arq)]
    titulo = "O preço de atacado do Tenda vale a pena?"
    desc = (f"Fizemos as contas: {len(linhas)} produtos com atacado no Tenda de Ubatuba, desconto típico de {med:.0f}% "
            f"e quando outro mercado já é mais barato ({data}).")
    return arq, _montar(P, arq, titulo, desc, "Atacado do Tenda", partes)


# ---------------------------------------------------------------- Descontou e clube Semar

def _pagina_clubes(itens, feed, nomes, P):
    arq = "descontos-clube-ubatuba.html"
    data = P._ddmm(feed["data"])
    desc_t, clube = [], []
    for it in itens:
        if ALCOOL.search(P._norm(it["n"])):
            continue
        t = it["o"].get("tenda") or {}
        pr = t.get("pr") or {}
        if "descontou" in (pr.get("tipo") or "").lower() and pr.get("preco_de") and pr["preco_de"] > t.get("p", 0):
            desc_t.append((it, t["p"], pr["preco_de"]))
        s = it["o"].get("semar") or {}
        if s.get("av"):
            m = re.search(r"R\$\s*([\d.]+,\d{2})", s["av"])
            if m:
                pc = float(m.group(1).replace(".", "").replace(",", "."))
                if 0 < pc < s.get("p", 0):
                    clube.append((it, pc, s["p"]))
    if len(desc_t) + len(clube) < 10:
        return None
    partes = [
        "<p>Dois mercados de Ubatuba dão preço menor para quem é cadastrado: o <b>Tenda</b>, com o Descontou "
        "(cadastro no app do Tenda e CPF no caixa), e o <b>Semar</b>, com o preço especial para clientes do clube. "
        f"Quanto isso vale de verdade? Contamos os produtos e os descontos nos sites dos dois mercados em <b>{data}</b>.</p>"]
    def bloco(lista, nome, como):
        if not lista:
            return ""
        pcts = [_pct(de, por) for _, por, de in lista]
        top = sorted(lista, key=lambda x: (-len(x[0]["o"]), -(x[2] - x[1])))[:12]
        corpo = "".join(f'<tr><td><a href="{P.esc(_link(it))}"><b>{P.esc(it["n"])}</b></a></td>'
                        f'<td class="num">{P.reais(de)}</td><td class="num melhor">{P.reais(por)}'
                        f'<small>-{_pct(de, por)}%</small></td></tr>' for it, por, de in top)
        return (f"<h2>{P.esc(nome)}</h2><p>{como} Hoje são <b>{len(lista)} produtos</b> com esse preço, com desconto típico "
                f"(mediana) de <b>{statistics.median(pcts):.0f}%</b> e máximo de {max(pcts)}%.</p>"
                '<div class="tabela"><table class="precos"><thead><tr><th>Produto</th><th class="num">Sem cadastro</th>'
                f'<th class="num">Com cadastro</th></tr></thead><tbody>{corpo}</tbody></table></div>')
    partes.append(bloco(desc_t, "Descontou (Tenda)", "No Tenda, o desconto aparece para quem tem cadastro no app do Tenda e informa o CPF no caixa."))
    partes.append(bloco(clube, "Clube Semar", "No Semar, alguns produtos têm preço menor para clientes do clube, com data de validade."))
    partes += [
        "<h2>Vale a pena se cadastrar?</h2><p>Os dois cadastros são gratuitos e o desconto aparece direto no preço, então "
        "para quem já compra nesses mercados costuma valer a pena. O ponto de atenção é o mesmo de qualquer promoção: "
        "o desconto só é economia se o preço final for bom. Antes de escolher o mercado pelo clube, compare o preço com "
        "cadastro com o preço normal dos outros mercados. Às vezes outro mercado já vende mais barato, sem cadastro "
        "nenhum.</p>",
        "<p>No app do OndeCompro?, os produtos com Descontou e com preço de clube aparecem marcados, com o preço com "
        "e sem cadastro.</p>",
        "<p class=\"nota\">Preços dos sites do Tenda e do Semar em Ubatuba, consultados três vezes por dia. Bebidas alcoólicas "
        "ficaram de fora. As regras de cada programa são definidas pelos mercados e podem mudar.</p>",
        '<p><a class="botao" href="./">Ver os preços no app</a></p>', _veja_tambem(P, arq)]
    titulo = "Descontou do Tenda e clube Semar: quanto se economiza em Ubatuba"
    desc = (f"{len(desc_t)} produtos com Descontou no Tenda e {len(clube)} com preço de clube no Semar em Ubatuba: "
            f"quanto é o desconto e quando compensa ({data}).")
    return arq, _montar(P, arq, titulo, desc, "Descontos com cadastro", [p for p in partes if p])


# ---------------------------------------------------------------- página inicial

def bloco_inicio(itens, feed, snap, P):
    """Texto da página inicial (HTML pronto, lido pelo Google e mostrado no fim da aba Início)."""
    esc, reais = P.esc, P.reais
    nomes = {m: v.get("nome", m) for m, v in (feed.get("mercados") or {}).items()}
    data = P._ddmm(feed["data"])
    multi = [it for it in itens if len(it["o"]) >= 2]
    partes = ['<section id="resumo-hoje" class="resumo-hoje">',
              f"<h2>Preços dos mercados de Ubatuba hoje ({esc(data)})</h2>",
              f"<p>O OndeCompro? junta num lugar só os preços do {', '.join(esc(nomes[m]) for m in nomes if m != 'maximo')} "
              f"e as ofertas do encarte do {esc(nomes.get('maximo', 'Máximo'))}, em Ubatuba. Hoje acompanhamos "
              f"<b>{_mil(len(itens))}</b> produtos, e <b>{_mil(len(multi))}</b> deles estão à venda em mais de um mercado, "
              "então dá para ver onde cada um sai mais barato. É grátis e não precisa de cadastro.</p>"]
    if snap and snap.get("totais"):
        t = snap["totais"]
        o = sorted(t, key=t.get)
        partes.append(f"<p><b>Mercado mais barato da semana:</b> na compra do mês ({len(snap.get('linhas') or [])} produtos "
                      f"iguais em todos os mercados), o {esc(nomes.get(o[0], o[0]))} saiu por {reais(t[o[0]])}, "
                      f"{reais(t[o[-1]] - t[o[0]])} a menos que o {esc(nomes.get(o[-1], o[-1]))}. "
                      '<a href="mercado-mais-barato-ubatuba.html">Veja a comparação completa</a>.</p>')
    try:  # as mesmas ofertas do post do dia (sem baixar foto aqui)
        from . import posts_visual
        ofs = posts_visual.escolher_ofertas(itens, checar_foto=False)
    except Exception:
        ofs = []
    if ofs:
        lis = "".join(f'<li><a href="./?p={esc(x["k"].replace("&", "%26"))}">{esc(posts_visual.nome_curto(x["n"]))}</a>: '
                      f'<b>{reais(x["p"])}</b> no {esc(nomes.get(x["m"], x["m"]))} '
                      f'({reais(x["p2"] - x["p"])} a menos que no {esc(nomes.get(x["m2"], x["m2"]))})</li>' for x in ofs)
        partes.append(f"<h3>Ofertas do dia</h3><ul>{lis}</ul>")
    try:
        from . import precos_seo
        preco = [(s, n) for s, n, *_ in precos_seo.TERMOS][:16]
        lis = "".join(f'<li><a href="preco-{s}.html">{esc(n)}</a></li>' for s, n in preco)
        partes.append(f'<h3>Preço por produto</h3><ul class="lista-inicio">{lis}<li><a href="precos.html">Todos os produtos</a></li></ul>')
    except Exception:
        pass
    partes.append('<h3>Para economizar</h3><ul class="lista-inicio">'
                  '<li><a href="cesta-basica-ubatuba.html">Quanto custa a cesta básica em Ubatuba</a></li>'
                  '<li><a href="atacado-tenda-vale-a-pena.html">O atacado do Tenda vale a pena?</a></li>'
                  '<li><a href="descontos-clube-ubatuba.html">Descontou e clube Semar</a></li>'
                  '<li><a href="encartes-ubatuba.html">Encartes da semana</a></li>'
                  '<li><a href="guia-mercados-ubatuba.html">Guia para turistas</a></li></ul>')
    partes.append("<h3>Como funciona</h3><p>Três vezes por dia, o OndeCompro? consulta as lojas online dos mercados na "
                  "unidade de Ubatuba, junta o mesmo produto (mesma marca e tamanho) e mostra o preço em cada lugar. "
                  "Você pode buscar um produto, montar a sua lista no carrinho e ver quanto ela custa em cada mercado. "
                  '<a href="sobre.html">Saiba mais</a> · <a href="perguntas.html">Perguntas frequentes</a></p>')
    partes.append("</section>")
    return "\n".join(partes)


def gerar(itens, feed, resumos, P):
    nomes = {m: v.get("nome", m) for m, v in (feed.get("mercados") or {}).items()}
    paginas = {}
    for fazer in (lambda: _pagina_cesta(itens, feed, nomes, resumos, P),
                  lambda: _pagina_atacado(itens, feed, nomes, P),
                  lambda: _pagina_clubes(itens, feed, nomes, P)):
        r = fazer()
        if r:
            paginas[r[0]] = r[1]
    return paginas
