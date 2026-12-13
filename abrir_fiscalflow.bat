@echo off
setlocal
cd /d "%~dp0"
set "FISCALFLOW_ENV=development"
set "PORT=5055"
set "FISCALFLOW_DATA_DIR=%LOCALAPPDATA%\FiscalFlow"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente nao instalado. Execute instalar_fiscalflow_dev.bat.
  pause
  exit /b 1
)
start "FiscalFlow - desenvolvimento" /min ".venv\Scripts\python.exe" run.py
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5055/"
endlocal
