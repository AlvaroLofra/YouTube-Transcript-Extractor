"""
Interfaz de línea de comandos (CLI) del Transcriptor de vídeos (para YouTube).
Contiene el parseo de argumentos, modo interactivo, atajos de portapapeles y presentación de resultados.
"""

import sys
import time
import argparse
from pathlib import Path
from typing import Dict, Any

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import extractor
from version import __version__
from ytpage import set_proxy


def get_clipboard_text() -> str:
    """
    Lee texto del portapapeles del sistema sin dependencias externas pesadas.
    En Windows utiliza la API Win32 directa vía ctypes; en otros sistemas usa tkinter si está disponible.
    Devuelve '' si el portapapeles no contiene texto o no se pudo acceder.
    """
    if sys.platform == "win32":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            user32.GetClipboardData.restype = ctypes.c_void_p
            kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
            kernel32.GlobalLock.restype = ctypes.c_wchar_p
            kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

            CF_UNICODETEXT = 13
            if user32.OpenClipboard(None):
                try:
                    handle = user32.GetClipboardData(CF_UNICODETEXT)
                    if handle:
                        ptr = kernel32.GlobalLock(handle)
                        if ptr:
                            text = str(ptr)
                            kernel32.GlobalUnlock(handle)
                            return text.strip()
                finally:
                    user32.CloseClipboard()
        except Exception:
            pass

    # Fallback multiplataforma con tkinter
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        text = root.clipboard_get()
        root.destroy()
        return (text or "").strip()
    except Exception:
        return ""


