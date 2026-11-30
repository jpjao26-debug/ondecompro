"""Liga o contador de visitas (Cloudflare Web Analytics) no app.

Lê o código que você colou em contador.txt, coloca no site/index.html e troca a
versão do sw.js para os celulares baixarem a página nova. Não usa cookies e não
guarda dados pessoais de ninguém. O código do contador não é senha: ele fica
visível na própria página, como em qualquer site.
"""
import re
import sys

from .comum import RAIZ

ARQ_CODIGO = RAIZ / "contador.txt"
INDEX = RAIZ / "site" / "index.html"
SW = RAIZ / "site" / "sw.js"
MARCA = "<!--CONTADOR-->"
BEACON = ('<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" '
          "data-cf-beacon='{{\"token\": \"{token}\"}}'></script>")


def ler_token():
    if not ARQ_CODIGO.exists():
        return None
    texto = ARQ_CODIGO.read_text(encoding="utf-8", errors="replace")
    achou = re.search(r'"token"\s*:\s*"([0-9a-fA-F]{32})"', texto) or re.search(r"\b([0-9a-fA-F]{32})\b", texto)
    return achou.group(1) if achou else None


def main():
    token = ler_token()
    if not token:
        print("Não achei o código do Cloudflare em contador.txt.")
        print("Copie o trecho inteiro que o Cloudflare mostra (começa com <script) e cole no arquivo.")
        sys.exit(1)

    html = INDEX.read_text(encoding="utf-8")
    if MARCA not in html:
        print("Não achei o lugar do contador no site/index.html.")
        sys.exit(1)
    linha = MARCA + BEACON.format(token=token)
    html_novo = re.sub(re.escape(MARCA) + r"[^\n]*", lambda _: linha, html, count=1)
    if html_novo == html:
        print("O contador já estava ligado com este código.")
        return
    INDEX.write_text(html_novo, encoding="utf-8", newline="\n")

    # troca a versão do service worker (oc-v3 -> oc-v4) para o celular pegar a página nova
    sw = SW.read_text(encoding="utf-8")
    sw_novo = re.sub(r'(const VERSAO = "oc-v)(\d+)(")', lambda m: f"{m.group(1)}{int(m.group(2)) + 1}{m.group(3)}", sw, count=1)
    SW.write_text(sw_novo, encoding="utf-8", newline="\n")
    print("Contador ligado.")


if __name__ == "__main__":
    main()
