@echo off
rem DeskMate setup script: copies the app to %LOCALAPPDATA%\Programs\Demak and makes shortcuts
if not exist "%~dp0app\install.ps1" (
  echo.
  echo  Please extract the zip first: right-click Demak.zip - "Extract All"
  echo  then open the extracted folder and run this file again.
  echo.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\install.ps1"
if errorlevel 1 pause
