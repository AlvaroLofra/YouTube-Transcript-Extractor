@echo off
chcp 65001 > nul
title Extractor de Transcripciones de YouTube
cd /d "%~dp0"

echo ===================================================================
echo     EXTRACTOR PROFESIONAL DE TRANSCRIPCIONES DE YOUTUBE
echo ===================================================================
echo.

:: Verificar que Python esté instalado
python --version > nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] No se ha encontrado Python en el sistema.
    echo Por favor, instala Python desde https://www.python.org/
    pause
    exit /b 1
)

:: Instalar dependencias si faltan (solo la primera vez)
python -c "import youtube_transcript_api" > nul 2>&1
if %errorlevel% neq 0 (
    echo Instalando dependencias, un momento...
    python -m pip install -r requirements.txt
)

:: Ejecutar el extractor en modo interactivo
python extractor.py

echo.
pause
