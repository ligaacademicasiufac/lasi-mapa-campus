@echo off
rem Mapa do Campus (LASI/UFAC) em modo demonstracao: usuarios e dados de teste, troca de usuario com um clique.
rem Usa data\demonstracao.db, uma copia do banco do pacote (que nunca muda), e a pasta data\demonstracao.
rem Para recomecar do zero: demonstrar.bat --novo
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "SLUG=lasi-mapa-campus"
set "VENV=%LOCALAPPDATA%\LASI\%SLUG%\venv"
rem A porta vem do ambiente, do arquivo .env (se existir) ou fica 5037.
if not defined PORT if exist ".env" for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do if /i "%%a"=="PORT" set "PORT=%%b"
if not defined PORT set "PORT=5037"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto :sem_python

if not exist "%VENV%\Scripts\python.exe" (
  echo Criando o ambiente Python em %VENV% ...
  %PY% -m venv "%VENV%" || goto :erro
)

echo Conferindo as bibliotecas ...
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :erro

rem so para este processo: modo demonstracao com banco e pasta proprios, fora do Git
set "AMBIENTE=demonstracao"
set "DB_PATH=data\demonstracao.db"
set "DATA_DIR=data\demonstracao"
set "NOVO="
if /i "%~1"=="--novo" set "NOVO=--novo"

echo Preparando a demonstracao (usuarios e dados de teste) ...
"%VENV%\Scripts\python.exe" gerenciar.py demo-preparar %NOVO%
if errorlevel 1 goto :erro_demo

echo Abrindo http://127.0.0.1:%PORT%/demonstracao (feche esta janela para parar o app)
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:%PORT%/demonstracao'"
"%VENV%\Scripts\python.exe" app.py
goto :fim

:sem_python
echo Python nao encontrado. Instale o Python 3.11 ou mais novo em https://www.python.org/downloads/
echo e marque a opcao "Add python.exe to PATH" durante a instalacao.
pause
goto :fim

:erro_demo
echo.
echo Nao deu para preparar a demonstracao. Veja a mensagem acima.
pause
goto :fim

:erro
echo.
echo Nao deu para preparar o ambiente. Na primeira vez precisa de internet para baixar as bibliotecas.
echo Confira tambem se o Python 3.11 ou mais novo esta instalado.
pause

:fim
endlocal
