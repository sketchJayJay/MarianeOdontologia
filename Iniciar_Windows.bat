@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv
  if errorlevel 1 goto erro
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto erro
start "" http://127.0.0.1:5000
.venv\Scripts\python.exe run.py
pause
exit /b
:erro
echo Instale o Python 3.12 ou superior e confira sua conexao.
pause
