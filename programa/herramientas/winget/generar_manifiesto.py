"""
Genera los 3 manifiestos YAML estándar de Winget (microsoft/winget-pkgs) para una versión publicada
en GitHub Releases a partir de programa/version.py y la huella SHA-256 del paquete de Windows.

Uso:
  python programa/herramientas/winget/generar_manifiesto.py <SHA256_DEL_ZIP_DE_WINDOWS>

Genera los archivos en programa/dist/winget/ (ignorado por Git), listos para enviar en una PR
a https://github.com/microsoft/winget-pkgs (manifests/a/AlvaroLofra/TranscriptorDeVideos/<versión>/).
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent  # programa/
sys.path.insert(0, str(ROOT))
from version import APP_NAME, __version__  # noqa: E402

PKG_ID = "AlvaroLofra.TranscriptorDeVideos"
REPO = "https://github.com/AlvaroLofra/YouTube-Transcript-Extractor"


def generate(sha256: str, out_dir: Path) -> Path:
    sha = sha256.strip().upper()
    if not re.fullmatch(r"[0-9A-F]{64}", sha):
        raise ValueError("El SHA-256 debe tener exactamente 64 caracteres hexadecimales.")

    url = f"{REPO}/releases/download/v{__version__}/Transcriptor-v{__version__}-windows.zip"
    target = out_dir / __version__
    target.mkdir(parents=True, exist_ok=True)

    (target / f"{PKG_ID}.yaml").write_text(
        f"PackageIdentifier: {PKG_ID}\n"
        f"PackageVersion: {__version__}\n"
        f"DefaultLocale: es-ES\n"
        f"ManifestType: version\n"
        f"ManifestVersion: 1.6.0\n",
        encoding="utf-8",
    )

    (target / f"{PKG_ID}.installer.yaml").write_text(
        f"PackageIdentifier: {PKG_ID}\n"
        f"PackageVersion: {__version__}\n"
        f"InstallerType: zip\n"
        f"NestedInstallerType: portable\n"
        f"NestedInstallerFiles:\n"
        f"  - RelativeFilePath: Transcriptor\\Transcriptor.exe\n"
        f"    PortableCommandAlias: transcriptor\n"
        f"Installers:\n"
        f"  - Architecture: x64\n"
        f"    InstallerUrl: {url}\n"
        f"    InstallerSha256: {sha}\n"
        f"ManifestType: installer\n"
        f"ManifestVersion: 1.6.0\n",
        encoding="utf-8",
    )

    (target / f"{PKG_ID}.locale.es-ES.yaml").write_text(
        f"PackageIdentifier: {PKG_ID}\n"
        f"PackageVersion: {__version__}\n"
        f"PackageLocale: es-ES\n"
        f"Publisher: AlvaroLofra\n"
        f"PublisherUrl: {REPO}\n"
        f"PackageName: {APP_NAME}\n"
        f"PackageUrl: {REPO}\n"
        f"License: MIT\n"
        f"LicenseUrl: {REPO}/blob/main/LICENSE\n"
        "ShortDescription: Extrae transcripciones oficiales de vídeos de YouTube por capítulos en local.\n"
        f"ManifestType: defaultLocale\n"
        f"ManifestVersion: 1.6.0\n",
        encoding="utf-8",
    )
    return target


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Uso: python programa/herramientas/winget/generar_manifiesto.py <SHA256>")
    out = generate(sys.argv[1], ROOT / "dist" / "winget")
    print(f"[OK] Manifiestos Winget creados en: {out}")


if __name__ == "__main__":
    main()
