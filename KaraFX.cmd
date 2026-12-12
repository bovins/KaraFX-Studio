@echo off
cd /d "%~dp0"
if exist "runtime\python.exe" (
  "runtime\python.exe" -s desktop.py %*
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" desktop.py %*
) else (
  python desktop.py %*
)
if errorlevel 1 pause
