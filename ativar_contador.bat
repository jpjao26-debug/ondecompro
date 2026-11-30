@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist contador.txt (
  echo Cole aqui embaixo o trecho que o Cloudflare mostrou, salve com Ctrl+S e feche o Bloco de Notas.> contador.txt
  echo.>> contador.txt
)
echo Abrindo o contador.txt. Cole o codigo do Cloudflare, salve e feche.
start /wait notepad contador.txt
py -3 -m coletor.contador
if errorlevel 1 goto erro
echo.
echo Enviando o app com o contador ao GitHub...
py -3 -m coletor.publicar
if errorlevel 1 goto erro
echo.
echo Pronto! As visitas comecam a aparecer no Cloudflare em alguns minutos.
pause
exit /b 0
:erro
echo.
echo Deu erro. Mande um print desta janela.
pause
