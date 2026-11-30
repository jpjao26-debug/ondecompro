@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist contato.txt (
  echo # Escreva seu nome e seu e-mail depois do sinal de igual, salve com Ctrl+S e feche.> contato.txt
  echo # Eles aparecem na politica de privacidade e no contato do app.>> contato.txt
  echo nome = >> contato.txt
  echo email = >> contato.txt
)
echo Abrindo o contato.txt. Preencha nome e e-mail, salve e feche o Bloco de Notas.
start /wait notepad contato.txt
echo.
echo Atualizando o app e gerando as paginas com seus dados...
py -3 -m coletor.refazer
if errorlevel 1 goto erro
echo.
echo Enviando o app ao GitHub...
py -3 -m coletor.publicar
if errorlevel 1 goto erro
echo.
echo Pronto! Confira em https://ondecomproubatuba.com.br/privacidade.html
pause
exit /b 0
:erro
echo.
echo Deu erro. Mande um print desta janela.
pause
