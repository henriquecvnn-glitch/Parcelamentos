@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
  start "FiscalFlow - servidor local" /min "%~dp0.venv\Scripts\python.exe" run.py
) else (
  start "FiscalFlow - servidor local" /min py run.py
)
timeout /t 5 /nobreak >nul
start "" "http://127.0.0.1:5000/?v=23"
