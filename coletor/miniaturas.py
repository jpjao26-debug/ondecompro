"""Miniaturas leves da 1ª página de cada encarte, para o destaque da tela Início do app.

As imagens originais dos encartes costumam ter 1 MB ou mais; no celular, isso atrasava a abertura
do app. Aqui cada 1ª página vira um .webp de ~720 px de largura (uns 60–100 KB), guardado em
site/dados/miniaturas/. A imagem grande continua sendo usada ao abrir o encarte.
"""
import hashlib
import io
import os

from .comum import log, sessao

LARGURA = 640


def gerar(encartes, pasta_dados):
    pasta = pasta_dados / "miniaturas"
    pasta.mkdir(parents=True, exist_ok=True)
    s, usadas, novas = None, set(), 0
    for e in encartes:
        imgs = e.get("imagens") or []
        if not imgs:
            continue
        url = imgs[0]
        nome = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + ".webp"
        alvo = pasta / nome
        usadas.add(nome)
        if not alvo.exists():
            try:
                arquivos = e.get("arquivos") or []
                if arquivos and arquivos[0] and os.path.exists(arquivos[0]):
                    with open(arquivos[0], "rb") as f:
                        dados = f.read()
                elif url.startswith("http"):
                    s = s or sessao()
                    r = s.get(url, timeout=60)
                    r.raise_for_status()
                    dados = r.content
                else:
                    continue
                from PIL import Image
                img = Image.open(io.BytesIO(dados)).convert("RGB")
                if img.width > LARGURA:
                    img = img.resize((LARGURA, round(img.height * LARGURA / img.width)), Image.LANCZOS)
                img.save(alvo, "WEBP", quality=68, method=6)
                novas += 1
            except Exception as ex:
                log(f"Miniatura: não consegui fazer a do encarte {e.get('mercado')} ({ex})")
                continue
        e["mini"] = f"dados/miniaturas/{nome}"
    for f in pasta.glob("*.webp"):
        if f.name not in usadas:
            f.unlink()
    if novas:
        log(f"Miniaturas: {novas} nova(s) para a tela Início")
