@echo off
color 0B
title Jarvis Desktop Assistant
cd /d "%~dp0"

echo.
echo ==========================================
echo   JARVIS DESKTOP ASSISTANT
echo ==========================================
echo.
echo Jarvis is starting...
echo.

if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" main.py
) else (
  python main.py
)

if errorlevel 1 (
  echo.
  echo ==========================================
  echo   ERROR
  echo ==========================================
  echo.
  echo Jarvis encountered an error. Please check:
  echo   1. Is Python installed? (run 'python --version')
  echo   2. Are dependencies installed? (run 'setup.bat')
  echo   3. Check logs\jarvis.log for details
  echo.
  pause
)
