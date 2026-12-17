@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Atualizado em 17/12/2026: mostra o que vai ser enviado, tenta de novo sozinho se o GitHub
rem tiver mudancas novas do robo, confere se chegou mesmo e diz o que acontece depois.
rem o Git nao pergunta mais "Should I try again? (y/n)" (responde "n" sozinho) e nao faz faxina automatica
set GIT_ASK_YESNO=false
git config gc.auto 0
git config maintenance.auto false
echo Enviando as mudancas do OndeCompro? de Ubatuba para o GitHub...
echo.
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
set COLETA=0
git diff --cached --name-only | findstr /i /l "robo.yml" >nul
if not errorlevel 1 set COLETA=1
git diff --cached --quiet
if errorlevel 1 (
  echo Arquivos que vao ser enviados:
  git diff --cached --name-only
  echo.
  git commit -q -m "Atualiza o robo" >nul 2>&1
) else (
  echo Nenhum arquivo novo. Vou so conferir se falta enviar alguma coisa.
  echo.
)
rem pega o que o robo salvou no GitHub; se der conflito, tenta de novo dando preferencia ao GitHub
git pull -q --rebase --autostash
if errorlevel 1 (
  if exist ".git\rebase-merge" git rebase --abort
  if exist ".git\rebase-apply" git rebase --abort
  git pull -q --rebase --autostash -X ours
)
if errorlevel 1 goto erro
git push -q
if errorlevel 1 (
  rem o robo pode ter salvo algo bem nessa hora: tenta mais uma vez
  timeout /t 5 /nobreak >nul
  git pull -q --rebase --autostash -X ours
  git push -q
)
if errorlevel 1 goto erro
git fetch -q origin
for /f %%n in ('git rev-list --count origin/main..HEAD') do set FALTA=%%n
if not "%FALTA%"=="0" goto erro
echo.
echo Pronto! Tudo foi enviado e o GitHub ja tem a versao nova.
if "%COLETA%"=="1" (
  echo Como o arquivo do robo mudou, uma coleta de precos ja comecou sozinha agora.
  echo Ela leva de 40 a 80 minutos. Os posts saem nos proximos horarios depois dela.
) else (
  echo A proxima coleta e os proximos posts ja usam a versao nova.
  echo Para rodar agora: na pagina que vai abrir, clique em "Robo de precos" e depois em "Run workflow".
)
start "" "https://github.com/jpjao26-debug/ondecompro/actions"
pause
exit /b 0

:erro
if exist ".git\rebase-merge" git rebase --abort
if exist ".git\rebase-apply" git rebase --abort
echo.
echo Nao consegui enviar. Mande um print desta janela.
git status -sb
pause
exit /b 1
