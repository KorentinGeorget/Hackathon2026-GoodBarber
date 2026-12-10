@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo   Installation de BrandKit Agent
echo ============================================
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Creation de l'environnement .venv ...
  py -3 -m venv .venv 2>nul
  if not exist "%PY%" python -m venv .venv
)
if not exist "%PY%" (
  echo.
  echo ERREUR : Python est introuvable. Installe Python 3.11 ou plus depuis python.org
  echo          en cochant "Add python.exe to PATH", puis relance ce script.
  pause
  exit /b 1
)
echo.
echo [1/4] Mise a jour de pip ...
"%PY%" -m pip install --upgrade pip
echo.
echo [2/4] Installation des modules (peut durer plusieurs minutes) ...
"%PY%" -m pip install -r backend\requirements.txt
if errorlevel 1 (
  echo.
  echo ERREUR pendant l'installation des modules. Copie le message ci-dessus pour obtenir de l'aide.
  pause
  exit /b 1
)
echo.
echo [3/4] Installation du navigateur utilise par Crawl4AI et l'analyse des couleurs ...
"%PY%" -m playwright install chromium
echo.
echo [4/4] Verification ...
"%PY%" backend\check.py
echo.
pause
