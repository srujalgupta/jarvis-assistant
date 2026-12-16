@echo off
cd /d "%~dp0"
echo Installing PyInstaller...
python -m pip install pyinstaller
echo Building Jarvis EXE...
python -m PyInstaller --noconfirm --onefile --windowed --name Jarvis main.py
echo.
echo Build complete. EXE is in dist\Jarvis.exe
pause
