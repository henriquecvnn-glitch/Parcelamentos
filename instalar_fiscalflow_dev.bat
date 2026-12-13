@echo off
setlocal
cd /d "%~dp0"
set "FISCALFLOW_ENV=development"
set "PORT=5055"
set "FISCALFLOW_DATA_DIR=%LOCALAPPDATA%\FiscalFlow"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Python Launcher nao encontrado. Instale Python 3.11 ou superior.
    pause
    exit /b 1
  )
  py -3 -m venv .venv
  if errorlevel 1 (pause & exit /b 1)
)
if not exist "%FISCALFLOW_DATA_DIR%\components\gestao-condominial\app.py" (
  where git >nul 2>nul
  if errorlevel 1 (
    echo Git nao encontrado. Instale Git para habilitar o motor condominial.
  ) else (
    if not exist "%FISCALFLOW_DATA_DIR%\components" mkdir "%FISCALFLOW_DATA_DIR%\components"
    git clone https://github.com/henriquecvnn-glitch/gestao-condominial.git "%FISCALFLOW_DATA_DIR%\components\gestao-condominial"
  )
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (pause & exit /b 1)
start "FiscalFlow DEV" /min ".venv\Scripts\python.exe" run.py
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5055/"
endlocal
