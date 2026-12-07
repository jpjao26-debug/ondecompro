"""Páginas de preço por produto (para o Google): preco-arroz.html, preco-cafe.html…

Cada página mostra, com os preços da última coleta, os produtos daquele tipo à venda nos mercados
da cidade, o preço em cada mercado e o mais barato. São páginas simples (HTML pronto, sem depender
de JavaScript), que o Google consegue ler, e que se atualizam sozinhas a cada coleta.
"""
import json
import re

# (arquivo, nome na página, grupo, padrão no nome do produto, palavras proibidas)
TERMOS = [
    # mercearia
    ("arroz", "Arroz", "Mercearia", r"^arroz\b", ["pronto", "congelad", "carreteiro", "doce", "biscoito"]),
    ("feijao", "Feijão", "Mercearia", r"^feijao\b", ["pronto", "tropeiro", "feijoada", "congelad"]),
    ("acucar", "Açúcar", "Mercearia", r"^acucar\b", []),
    ("cafe", "Café", "Mercearia", r"^cafe\b", ["com leite", "capsula", "cappuccino", "bebida", "pronto", "filtro", "coador", "biscoito", "achocolatado", "gelado"]),
    ("capsula-de-cafe", "Cápsula de café", "Mercearia", r"^(capsula|capsulas)\b.*\bcafe\b|^cafe\b.*\bcapsula", []),
    ("oleo-de-soja", "Óleo de soja", "Mercearia", r"^oleo\b.*\bsoja\b", []),
    ("azeite", "Azeite", "Mercearia", r"^azeite\b", []),
    ("macarrao", "Macarrão", "Mercearia", r"^(macarrao|massa|espaguete|lasanha)\b", ["fresca", "congelad", "pronto", "molho", "bolonhesa"]),
    ("farinha-de-trigo", "Farinha de trigo", "Mercearia", r"^farinha\b.*\btrigo\b", ["mistura", "bolo"]),
    ("molho-de-tomate", "Molho e extrato de tomate", "Mercearia", r"^(molho|extrato|polpa)\b.*\btomate\b", []),
    ("sal", "Sal", "Mercearia", r"^sal\b", []),
    ("leite-condensado", "Leite condensado", "Mercearia", r"^leite condensado\b", []),
    ("creme-de-leite", "Creme de leite", "Mercearia", r"^creme de leite\b", []),
    ("achocolatado", "Achocolatado", "Mercearia", r"^(achocolatado|nescau|toddy)\b", ["biscoito", "cereal", "barra"]),
    ("biscoito", "Biscoito e bolacha", "Mercearia", r"^(biscoito|bolacha)\b", ["cachorro", "\\bpet\\b", "caes", "gatos"]),
    ("maionese", "Maionese", "Mercearia", r"^maionese\b", []),
    ("atum-e-sardinha", "Atum e sardinha", "Mercearia", r"^(atum|sardinha|sardinhas)\b", ["pate"]),
    ("milho-e-ervilha", "Milho e ervilha em conserva", "Mercearia", r"^(milho|ervilha|seleta)\b.*(conserva|verde|lata|sache|grao)", ["pipoca", "farinha", "flocos", "creme", "fuba"]),
    # padaria e matinais
    ("pao-de-forma", "Pão de forma", "Padaria e matinais", r"^(pao|bisnaguinha)\b.*\b(forma|sanduiche|integral|bisnaguinha|brioche)\b|^bisnaguinha\b", ["queijo", "torrada", "farinha", "mistura", "congelad"]),
    ("cereal-matinal", "Cereal matinal e aveia", "Padaria e matinais", r"^(cereal|sucrilhos|granola|aveia|flocos de milho)\b", ["barra", "bebida"]),
    # frios e laticínios
    ("leite", "Leite", "Frios e laticínios", r"^leite\b.*\b(integral|desnatado|semidesnatado|uht|longa vida|lactose|pasteurizado)\b", ["condensado", "\\bpo\\b", "fermentado", "coco", "creme", "achocolatado", "aveia", "amendoa", "soja"]),
    ("leite-em-po", "Leite em pó", "Frios e laticínios", r"^leite em po\b", []),
    ("ovos", "Ovos", "Frios e laticínios", r"^ovos?\b", ["pascoa", "chocolate"]),
    ("manteiga", "Manteiga", "Frios e laticínios", r"^manteiga\b", ["cacau", "amendoim", "garrafa"]),
    ("margarina", "Margarina", "Frios e laticínios", r"^margarina\b", []),
    ("queijo", "Queijo", "Frios e laticínios", r"^queijo\b", ["pao de queijo", "biscoito", "salgadinho"]),
    ("presunto", "Presunto e apresuntado", "Frios e laticínios", r"^(presunto|apresuntado)\b", []),
    ("requeijao", "Requeijão", "Frios e laticínios", r"^requeijao\b", []),
    ("iogurte", "Iogurte", "Frios e laticínios", r"^iogurte\b", []),
    # carnes
    ("frango", "Frango", "Carnes", r"^(frango|coxa|sobrecoxa|peito|file de peito|asa|coxinha da asa|tulipa|moela|figado|coracao|sassami|filezinho)\b.*\bfrango\b|^frango\b", ["empanad", "nuggets", "hamburguer", "tempero", "caldo", "sopa", "pate"]),
    ("carne-moida", "Carne moída", "Carnes", r"^carne\b.*\bmoida\b|^(patinho|acem|musculo)\b.*\bmoid", []),
    ("carne-bovina", "Carne bovina", "Carnes", r"^(picanha|alcatra|contrafile|contra file|contra-file|patinho|acem|costela bovina|costela|maminha|fraldinha|cupim|musculo|coxao|file mignon|carne bovina|bisteca bovina|lagarto|paleta bovina)\b", ["suina", "suino", "frango", "linguica", "tempero", "sopa", "caldo", "molho", "hamburguer"]),
    ("linguica", "Linguiça", "Carnes", r"^linguica\b", []),
    ("salsicha", "Salsicha", "Carnes", r"^salsicha\b", []),
    # hortifrúti
    ("banana", "Banana", "Hortifrúti", r"^banana\b", ["chips", "doce", "passa", "bolo", "desidratada"]),
    ("tomate", "Tomate", "Hortifrúti", r"^tomate\b", ["molho", "extrato", "seco", "pelado", "pelados"]),
    ("batata", "Batata", "Hortifrúti", r"^batata\b", ["palha", "frita", "chips", "congelad", "pre frita", "lays", "pringles"]),
    ("cebola", "Cebola", "Hortifrúti", r"^cebola\b", ["frita", "creme", "sopa", "chips", "desidratada"]),
    # bebidas
    ("cerveja", "Cerveja", "Bebidas", r"^cerveja\b", ["sem alcool", "zero alcool"]),
    ("refrigerante", "Refrigerante", "Bebidas", r"^refrigerante\b", []),
    ("agua-mineral", "Água mineral", "Bebidas", r"^agua mineral\b", []),
    ("suco", "Suco", "Bebidas", r"^(suco|nectar)\b", ["\\bpo\\b", "refresco"]),
    # limpeza
    ("sabao-em-po", "Sabão em pó", "Limpeza", r"^(sabao|lava roupas?|lava-roupas)\b.*\bpo\b", []),
    ("lava-roupas-liquido", "Lava-roupas líquido", "Limpeza", r"^(sabao|lava roupas?|lava-roupas)\b.*\bliquido\b", ["louca", "maos"]),
    ("amaciante", "Amaciante", "Limpeza", r"^amaciante\b", []),
    ("detergente", "Detergente", "Limpeza", r"^detergente\b", ["maquina", "lava loucas", "lava-loucas"]),
    ("agua-sanitaria", "Água sanitária", "Limpeza", r"^agua sanitaria\b", []),
    ("desinfetante", "Desinfetante", "Limpeza", r"^desinfetante\b", []),
    ("papel-higienico", "Papel higiênico", "Limpeza", r"^papel higienico\b", ["umido"]),
    ("papel-toalha", "Papel toalha", "Limpeza", r"^papel toalha\b", []),
    # higiene
    ("creme-dental", "Creme dental", "Higiene", r"^creme dental\b", []),
    ("sabonete", "Sabonete", "Higiene", r"^sabonete\b", ["intimo"]),
    ("shampoo", "Shampoo", "Higiene", r"^shampoo\b", ["\\bpet\\b", "caes", "gatos", "seco"]),
    ("desodorante", "Desodorante", "Higiene", r"^desodorante\b", ["\\bpes?\\b", "sapato"]),
    ("absorvente", "Absorvente", "Higiene", r"^absorvente\b", []),
    ("fralda", "Fralda", "Higiene", r"^fraldas?\b", ["geriatrica", "adulto", "\\bpet\\b", "caes"]),
    ("fralda-geriatrica", "Fralda geriátrica", "Higiene", r"^fraldas?\b.*\b(geriatrica|adulto)\b", []),
    # pet
    ("racao-cachorro", "Ração para cachorro", "Pet", r"^(racao|alimento)\b.*\b(caes|cao|cachorros?|dog)\b", []),
    ("racao-gato", "Ração para gato", "Pet", r"^(racao|alimento)\b.*\b(gatos?|cat)\b", []),
]

