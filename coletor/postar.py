"""Publica os posts do dia na Página do Facebook e no Instagram (conta profissional) do OndeCompro?.

Usa a API oficial da Meta (Graph API), com a chave da própria Página (guardada como segredo no GitHub:
META_PAGE_ID, META_PAGE_TOKEN e META_IG_ID). Sem esses segredos, não faz nada.

Regras para não errar:
- cada post é publicado uma vez só em cada rede (o que já foi fica anotado em dados/postagens.json);
- horários: ranking a partir das 7h (só segunda), ofertas a partir das 11h, produto do dia a partir das 17h;
  se uma coleta atrasar ou falhar, a próxima do mesmo dia publica o que faltou;
- antes de postar, confere se a imagem do dia já está no ar no site (o Instagram busca a imagem pelo link);
- no Instagram, espera a Meta terminar de processar a imagem antes de publicar;
- no máximo 3 tentativas por post e por rede; erro de chave vencida avisa no relatório.

Uso: python -m coletor.postar          (nuvem: roda depois do publicar)
     python -m coletor.postar --teste  (só confere a configuração e as chaves, sem postar nada)
"""
import json
import os
import sys
import time
from pathlib import Path

import requests

from .comum import DADOS, RAIZ, agora_br, ler_json, log, salvar_json

DOMINIO = "https://ondecomproubatuba.com.br"
VERSAO = os.getenv("META_API_VERSION", "v25.0")
GRAPH = f"https://graph.facebook.com/{VERSAO}"
ESTADO = DADOS / "postagens.json"
HORA_MINIMA = {"ranking": 7, "ofertas": 11, "produto": 17}
MAX_TENTATIVAS = 3


class ErroMeta(Exception):
    pass


def _chamar(metodo, caminho, **dados):
    for tentativa in range(3):
        try:
            r = requests.request(metodo, f"{GRAPH}/{caminho}", data=dados if metodo == "POST" else None,
                                 params=dados if metodo == "GET" else None, timeout=90)
        except requests.RequestException as e:
            if tentativa == 2:
                raise ErroMeta(f"sem conexão com a Meta ({e})")
            time.sleep(5 * (tentativa + 1))
            continue
        try:
            j = r.json()
        except ValueError:
            j = {}
        if r.status_code == 200 and "error" not in j:
            return j
        err = j.get("error") or {}
        cod = err.get("code")
        if cod == 190:
            raise ErroMeta("a chave da Página venceu ou foi trocada (erro 190): gere uma chave nova e atualize o segredo META_PAGE_TOKEN")
        if cod in (4, 17, 32, 613) or r.status_code >= 500:  # limite de uso ou instabilidade: espera e tenta de novo
            time.sleep(15 * (tentativa + 1))
            continue
        raise ErroMeta(f"{err.get('message') or r.text[:300]} (código {cod})")
    raise ErroMeta("a Meta não respondeu depois de 3 tentativas")


def _imagem_no_ar(caminho_site, local):
    """Espera (até 6 min) a imagem do dia estar publicada no site, igual à gerada agora."""
    url = f"{DOMINIO}/{caminho_site}"
    tamanho = local.stat().st_size if local.exists() else None
    for _ in range(24):
        try:
            r = requests.get(url, timeout=30, params={"v": int(time.time())})
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and \
                    (tamanho is None or len(r.content) == tamanho):
                return url
        except requests.RequestException:
            pass
        time.sleep(15)
    return None


def _legenda_facebook(texto):
    # no Facebook o link é clicável: troca o "(link na bio)" do Instagram pelo endereço completo
    return texto.replace(" (link na bio)", "").replace("ondecomproubatuba.com.br", "https://ondecomproubatuba.com.br")


def _postar_facebook(page_id, token, url_img, legenda):
    j = _chamar("POST", f"{page_id}/photos", url=url_img, caption=_legenda_facebook(legenda), published="true",
                access_token=token)
    return j.get("post_id") or j.get("id")


def _postar_instagram(ig_id, token, url_img, legenda):
    cont = _chamar("POST", f"{ig_id}/media", image_url=url_img, caption=legenda, access_token=token)["id"]
    for _ in range(30):  # espera a Meta processar a imagem (normalmente poucos segundos)
        st = _chamar("GET", cont, fields="status_code,status", access_token=token)
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise ErroMeta(f"o Instagram recusou a imagem ({st.get('status')})")
        time.sleep(4)
    else:
        raise ErroMeta("o Instagram demorou demais para processar a imagem")
    return _chamar("POST", f"{ig_id}/media_publish", creation_id=cont, access_token=token).get("id")


