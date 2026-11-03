@echo off
chcp 65001 > nul
title Extractor de Transcripciones - Desde Portapapeles
cd /d "%~dp0"

python --version > nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] No se ha encontrado Python en el sistema.
    echo Instala Python desde https://www.python.org/
    pause
    exit /b 1
)

python -c "import youtube_transcript_api" > nul 2>&1
if %errorlevel% neq 0 (
    echo Instalando dependencias, un momento...
    python -m pip install -r requirements.txt
)

python extractor.py --clipboard
pause
