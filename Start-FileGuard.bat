@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" -B "%~dp0desktop_app.py"
) else (
  python -B "%~dp0desktop_app.py"
)
if errorlevel 1 (
 echo FileGuard could not start. See README.md for setup instructions.
 pause
)
