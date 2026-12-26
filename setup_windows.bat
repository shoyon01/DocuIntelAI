@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3.12 -m venv .venv
    if errorlevel 1 py -3 -m venv .venv
) else (
    python -m venv .venv
)
if errorlevel 1 goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto error
python -m pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Setup complete. Run start_windows.bat to launch DocuIntel AI.
echo Install Tesseract and Ollama separately as described in README.md.
pause
exit /b 0
:error
echo Setup failed. Verify Python 3.11 or 3.12 and your internet connection.
pause
exit /b 1
