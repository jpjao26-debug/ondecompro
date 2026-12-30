"""Páginas de texto do OndeCompro? (as que o Google lê): sobre, resumo da semana, dicas,
perguntas frequentes e política de privacidade. Também gera sitemap.xml, robots.txt e,
quando houver conta do AdSense, o ads.txt.

Roda a cada coleta (chamado pelo comparar.gerar). O resumo da semana é montado com os
preços do dia; cada semana fica guardada em dados/resumos.json e ganha uma página própria.

O nome do responsável e o e-mail de contato vêm do arquivo contato.txt (na pasta do app),
que o dono preenche com o configurar_contato.bat.
"""
import html
import json
import re
import urllib.parse
import sys
from datetime import datetime, timedelta

from .comum import DADOS, RAIZ, ler_json, log, salvar_json, sem_acento

SITE = RAIZ / "site"
DOMINIO = "https://ondecomproubatuba.com.br"
ARQ_CONTATO = RAIZ / "contato.txt"
ARQ_PIX = RAIZ / "pix.txt"
CIDADE_PIX = "UBATUBA"
# número da conta do AdSense ("ca-pub-..."), preenchido quando a conta for criada.
# Vazio = sem anúncios, sem aviso de cookies e sem ads.txt.
ADSENSE_ID = "ca-pub-9157128112705083"
# blocos de anúncio fixos do app (números dos "blocos de anúncios" criados no AdSense, campo data-ad-slot).
# Vazios = sem anúncio no app. O carrinho nunca tem anúncio.
SLOT_INICIO = ""   # Início, abaixo das promoções
SLOT_BUSCA = ""    # lista da busca, a cada 20 produtos
# redes sociais do OndeCompro? (aparecem no app, no rodapé do site e nos dados para o Google)
REDES = [
    ("WhatsApp", "https://whatsapp.com/channel/0029VbDZMHl7z4keyl5nVn3A", "Canal no WhatsApp"),
    ("Instagram", "https://www.instagram.com/ondecomproubatuba/", "@ondecomproubatuba"),
    ("TikTok", "https://www.tiktok.com/@ondecomproubatuba", "@ondecomproubatuba"),
    ("Facebook", "https://www.facebook.com/people/OndeCompro-Ubatuba/61597329712471/", "OndeCompro? Ubatuba"),
]
CANAL_WHATSAPP = REDES[0][1]


def redes_html(classe="redes"):
    itens = "".join(f'<a class="rede rede-{esc(n.lower())}" href="{esc(u)}" target="_blank" rel="noopener me">{esc(n)}</a>'
                    for n, u, _ in REDES)
    return f'<div class="{classe}">{itens}</div>' if REDES else ""


# Associados Amazon: o ID de rastreamento (ex.: "seunome-20"). Vazio = sem botão "Comprar na Amazon".
AMAZON_TAG = "ondecompro01-20"
AVISO_AMAZON = "Como Associado da Amazon, o OndeCompro? ganha com compras qualificadas, sem custo extra para você."


def link_amazon(busca):
    from urllib.parse import quote_plus
    return f"https://www.amazon.com.br/s?k={quote_plus(busca)}&tag={AMAZON_TAG}" if AMAZON_TAG else ""
POLITICA_DATA = "28/11/2026"

# mercados com loja online (entram na compra do mês); o Máximo só tem encarte
CIDADE = "Ubatuba"
MERCADOS_CESTA = ["tenda", "shibata", "semar", "pao"]

# itens da compra do mês: (nome na tabela, padrão no nome do produto, tamanho, unidade, palavras proibidas)
CESTA = [
    ("Arroz branco tipo 1 · 5 kg", r"\barroz\b.*(tipo 1|agulhinha|branco)", 5, "kg", ["integral", "parboil", "arboreo", "japones", "graos", "cateto", "negro", "vermelho"]),
    ("Feijão carioca · 1 kg", r"feijao.*carioca", 1, "kg", []),
    ("Açúcar refinado · 1 kg", r"acucar.*refinado", 1, "kg", []),
    ("Óleo de soja · 900 ml", r"oleo.*soja", 0.9, "l", []),
    ("Café torrado e moído · 500 g", r"\bcafe\b.*(torrado|tradicional|extra ?forte)", 0.5, "kg", ["capsula", "soluvel", "graos", "cappuccino", "descafeinado"]),
    ("Leite integral · 1 l", r"\bleite\b.*integral", 1, "l", ["po", "condensado", "fermentado", "lactose", "coco"]),
    ("Macarrão espaguete · 500 g", r"(macarrao|massa).*espaguete", 0.5, "kg", ["integral", "arroz"]),
    ("Farinha de trigo · 1 kg", r"farinha.*trigo", 1, "kg", ["integral"]),
    ("Sal refinado · 1 kg", r"\bsal\b.*refinado", 1, "kg", ["light"]),
    ("Molho de tomate · 300 g", r"molho.*tomate", 0.3, "kg", []),
    ("Extrato de tomate", r"extrato.*tomate", None, None, []),
    ("Margarina · 500 g", r"\bmargarina\b", 0.5, "kg", []),
    ("Detergente líquido · 500 ml", r"detergente.*(liquido|lava)", 0.5, "l", []),
    ("Água sanitária · 2 l", r"agua sanitaria", 2, "l", []),
    ("Creme dental · 90 g", r"creme dental", 0.09, "kg", ["infantil", "kids"]),
    ("Sabonete em barra · 85 g", r"\bsabonete\b", 0.085, "kg", ["liquido", "intimo", "infantil"]),
]


def esc(t):
    return html.escape(str(t if t is not None else ""), quote=True)


