@echo off
setlocal
cd /d "%~dp0backend"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo L'environnement .venv n'existe pas encore : lance d'abord install.bat
  pause
  exit /b 1
)
echo BrandKit Agent demarre sur http://localhost:8000  (Ctrl+C pour arreter)
start "" /b cmd /c "timeout /t 4 >nul & start http://localhost:8000"
"%PY%" -m uvicorn main:app --port 8000
pause
