@echo off
setlocal
cd /d "%~dp0"
where ollama >nul 2>nul
if errorlevel 1 (
    echo Install Ollama and reopen this terminal first. See README.md.
    pause
    exit /b 1
)
ollama list
if errorlevel 1 (
    echo Start the Ollama desktop application first.
    pause
    exit /b 1
)
set "AI_MODEL=qwen2.5:3b"
set "EMBED_MODEL=nomic-embed-text"
set "WORKERS=1"
call start_windows.bat
