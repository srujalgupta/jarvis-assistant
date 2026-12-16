@echo off
cd /d "%~dp0"
echo Installing optional microphone support...
echo If this fails, install Microsoft C++ Build Tools or use Python 3.12/3.13 with a PyAudio wheel.
python -m pip install -r requirements-voice.txt
pause
