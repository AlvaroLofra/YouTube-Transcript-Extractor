"""
Compila el programa en una versión portable para Windows (no hace falta tener Python).

Genera en programa/dist/ (ignorado por Git):
  - Transcriptor/                         carpeta con Transcriptor.exe y sus archivos (_internal/)
  - Transcriptor-v<versión>-windows.zip   lo que se publica: la carpeta + LEEME, licencia y config de ejemplo
  - Transcriptor-v<versión>-windows.zip.sha256   huella para comprobar que la descarga no se ha alterado
  - Transcriptor-windows.zip (+ .sha256)  la misma copia con nombre fijo: así el enlace
    .../releases/latest/download/Transcriptor-windows.zip siempre descarga la última versión

Transcriptor.exe no abre ventana de consola, lleva el icono y la versión (Propiedades → Detalles),
y guarda transcripciones/, config.json y registro.log junto a sí mismo.
Requiere las dependencias de desarrollo: python -m pip install -r programa/requirements-dev.txt
Uso: python programa/herramientas/build_exe.py
"""

import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # programa/
PROJECT = ROOT.parent
DIST, BUILD = ROOT / "dist", ROOT / "build"
NAME = "Transcriptor"

sys.path.insert(0, str(ROOT))
from version import APP_NAME, __version__  # noqa: E402

LEEME = f"""{APP_NAME} {__version__} (para YouTube) — versión portable para Windows
{"=" * 70}

1. Descomprime esta carpeta donde quieras (Escritorio, Documentos, un USB…).
2. Abre la carpeta «{NAME}» y haz doble clic en {NAME}.exe.
3. Se abre el navegador: pega el enlace del vídeo y pulsa «Transcribir».

Las transcripciones se guardan en la carpeta «transcripciones», junto a {NAME}.exe.
Para cerrar el programa, pulsa «Cerrar programa» en la página (o cierra la pestaña: se apaga solo).

AVISO DE WINDOWS: la primera vez, Windows puede mostrar «Windows protegió su PC», porque el
programa no lleva una firma digital de pago. Pulsa «Más información» y «Ejecutar de todas formas».
Comprueba antes que el archivo viene de la página oficial del proyecto y que su huella SHA-256
coincide con la publicada.

Opcional: copia config.ejemplo.json como config.json, junto a {NAME}.exe, para cambiar las opciones
por defecto (formatos, carpeta de destino, proxy…).

No está afiliado a YouTube ni a Google. Úsalo para fines personales y respeta los derechos de
autor de los vídeos. Licencia: MIT (archivo LICENSE).
"""


def version_file() -> Path:
    """Datos que Windows enseña en Propiedades → Detalles del .exe."""
    nums = tuple(int(n) for n in __version__.split(".")) + (0,)
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('0c0a04b0', [
      StringStruct('FileDescription', '{APP_NAME} (para YouTube)'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', '{NAME}'),
      StringStruct('LegalCopyright', 'Licencia MIT'),
      StringStruct('OriginalFilename', '{NAME}.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [0x0c0a, 1200])])
  ]
)
"""
    BUILD.mkdir(parents=True, exist_ok=True)
    path = BUILD / "version_info.txt"
    path.write_text(text, encoding="utf-8")
    return path


def compile_exe() -> Path:
    import PyInstaller.__main__

    sep = ";" if sys.platform == "win32" else ":"
    PyInstaller.__main__.run([
        str(ROOT / "lanzador.py"),
        f"--name={NAME}",
        "--onedir",
        "--windowed",                         # sin ventana de consola
        "--noconfirm",
        "--clean",
        f"--icon={ROOT / 'web' / 'icono.ico'}",
        f"--version-file={version_file()}",
        f"--add-data={ROOT / 'web'}{sep}web",
        "--hidden-import=interfaz",
        "--hidden-import=socks",
        "--hidden-import=sockshandler",
        "--distpath", str(DIST),
        "--workpath", str(BUILD),
        "--specpath", str(BUILD),
    ])
    return DIST / NAME


def package(app_dir: Path) -> Path:
    """Zip publicable y su huella SHA-256."""
    extras = {
        "LEEME.txt": LEEME,
        "config.ejemplo.json": (ROOT / "config.ejemplo.json").read_text(encoding="utf-8"),
    }
    if (PROJECT / "LICENSE").is_file():
        extras["LICENSE.txt"] = (PROJECT / "LICENSE").read_text(encoding="utf-8")
    for name, content in extras.items():
        (app_dir / name).write_text(content, encoding="utf-8", newline="\r\n")

    zip_path = DIST / f"{NAME}-v{__version__}-windows.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(app_dir.rglob("*")):
            if f.is_file() and f.name not in ("registro.log", ".puerto", "config.json"):
                z.write(f, Path(NAME) / f.relative_to(app_dir))
    fixed = DIST / f"{NAME}-windows.zip"         # nombre fijo para el enlace permanente de descarga
    shutil.copyfile(zip_path, fixed)
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    for path in (zip_path, fixed):
        (path.parent / (path.name + ".sha256")).write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    return zip_path


def main() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("[ERROR] Falta PyInstaller. Instala: python -m pip install -r programa/requirements-dev.txt")
    for old in (DIST / NAME, BUILD):
        shutil.rmtree(old, ignore_errors=True)
    app_dir = compile_exe()
    zip_path = package(app_dir)
    size = zip_path.stat().st_size / 1_048_576
    print(f"\n[OK] {app_dir / (NAME + '.exe')}\n[OK] {zip_path} ({size:.1f} MB) y su .sha256")


if __name__ == "__main__":
    main()
