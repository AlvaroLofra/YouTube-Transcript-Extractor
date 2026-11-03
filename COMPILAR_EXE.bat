@echo off
chcp 65001 > nul
title Compilar Extractor en .exe (PyInstaller)
cd /d "%~dp0"

echo ===================================================================
echo     COMPILADOR DE EJECUTABLES (.EXE) CON PYINSTALLER
echo ===================================================================
echo.

python --version > nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] No se ha encontrado Python en el sistema.
    echo Por favor, instala Python desde https://www.python.org/
    pause
    exit /b 1
)

python -m pip install -r requirements-dev.txt
python build_exe.py

echo.
pause
