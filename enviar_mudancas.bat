@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem o Git nao pergunta mais "Should I try again? (y/n)" (responde "n" sozinho) e nao faz faxina automatica
set GIT_ASK_YESNO=false
git config gc.auto 0
git config maintenance.auto false
echo Enviando as mudancas do OndeCompro? de Ubatuba para o GitHub...
if exist ".git\rebase-merge" git rebase --abort
if exist ".git\rebase-apply" git rebase --abort
if not exist ".github\workflows" mkdir ".github\workflows"
for %%f in (nuvem\*.yml) do copy /y "%%f" ".github\workflows\%%~nxf" >nul
git add -A
git diff --cached --name-only | findstr /i /l "chaves.env navegador_robo .env" >nul
if not errorlevel 1 (
  echo ATENCAO: um arquivo secreto ia ser enviado. Parei sem enviar nada.
  git reset -q
  pause
  exit /b 1
)
git commit -q -m "Atualiza o robo" >nul 2>&1
git pull -q --rebase --autostash
git push -q
if errorlevel 1 (
  echo Nao consegui enviar. Mande um print desta janela.
  pause
  exit /b 1
)
echo.
echo Pronto! A proxima coleta ja usa a versao nova.
echo Para rodar agora: na pagina que vai abrir, clique em "Robo de precos" e depois em "Run workflow".
start "" "https://github.com/jpjao26-debug/ondecompro/actions"
pause
