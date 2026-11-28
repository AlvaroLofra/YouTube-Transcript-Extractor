@echo off
chcp 65001 > nul
title Extractor de Transcripciones de YouTube - Consola
rem Modo consola (interactivo). Lo normal es usar "Transcribir video de YouTube.bat" en la carpeta principal.
cd /d "%~dp0.."

python --version > nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se ha encontrado Python en el sistema.
    echo Instala Python desde https://www.python.org/
    pause
    exit /b 1
)

python -c "import youtube_transcript_api, socks" > nul 2>&1
if errorlevel 1 (
    echo Instalando dependencias, un momento...
    python -m pip install -r requirements.txt
)

python extractor.py
echo.
pause
