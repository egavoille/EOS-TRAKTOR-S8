@echo off
setlocal
cd /d "%~dp0"
title S8 -^> EOS

rem --- Choix d'une version de Python compatible (3.13, 3.12 ou 3.11) ---
set "PYV="
for %%V in (3.13 3.12 3.11) do (
  if not defined PYV (
    py -%%V -c "import sys" >nul 2>&1 && set "PYV=%%V"
  )
)
if not defined PYV (
  echo.
  echo  Aucune version de Python compatible trouvee ^(il faut 3.11, 3.12 ou 3.13^).
  echo  Python 3.15 est trop recent : les modules ne sont pas encore disponibles pour lui.
  echo.
  echo  Installe Python 3.13 depuis https://www.python.org/downloads/windows/
  echo  ^(il s'installe a cote de 3.15, sans rien casser^), puis relance ce fichier.
  echo.
  pause
  exit /b 1
)
echo Python %PYV% utilise.

rem --- Environnement isole dans le dossier du pont (.venv) ---
if not exist ".venv\Scripts\python.exe" (
  echo Creation de l'environnement .venv ...
  py -%PYV% -m venv .venv || goto :err
)
".venv\Scripts\python.exe" -m pip install -q --upgrade pip >nul 2>&1
echo Installation des modules ^(premiere fois : 1 a 2 minutes^) ...
".venv\Scripts\python.exe" -m pip install -q --only-binary=:all: -r requirements.txt || goto :err

".venv\Scripts\python.exe" s8_eos_bridge.py --sim %*
pause
exit /b 0

:err
echo.
echo  L'installation a echoue. Copie le texte ci-dessus et envoie-le a Claude.
pause
exit /b 1