def _guardar_estado():
    """Anota no GitHub o que já foi postado (para a próxima coleta não repetir)."""
    if not os.getenv("GITHUB_ACTIONS"):
        return
    from .publicar import git
    from .comum import hoje
    arquivos = [f for f in ("dados/postagens.json", "dados/relatorio_coleta.json") if (RAIZ / f).exists()]
    git("add", *arquivos)
    if git("diff", "--cached", "--quiet", checar=False).returncode == 0:
        return
    git("commit", "-m", f"Postagens de {hoje()}")
    if git("push", checar=False).returncode != 0:
        git("pull", "--rebase", "--autostash")
        git("push")


def _anotar_relatorio(resumo):
    rel = ler_json(DADOS / "relatorio_coleta.json", {})
    rel["postagens"] = resumo
    salvar_json(DADOS / "relatorio_coleta.json", rel)


def testar():
    page_id, token, ig_id = os.getenv("META_PAGE_ID"), os.getenv("META_PAGE_TOKEN"), os.getenv("META_IG_ID")
    if not (page_id and token):
        print("Faltam os segredos META_PAGE_ID e/ou META_PAGE_TOKEN.")
        return 1
    try:
        p = _chamar("GET", page_id, fields="name", access_token=token)
        print(f"Facebook OK: Página \"{p.get('name')}\"")
        if ig_id:
            i = _chamar("GET", ig_id, fields="username", access_token=token)
            print(f"Instagram OK: @{i.get('username')}")
        else:
            print("Instagram: falta o segredo META_IG_ID")
    except ErroMeta as e:
        print(f"Erro: {e}")
        return 1
    return 0


def main():
    page_id, token, ig_id = os.getenv("META_PAGE_ID"), os.getenv("META_PAGE_TOKEN"), os.getenv("META_IG_ID")
    if not (page_id and token):
        log("Redes: Facebook/Instagram ainda não configurados (sem segredos META_*); nada a postar")
        return
    pacote = ler_json(DADOS / "posts_hoje.json", {})
    agora = agora_br()
    if pacote.get("data") != agora.strftime("%Y-%m-%d"):
        log("Redes: os posts gerados não são de hoje; nada a postar")
        return
    estado = ler_json(ESTADO, {})
    # guarda só os últimos 30 dias
    limite = (agora.toordinal() - 30)
    estado = {k: v for k, v in estado.items() if _ordinal(k) >= limite}
    redes = {"facebook": lambda u, l: _postar_facebook(page_id, token, u, l)}
    if ig_id:
        redes["instagram"] = lambda u, l: _postar_instagram(ig_id, token, u, l)
    resumo = []
    for p in pacote.get("posts", []):
        if agora.hour < HORA_MINIMA.get(p["tipo"], 0):
            continue
        reg = estado.setdefault(p["id"], {})
        faltam = [r for r in redes if not reg.get(r) and reg.get(f"{r}_tentativas", 0) < MAX_TENTATIVAS]
        if not faltam:
            continue
        url = _imagem_no_ar(p["imagem"], RAIZ / "site" / p["imagem"])
        if not url:
            log(f"Redes: a imagem de {p['id']} ainda não está no ar; fica para a próxima coleta")
            resumo.append({"post": p["id"], "erro": "imagem ainda não publicada no site"})
            continue
        for rede in faltam:
            try:
                reg[rede] = redes[rede](url, p["legenda"])
                log(f"Redes: {p['id']} publicado no {rede} ({reg[rede]})")
                resumo.append({"post": p["id"], "rede": rede, "ok": True})
            except ErroMeta as e:
                reg[f"{rede}_tentativas"] = reg.get(f"{rede}_tentativas", 0) + 1
                reg[f"{rede}_erro"] = str(e)[:300]
                log(f"Redes: falhou {p['id']} no {rede}: {e}")
                resumo.append({"post": p["id"], "rede": rede, "erro": str(e)[:300]})
            salvar_json(ESTADO, estado)
            time.sleep(5)
    salvar_json(ESTADO, estado)
    if resumo:
        _anotar_relatorio(resumo)
        _guardar_estado()


def _ordinal(chave):
    from datetime import datetime
    try:
        return datetime.strptime(chave[:10], "%Y-%m-%d").toordinal()
    except ValueError:
        return 0


if __name__ == "__main__":
    if "--teste" in sys.argv:
        sys.exit(testar())
    try:
        main()
    except Exception as e:  # postar nunca pode derrubar a atualização dos preços
        log(f"Redes: erro inesperado ({e})")
