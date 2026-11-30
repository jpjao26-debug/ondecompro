@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Refazendo o app com a ultima coleta (sem coletar de novo)...
py -3 -m coletor.refazer
if errorlevel 1 goto erro
echo.
echo Enviando o app ao GitHub...
py -3 -m coletor.publicar
if errorlevel 1 goto erro
echo.
echo Pronto! Em 1 a 2 minutos o app novo aparece no celular.
pause
exit /b 0
:erro
echo.
echo Deu erro. Mande um print desta janela.
pause
