"""Roda tudo: coleta os mercados, lê os encartes, compara e gera os dados do app.

Uso:  python -m coletor.rodar            (todos os mercados)
      MERCADOS=tenda python -m coletor.rodar
"""
import os
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, TimeoutError as TempoEsgotado, as_completed
from datetime import datetime
from pathlib import Path

import hashlib
import re

from . import comparar, ler_encartes, maximo, paodeacucar, semar, shibata, tenda
from .comum import DADOS, RAIZ, agora_br, ler_json, log, salvar_json, sem_acento

# o Conde (posts do Instagram) saiu: os termos do Instagram não permitem coleta automática
COLETORES = {"tenda": tenda, "shibata": shibata, "semar": semar, "maximo": maximo, "pao": paodeacucar}
SO_ENCARTE = {"maximo"}  # não vende online: o preço vem só do encarte
# se o site de um mercado travar, a coleta não pode prender o robô até o GitHub cancelar (2h30):
# passado este tempo, o mercado travado usa a coleta anterior e o resto segue (normal é uns 40 min)
LIMITE_COLETA_MIN = 75
# decisão do usuário (30/12/2026): mercado que passa de 3 dias sem atualizar sai do app
# (preço velho mostrado como se fosse de hoje engana quem vai ao mercado); volta sozinho na primeira coleta boa
DIAS_SEM_ATUALIZAR = 3
ULTIMA_COLETA = DADOS / "ultima_coleta.json"  # quando cada mercado foi coletado com sucesso pela última vez


LOCAIS_CHAVES = [
    RAIZ / "chaves.env",
    Path.home() / "Desktop" / "Canal Ocean" / "chaves.env",
    Path.home() / "OneDrive" / "Desktop" / "Canal Ocean" / "chaves.env",
    Path.home() / "chaves.env",
]
NOMES_CHAVE_CLAUDE = ("ANTHROPIC_API_KEY", "CLAUDE_API_KEY", "ANTHROPIC_KEY", "CLAUDE_KEY")
NOMES_CHAVE_GEMINI = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_KEY")


def carregar_chaves():
    """Lê o chaves.env (nunca mostra os valores). Aceita a chave do Claude com nomes comuns."""
    extra = os.getenv("CHAVES_ENV")
    for caminho in ([Path(extra)] if extra else []) + LOCAIS_CHAVES:
        if caminho.exists():
            for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
                linha = linha.strip()
                if linha.lower().startswith("export "):
                    linha = linha[7:]
                if linha and not linha.startswith("#") and "=" in linha:
                    k, v = linha.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            break
    if not os.getenv("GEMINI_API_KEY"):
        for nome in NOMES_CHAVE_GEMINI[1:]:
            if os.getenv(nome):
                os.environ["GEMINI_API_KEY"] = os.environ[nome]
                break
    if not os.getenv("ANTHROPIC_API_KEY"):
        for nome in NOMES_CHAVE_CLAUDE[1:]:
            if os.getenv(nome):
                os.environ["ANTHROPIC_API_KEY"] = os.environ[nome]
                break


def aplicar_encartes(brutos, promos):
    """Oferta de encarte vale como preço do mercado durante a validade (quando não tem condição especial)."""
    por_id = {p["id"]: p for lista in brutos.values() for p in lista}
    for of in promos:
        p = por_id.get(of.get("id"))
        if not p or not of.get("preco"):
            continue
        preco = float(of["preco"])
        if preco >= p["preco"]:
            continue
        p["promo"] = {"preco": preco, "tipo": "Encarte", "ate": of.get("fim") or of.get("periodo"),
                      "preco_de": p["preco"], "condicao": of.get("condicao")}
        if not of.get("condicao"):
            p["preco"] = preco


def _real(cond):
    """Condição que muda o preço (a partir de 3 un, no app...). "Preço por kg" é só a unidade."""
    c = (cond or "").strip().lower()
    so_unidade = ("kg", "quilo", "100g", "cada", "unidade", "und", "un.", "bdj", "bandeja", "pct", "peça")
    return bool(c) and not any(u in c for u in so_unidade)


def produtos_do_encarte(promos, mercado):
    """Para quem só tem encarte: cada oferta lida vira um produto, para comparar com os outros mercados.
    Quando o encarte tem dois preços do mesmo produto (normal e "a partir de 3 un" / "no app"),
    o preço normal é o que conta e o outro vira aviso."""
    grupos = {}
    for of in promos:
        if of.get("m") != mercado or not of.get("preco"):
            continue
        partes = [of.get("produto") or ""]
        base = sem_acento(partes[0]).lower()
        for extra in (of.get("marca"), of.get("tamanho")):
            if extra and sem_acento(extra).lower() not in base:
                partes.append(extra)
        nome = re.sub(r"\s+", " ", " ".join(partes)).strip()
        if not nome:
            continue
        chave = hashlib.md5(sem_acento(nome).lower().encode()).hexdigest()[:12]
        of["id"] = f"{mercado}:enc:{chave}"  # liga a oferta do encarte ao item no app
        grupos.setdefault(chave, (nome, []))[1].append(of)
    saida = []
    for chave, (nome, ofs) in grupos.items():
        normais = [o for o in ofs if not _real(o.get("condicao"))]
        of = normais[0] if normais else ofs[0]
        outros = [(float(o["preco"]), o.get("condicao").strip()) for o in ofs
                  if _real(o.get("condicao")) and float(o["preco"]) < float(of["preco"])]
        for o in ofs:  # preço de clube/cartão/app lido à parte
            if o.get("preco_clube") and float(o["preco_clube"]) < float(of["preco"]):
                outros.append((float(o["preco_clube"]), (o.get("clube") or "clube").strip()))
        outros = sorted(set(outros))
        aviso = " · ".join(f"{c[0].upper() + c[1:]}: R$ {p:.2f}".replace(".", ",") for p, c in outros) or None
        cond = (of.get("condicao") or "").lower()
        por_kg = "kg" in cond or (of.get("tamanho") or "").strip().lower() in ("kg", "1kg", "o kg")
        promo = {"preco": float(of["preco"]), "tipo": "Encarte", "ate": of.get("fim") or of.get("periodo"),
                 "preco_de": float(of["preco_normal"]) if of.get("preco_normal") else None,
                 "condicao": of.get("condicao") if _real(of.get("condicao")) else None}
        foto = next((o.get("foto") for o in ofs if o.get("foto")), None)
        saida.append({
            "mercado": mercado, "id": f"{mercado}:enc:{chave}", "nome": nome, "marca": of.get("marca"),
            "ean": None, "preco": float(of["preco"]), "atacado": [], "promo": promo, "categoria": "Encarte",
            "unidade": "kg" if por_kg else None, "url": of.get("img"), "foto": foto, "disponivel": True,
            "encarte": True, "aviso": aviso,
        })
    return saida


