@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "pix.txt" (
  > "pix.txt" echo # Cole sua chave Pix ALEATORIA depois do sinal de igual, salve com Ctrl+S e feche o Bloco de Notas.
  >> "pix.txt" echo # A chave aleatoria se cria no app do seu banco: Pix - Minhas chaves - Cadastrar chave - Chave aleatoria.
  >> "pix.txt" echo # Ela aparece para quem quiser apoiar o app (no QR code e no Pix copia e cola).
  >> "pix.txt" echo chave = 
)
echo Vai abrir o Bloco de Notas. Cole a chave Pix aleatoria depois de "chave =", salve (Ctrl+S) e feche.
start /wait notepad "pix.txt"
findstr /r /c:"^chave *= *[0-9a-fA-F]" "pix.txt" >nul
if errorlevel 1 (
  echo.
  echo Nao achei a chave no pix.txt. Abra de novo este arquivo e cole a chave depois de "chave =".
  pause
  exit /b 1
)
echo Chave salva. Agora vou enviar tudo para o GitHub...
call "%~dp0enviar_mudancas.bat"
