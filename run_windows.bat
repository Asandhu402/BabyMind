@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher was not found.
  echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
py -3 app.py
if errorlevel 1 (
  echo.
  echo BabyMind did not start. Check the error above.
  pause
)
