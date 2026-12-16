@echo off
color 0E
title Jarvis Diagnostic Tool
cd /d "%~dp0"

echo.
echo ==========================================
echo   JARVIS DIAGNOSTIC TOOL
echo ==========================================
echo.

echo Checking Python installation...
python --version
if errorlevel 1 (
  echo ERROR: Python is not installed or not in PATH
  pause
  exit /b 1
)
echo OK - Python is installed
echo.

echo Checking Python packages...
python -c "
import sys
packages = ['pyttsx3', 'speech_recognition', 'sounddevice', 'numpy', 'openai', 'requests', 'psutil', 'google.generativeai', 'anthropic']
installed = []
missing = []
for pkg in packages:
    try:
        __import__(pkg)
        installed.append(pkg)
    except ImportError:
        missing.append(pkg)

print(f'Installed: {len(installed)}/{len(packages)}')
for p in installed:
    print(f'  ✓ {p}')
if missing:
    print(f'Missing: {len(missing)}')
    for p in missing:
        print(f'  ✗ {p}')
" 
echo.

echo Checking config.json...
if exist "config.json" (
  echo OK - config.json exists
) else (
  echo ERROR - config.json not found
)
echo.

echo Checking logs directory...
if exist "logs" (
  echo OK - logs directory exists
) else (
  echo Creating logs directory...
  mkdir logs
)
echo.

echo Checking Jarvis modules...
python -c "
try:
    from jarvis.commands import handle_command, HELP_TEXT
    from jarvis.config import load_config
    from jarvis.speech import SpeechEngine
    from jarvis.logger import get_logger
    print('✓ All Jarvis modules load successfully')
except ImportError as e:
    print(f'✗ Module error: {e}')
"
echo.

echo Checking audio devices...
python -c "
try:
    from jarvis.commands import microphone_status
    print(microphone_status())
except Exception as e:
    print(f'Could not check audio devices: {e}')
"
echo.

echo ==========================================
echo   DIAGNOSTIC COMPLETE
echo ==========================================
echo.

pause
