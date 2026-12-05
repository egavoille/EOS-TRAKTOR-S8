@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Lance d'abord Lancer_Windows.bat une fois.
  pause
  exit /b 1
)
echo Diagnostic en cours (fermer le pont avant) ...
".venv\Scripts\python.exe" diag_ecrans.py > diag_ecrans.txt 2>&1
start notepad diag_ecrans.txt
