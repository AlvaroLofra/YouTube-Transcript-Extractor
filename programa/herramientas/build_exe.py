# -*- coding: utf-8 -*-
"""
Script para compilar el Extractor de Transcripciones de YouTube en ejecutables Windows (.exe).
Requiere PyInstaller (incluido en requirements-dev.txt).
Genera en programa/dist/ (ignorado por Git):
  - Extractor.exe (consola interactiva y línea de comandos)
  - Interfaz.exe (servidor web local con interfaz en navegador)
Los .exe guardan config.json y transcripciones/ junto a sí mismos.
"""

import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # programa/


def build():
    try:
        import PyInstaller
    except ImportError:
        print("[AVISO] PyInstaller no está instalado en el entorno. Instalando dependencias de desarrollo...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements-dev.txt")])

    import PyInstaller.__main__

    sep = ";" if sys.platform == "win32" else ":"

    print("\n" + "=" * 60)
    print(" Compilando Extractor.exe (CLI / Modo interactivo)")
    print("=" * 60)
    PyInstaller.__main__.run([
        str(ROOT / "extractor.py"),
        "--name=Extractor",
        "--onefile",
        "--clean",
        "--hidden-import=socks",
        "--hidden-import=sockshandler",
        f"--add-data={ROOT / 'config.ejemplo.json'}{sep}.",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
    ])

    print("\n" + "=" * 60)
    print(" Compilando Interfaz.exe (Web local)")
    print("=" * 60)
    PyInstaller.__main__.run([
        str(ROOT / "interfaz.py"),
        "--name=Interfaz",
        "--onefile",
        "--clean",
        "--hidden-import=socks",
        "--hidden-import=sockshandler",
        f"--add-data={ROOT / 'web'}{sep}web",
        f"--add-data={ROOT / 'config.ejemplo.json'}{sep}.",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
    ])

    print("\n[ÉXITO] Compilación finalizada. Revisa la carpeta dist/ para los ejecutables.")


if __name__ == "__main__":
    build()
