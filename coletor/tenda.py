"""Coletor do Tenda Atacado — usa a API pública do site (a mesma que o site usa).

A loja de Ubatuba é a filial 72 (CT57). Cada loja do Tenda tem o seu preço: o site só mostra o preço
da loja depois que o visitante informa o CEP e escolhe a loja, o que cria um carrinho ligado a ela.
O robô faz o mesmo (abre o site num navegador invisível, informa o CEP de Ubatuba e escolhe a loja) e
pede os preços com esse carrinho. Se isso falhar, usa o preço geral do site e avisa no log.
O estoque vem por filial: marcamos se há estoque em Ubatuba, e produto que a filial 72 nem lista fica de fora.
"""
import os
import re
import time

from .comum import ean_valido, log, pegar_json, sessao

API = "https://api.tendaatacado.com.br/api/public/store"
FILIAL_UBATUBA = "72"
PAUSA = float(os.getenv("TENDA_PAUSA", "0.4"))  # segundos entre páginas
CEP_LOJA, NOME_LOJA = "11680000", "Ubatuba"
PAGINA_QUALQUER = "https://www.tendaatacado.com.br/produto/batata-palha-extrafina-yoki-100g"


def carrinho_da_loja(tentativas=2):
    """Faz o que um visitante faz no site (CEP → Clique & Retire → loja) e devolve o carrinho criado.
    Só usa o carrinho que o próprio robô criou. Devolve None se não conseguir."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        log("Tenda: Playwright não instalado; usando o preço geral do site")
        return None
    for tentativa in range(1, tentativas + 1):
        try:
            with sync_playwright() as p:
                nav = p.chromium.launch()
                ctx = nav.new_context(locale="pt-BR", viewport={"width": 1280, "height": 900})
                pg = ctx.new_page()
                pg.set_default_timeout(45000)
                pg.goto(PAGINA_QUALQUER, wait_until="domcontentloaded")
                pg.get_by_text("Informe seu CEP").first.wait_for()
                # o aviso de cookies fica por cima dos botões: só escondemos (não aceitamos nada)
                pg.add_style_tag(content=".DisclaimerCookieComponent{display:none!important}")
                pg.locator("#shipping-cep").focus()
                pg.keyboard.type(CEP_LOJA, delay=80)
                modal = pg.locator(".ShippingModalContainer")
                modal.get_by_text("Clique & Retire").first.click()
                modal.get_by_text(NOME_LOJA, exact=True).first.click()
                ck = {}
                for _ in range(40):
                    ck = {c["name"]: c["value"] for c in ctx.cookies()}
                    if ck.get("_Tendaatacado-cartID") and ck.get("_Tendaatacado-branchID"):
                        break
                    time.sleep(0.5)
                nav.close()
            carrinho, filial = ck.get("_Tendaatacado-cartID"), ck.get("_Tendaatacado-branchID")
            if carrinho and filial == FILIAL_UBATUBA:
                log(f"Tenda: preços da loja de {NOME_LOJA} (filial {filial})")
                return carrinho
            log(f"Tenda: o site não confirmou a loja de {NOME_LOJA} (filial {filial}), tentativa {tentativa}")
        except Exception as e:
            log(f"Tenda: não consegui escolher a loja no site (tentativa {tentativa}): {str(e)[:160]}")
    log("Tenda: usando o preço geral do site (pode diferir da loja)")
    return None


def _promo(p):
    for pr in p.get("promotions") or []:
        preco = pr.get("price")
        if not preco:
            continue
        ate = None
        for regra in (pr.get("restriction") or {}).get("rules") or []:
            m = re.search(r"(\d{2}/\d{2}/\d{4})", regra.get("description") or "")
            if m:
                ate = m.group(1)
        tipo = (pr.get("template") or "Promoção").capitalize()
        if tipo.upper() == "DESCONTOU":
            tipo = "Descontou (cadastro no app Tenda + CPF no caixa)"
        return {"preco": float(preco), "tipo": tipo, "ate": ate}
    return None


def _produto(p, depto_nome):
    seller = p.get("seller") or {}
    if isinstance(seller, dict) and seller and not seller.get("tendaMainSeller", False):
        return None  # ignora vendedores de marketplace
    preco = p.get("price")
    if not preco:
        return None
    estoque_uba = None
    inventario = p.get("inventory") or []
    for inv in inventario:
        if str(inv.get("branchId")) == FILIAL_UBATUBA:
            estoque_uba = (inv.get("totalAvailable") or 0) > 0
    if inventario and estoque_uba is None:
        # a loja de Ubatuba nem aparece na lista: produto só de algumas lojas (às vezes com preço especial
        # delas, ex.: Coca-Cola 3L a R$ 5,97 só em 4 lojas) — não é vendido aqui
        return None
    promo = _promo(p)
    if promo and promo["tipo"].startswith("Descontou") and promo["preco"] < float(preco):
        # decisão do usuário: o preço Descontou conta como o preço do Tenda; o normal fica riscado
        promo["preco_de"] = float(preco)
        preco = promo["preco"]
    return {
        "mercado": "tenda",
        "id": f"tenda:{p.get('id')}",
        "nome": (p.get("name") or "").strip(),
        "marca": p.get("brand") or None,
        "ean": ean_valido(p.get("barcode")),
        "preco": float(preco),
        "atacado": [
            {"qtd": w.get("minQuantity"), "preco": float(w.get("price"))}
            for w in (p.get("wholesalePrices") or []) if w.get("price")
        ],
        "promo": promo,
        "categoria": depto_nome,
        "url": (p.get("url") or "").replace("https://tendaatacado", "https://www.tendaatacado"),
        "foto": p.get("thumbnail"),
        "disponivel": estoque_uba if estoque_uba is not None else (p.get("availability") == "in_stock"),
    }


NOMES_DEPTO = {
    "bebidas": "Bebidas", "mercearia": "Mercearia", "congelados": "Congelados",
    "frios-e-laticinios": "Frios e Laticínios", "carnes-aves-e-peixes": "Açougue e Peixaria",
    "limpeza": "Limpeza", "higiene-e-perfumaria": "Higiene e Beleza", "bebe": "Bebê",
    "bomboniere": "Doces e Bomboniere", "paes-e-bolos": "Padaria", "hortifruti": "Hortifrúti",
    "bazar": "Bazar e Utilidades", "pet-shop": "Pet", "bem-estar": "Saúde e Bem-estar",
}


SIMULTANEOS = int(os.getenv("TENDA_SIMULTANEOS", "3"))  # departamentos coletados ao mesmo tempo


def _coletar_depto(d, nome, limite_paginas, carrinho=None):
    s = sessao()  # uma conexão por departamento
    itens, pagina, total = [], 1, 1
    while pagina <= total:
        # "order" é obrigatório para a paginação funcionar; por nome a ordem fica estável
        url = f"{API}/category/{d['id']}/products?page={pagina}&order=name&filters=false"
        if carrinho:
            url += f"&cartId={carrinho}"  # preço da loja escolhida
        j = pegar_json(s, url)
        total = j.get("total_pages") or 1
        if limite_paginas:
            total = min(total, limite_paginas)
        for p in j.get("products") or []:
            item = _produto(p, nome)
            if item:
                itens.append(item)
        pagina += 1
        time.sleep(PAUSA)
    log(f"Tenda · {nome}: {len(itens)} produtos")
    return itens


def coletar(limite_paginas=None):
    from concurrent.futures import ThreadPoolExecutor

    deptos = pegar_json(sessao(), f"{API}/departments")
    # pula "marca própria" (repete itens) e food service
    escolhidos = [(d, NOMES_DEPTO[d.get("link")]) for d in deptos if d.get("link") in NOMES_DEPTO]
    carrinho = carrinho_da_loja()
    with ThreadPoolExecutor(max_workers=max(1, SIMULTANEOS)) as pool:
        resultados = list(pool.map(lambda dn: _coletar_depto(dn[0], dn[1], limite_paginas, carrinho), escolhidos))
    produtos, vistos = [], set()
    for itens in resultados:  # mesma ordem dos departamentos, sem repetir produto
        for item in itens:
            if item["id"] not in vistos:
                vistos.add(item["id"])
                produtos.append(item)
    return produtos


def encartes():
    """Encarte semanal (o mesmo para todas as lojas; pegamos o da loja de Ubatuba)."""
    s = sessao()
    lista, pagina = [], 1
    while pagina < 10:
        j = s.get(f"{API.replace('/store', '')}/branch/flyers?per_page=50&page={pagina}", timeout=60).json()
        dados = j.get("data") or []
        if not dados:
            break
        lista += dados
        pagina += 1
    saida = []
    for f in lista:
        if str((f.get("branch") or {}).get("id")) == FILIAL_UBATUBA:
            saida.append({
                "mercado": "tenda",
                "titulo": f.get("name") or "Ofertas da Semana",
                "inicio": f.get("startDate"),
                "fim": f.get("endDate"),
                "imagens": [pg["image"] for pg in sorted(f.get("pages") or [], key=lambda x: x.get("order", 0))],
            })
    return saida


if __name__ == "__main__":
    import json
    ps = coletar(limite_paginas=int(os.getenv("LIMITE", "1")))
    print(len(ps))
    print(json.dumps(ps[:3], ensure_ascii=False, indent=1))
    print(json.dumps(encartes(), ensure_ascii=False, indent=1)[:800])
