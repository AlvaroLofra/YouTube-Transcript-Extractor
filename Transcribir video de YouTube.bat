@echo off
chcp 65001 > nul
title Extractor de Transcripciones de YouTube
cd /d "%~dp0programa"

python --version > nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se ha encontrado Python en este equipo.
    echo Instala Python desde https://www.python.org/ marcando "Add Python to PATH" y vuelve a abrir este archivo.
    pause
    exit /b 1
)

rem La primera vez instala lo que falte
python -c "import youtube_transcript_api, socks" > nul 2>&1
if errorlevel 1 (
    echo Instalando lo necesario, solo la primera vez...
    python -m pip install -r requirements.txt
)

python lanzador.py
if errorlevel 1 pause
