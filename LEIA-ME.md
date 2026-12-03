# OndeCompro? (Ubatuba)

App que mostra os preços dos mercados de Ubatuba e onde cada produto está mais barato.
Site: https://ondecomproubatuba.com.br

## Como funciona (tudo na nuvem, sem usar o PC)

- **Coleta:** o robô roda sozinho no GitHub, por volta das 7h, 12h e 18h (o GitHub às vezes atrasa de 30 a 60 min).
  Mercados: Tenda, Shibata, Semar, Pão de Açúcar e Máximo (encarte, lido por IA).
- **Redes sociais:** depois da coleta, o robô posta sozinho no Facebook e no Instagram (feed e Stories):
  ranking na segunda, ofertas do dia (a partir das 11h) e produto em destaque (a partir das 17h).
- **TikTok:** o vídeo do dia e as imagens ficam prontos em https://ondecomproubatuba.com.br/postar.html
  (botão "Postar no TikTok pelo PC").
- **Para ver se deu certo:** https://github.com/jpjao26-debug/ondecompro/actions

## O que tem nesta pasta

| Arquivo / pasta | Para que serve |
|---|---|
| `enviar_mudancas.bat` | Manda para o GitHub as mudanças que o Claude deixou na pasta. |
| `configurar_pix.bat` / `pix.txt` | Trocar a chave Pix do cartão "Apoie o OndeCompro?". |
| `configurar_contato.bat` / `contato.txt` | Trocar o nome e o e-mail que aparecem no site. |
| `chaves.env` | Chave do Gemini (só no PC; **nunca** vai para o GitHub). Na nuvem a chave fica nos segredos do GitHub. |
| `coletor/` | O robô (Python). |
| `site/` | O app e as páginas do site. |
| `dados/` | Histórico de preços e controle das postagens. |
| `nuvem/` | Os horários e passos do robô no GitHub (`robo.yml`) e o teste das redes (`testar_redes.yml`). |
| `divulgacao/` | Cartaz A4 com QR code. |

## Se algo der errado

- Em **Actions**, abra a última execução do "Robô de preços" e veja o passo que ficou vermelho.
- Se um mercado falhar, o app continua com os preços da coleta anterior dele.
- Para rodar na hora: **Actions → Robô de preços → Run workflow**.
