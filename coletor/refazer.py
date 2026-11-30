"""Refaz os dados do app com a última coleta, sem coletar de novo (rápido).
Serve para aplicar na hora mudanças na comparação (ex.: tirar o Conde, trocar fotos)
e para gerar as páginas de texto. Mantém as ofertas de encarte já lidas."""
from . import comparar
from .comum import DADOS, SITE_DADOS, ler_json, log
from .rodar import COLETORES, SO_ENCARTE


def main():
    feed = ler_json(SITE_DADOS / "feed.json", {}) or {}
    brutos = {}
    for m in COLETORES:
        if m in SO_ENCARTE:
            continue
        lista = ler_json(DADOS / f"bruto_{m}.json")
        if lista:
            brutos[m] = lista
    encartes = [e for e in feed.get("encartes", []) if e.get("mercado") in COLETORES]
    promos = [p for p in feed.get("promos_encarte", []) if p.get("m") in COLETORES]
    # quem só tem encarte (Máximo) volta a partir das ofertas já lidas
    from .rodar import produtos_do_encarte
    for m in SO_ENCARTE:
        brutos[m] = produtos_do_encarte(promos, m)
    if not brutos:
        log("Refazer: ainda não há coleta salva")
        raise SystemExit(1)
    comparar.gerar(brutos, encartes, promos)


if __name__ == "__main__":
    main()
