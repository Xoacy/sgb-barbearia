@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONPATH=src
where python >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale em https://www.python.org/downloads/ marcando "Add Python to PATH".
  pause
  exit /b
)
echo Abrindo o SGB no navegador... Para encerrar, feche esta janela.
start "" http://127.0.0.1:8000
python -m sgb web
pause
