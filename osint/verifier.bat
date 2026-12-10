@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo L'environnement .venv n'existe pas encore : lance d'abord install.bat
  pause
  exit /b 1
)
"%PY%" backend\check.py %*
echo.
pause
