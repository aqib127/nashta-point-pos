@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo   Nashta Point POS - Windows Build
echo ==========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python was not found. Install Python 3.10+ from python.org and check "Add Python to PATH".
  echo.
  pause
  exit /b 1
)

echo Installing build dependency (PyInstaller) if needed...
python -m pip install --upgrade pip pyinstaller
if errorlevel 1 (
  echo.
  echo ERROR: Could not install PyInstaller.
  pause
  exit /b 1
)

echo.
echo Building standalone app and installer...
python scripts\build_windows_release.py
if errorlevel 1 (
  echo.
  echo ERROR: Build failed. Make sure Inno Setup 6 is installed:
  echo   https://jrsoftware.org/isinfo.php
  echo.
  pause
  exit /b 1
)

echo.
echo SUCCESS.
echo Installer created at:
echo   dist\installer\NashtaPointPOS_Setup.exe
echo.
echo Upload this single file to Google Drive and share it with the client.
echo.
pause