MAX_LINHAS = 25
# cortes e tipos muito diferentes entre si: a conta "por quilo" confundiria
SEM_POR_QUILO = {"ovos", "carne-bovina", "frango", "queijo", "linguica"}
PET = re.compile(r"\b(caes|cachorros?|gatos?|pet)\b")


def _escolher(itens, padrao, proibidas, norm, pet=False):
    achados = []
    for it in itens:
        n = norm(it["n"])
        if not pet and PET.search(n):
            continue
        if not re.search(padrao, n) or any(re.search(p if "\\" in p else rf"\b{re.escape(p)}", n) for p in proibidas):
            continue
        achados.append(it)
    # primeiro os que dá para comparar (vendidos em mais mercados), depois o mais barato
    achados.sort(key=lambda it: (-len(it["o"]), min(o["p"] for o in it["o"].values())))
    return achados


def _unit(it, preco):
    q, b = it.get("q"), it.get("b")
    if not q or not b or (b == "un" and q == 1):
        return ""
    rot = {"kg": "kg", "l": "litro"}.get(b, "un")
    return "R$ " + f"{preco / q:.2f}".replace(".", ",") + f"/{rot}"


def gerar(itens, feed, P):
    """P = o módulo paginas (moldura, esc, reais, DOMINIO, cidade…). Devolve {arquivo: html}."""
    esc, reais, norm = P.esc, P.reais, P._norm
    nomes = {m: v.get("nome", m) for m, v in (feed.get("mercados") or {}).items()}
    data = P._ddmm(feed["data"])
    cidade = P.CIDADE
    paginas, indice = {}, []
    for slug, nome, grupo, padrao, proibidas in TERMOS:
        achados = _escolher(itens, padrao, proibidas, norm, pet=grupo == "Pet")
        if len(achados) < 3:
            continue
        arquivo = f"preco-{slug}.html"
        linhas_mostrar = achados[:MAX_LINHAS]
        mercados = [m for m in nomes if any(m in it["o"] for it in linhas_mostrar)]
        # quem tem o menor preço em mais produtos (só entre os vendidos em 2 ou mais mercados)
        vitorias = {m: 0 for m in mercados}
        comparaveis = [it for it in achados if len(it["o"]) > 1]
        for it in comparaveis:
            menor = min(o["p"] for o in it["o"].values())
            for m, o in it["o"].items():
                if o["p"] <= menor + 0.001 and m in vitorias:
                    vitorias[m] += 1
        partes = []
        frase = (f"<p>Com os preços de <b>{data}</b>, encontramos <b>{len(achados)} produtos</b> de "
                 f"{esc(nome.lower())} à venda nos mercados de {esc(cidade)}")
        if comparaveis:
            lider = max(vitorias, key=vitorias.get)
            if len(comparaveis) == 1:
                frase += f". O único vendido em mais de um mercado está mais barato no <b>{esc(nomes[lider])}</b>"
            else:
                frase += (f". Dos {len(comparaveis)} que dá para comparar (vendidos em mais de um mercado), o "
                          f"<b>{esc(nomes[lider])}</b> tem o menor preço em {vitorias[lider]}")
        partes.append(frase + ".</p>")
        # o mais em conta por quilo ou litro (entre os produtos com tamanho conhecido)
        por_base = {}
        for it in achados:
            if it.get("q") and it.get("b") in ("kg", "l"):
                por_base.setdefault(it["b"], []).append(it)
        if por_base and slug not in SEM_POR_QUILO:
            base, lista = max(por_base.items(), key=lambda x: len(x[1]))
            if len(lista) >= 3:
                barato = min(lista, key=lambda it: min(o["p"] for o in it["o"].values()) / it["q"])
                mb, ob = min(barato["o"].items(), key=lambda x: x[1]["p"])
                rot = "quilo" if base == "kg" else "litro"
                partes.append(f"<p>Pelo preço do {rot}, o mais em conta hoje é <b>{esc(barato['n'])}</b>: "
                              f"<b>{reais(ob['p'])}</b> no {esc(nomes.get(mb, mb))} "
                              f"({reais(ob['p'] / barato['q'])} o {rot}).</p>")
        cab = "".join(f'<th class="num">{esc(nomes[m])}</th>' for m in mercados)
        corpo_tab, ld_itens = "", []
        for pos, it in enumerate(linhas_mostrar, 1):
            precos = {m: o["p"] for m, o in it["o"].items()}
            menor = min(precos.values())
            cels = ""
            for m in mercados:
                if m in precos:
                    melhor = len(precos) > 1 and precos[m] <= menor + 0.001
                    cels += f'<td class="num{" melhor" if melhor else ""}">{reais(precos[m])}</td>'
                else:
                    cels += '<td class="num vazio">–</td>'
            u = _unit(it, menor)
            link = "./?p=" + it["k"].replace("&", "%26")
            corpo_tab += (f'<tr><td><a href="{esc(link)}"><b>{esc(it["n"])}</b></a>'
                          f'{f"<small>{u} no mais barato</small>" if u else ""}</td>{cels}</tr>')
            prod = {"@type": "Product", "name": it["n"],
                    "offers": {"@type": "AggregateOffer", "priceCurrency": "BRL", "lowPrice": round(menor, 2),
                               "highPrice": round(max(precos.values()), 2), "offerCount": len(precos)}}
            if it.get("f"):
                prod["image"] = it["f"]
            ld_itens.append({"@type": "ListItem", "position": pos, "item": prod})
        partes.append(f'<div class="tabela"><table class="precos"><thead><tr><th>Produto</th>{cab}</tr></thead>'
                      f'<tbody>{corpo_tab}</tbody></table></div>'
                      '<p class="nota">Em verde, o menor preço de cada produto. Toque no nome para ver os detalhes no app.</p>')
        # perguntas frequentes com as contas do dia (texto próprio de cada página, também para o Google)
        faq = []
        lider_txt = ""
        if comparaveis:
            ordem_v = sorted((m for m in vitorias if vitorias[m]), key=lambda m: -vitorias[m])
            lider_txt = ", ".join(f"{nomes[m]} em {vitorias[m]}" for m in ordem_v)
            faq.append((f"Qual mercado tem o {nome.lower()} mais barato em {cidade}?",
                        f"Depende do produto. Entre os {len(comparaveis)} produtos de {nome.lower()} vendidos em mais de um "
                        f"mercado, o menor preço ficou assim em {data}: {lider_txt} (empates contam para os dois)."))
        mais_barato = min(achados, key=lambda it: min(o["p"] for o in it["o"].values()))
        mmb, omb = min(mais_barato["o"].items(), key=lambda x: x[1]["p"])
        faq.append((f"Quanto custa o {nome.lower()} mais barato em {cidade} hoje?",
                    f"O menor preço encontrado em {data} foi {reais(omb['p'])}, do produto {mais_barato['n']}, no "
                    f"{nomes.get(mmb, mmb)}. Para comparar tamanhos diferentes, veja o preço do quilo ou do litro de cada item."))
        difs = [(max(o["p"] for o in it["o"].values()), min(o["p"] for o in it["o"].values())) for it in comparaveis]
        difs = [(a_, b_) for a_, b_ in difs if a_ > 0]
        if len(difs) >= 3:
            pcts = sorted(round((a_ - b_) / a_ * 100) for a_, b_ in difs)
            med = pcts[len(pcts) // 2]
            maior = max(comparaveis, key=lambda it: max(o["p"] for o in it["o"].values()) - min(o["p"] for o in it["o"].values()))
            pm = {m: o["p"] for m, o in maior["o"].items()}
            faq.append((f"Vale a pena comparar o preço do {nome.lower()}?",
                        f"Sim. No mesmo produto, a diferença típica entre o mercado mais barato e o mais caro é de {med}%. "
                        f"A maior diferença hoje é em {maior['n']}: {reais(min(pm.values()))} no "
                        f"{nomes.get(min(pm, key=pm.get), '')} contra {reais(max(pm.values()))} no {nomes.get(max(pm, key=pm.get), '')}."))
        promos = [(it, m, o) for it in achados for m, o in it["o"].items() if o.get("pr") and (o["pr"].get("preco_de") or 0) > o["p"]]
        if promos:
            it_p, m_p, o_p = max(promos, key=lambda x: (x[2]["pr"]["preco_de"] - x[2]["p"]) / x[2]["pr"]["preco_de"])
            pct_p = round((o_p["pr"]["preco_de"] - o_p["p"]) / o_p["pr"]["preco_de"] * 100)
            faq.append((f"Tem {nome.lower()} em promoção em {cidade}?",
                        f"Em {data}, {len(promos)} ofertas de {nome.lower()} estavam com preço promocional nos sites dos "
                        f"mercados. O maior desconto era {it_p['n']} no {nomes.get(m_p, m_p)}: de "
                        f"{reais(o_p['pr']['preco_de'])} por {reais(o_p['p'])} (-{pct_p}%)."))
        if faq:
            partes.append("<h2>Perguntas frequentes</h2>" + "".join(
                f"<h3>{esc(q)}</h3><p>{esc(r)}</p>" for q, r in faq))
        if len(achados) > MAX_LINHAS:
            partes.append(f'<p>Mostramos {MAX_LINHAS} de {len(achados)} produtos. '
                          f'<a href="./?q={esc(slug.replace("-", " "))}">Ver todos no app</a>.</p>')
        partes.append(f'<p class="nota">Preços das lojas online de cada mercado em {esc(cidade)}, consultados três vezes por dia. '
                      "Os valores podem mudar e podem ser diferentes na loja física.</p>")
        amazon = P.link_amazon(nome) if hasattr(P, "link_amazon") else ""
        partes.append(f'<p><a class="botao" href="./?q={esc(slug.replace("-", " "))}">Comparar {esc(nome.lower())} no app</a></p>'
                      + (f'<p><a class="botao botao-amazon" href="{esc(amazon)}" target="_blank" rel="sponsored noopener">'
                         f'Ver {esc(nome.lower())} na Amazon</a><br><small>Link de afiliado</small></p>' if amazon else "")
                      + '<p><a href="precos.html">Ver outros produtos</a></p>')
        titulo = f"Preço de {nome.lower()} em {cidade} hoje"
        desc = (f"Onde está mais barato o {nome.lower()} em {cidade}: preços de {len(achados)} produtos em "
                + ", ".join(nomes[m] for m in mercados) + f", atualizados em {data}.")
        ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": titulo, "itemListElement": ld_itens},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "OndeCompro?", "item": P.DOMINIO + "/"},
                  {"@type": "ListItem", "position": 2, "name": "Preços", "item": P.DOMINIO + "/precos.html"},
                  {"@type": "ListItem", "position": 3, "name": nome, "item": f"{P.DOMINIO}/{arquivo}"}]}]
        if faq:
            ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]})
        corpo = (f"    <p class=\"migalha\"><a href=\"./\">Início</a> › <a href=\"precos.html\">Preços</a> › {esc(nome)}</p>\n"
                 f"    <h1>{esc(titulo)}</h1>\n    " + "\n    ".join(partes) + "\n")
        paginas[arquivo] = P.moldura(arquivo, titulo, desc, corpo, ld=ld)
        indice.append((grupo, nome, arquivo, len(achados)))
    # índice
    grupos = {}
    for g, n, a, q in indice:
        grupos.setdefault(g, []).append((n, a, q))
    blocos = "".join(f"<h2>{esc(g)}</h2><ul class=\"lista-precos\">" + "".join(
        f'<li><a href="{a}">{esc(n)}</a> <small>{q} produtos</small></li>' for n, a, q in lst) + "</ul>"
        for g, lst in grupos.items())
    corpo = (f"    <h1>Preços dos mercados de {esc(cidade)} por produto</h1>\n"
             f"    <p>Escolha um produto para ver o preço em cada mercado de {esc(cidade)} e onde está mais barato hoje "
             f"(atualizado em {data}).</p>\n    {blocos}\n"
             '    <p><a class="botao" href="./">Buscar qualquer produto no app</a></p>\n')
    paginas["precos.html"] = P.moldura("precos.html", f"Preços por produto em {cidade}",
                                       f"Preço de arroz, feijão, café, carne, leite, fralda e mais em {cidade}: veja onde está mais barato hoje.",
                                       corpo)
    return paginas
