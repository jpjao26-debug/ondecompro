@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Gerando as paginas e o ads.txt...
py -3 -m coletor.paginas
if errorlevel 1 goto erro
echo.
echo Enviando o app ao GitHub...
py -3 -m coletor.publicar
if errorlevel 1 goto erro
echo.
echo Pronto! Espere 2 minutos e volte no AdSense para verificar o site.
pause
exit /b 0
:erro
echo.
echo Deu erro. Mande um print desta janela.
pause
