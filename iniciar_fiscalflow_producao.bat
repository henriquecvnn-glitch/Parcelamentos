@echo off
setlocal
cd /d "%~dp0"
set "FISCALFLOW_ENV=production"
set "FISCALFLOW_DATA_DIR=%LOCALAPPDATA%\FiscalFlow"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente Python indisponivel. Execute primeiro instalar_fiscalflow_dev.bat.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run.py
endlocal
