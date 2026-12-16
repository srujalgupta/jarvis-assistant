@echo off
color 0A
title Jarvis Setup
cd /d "%~dp0"

echo.
echo ==========================================
echo   JARVIS ASSISTANT - SETUP
echo ==========================================
echo.

echo Updating pip...
python -m pip install --upgrade pip --quiet

echo Installing core dependencies from requirements.txt...
python -m pip install -r requirements.txt --quiet

echo Installing additional dependencies...
python -m pip install requests beautifulsoup4 feedparser psutil google-generativeai anthropic pydub pywhatkit --quiet

echo.
echo ==========================================
echo   SETUP COMPLETE
echo ==========================================
echo.
echo Jarvis is ready to use!
echo.
echo To start Jarvis, run:
echo   run_jarvis.bat
echo.
echo Optional: To enable PyAudio microphone support, run:
echo   install_voice_optional.bat
echo.
echo Optional: To enable AI features, set environment variables:
echo   setx OPENAI_API_KEY "your_key_here"
echo   setx NEWSAPI_KEY "your_key_here"
echo.
pause
