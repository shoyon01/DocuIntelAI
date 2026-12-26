@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run setup_windows.bat first.
    pause
    exit /b 1
)
if not defined TESSERACT_CMD if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe"
set "AI_MODEL="
set "EMBED_MODEL="
.venv\Scripts\python.exe scripts\benchmark.py --output docs\evaluation-windows.json
pause
