@echo off
chcp 65001 > nul
title Compilar Transcriptor.exe (PyInstaller)
rem Genera programa\dist\Transcriptor\Transcriptor.exe y el .zip portable para publicar. Opcional: el uso normal no lo necesita.
cd /d "%~dp0.."

python --version > nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se ha encontrado Python en el sistema.
    echo Instala Python desde https://www.python.org/
    pause
    exit /b 1
)

python -m pip install -r requirements-dev.txt
python herramientas\build_exe.py

echo.
pause