def print_result(res: Dict[str, Any]) -> None:
    """Muestra en consola el resumen de la transcripción extraída."""
    print("\n=== Transcripción Extraída con Éxito ===")
    print(f"Título:    {res['title']}")
    print(f"Canal:     {res['author']}")
    print(f"Idioma:    {res['lang_desc']}")
    print(f"Capítulos: {len(res['chapters']) or 'ninguno'}")
    print(f"\nCarpeta: {res['folder']}")
    for i, path in enumerate(res["files"].values(), 1):
        print(f"{i}. {path.name}")
    if res["chapter_files"]:
        print(f"+  capitulos/ ({len(res['chapter_files'])} archivos)")
    for w in res["warnings"]:
        print(f"[AVISO] {w}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Extrae la transcripción oficial de un vídeo de YouTube (idioma original, con y sin tiempos)."
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    p.add_argument("url", nargs="?", help="URL del vídeo (watch, youtu.be, shorts, embed) o ID")
    p.add_argument("-c", "--clipboard", action="store_true",
                   help="Leer URL directamente desde el portapapeles del sistema")
    p.add_argument("-o", "--out-dir", default=None,
                   help=f"Carpeta de salida (por defecto: {extractor.DEFAULT_OUT_DIR})")
    p.add_argument("-l", "--lang", nargs="+", default=None,
                   help="Forzar idioma(s) en orden de prioridad (ej. -l es en). Por defecto: el original del vídeo")
    p.add_argument("-t", "--translate", default=None, help="Traducir a este idioma (ej. -t es)")
    p.add_argument("-f", "--formats", nargs="+", default=None, choices=extractor.VALID_FORMATS,
                   help="Formatos extra además de los dos .txt: " + ", ".join(extractor.VALID_FORMATS))
    p.add_argument("--json", action="store_true", help="Atajo para añadir el formato json")
    p.add_argument("--clean", action="store_true", default=None, help="Quitar [Music], ♪ y >> del texto")
    p.add_argument("--keep", dest="clean", action="store_false", help="Mantener el texto tal cual (por defecto)")
    p.add_argument("--folder-pattern", default=None, help="Patrón de carpeta: {title} {channel} {date} {id}")
    p.add_argument("--filename-pattern", default=None, help="Patrón de archivo: {title} {channel} {date} {id}")
    p.add_argument("--retry", type=int, default=None, help="Reintentos ante fallos de red (por defecto 3)")
    p.add_argument("--delay", type=float, default=None, help="Segundos de espera entre vídeos del lote")
    p.add_argument("--proxy", default=None, help="Proxy HTTP/HTTPS/SOCKS: http://... o socks5://usuario:clave@host:puerto")
    p.add_argument("--config", default=None,
                   help=f"Archivo de configuración JSON (por defecto {extractor.CONFIG_PATH.name})")
    p.add_argument("-b", "--batch", help="Archivo de texto con un vídeo por línea")
    p.add_argument("--overwrite", action="store_true", help="En lote: rehacer también los vídeos ya extraídos")
    return p


def resolve_config(args: argparse.Namespace) -> Dict[str, Any]:
    """Valores por defecto < config.json < opciones de consola."""
    cfg = extractor.load_config(args.config)
    for key, value in (("lang", args.lang), ("translate", args.translate), ("clean", args.clean),
                       ("folder_pattern", args.folder_pattern), ("filename_pattern", args.filename_pattern),
                       ("retry", args.retry), ("delay", args.delay), ("proxy", args.proxy),
                       ("output_dir", args.out_dir)):
        if value is not None:
            cfg[key] = value
    if args.formats is not None:
        cfg["formats"] = extractor.normalize_formats(args.formats)
    if args.json:
        cfg["formats"] = extractor.normalize_formats(cfg["formats"] + ["json"])
    return cfg


def interactive_mode(cfg: Dict[str, Any], out_dir: Path):
    print("\n" + "=" * 65)
    print("   EXTRACTOR DE TRANSCRIPCIONES DE YOUTUBE (Nativo)")
    print("=" * 65)
    print("Extrae la transcripción oficial con y sin marcas de tiempo.\n")

    while True:
        clip_candidate = get_clipboard_text()
        has_clip = False
        if clip_candidate:
            try:
                extractor.extract_video_id(clip_candidate)
                has_clip = True
            except ValueError:
                has_clip = False

        if has_clip:
            prompt = f"Introduce URL o ID [Enter para usar portapapeles: {clip_candidate[:45]}...] ('q' para salir): "
        else:
            prompt = "Introduce la URL o ID del vídeo de YouTube (o 'q' para salir): "

        url_input = input(prompt).strip()
        if not url_input:
            if has_clip:
                url_input = clip_candidate
            else:
                continue
        if url_input.lower() in ("q", "quit", "exit", "salir"):
            print("Saliendo del programa.")
            break
        print("\nConectando con YouTube...")
        try:
            print_result(extractor.process_youtube_video(url_input, out_dir, **extractor.run_options(cfg)))
            print("-" * 65 + "\n")
        except Exception as e:
            print(f"[ERROR] {e}\n")


def main():
    args = build_parser().parse_args()
    try:
        cfg = resolve_config(args)
    except ValueError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    set_proxy(cfg["proxy"] or None)
    out_dir = Path(cfg["output_dir"] or extractor.DEFAULT_OUT_DIR).resolve()

    target_url = args.url

    # Atajo de portapapeles
    if args.clipboard:
        clip_text = get_clipboard_text()
        if not clip_text:
            print("[ERROR] El portapapeles está vacío o no contiene texto.")
            sys.exit(1)
        try:
            extractor.extract_video_id(clip_text)
            target_url = clip_text
            print(f"URL detectada en el portapapeles: {clip_text}")
        except ValueError:
            print(f"[ERROR] El contenido del portapapeles no es un enlace válido de YouTube: '{clip_text[:60]}'")
            sys.exit(1)

    if not target_url and not args.batch:
        interactive_mode(cfg, out_dir)
        return

    if args.batch:
        batch_file = Path(args.batch)
        if not batch_file.exists():
            print(f"[ERROR] No existe el archivo de lista: {batch_file}")
            sys.exit(1)
        # utf-8-sig: admite listas guardadas con el Bloc de notas (que añade una marca BOM al principio)
        urls = [line.strip() for line in batch_file.read_text(encoding="utf-8-sig").splitlines()
                if line.strip() and not line.strip().startswith("#")]
        print(f"Procesando {len(urls)} vídeos desde {batch_file.name}...")
        failed = 0
        for i, u in enumerate(urls, 1):
            print(f"\n[{i}/{len(urls)}] {u}")
            try:
                if not args.overwrite and extractor.already_extracted(out_dir, extractor.extract_video_id(u)):
                    print("    = Ya extraído (usa --overwrite para rehacerlo)")
                    continue
                res = extractor.process_youtube_video(u, out_dir, **extractor.run_options(cfg))
                print(f"    ✓ '{res['title']}' ({res['total_snippets']} segmentos, {len(res['chapters'])} capítulos)")
                for w in res["warnings"]:
                    print(f"    [AVISO] {w}")
            except Exception as e:
                failed += 1
                print(f"    ✗ Falló: {e}")
            if cfg["delay"] and i < len(urls):
                time.sleep(float(cfg["delay"]))
        if failed:
            print(f"\n{failed} de {len(urls)} vídeos fallaron.")
            sys.exit(1)
        return

    try:
        print_result(extractor.process_youtube_video(target_url, out_dir, **extractor.run_options(cfg)))
    except Exception as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