def reais(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _norm(t):
    return sem_acento(t or "").lower()


def ler_contato():
    """Lê nome e e-mail do contato.txt (linhas "nome = ..." e "email = ...")."""
    dados = {}
    if ARQ_CONTATO.exists():
        for linha in ARQ_CONTATO.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if "=" in linha and not linha.strip().startswith("#"):
                k, v = linha.split("=", 1)
                dados[_norm(k).strip()] = v.strip()
    nome, email = dados.get("nome", ""), dados.get("email", "")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        email = ""
    if not nome or not email:
        log("Páginas: preencha o contato.txt (configurar_contato.bat) com seu nome e e-mail")
    return nome, email


NOME, EMAIL = "", ""


def ler_whatsapp():
    """WhatsApp de contato (linha "whatsapp = ..." do contato.txt), só os números, com 55 na frente."""
    if not ARQ_CONTATO.exists():
        return ""
    for linha in ARQ_CONTATO.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if "=" in linha and not linha.strip().startswith("#") and _norm(linha.split("=", 1)[0]).strip() == "whatsapp":
            num = re.sub(r"\D", "", linha.split("=", 1)[1])
            if len(num) in (10, 11):
                num = "55" + num
            return num if len(num) in (12, 13) else ""
    return ""


# ---------------------------------------------------------------- Pix de apoio

def ler_pix():
    """Lê a chave Pix do pix.txt (linha "chave = ..."). Vazio = o cartão de apoio não aparece."""
    if not ARQ_PIX.exists():
        return ""
    for linha in ARQ_PIX.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if "=" in linha and not linha.strip().startswith("#"):
            k, v = linha.split("=", 1)
            if _norm(k).strip() == "chave":
                v = v.strip()
                if re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", v):
                    return v.lower()  # chave aleatória
                if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
                    return v.lower()  # e-mail
                tel = re.sub(r"\D", "", v)
                if 10 <= len(tel) <= 13:
                    return "+" + (tel if tel.startswith("55") and len(tel) >= 12 else "55" + tel)
                log("Pix: a chave do pix.txt não parece uma chave Pix válida")
    return ""


def _campo(id_, valor):
    return f"{id_}{len(valor):02d}{valor}"


def _crc16(texto):
    crc = 0xFFFF
    for b in texto.encode("utf-8"):
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def codigo_pix(chave, nome, cidade):
    """Código "Pix copia e cola" (padrão do Banco Central), sem valor: quem doa escolhe quanto."""
    nome = re.sub(r"[^A-Za-z0-9 ]", "", sem_acento(nome or "OndeCompro")).strip()[:25] or "OndeCompro"
    cidade = re.sub(r"[^A-Za-z0-9 ]", "", sem_acento(cidade)).strip().upper()[:15]
    corpo = (_campo("00", "01") + _campo("26", _campo("00", "br.gov.bcb.pix") + _campo("01", chave))
             + _campo("52", "0000") + _campo("53", "986") + _campo("58", "BR") + _campo("59", nome)
             + _campo("60", cidade) + _campo("62", _campo("05", "***")) + "6304")
    return corpo + _crc16(corpo)


def gerar_pix():
    """Gera o QR code (pix.svg) e devolve o código copia e cola, ou "" se não tiver chave."""
    chave = ler_pix()
    alvo = SITE / "pix.svg"
    if not chave:
        if alvo.exists():
            alvo.unlink()
        return ""
    codigo = codigo_pix(chave, NOME, CIDADE_PIX)
    try:
        import segno
        segno.make(codigo, error="m").save(str(alvo), kind="svg", scale=6, border=2, dark="#082652", xmldecl=False)
    except Exception as e:  # sem o QR, o botão de copiar o código continua funcionando
        log(f"Pix: não consegui gerar o QR code ({e})")
    return codigo


def contato_html():
    return f'<a href="mailto:{esc(EMAIL)}">{esc(EMAIL)}</a>' if EMAIL else "o e-mail de contato (em breve)"


# ---------------------------------------------------------------- moldura das páginas

BANDEIRA = ('<svg class="bandeira" viewBox="0 0 30 21" aria-hidden="true">'
            + "".join(f'<rect y="{i * 1.615:.3f}" width="30" height="1.635" fill="{"#0d4fa0" if i % 2 == 0 else "#fff"}"/>' for i in range(13))
            + '<rect width="12.6" height="11.308" fill="#d62828"/><path d="M5.6 1.8h1.4v8.2H5.6zM3.1 4.3h6.4v1.4H3.1z" fill="#f5b301"/></svg>')

MENU = [("sobre.html", "Sobre"), ("resumo.html", "Resumo da semana"), ("precos.html", "Preços"), ("dicas.html", "Dicas"),
        ("perguntas.html", "Perguntas"), ("anuncie.html", "Anuncie"), ("privacidade.html", "Privacidade")]


def _meta_adsense():
    return f'\n  <meta name="google-adsense-account" content="{esc(ADSENSE_ID)}">' if ADSENSE_ID else ""


def _cabeca_social(url, titulo, descricao, ld=None):
    """Prévia do link no WhatsApp/Facebook (Open Graph) e dados estruturados para o Google."""
    img = f"{DOMINIO}/compartilhar/previa.png"
    tags = (f'\n  <meta property="og:type" content="website">'
            f'\n  <meta property="og:site_name" content="OndeCompro?">'
            f'\n  <meta property="og:locale" content="pt_BR">'
            f'\n  <meta property="og:url" content="{esc(url)}">'
            f'\n  <meta property="og:title" content="{esc(titulo)}">'
            f'\n  <meta property="og:description" content="{esc(descricao)}">'
            f'\n  <meta property="og:image" content="{img}">'
            f'\n  <meta property="og:image:width" content="1200">'
            f'\n  <meta property="og:image:height" content="630">'
            f'\n  <meta name="twitter:card" content="summary_large_image">')
    for bloco in (ld or []):
        tags += '\n  <script type="application/ld+json">' + json.dumps(bloco, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    return tags


def moldura(arquivo, titulo, descricao, corpo, ld=None):
    atual = ' aria-current="page"'
    menu = "".join(f'<a href="{a}"{atual if a == arquivo else ""}>{esc(n)}</a>' for a, n in MENU)
    links = " · ".join(f'<a href="{a}">{esc(n)}</a>' for a, n in MENU)
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#082652">
  <title>{esc(titulo)} · OndeCompro? Ubatuba</title>
  <meta name="description" content="{esc(descricao)}">
  <link rel="canonical" href="{DOMINIO}/{arquivo}">{_cabeca_social(f"{DOMINIO}/{arquivo}", f"{titulo} · OndeCompro?", descricao, ld)}
  <link rel="icon" href="/favicon.ico" sizes="48x48">
  <link rel="icon" type="image/png" sizes="192x192" href="icones/icone-192.png">
  <link rel="stylesheet" href="paginas.css?v=6">{_meta_adsense()}
</head>
<body class="paginas">
  <header class="topo">
    <a class="marca" href="./">{BANDEIRA}<span>OndeCompro<b>?</b></span></a>
    <a class="abrir" href="./">Abrir o app</a>
  </header>
  <nav class="menu" aria-label="Páginas">{menu}</nav>
  <main class="texto">
{corpo}
  </main>
  <footer class="rodape">
    <p><a href="./">App</a> · {links}<span class="so-anuncios" hidden> · <a href="#" data-cookies>Preferências de cookies</a></span></p>
    <div class="siga"><span>Siga o OndeCompro?:</span> {redes_html()}</div>
    <p>OndeCompro? não é afiliado a nenhum supermercado. Os nomes e as marcas pertencem aos seus donos.</p>{f"""
    <p>{esc(AVISO_AMAZON)}</p>""" if AMAZON_TAG else ""}
    <p>Contato: {contato_html()}</p>
  </footer>
  <script src="analitica.js?v=1"></script>
  <script src="anuncios.js?v=3"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- páginas fixas

def pagina_sobre(feed):
    lista = []
    for m, info in feed.get("mercados", {}).items():
        if m == "maximo":
            lista.append(f"<li><b>{esc(info['nome'])}</b>: ofertas do encarte publicado no site do mercado.</li>")
        else:
            extra = f" ({esc(info['obs'])})" if info.get("obs") else ""
            lista.append(f"<li><b>{esc(info['nome'])}</b>: preços da loja online de Ubatuba{extra}.</li>")
    quem = f"O OndeCompro? é feito por {esc(NOME)}. " if NOME else ""
    corpo = f"""    <h1>Sobre o OndeCompro?</h1>
    <p>O OndeCompro? é um app gratuito que junta, num lugar só, os preços dos supermercados de Ubatuba (SP)
    e mostra onde cada produto está mais barato. A ideia é simples: antes de sair de casa, você confere
    quanto custa o que precisa em cada mercado e decide onde comprar, ou se vale dividir a compra.</p>

    <h2>De onde vêm os preços</h2>
    <p>Três vezes por dia (por volta das 7h, 12h e 18h), um programa consulta os preços que os próprios mercados
    publicam na internet, nas lojas online e nos encartes de ofertas. Hoje entram:</p>
    <ul>
      {"".join(lista)}
    </ul>
    <p>Quando o mesmo produto aparece em mais de um mercado, o app coloca os preços lado a lado. Para saber
    que é o mesmo produto, ele usa o código de barras e, quando o site não informa, o nome e o tamanho da
    embalagem. As ofertas dos encartes são lidas por inteligência artificial e podem ter erros de leitura:
    confira sempre a validade e o preço no encarte original.</p>

    <h2>O que o app não é</h2>
    <p>O OndeCompro? não vende nada, não recebe pedidos e <b>não é afiliado a nenhum supermercado</b>.
    Os preços podem mudar ao longo do dia e podem ser diferentes na loja física. O valor que vale é sempre
    o do mercado no momento da compra.</p>

    <h2>Como o app se mantém</h2>
    <p>O app é gratuito para quem usa. Para cobrir os custos, ele pode exibir anúncios, sempre separados
    dos preços. Nenhum anúncio muda a ordem dos preços ou esconde o mercado mais barato.</p>

    <h2>Contato</h2>
    <p>{quem}Achou um preço errado, um produto juntado com outro ou quer sugerir um mercado?
    Escreva para {contato_html()}.</p>
"""
    return moldura("sobre.html", "Sobre", "O que é o OndeCompro?, de onde vêm os preços dos mercados de Ubatuba e como falar com a gente.", corpo)


DICAS = [
    ("Compare pelo preço do quilo ou do litro",
     "Embalagem maior nem sempre sai mais barata. Um pacote de 1 kg pode custar menos por quilo do que o de "
     "5 kg, principalmente quando o menor está em promoção. No app, cada produto mostra o preço por quilo ou "
     "por litro no mercado mais barato. Use esse número para comparar tamanhos diferentes."),
    ("Veja se vale dividir a compra",
     "Montando o carrinho no app, você vê quanto a compra inteira custaria em cada mercado e quanto economiza "
     "comprando cada item onde ele está mais barato. Se a diferença for de poucos reais, talvez não compense ir "
     "a dois lugares. Se for grande, pode valer a viagem a mais."),
    ("Atenção ao preço de atacado",
     "Alguns mercados baixam o preço quando você leva várias unidades (\"a partir de 6 un\", por exemplo). "
     "Vale a pena para itens que você usa sempre e que não estragam rápido. Para o resto, comprar a mais "
     "acaba virando desperdício."),
    ("Desconfie de promoção sem histórico",
     "Um preço \"de/por\" chamativo nem sempre é o menor. O app guarda o histórico e avisa quando um produto "
     "está no menor preço dos últimos 30 dias. Se não estiver, talvez seja melhor esperar."),
    ("Confira a validade do encarte",
     "As ofertas de encarte valem por poucos dias e, às vezes, só em dias específicos da semana ou com o "
     "cartão do mercado. Antes de ir, confira a data e as condições no encarte original."),
    ("Teste marcas diferentes",
     "Para muitos produtos básicos, a diferença de preço entre marcas é grande. Na busca do app, você vê as "
     "opções do mesmo tamanho e pode experimentar uma marca mais em conta nos itens em que ela não faz "
     "diferença para você."),
    ("Faça a lista antes de sair",
     "Quem vai ao mercado sem lista costuma gastar mais. Adicione os itens no carrinho do app ao longo da semana: "
     "ele já mostra o total estimado e em qual mercado cada item está mais barato."),
    ("Produtos vendidos por quilo variam",
     "Frutas, verduras, carnes e frios vendidos por peso mudam muito de preço e de qualidade. Use o app como "
     "referência e confira na balança da loja."),
    ("O preço do site pode ser diferente da loja",
     "O app mostra os preços publicados pelos mercados na internet. Eles costumam ser os mesmos da loja, mas nem "
     "sempre. Em caso de diferença, vale o preço do mercado na hora da compra."),
    ("Conte o tempo e o deslocamento",
     "Economia de verdade é o que sobra depois da gasolina, da passagem e do seu tempo. Para compras pequenas, "
     "o mercado mais perto pode sair mais barato no fim das contas."),
]


def pagina_dicas():
    itens = "".join(f"    <h2>{i}. {esc(t)}</h2>\n    <p>{esc(p)}</p>\n" for i, (t, p) in enumerate(DICAS, 1))
    corpo = f"""    <h1>Dicas para economizar no mercado em Ubatuba</h1>
    <p>Algumas ideias simples para gastar menos na compra do mês, usando o que o OndeCompro? mostra.</p>
{itens}    <p class="nota">Quer ver na prática? Confira o <a href="resumo.html">resumo da semana</a>, com a compra do mês
    somada em cada mercado.</p>
"""
    return moldura("dicas.html", "Dicas de economia", "Dicas práticas para gastar menos no supermercado em Ubatuba comparando preços.", corpo)


def pagina_perguntas():
    perguntas = [
        ("De onde vêm os preços?",
         "Dos próprios mercados: das lojas online de cada um (loja de Ubatuba) e dos encartes de ofertas publicados "
         "na internet. Veja a lista completa na página <a href=\"sobre.html\">Sobre</a>."),
        ("Com que frequência os preços são atualizados?",
         "Três vezes por dia, por volta das 7h, 12h e 18h. A data e a hora da última atualização aparecem no topo do app."),
        ("O preço na loja pode ser diferente do app?",
         "Pode. Os mercados mudam preços ao longo do dia, e o preço da loja física nem sempre é igual ao do site. "
         "Vale sempre o preço do mercado na hora da compra."),
        ("Como o app sabe que é o mesmo produto?",
         "Pelo código de barras. Quando o site não informa o código, o app compara o nome, a marca e o tamanho da "
         "embalagem, e às vezes pode juntar produtos diferentes. Se encontrar um erro, avise pelo e-mail abaixo."),
        ("Por que alguns produtos aparecem com um desenho em vez de foto?",
         "Quando não temos uma foto que possamos usar daquele produto, o app mostra um ícone da categoria "
         "(bebidas, limpeza, mercearia...)."),
        ("O que quer dizer \"lidas por IA\"?",
         "As ofertas dos encartes vêm em imagens. Um programa de inteligência artificial lê essas imagens e "
         "transforma em preços. Ele acerta quase sempre, mas pode errar: confira no encarte original."),
        ("Por que o Máximo só tem ofertas de encarte?",
         "Porque ele não tem loja online com todos os preços. Do Máximo entram só os produtos do encarte de ofertas."),
        ("O app é de algum supermercado?",
         "Não. O OndeCompro? é independente e não é afiliado a nenhum mercado."),
        ("Preciso criar conta?",
         "Não. Os favoritos e o carrinho ficam guardados só no seu celular. Ninguém mais tem acesso a eles."),
        ("O app é gratuito?",
         "Sim. Ele pode exibir anúncios para cobrir os custos, sempre separados dos preços."),
        ("Como coloco o app na tela do celular?",
         "Abra o site no navegador do celular e toque em \"Adicionar à tela inicial\" (no Chrome, fica no menu de "
         "três pontinhos; no iPhone, no botão de compartilhar)."),
        ("Achei um erro. Como aviso?",
         f"Escreva para {contato_html()} contando o produto, o mercado e o que está errado."),
    ]
    blocos = "".join(f"    <details>\n      <summary>{esc(q)}</summary>\n      <p>{r}</p>\n    </details>\n" for q, r in perguntas)
    corpo = f"""    <h1>Perguntas frequentes</h1>
{blocos}"""
    return moldura("perguntas.html", "Perguntas frequentes", "Respostas sobre o OndeCompro?: de onde vêm os preços, atualização, erros e privacidade.", corpo)


def pagina_anuncie():
    """Página para comércios de Ubatuba anunciarem (preços de entrada decididos pelo João em 07/12/2026)."""
    assunto = "Quero anunciar no OndeCompro?"
    msg = "Olá! Quero anunciar meu comércio no OndeCompro?. Meu comércio é: "
    botoes = []
    whats = ler_whatsapp()
    if whats:
        botoes.append(f'<a class="botao" href="https://wa.me/{whats}?text={urllib.parse.quote(msg)}" target="_blank" rel="noopener">Falar no WhatsApp</a>')
    if EMAIL:
        botoes.append(f'<a class="botao botao-2" href="mailto:{esc(EMAIL)}?subject={urllib.parse.quote(assunto)}">Mandar e-mail</a>')
    contato = (f'<p class="botoes-anuncie">{" ".join(botoes)}</p>\n'
               '    <p>Conte o nome do seu comércio, o que você vende e qual formato quer. A gente monta o anúncio com você.</p>'
               if botoes else "<p>O contato para anunciar fica disponível em breve.</p>")
    corpo = f"""    <h1>Anuncie no OndeCompro?</h1>
    <p>O OndeCompro? é o app gratuito que compara os preços dos supermercados de Ubatuba. Quem abre o app está
    planejando as compras da casa: moradores da cidade e, na temporada, muita gente que alugou casa e vai fazer a
    compra da semana. É o público certo para quem vende ou entrega alguma coisa em Ubatuba.</p>

    <h2>Onde o seu anúncio aparece</h2>
    <ul>
      <li><b>No app e no site:</b> faixa de <b>Apoio</b> na tela inicial, com o nome do seu comércio, uma frase curta,
      o WhatsApp e o link do seu site ou Instagram. Aparece para todo mundo que abre o app.</li>
      <li><b>Nas redes do OndeCompro?:</b> o Instagram e o Facebook recebem 6 posts por dia com as ofertas dos
      mercados da cidade, e o canal do WhatsApp recebe as ofertas todo dia. O post patrocinado é um post só do
      seu comércio, nessas mesmas redes, marcado como publicidade.</li>
    </ul>

    <h2>Preços</h2>
    <div class="tabela"><table class="precos">
      <thead><tr><th>Formato</th><th class="num">Preço</th></tr></thead>
      <tbody>
        <tr><td><b>Faixa no app e no site</b><small>o mês inteiro na tela inicial</small></td><td class="num">R$ 49/mês</td></tr>
        <tr><td><b>Post patrocinado</b><small>no feed e nos Stories do Instagram e do Facebook</small></td><td class="num">R$ 29/post</td></tr>
        <tr><td><b>Pacote</b><small>faixa no app + 4 posts patrocinados no mês</small></td><td class="num melhor">R$ 99/mês</td></tr>
      </tbody>
    </table></div>
    <p><b>Primeiro mês pela metade do preço</b> para os primeiros anunciantes. Sem fidelidade: você pode parar quando quiser.</p>

    <h2>Quem pode anunciar</h2>
    <p>Comércios e serviços de Ubatuba e região: padaria, açougue, hortifrúti, farmácia, pet shop, gás e água,
    delivery, restaurante, quiosque, pousada, imobiliária de temporada, prestadores de serviço…</p>
    <p class="nota">Para o app continuar neutro, <b>supermercados não anunciam</b>, e nenhum anúncio muda a ordem
    ou os preços mostrados no app.</p>

    <h2>Como combinar</h2>
    {contato}
"""
    return moldura("anuncie.html", "Anuncie no app", "Anuncie seu comércio no OndeCompro?, o app que compara os preços dos supermercados de Ubatuba.", corpo)


def pagina_privacidade():
    resp = f"<b>{esc(NOME)}</b>" if NOME else "o criador do app"
    corpo = f"""    <h1>Política de privacidade</h1>
    <p class="nota">Última atualização: {POLITICA_DATA}</p>
    <p>Esta política explica quais dados o OndeCompro? (site e app <a href="{DOMINIO}">ondecomproubatuba.com.br</a>)
    trata, para quê e quais são os seus direitos, de acordo com a Lei Geral de Proteção de Dados (Lei 13.709/2018).</p>

    <h2>Quem é o responsável</h2>
    <p>O responsável pelo OndeCompro? é {resp}. Para qualquer assunto sobre privacidade ou sobre os seus dados,
    escreva para {contato_html()}.</p>

    <h2>O que o app guarda no seu aparelho</h2>
    <p>O OndeCompro? não tem cadastro nem login. Os <b>favoritos</b>, o <b>carrinho</b> e as suas escolhas de
    filtro ficam guardados apenas no armazenamento do seu navegador ou celular, para o app funcionar do jeito que
    você deixou. Essas informações não são enviadas para nós nem para ninguém. Para apagar, basta limpar os dados
    do site no navegador ou desinstalar o app.</p>

    <h2>Hospedagem</h2>
    <p>O site é hospedado no GitHub Pages, serviço do GitHub. Como qualquer servidor de internet, ele registra
    dados técnicos das visitas (como o endereço IP e o tipo de navegador) por segurança e funcionamento. Esses
    registros são tratados pelo GitHub conforme a <a href="https://docs.github.com/pt/site-policy/privacy-policies/github-general-privacy-statement">declaração de privacidade do GitHub</a>.
    Nós não temos acesso a eles.</p>

    <h2>Contagem de visitas</h2>
    <p>Para saber quantas pessoas usam o app e quais páginas são mais vistas, o OndeCompro? usa o
    <b>Google Analytics</b>. Antes de você aceitar os cookies, ele funciona sem cookies e só recebe contagens
    anônimas, sem identificar você. Se você aceitar, ele passa a usar cookies de estatística. Se recusar, continua
    sem cookies. A escolha é a mesma do aviso de cookies e pode ser mudada a qualquer momento.</p>

    <h2>Anúncios e cookies</h2>
    <p>O OndeCompro? pode exibir anúncios do <b>Google AdSense</b> para cobrir os custos do app. Quando os
    anúncios estão ativos, o Google e seus parceiros podem usar cookies e identificadores para exibir anúncios,
    limitar quantas vezes você vê o mesmo anúncio e medir os resultados. Anúncios personalizados podem usar
    informações das suas visitas a este e a outros sites.</p>
    <ul>
      <li>Na primeira visita com anúncios ativos, o app pergunta se você aceita esses cookies. Os botões
      <b>Aceitar</b> e <b>Recusar</b> têm o mesmo destaque.</li>
      <li>Se você recusar, os anúncios do Google não são carregados e você continua usando o app normalmente.</li>
      <li>Você pode mudar sua escolha a qualquer momento pelo link <b>Preferências de cookies</b>, no rodapé
      das páginas.</li>
      <li>Saiba como o Google usa dados: <a href="https://policies.google.com/technologies/partner-sites?hl=pt-BR">Como o Google usa informações de sites ou apps que utilizam nossos serviços</a>.</li>
      <li>Você pode desativar a personalização dos anúncios do Google na <a href="https://myadcenter.google.com/">Minha Central de Anúncios</a>
      ou dos anúncios de outras empresas em <a href="https://www.aboutads.info/choices/">www.aboutads.info</a>.</li>
    </ul>
    <p>O uso desses cookies pelo Google tem como base o seu consentimento (art. 7º, I, da LGPD), que pode ser
    retirado a qualquer momento.</p>

    <h2>Preços e dados dos mercados</h2>
    <p>Os preços mostrados no app são informações públicas que os próprios supermercados publicam na internet.
    Eles não são dados pessoais.</p>

    <h2>Seus direitos</h2>
    <p>Pela LGPD (art. 18), você pode pedir a confirmação de que tratamos dados seus, acesso, correção,
    eliminação, informação sobre compartilhamento e revogação do consentimento, entre outros direitos. Basta
    escrever para {contato_html()}. Você também pode procurar a Autoridade Nacional de Proteção de Dados (ANPD).</p>

    <h2>Crianças</h2>
    <p>O OndeCompro? não é direcionado a crianças e não coleta, de propósito, dados de menores de idade.</p>

    <h2>Mudanças nesta política</h2>
    <p>Esta política pode ser atualizada, por exemplo, quando os anúncios forem ativados ou quando o app ganhar
    novos recursos. A data da última atualização fica no topo desta página.</p>
"""
    return moldura("privacidade.html", "Política de privacidade", "Política de privacidade e de cookies do OndeCompro?, app de preços dos mercados de Ubatuba.", corpo)


# ---------------------------------------------------------------- resumo da semana

def _preco_em(serie, data):
    """Preço vigente numa data a partir da série [[data, preço], ...]."""
    antes = [p for d, p in (serie or []) if d <= data]
    return antes[-1] if antes else None


def montar_cesta(itens, hist, data):
    """Escolhe, para cada item da cesta, um produto vendido nos 4 mercados com loja online.
    Entre os candidatos, fica o de menor preço médio (a versão mais em conta encontrada em todos)."""
    linhas = []
    data_ant = (datetime.strptime(data, "%Y-%m-%d") - timedelta(days=7)).strftime("%Y-%m-%d")
    for nome, padrao, q, base, proibidas in CESTA:
        cands = []
        for it in itens:
            if not all(m in it["o"] for m in MERCADOS_CESTA):
                continue
            n = _norm(it["n"])
            if not re.search(padrao, n) or any(re.search(rf"\b{p}", n) for p in proibidas):
                continue
            if q is not None and not (it.get("q") and abs(it["q"] - q) < 1e-6 and it.get("b") == base):
                continue
            precos = [it["o"][m]["p"] for m in MERCADOS_CESTA]
            if max(precos) / max(0.01, min(precos)) > 2.0:
                continue  # diferença grande demais costuma ser produto juntado errado
            cands.append((sum(precos) / len(precos), it))
        if not cands:
            continue
        _, it = min(cands, key=lambda x: x[0])
        ids = it.get("_ids") or {}
        linhas.append({
            "item": nome, "produto": it["n"],
            "precos": {m: it["o"][m]["p"] for m in MERCADOS_CESTA},
            "semana_passada": {m: _preco_em(hist.get(ids.get(m), []), data_ant) for m in MERCADOS_CESTA},
        })
    totais = {m: round(sum(l["precos"][m] for l in linhas), 2) for m in MERCADOS_CESTA}
    antes = None
    if linhas and all(l["semana_passada"][m] is not None for l in linhas for m in MERCADOS_CESTA):
        antes = {m: round(sum(l["semana_passada"][m] for l in linhas), 2) for m in MERCADOS_CESTA}
    return {"linhas": linhas, "totais": totais, "antes": antes}


def _semana(data):
    ano, sem, _ = datetime.strptime(data, "%Y-%m-%d").isocalendar()
    return f"{ano}-s{sem:02d}"


def _ddmm(data):
    return datetime.strptime(data, "%Y-%m-%d").strftime("%d/%m/%Y")


def _intervalo(chave):
    ano, sem = chave.split("-s")
    seg = datetime.fromisocalendar(int(ano), int(sem), 1)
    return seg.strftime("%d/%m"), (seg + timedelta(days=6)).strftime("%d/%m/%Y")


def _html_resumo(snap, nomes, arquivo, atual, anteriores):
    linhas, totais, antes = snap["linhas"], snap["totais"], snap.get("antes")
    ordem = sorted(MERCADOS_CESTA, key=lambda m: totais[m])

    def nome(m):
        return nomes.get(m, {}).get("nome", m)

    ini, fim = _intervalo(snap["semana"])
    partes = []
    if not linhas:
        partes.append("<p>Ainda não há produtos suficientes à venda nos quatro mercados para montar a compra do mês.</p>")
    else:
        barato, caro = ordem[0], ordem[-1]
        dif = totais[caro] - totais[barato]
        partes.append(
            f"<p>Somamos <b>{len(linhas)} produtos básicos</b> da compra do mês, exatamente os mesmos produtos "
            f"(mesma marca e tamanho) à venda nos quatro mercados de Ubatuba com loja online. Com os preços de "
            f"{_ddmm(snap['data'])}, a compra saiu mais barata no <b>{esc(nome(barato))}</b>: "
            f"<b>{reais(totais[barato])}</b>, {reais(dif)} a menos que no {esc(nome(caro))} "
            f"({reais(totais[caro])}).</p>")
        if antes:
            mudancas = []
            for m in ordem:
                d = totais[m] - antes[m]
                if abs(d) >= 0.01:
                    mudancas.append(f"no {esc(nome(m))}, a mesma lista {'subiu' if d > 0 else 'caiu'} {reais(abs(d))}")
            partes.append("<p>Em relação a sete dias antes, " + ("; ".join(mudancas) if mudancas else "os totais não mudaram") + ".</p>")
        linhas_rk = []
        for i, m in enumerate(ordem):
            dif_m = totais[m] - totais[ordem[0]]
            classe = ' class="melhor"' if i == 0 else ""
            obs = "mais barato" if i == 0 else f"+{reais(dif_m)}"
            linhas_rk.append(f'<tr{classe}><td>{i + 1}º</td><td>{esc(nome(m))}</td><td class="num">{reais(totais[m])}</td><td class="num">{obs}</td></tr>')
        partes.append('<h2>Ranking</h2><div class="tabela"><table class="ranking"><tbody>' + "".join(linhas_rk) + "</tbody></table></div>")
        cab = "".join(f'<th class="num">{esc(nome(m))}</th>' for m in MERCADOS_CESTA)
        corpo_tab = ""
        for l in linhas:
            menor = min(l["precos"].values())
            cels = "".join(f'<td class="num{" melhor" if l["precos"][m] == menor else ""}">{reais(l["precos"][m])}</td>' for m in MERCADOS_CESTA)
            corpo_tab += f'<tr><td><b>{esc(l["item"])}</b><small>{esc(l["produto"])}</small></td>{cels}</tr>'
        total_cels = "".join(f'<td class="num">{reais(totais[m])}</td>' for m in MERCADOS_CESTA)
        partes.append(f'<h2>Produto por produto</h2><div class="tabela"><table><thead><tr><th>Produto</th>{cab}</tr></thead>'
                      f'<tbody>{corpo_tab}</tbody><tfoot><tr><td>Total</td>{total_cels}</tr></tfoot></table></div>'
                      '<p class="nota">Em verde, o menor preço de cada produto.</p>')
    quedas = snap.get("quedas") or []
    if quedas:
        partes.append("<h2>Maiores quedas de preço</h2><p>Produtos que ficaram mais baratos desde a coleta anterior.</p><ul class=\"quedas\">"
                      + "".join(f"<li><b>{esc(q['n'])}</b> no {esc(nome(q['m']))}: de {reais(q['de'])} por {reais(q['por'])} (−{q['pct']}%)</li>" for q in quedas)
                      + "</ul>")
    partes.append('<p class="nota">Preços das lojas online de cada mercado em Ubatuba, consultados três vezes por dia. O preço do '
                  "Pão de Açúcar é o de retirar na loja. Os valores podem mudar e podem ser diferentes na loja física. "
                  "O Máximo não entra na soma porque publica só o encarte de ofertas.</p>")
    partes.append('<p><a class="botao" href="./">Ver todos os preços no app</a></p>')
    if atual and linhas:
        partes.append('<h2>Compartilhe</h2><p>Imagens prontas com o ranking da semana para mandar no WhatsApp ou postar:</p>'
                      '<p class="compartilhar"><a href="compartilhar/compra-do-mes.png" download>'
                      '<img src="compartilhar/compra-do-mes.png" alt="Ranking da compra do mês para compartilhar" width="216" height="270" loading="lazy"></a>'
                      '<a href="compartilhar/compra-do-mes-story.png" download>'
                      '<img src="compartilhar/compra-do-mes-story.png" alt="Ranking da compra do mês para o Status" width="152" height="270" loading="lazy"></a></p>'
                      '<p class="nota">Toque na imagem para baixar (no celular, segure o dedo na imagem e escolha salvar).</p>')
    if anteriores:
        partes.append("<h2>Semanas anteriores</h2><ul>" + "".join(
            f'<li><a href="{a}">Semana de {_intervalo(k)[0]} a {_intervalo(k)[1]}</a></li>' for k, a in anteriores) + "</ul>")
    titulo = "Compra do mês em Ubatuba: onde está mais barato" if atual else f"Compra do mês em Ubatuba · semana de {ini} a {fim}"
    rotulo = "Atualizado em" if atual else "Preços de"
    corpo = (f"    <h1>{esc(titulo)}</h1>\n    <p class=\"nota\">{rotulo} {esc(_ddmm(snap['data']))} · semana de {ini} a {fim}</p>\n    "
             + "\n    ".join(partes) + "\n")
    desc = ("Compra do mês em Ubatuba somada no Tenda, Shibata, Semar e Pão de Açúcar: veja onde ficou mais barato"
            + ("" if atual else f" na semana de {ini} a {fim}") + ".")
    return moldura(arquivo, "Resumo da semana" if atual else titulo, desc, corpo)


def gerar_resumo(itens, feed, hist):
    data = feed["data"]
    cesta = montar_cesta(itens, hist, data)
    mapa = {i["k"]: i for i in itens}
    quedas = []
    for b in feed.get("baixaram", []):
        it = mapa.get(b["k"])
        if it and len(quedas) < 10 and b["m"] in MERCADOS_CESTA:
            quedas.append({"n": it["n"], "m": b["m"], "de": b["de"], "por": b["por"], "pct": b["pct"]})
    snap = {"semana": _semana(data), "data": data, **cesta, "quedas": quedas}
    caminho = DADOS / "resumos.json"
    resumos = ler_json(caminho, {})
    resumos[snap["semana"]] = snap  # durante a semana, vale a última coleta
    resumos = dict(sorted(resumos.items())[-104:])  # guarda até 2 anos
    salvar_json(caminho, resumos)
    nomes = feed.get("mercados", {})
    try:  # imagens para compartilhar (post e Status) com o ranking da semana
        from . import imagem_semana
        imagem_semana.gerar(snap, nomes, "Ubatuba", DOMINIO, MERCADOS_CESTA, SITE)
    except Exception as e:
        log(f"Imagem da semana: não consegui gerar ({e})")
    anteriores = [(k, f"resumo-{k}.html") for k in sorted(resumos, reverse=True)
                  if k != snap["semana"] and resumos[k].get("linhas")]
    paginas = {"resumo.html": _html_resumo(snap, nomes, "resumo.html", True, anteriores)}
    for k, arq in anteriores:
        paginas[arq] = _html_resumo(resumos[k], nomes, arq, False, [])
    return paginas


# ---------------------------------------------------------------- tudo junto

def gerar(itens, feed, hist):
    global NOME, EMAIL
    NOME, EMAIL = ler_contato()
    paginas = {
        "sobre.html": pagina_sobre(feed),
        "dicas.html": pagina_dicas(),
        "perguntas.html": pagina_perguntas(),
        "privacidade.html": pagina_privacidade(),
        "anuncie.html": pagina_anuncie(),
    }
    paginas.update(gerar_resumo(itens, feed, hist))
    try:  # posts prontos para as redes sociais (e a página postar.html, fora do mapa do site)
        from . import posts
        snap = ler_json(DADOS / "resumos.json", {}).get(_semana(feed["data"]))
        posts.gerar(itens, feed, snap, sys.modules[__name__])
    except Exception as e:
        log(f"Posts do dia: não consegui gerar ({e})")
    try:  # coleta da noite: já deixa prontos os posts de amanhã cedo (9h e 11h saem na hora)
        from datetime import datetime, timedelta
        from .comum import agora_br
        if agora_br().hour >= 18 and feed["data"] == agora_br().strftime("%Y-%m-%d"):
            amanha = (datetime.strptime(feed["data"], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
            posts.gerar(itens, feed, snap, sys.modules[__name__], dia=amanha)
    except Exception as e:
        log(f"Posts de amanhã: não consegui gerar ({e})")
    try:  # páginas de preço por produto (para o Google)
        from . import precos_seo
        paginas.update(precos_seo.gerar(itens, feed, sys.modules[__name__]))
    except Exception as e:
        log(f"Páginas de preço: não consegui gerar ({e})")
    try:  # mercado mais barato, ofertas de cada mercado, encartes e guia para turistas (para o Google)
        from . import paginas_guia
        snap = ler_json(DADOS / "resumos.json", {}).get(_semana(feed["data"]))
        guias = paginas_guia.gerar(itens, feed, snap, sys.modules[__name__])
        try:  # textos com análise (cesta básica, atacado, descontos com cadastro)
            from . import artigos
            guias.update(artigos.gerar(itens, feed, ler_json(DADOS / "resumos.json", {}), sys.modules[__name__]))
        except Exception as e:
            log(f"Artigos: não consegui gerar ({e})")
        paginas.update(guias)
        if "precos.html" in paginas:
            lis = "".join(f'<li><a href="{a}">{esc(re.sub(r"<[^>]+>", "", h.split("<h1>", 1)[1].split("</h1>", 1)[0]))}</a></li>'
                          for a, h in guias.items() if "<h1>" in h)
            paginas["precos.html"] = paginas["precos.html"].replace(
                '<p><a class="botao" href="./">Buscar qualquer produto no app</a></p>',
                f'<h2>Ofertas e guias</h2><ul class="lista-precos">{lis}</ul>\n'
                '    <p><a class="botao" href="./">Buscar qualquer produto no app</a></p>', 1)
    except Exception as e:
        log(f"Páginas de guia: não consegui gerar ({e})")
    for nome, conteudo in paginas.items():
        (SITE / nome).write_text(conteudo, encoding="utf-8", newline="\n")
    # mapa do site e robots para o Google achar as páginas
    data = feed["data"]
    urls = [""] + list(paginas)
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"  <url><loc>{DOMINIO}/{u}</loc><lastmod>{data}</lastmod></url>\n" for u in urls)
               + "</urlset>\n")
    (SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8", newline="\n")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {DOMINIO}/sitemap.xml\n", encoding="utf-8", newline="\n")
    ads = SITE / "ads.txt"
    if ADSENSE_ID:
        pub = ADSENSE_ID.replace("ca-", "")
        ads.write_text(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8", newline="\n")
    elif ads.exists():
        ads.unlink()
    # o app (index.html) também recebe a marca de verificação do AdSense
    index = SITE / "index.html"
    if index.exists():
        h = index.read_text(encoding="utf-8")
        novo = re.sub(r'\n\s*<meta name="(google-adsense-account|oc-email|oc-pix|oc-ads-inicio|oc-ads-busca|oc-amazon)"[^>]*>', "", h)
        if ADSENSE_ID:
            novo = novo.replace('<link rel="manifest"', f'<meta name="google-adsense-account" content="{esc(ADSENSE_ID)}">\n  <link rel="manifest"', 1)
        novo = re.sub(r'\n\s*<meta name="oc-redes"[^>]*>', "", novo)
        if REDES:  # faixa "Siga o OndeCompro?" do app
            redes_json = json.dumps([[n, u] for n, u, _ in REDES], ensure_ascii=False)
            novo = novo.replace('<link rel="manifest"', f'<meta name="oc-redes" content="{esc(redes_json)}">\n  <link rel="manifest"', 1)
        if AMAZON_TAG:  # botão "Comprar na Amazon" na ficha de cada produto
            novo = novo.replace('<link rel="manifest"', f'<meta name="oc-amazon" content="{esc(AMAZON_TAG)}">\n  <link rel="manifest"', 1)
        for nome_meta, slot in (("oc-ads-inicio", SLOT_INICIO), ("oc-ads-busca", SLOT_BUSCA)):
            if ADSENSE_ID and slot:  # blocos de anúncio fixos do app
                novo = novo.replace('<link rel="manifest"', f'<meta name="{nome_meta}" content="{esc(slot)}">\n  <link rel="manifest"', 1)
        if EMAIL:  # botão "Mandar sugestão" do app usa este e-mail
            novo = novo.replace('<link rel="manifest"', f'<meta name="oc-email" content="{esc(EMAIL)}">\n  <link rel="manifest"', 1)
        pix = gerar_pix()
        if pix:  # cartão "Apoie o OndeCompro?" da tela Início
            novo = novo.replace('<link rel="manifest"', f'<meta name="oc-pix" content="{esc(pix)}">\n  <link rel="manifest"', 1)
        try:  # texto da página inicial (o Google lê; o app mostra no fim da aba Início)
            from . import artigos
            snap_i = ler_json(DADOS / "resumos.json", {}).get(_semana(feed["data"]))
            bloco = artigos.bloco_inicio(itens, feed, snap_i, sys.modules[__name__])
            novo = re.sub(r"\n?\s*<!-- resumo-hoje -->.*?<!-- /resumo-hoje -->", "", novo, flags=re.S)
            novo = novo.replace("</main>", f"    <!-- resumo-hoje -->\n{bloco}\n    <!-- /resumo-hoje -->\n  </main>", 1)
        except Exception as e:
            log(f"Página inicial: não consegui montar o texto ({e})")
        if novo != h:
            index.write_text(novo, encoding="utf-8", newline="\n")
    log(f"Páginas: {len(paginas)} geradas")
    return list(paginas)


if __name__ == "__main__":
    # gera as páginas na hora, com os preços da última coleta (sem esperar o robô)
    feed = ler_json(SITE / "dados" / "feed.json")
    itens = (ler_json(SITE / "dados" / "itens.json") or {}).get("itens", [])
    if not feed:
        log("Páginas: ainda não há coleta (site/dados/feed.json)")
    else:
        gerar(itens, feed, ler_json(DADOS / "historico_precos.json", {}))