def main():
    carregar_chaves()
    escolhidos = [m.strip() for m in os.getenv("MERCADOS", ",".join(COLETORES)).split(",") if m.strip()]
    brutos, encartes, falhas = {}, [], []
    relatorio = {"quando": agora_br().strftime("%d/%m/%Y %H:%M"), "mercados": {}}

    def coletar_um(m):
        mod = COLETORES[m]
        log(f"Coletando {m}…")
        produtos = mod.coletar()
        salvar_json(DADOS / f"bruto_{m}.json", produtos)
        try:
            encs = mod.encartes()
        except Exception:
            traceback.print_exc()
            encs = []
        return produtos, encs

    ultima = ler_json(ULTIMA_COLETA, {})
    fora = {}

    def usar_anterior(m, erro):
        falhas.append(m)
        relatorio["mercados"][m] = {"produtos": 0, "erro": erro[-700:]}
        quando = ultima.get(m)
        if quando and m not in SO_ENCARTE:
            dias = (agora_br().replace(tzinfo=None) - datetime.strptime(quando, "%Y-%m-%d %H:%M")).total_seconds() / 86400
            if dias > DIAS_SEM_ATUALIZAR:
                desde = f"{quando[8:10]}/{quando[5:7]}"
                log(f"{m}: sem atualizar desde {desde} (mais de {DIAS_SEM_ATUALIZAR} dias); fica fora do app")
                relatorio["mercados"][m]["fora_do_app"] = f"sem atualizar desde {desde}"
                fora[m] = desde
                return
        antigo = ler_json(DADOS / f"bruto_{m}.json")
        if antigo:
            log(f"{m}: usando a coleta anterior")
            brutos[m] = antigo

    # os mercados são sites diferentes, então coletamos todos ao mesmo tempo
    travou = []
    pool = ThreadPoolExecutor(max_workers=len(escolhidos) or 1)
    tarefas = {pool.submit(coletar_um, m): m for m in escolhidos}
    try:
        for t in as_completed(tarefas, timeout=LIMITE_COLETA_MIN * 60):
            m = tarefas[t]
            try:
                brutos[m], encs = t.result()
                encartes += encs
                if brutos[m] and m not in SO_ENCARTE:
                    ultima[m] = agora_br().strftime("%Y-%m-%d %H:%M")
                log(f"{m}: {len(brutos[m])} produtos")
                relatorio["mercados"][m] = {"produtos": len(brutos[m]), "encartes": len(encs)}
            except Exception:
                traceback.print_exc()
                usar_anterior(m, traceback.format_exc())
    except TempoEsgotado:
        travou = [tarefas[t] for t in tarefas if not t.done()]
        log(f"Atenção: {', '.join(travou)} travou (mais de {LIMITE_COLETA_MIN} min); seguindo sem esperar")
        for m in travou:
            usar_anterior(m, f"travou: passou de {LIMITE_COLETA_MIN} minutos sem terminar")
    pool.shutdown(wait=False, cancel_futures=True)
    promos = ler_encartes.processar(encartes, brutos)
    aplicar_encartes(brutos, promos)
    for m in SO_ENCARTE & set(escolhidos):
        brutos[m] = produtos_do_encarte(promos, m)
        log(f"{m}: {len(brutos[m])} ofertas lidas do encarte")
    for m in SO_ENCARTE & set(escolhidos):
        relatorio["mercados"].setdefault(m, {})["ofertas_do_encarte"] = len(brutos.get(m) or [])
    # relatório da coleta (vai junto com o histórico para o GitHub: dá para ver o que falhou sem abrir o Actions)
    salvar_json(DADOS / "relatorio_coleta.json", relatorio)
    salvar_json(ULTIMA_COLETA, ultima)
    comparar.FORA = {m: {"nome": comparar.MERCADOS.get(m, {}).get("nome", m), "desde": d} for m, d in fora.items()}
    comparar.gerar(brutos, encartes, promos)
    if falhas:
        log(f"Atenção: falha na coleta de {', '.join(falhas)}")
    codigo = 1 if falhas and len(falhas) == len(escolhidos) else 0
    if travou:  # o mercado travado ainda está rodando: sai sem esperar por ele
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(codigo)
    if codigo:
        sys.exit(codigo)


if __name__ == "__main__":
    main()
