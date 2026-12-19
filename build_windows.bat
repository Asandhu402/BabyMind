@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher was not found. Install Python 3.10 or newer first.
  pause
  exit /b 1
)
py -3 -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed
py -3 -m PyInstaller --noconfirm --clean --windowed --onedir --name BabyMind app.py
if errorlevel 1 goto failed
echo.
echo Build complete: %CD%\dist\BabyMind\BabyMind.exe
pause
exit /b 0
:failed
echo.
echo Build failed. Review the error above.
pause
exit /b 1
