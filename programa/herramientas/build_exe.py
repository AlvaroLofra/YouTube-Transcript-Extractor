"""
Compila el programa en una versión portable (sin necesidad de tener Python instalado)
para el sistema operativo actual: Windows (.zip), macOS (.zip) o Linux (.tar.gz).

Genera en programa/dist/ (ignorado por Git):
  - Transcriptor/                                  carpeta con el ejecutable y sus archivos (_internal/)
  - Transcriptor-v<versión>-<so>.<zip|tar.gz>      paquete versionado (+ .sha256)
  - Transcriptor-<so>.<zip|tar.gz>                 copia con nombre fijo (+ .sha256) para el enlace permanente

En Windows, Transcriptor.exe no abre ventana de consola, lleva icono propio y datos en Propiedades → Detalles.
Requiere las dependencias de desarrollo: python -m pip install -r programa/requirements-dev.txt
Uso: python programa/herramientas/build_exe.py
"""

import hashlib
import shutil
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # programa/
PROJECT = ROOT.parent
DIST, BUILD = ROOT / "dist", ROOT / "build"
NAME = "Transcriptor"

sys.path.insert(0, str(ROOT))
from version import APP_NAME, __version__  # noqa: E402


def _platform_tag() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _leeme_text(platform_tag: str) -> str:
    exe_hint = f"{NAME}.exe" if platform_tag == "windows" else NAME
    win_note = (
        "\nAVISO DE WINDOWS: la primera vez, Windows puede mostrar «Windows protegió su PC», porque el\n"
        "programa no lleva una firma digital de pago. Pulsa «Más información» y «Ejecutar de todas formas».\n"
        "Comprueba antes que el archivo viene de la página oficial del proyecto y que su huella SHA-256\n"
        "coincide con la publicada.\n"
        if platform_tag == "windows"
        else ""
    )
    return f"""{APP_NAME} {__version__} (para YouTube) — versión portable ({platform_tag})
{"=" * 70}

1. Descomprime esta carpeta donde quieras (Escritorio, Documentos, un USB…).
2. Abre la carpeta «{NAME}» y ejecuta {exe_hint}.
3. Se abre el navegador: pega uno o varios enlaces y pulsa «Transcribir».

Las transcripciones se guardan en la carpeta «transcripciones», junto al programa (puedes cambiarla
desde el botón «Ajustes» de la propia página).
Para cerrar el programa, pulsa «Cerrar programa» en la página (o cierra la pestaña: se apaga solo).
{win_note}
Opcional: puedes ajustar formatos, carpeta por defecto, proxy y avisos desde «Ajustes» en la interfaz
(o editando config.json junto al programa).

No está afiliado a YouTube ni a Google. Úsalo para fines personales y respeta los derechos de
autor de los vídeos. Licencia: MIT (archivo LICENSE.txt).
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
    args = [
        str(ROOT / "lanzador.py"),
        f"--name={NAME}",
        "--onedir",
        "--windowed",                         # sin ventana de consola
        "--noconfirm",
        "--clean",
        f"--add-data={ROOT / 'web'}{sep}web",
        "--hidden-import=interfaz",
        "--hidden-import=destinos",
        "--hidden-import=guardado",
        "--hidden-import=trabajos",
        "--hidden-import=docx_export",
        "--hidden-import=socks",
        "--hidden-import=sockshandler",
        "--distpath", str(DIST),
        "--workpath", str(BUILD),
        "--specpath", str(BUILD),
    ]
    if sys.platform == "win32":
        args += [f"--icon={ROOT / 'web' / 'icono.ico'}", f"--version-file={version_file()}"]
    elif sys.platform == "darwin":
        args.append(f"--icon={ROOT / 'web' / 'icono.png'}")
    PyInstaller.__main__.run(args)
    return DIST / NAME


def package(app_dir: Path) -> Path:
    """Archivo comprimido publicable (.zip o .tar.gz) y su huella SHA-256."""
    tag = _platform_tag()
    newline = "\r\n" if tag == "windows" else "\n"
    extras = {
        "LEEME.txt": _leeme_text(tag),
        "config.ejemplo.json": (ROOT / "config.ejemplo.json").read_text(encoding="utf-8"),
    }
    if (PROJECT / "LICENSE").is_file():
        extras["LICENSE.txt"] = (PROJECT / "LICENSE").read_text(encoding="utf-8")
    for name, content in extras.items():
        (app_dir / name).write_text(content, encoding="utf-8", newline=newline)

    ignored = ("registro.log", ".puerto", "config.json", ".arranque.lock")
    if tag == "linux":
        arch_path = DIST / f"{NAME}-v{__version__}-{tag}.tar.gz"
        with tarfile.open(arch_path, "w:gz", compresslevel=9) as tf:
            for f in sorted(app_dir.rglob("*")):
                if f.is_file() and f.name not in ignored:
                    tf.add(f, arcname=str(Path(NAME) / f.relative_to(app_dir)))
        fixed = DIST / f"{NAME}-{tag}.tar.gz"
    else:
        arch_path = DIST / f"{NAME}-v{__version__}-{tag}.zip"
        with zipfile.ZipFile(arch_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(app_dir.rglob("*")):
                if f.is_file() and f.name not in ignored:
                    z.write(f, Path(NAME) / f.relative_to(app_dir))
        fixed = DIST / f"{NAME}-{tag}.zip"

    shutil.copyfile(arch_path, fixed)
    digest = hashlib.sha256(arch_path.read_bytes()).hexdigest()
    for path in (arch_path, fixed):
        (path.parent / (path.name + ".sha256")).write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    return arch_path


def main() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("[ERROR] Falta PyInstaller. Instala: python -m pip install -r programa/requirements-dev.txt")
    for old in (DIST / NAME, BUILD):
        shutil.rmtree(old, ignore_errors=True)
    app_dir = compile_exe()
    arch_path = package(app_dir)
    size = arch_path.stat().st_size / 1_048_576
    exe_name = NAME + (".exe" if sys.platform == "win32" else "")
    print(f"\n[OK] {app_dir / exe_name}\n[OK] {arch_path} ({size:.1f} MB) y su .sha256")


if __name__ == "__main__":
    main()
