@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B app.py --open
) else (
  python -B app.py --open
)
if errorlevel 1 pause
