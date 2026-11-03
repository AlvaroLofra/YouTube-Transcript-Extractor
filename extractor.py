#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extractor Profesional de Transcripciones de YouTube
===================================================
Extrae la transcripción oficial de un vídeo de YouTube (sin API key) en su idioma original
y la guarda en una carpeta con el título del vídeo.

Siempre genera dos versiones:
1. Con marcas de tiempo [MM:SS] (como el panel oficial de YouTube).
2. Sin marcas de tiempo (texto continuo en párrafos, para leer o pasar a una IA).
Si el vídeo tiene capítulos, ambas se dividen por capítulos.

Opcionales (formats): md, srt, vtt, json, capitulos (un .txt por capítulo), descripcion.
Módulos: ytpage.py (página de YouTube) · formatos.py (formatos de salida) · interfaz.py (web local).
"""

import sys
import re
import json
import time
import argparse
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any, Iterable

try:
    from youtube_transcript_api import (
        YouTubeTranscriptApi,
        TranscriptsDisabled,
        NoTranscriptFound,
        VideoUnavailable,
        InvalidVideoId,
        AgeRestricted,
        IpBlocked,
        RequestBlocked,
    )
except ImportError:
    print("[ERROR] No se encontró la librería 'youtube_transcript_api'.")
    print("Por favor, instálala ejecutando: pip install youtube-transcript-api")
    sys.exit(1)

import ytpage
from ytpage import (  # noqa: F401  (re-exportados: API pública del proyecto)
    get_video_chapters,
    get_video_metadata,
    parse_description_chapters,
    set_proxy,
    get_proxy,
)
from formatos import (  # noqa: F401
    sanitize_filename,
    format_timestamp,
    build_text_versions,
    build_markdown,
    build_srt,
    build_vtt,
    build_chapter_files,
    clean_snippets,
)

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"
DEFAULT_OUT_DIR = Path(__file__).resolve().parent / "transcripciones"
VALID_FORMATS = ("md", "srt", "vtt", "json", "capitulos", "descripcion")

DEFAULT_CONFIG: Dict[str, Any] = {
    "lang": None,                                  # None = idioma original del vídeo
    "translate": None,
    "formats": ["json"],                           # además de los dos .txt, que siempre se generan
    "clean": False,                                # True = quitar [Music], ♪, >>
    "folder_pattern": "{title}",
    "filename_pattern": "[{channel}] {title}_{id}",
    "retry": 3,
    "delay": 0.0,                                  # segundos entre vídeos en modo lote
    "proxy": None,                                 # http://usuario:clave@host:puerto
    "output_dir": None,
}


# ---------------------------------------------------------------- configuración

def normalize_formats(formats: Optional[Iterable[str]]) -> List[str]:
    chosen = []
    for f in formats or []:
        f = str(f).lower()
        if f not in VALID_FORMATS:
            raise ValueError(f"Formato desconocido '{f}'. Opciones: {', '.join(VALID_FORMATS)}")
        if f not in chosen:
            chosen.append(f)
    return chosen


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    """Valores por defecto + config.json (si existe). Las claves que empiezan por '_' son comentarios."""
    cfg = dict(DEFAULT_CONFIG)
    p = Path(path) if path else CONFIG_PATH
    if p.is_file():
        try:
            user = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ValueError(f"{p.name} no es un JSON válido: {e}")
        unknown = [k for k in user if k not in cfg and not k.startswith("_")]
        if unknown:
            raise ValueError(f"Opciones desconocidas en {p.name}: {', '.join(unknown)}")
        cfg.update({k: v for k, v in user.items() if k in cfg})
    if isinstance(cfg["lang"], str):
        cfg["lang"] = cfg["lang"].split()
    cfg["formats"] = normalize_formats(cfg["formats"])
    return cfg


# ---------------------------------------------------------------- ID del vídeo

def extract_video_id(url_or_id: str) -> str:
    """
    Extrae el ID de 11 caracteres de cualquier formato de URL de YouTube.
    Soporta URLs estándar, acortadas (youtu.be), Shorts, incrustadas y IDs directos.
    """
    url_or_id = url_or_id.strip()
    patterns = [
        r'(?:v=|\/v\/|youtu\.be\/|\/embed\/|\/shorts\/)([a-zA-Z0-9_-]{11})',
        r'^[a-zA-Z0-9_-]{11}$'
    ]
    for pattern in patterns:
        match = re.search(pattern, url_or_id)
        if match:
            return match.group(1) if match.groups() else match.group(0)
    raise ValueError(f"No se pudo identificar un ID válido de YouTube en: '{url_or_id}'")


# ---------------------------------------------------------------- transcripción

_sleep = time.sleep
_NON_RETRIABLE = (TranscriptsDisabled, VideoUnavailable, InvalidVideoId, NoTranscriptFound, AgeRestricted)


def _with_retries(fn, retries: int):
    """Reintenta con espera creciente los fallos de red; los errores definitivos se propagan al instante."""
    for attempt in range(max(retries, 0) + 1):
        try:
            return fn()
        except _NON_RETRIABLE:
            raise
        except Exception:
            if attempt >= retries:
                raise
            _sleep(min(2 ** attempt, 8))


def _make_api() -> "YouTubeTranscriptApi":
    proxy = get_proxy()
    if proxy:
        from youtube_transcript_api.proxies import GenericProxyConfig
        return YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy))
    return YouTubeTranscriptApi()


def pick_original_transcript(available: List[Any]) -> Any:
    """
    Elige la transcripción en el idioma original (hablado) del vídeo.
    YouTube genera los subtítulos automáticos siempre en el idioma hablado, así que su idioma
    es el original; si además hay una versión manual en ese idioma, se prefiere (más fiable).
    Sin subtítulos automáticos, se toma la primera pista manual (la que sube el autor).
    """
    generated = [t for t in available if t.is_generated]
    if not generated:
        return available[0]
    base = generated[0].language_code.split("-")[0]
    manual_same = [t for t in available if not t.is_generated and t.language_code.split("-")[0] == base]
    return manual_same[0] if manual_same else generated[0]


def fetch_transcript_data(
    video_id: str,
    preferred_languages: Optional[List[str]] = None,
    translate_to: Optional[str] = None,
    retries: int = 3,
) -> Tuple[str, str, List[Dict[str, Any]]]:
    """
    Obtiene los segmentos de la transcripción. Sin `preferred_languages`, el idioma original.
    Retorna (descripcion_idioma, codigo_idioma, snippets).
    """
    api = _make_api()

    try:
        transcript_list = _with_retries(lambda: api.list(video_id), retries)
    except TranscriptsDisabled:
        raise RuntimeError(f"El vídeo {video_id} tiene las transcripciones desactivadas por el autor.")
    except AgeRestricted:
        raise RuntimeError(f"El vídeo {video_id} tiene restricción de edad y no se puede leer sin iniciar sesión "
                           "(limitación conocida de la librería).")
    except VideoUnavailable:
        raise RuntimeError(f"El vídeo {video_id} no está disponible (privado, eliminado o con restricción geográfica).")
    except InvalidVideoId:
        raise RuntimeError(f"El ID del vídeo '{video_id}' no es válido.")
    except (IpBlocked, RequestBlocked):
        raise RuntimeError("YouTube está bloqueando las peticiones desde esta conexión. Espera un rato, "
                           "cambia de red o configura un proxy (--proxy / config.json).")
    except Exception as e:
        raise RuntimeError(f"Error al conectar con YouTube para {video_id}: {e}")

    available = list(transcript_list)
    if not available:
        raise RuntimeError(f"No se encontró ninguna transcripción disponible para el vídeo {video_id}.")

    if preferred_languages:
        try:
            transcript = transcript_list.find_transcript(preferred_languages)
        except NoTranscriptFound:
            transcript = available[0]
    else:
        transcript = pick_original_transcript(available)

    if translate_to and transcript.is_translatable:
        transcript = transcript.translate(translate_to)

    try:
        fetched = _with_retries(transcript.fetch, retries)
    except Exception as e:
        raise RuntimeError(f"Error al descargar la transcripción de {video_id}: {e}")

    snippets = []
    for s in fetched.snippets:
        clean = re.sub(r"\s+", " ", s.text).strip()
        if clean:
            snippets.append({"start": s.start, "duration": s.duration, "text": clean})
    if not snippets:
        raise RuntimeError(f"La transcripción para {video_id} está vacía.")

    lang_desc = f"{transcript.language} ({transcript.language_code})" + (
        " [Auto-generada]" if transcript.is_generated else " [Manual]")
    return lang_desc, transcript.language_code, snippets


# ---------------------------------------------------------------- nombres y guardado

def build_names(metadata: Dict[str, Any], video_id: str, folder_pattern: str, filename_pattern: str) -> Tuple[str, str]:
    """Nombre de carpeta y de archivo base según los patrones ({title} {channel} {date} {id})."""
    tokens = {
        "title": sanitize_filename(metadata["title"], 70),
        "channel": sanitize_filename(metadata["author"], 30),
        "date": metadata.get("upload_date") or "sin-fecha",
        "id": video_id,
    }

    def render(pattern: str) -> str:
        try:
            return pattern.format(**tokens)
        except (KeyError, IndexError, ValueError):
            raise ValueError(f"Patrón no válido '{pattern}': usa {{title}}, {{channel}}, {{date}} e {{id}}.")

    # Windows no admite punto o espacio al final de un nombre de carpeta
    folder = sanitize_filename(render(folder_pattern), 100).rstrip(". ") or video_id
    base = sanitize_filename(render(filename_pattern), 150).rstrip(". ") or video_id
    return folder, base


def _folder_videos(folder: Path) -> List[str]:
    """Cabeceras de las transcripciones guardadas en una carpeta (para saber de qué vídeo son)."""
    heads = []
    for f in folder.glob("*_CON_TIEMPOS.txt"):
        try:
            heads.append(f.read_text(encoding="utf-8")[:1200])
        except OSError:
            pass
    return heads


def already_extracted(output_dir: Path, video_id: str) -> bool:
    if not output_dir.is_dir():
        return False
    needle = f"v={video_id}\n"
    return any(needle in h for sub in output_dir.iterdir() if sub.is_dir() for h in _folder_videos(sub))


def _resolve_folder(output_dir: Path, folder_name: str, video_id: str) -> Path:
    """Si ya existe una carpeta con ese nombre con transcripciones de OTRO vídeo, añade el ID."""
    folder = output_dir / folder_name
    if folder.is_dir():
        heads = _folder_videos(folder)
        if heads and not any(f"v={video_id}\n" in h for h in heads):
            return output_dir / f"{folder_name} ({video_id})"
    return folder


def save_outputs(
    video_id: str,
    metadata: Dict[str, Any],
    raw_snippets: List[Dict[str, Any]],
    snippets: List[Dict[str, Any]],
    lang_desc: str,
    lang_code: str,
    chapters: List[Dict[str, Any]],
    output_dir: Path,
    formats: Iterable[str] = (),
    folder_pattern: str = "{title}",
    filename_pattern: str = "[{channel}] {title}_{id}",
    description: str = "",
) -> Tuple[Path, Dict[str, Path], List[str]]:
    """
    Guarda todo en una carpeta propia del vídeo. `raw_snippets` va al JSON; `snippets` (limpios o no)
    a los demás formatos. Devuelve (carpeta, archivos, nombres de los archivos por capítulo).
    """
    formats = set(normalize_formats(formats))
    folder_name, base = build_names(metadata, video_id, folder_pattern, filename_pattern)
    folder = _resolve_folder(output_dir, folder_name, video_id)
    folder.mkdir(parents=True, exist_ok=True)

    def write(name: str, content: str) -> Path:
        path = folder / name
        path.write_text(content, encoding="utf-8")
        return path

    with_times, without_times = build_text_versions(snippets, metadata, video_id, lang_desc, chapters)
    files = {
        "con_tiempos": write(f"{base}_CON_TIEMPOS.txt", with_times),
        "sin_tiempos": write(f"{base}_SIN_TIEMPOS.txt", without_times),
    }
    if "md" in formats:
        files["md"] = write(f"{base}.md", build_markdown(snippets, metadata, video_id, lang_desc, chapters))
    if "srt" in formats:
        files["srt"] = write(f"{base}.srt", build_srt(snippets))
    if "vtt" in formats:
        files["vtt"] = write(f"{base}.vtt", build_vtt(snippets))
    if "descripcion" in formats and description:
        files["descripcion"] = write(f"{base}_DESCRIPCION.txt", description.strip() + "\n")
    if "json" in formats:
        files["json"] = write(f"{base}_DATOS.json", json.dumps({
            "video_id": video_id,
            "title": metadata["title"],
            "author": metadata["author"],
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "language_code": lang_code,
            "upload_date": metadata.get("upload_date"),
            "duration_seconds": metadata.get("duration_seconds"),
            "views": metadata.get("views"),
            "total_segments": len(raw_snippets),
            "chapters": chapters,
            "snippets": raw_snippets,
        }, ensure_ascii=False, indent=2))

    chapter_names: List[str] = []
    if "capitulos" in formats:
        chapters_dir = folder / "capitulos"
        chapters_dir.mkdir(exist_ok=True)
        for name, content in build_chapter_files(snippets, metadata, chapters):
            (chapters_dir / name).write_text(content, encoding="utf-8")
            chapter_names.append(name)
    return folder, files, chapter_names


def process_youtube_video(
    url_or_id: str,
    output_dir: Path,
    preferred_languages: Optional[List[str]] = None,
    translate_to: Optional[str] = None,
    save_json: bool = False,
    formats: Optional[Iterable[str]] = None,
    clean: bool = False,
    folder_pattern: str = "{title}",
    filename_pattern: str = "[{channel}] {title}_{id}",
    retries: int = 3,
) -> Dict[str, Any]:
    """Pipeline integral para un vídeo. `save_json=True` equivale a añadir "json" a `formats`."""
    chosen = normalize_formats(formats)
    if save_json and "json" not in chosen:
        chosen.append("json")

    video_id = extract_video_id(url_or_id)
    metadata: Dict[str, Any] = dict(get_video_metadata(video_id))
    lang_desc, lang_code, raw_snippets = fetch_transcript_data(
        video_id=video_id, preferred_languages=preferred_languages, translate_to=translate_to, retries=retries)

    page = ytpage.analyze_watch_page(ytpage.fetch_watch_page(video_id))
    if metadata.pop("fallback", False) and page["title"]:
        metadata["title"], metadata["author"] = page["title"], page["author"] or metadata["author"]
    for key in ("upload_date", "duration_seconds", "views"):
        metadata[key] = page[key]
    chapters = page["chapters"]

    snippets = clean_snippets(raw_snippets) if clean else raw_snippets
    if not snippets:
        raise RuntimeError("Tras la limpieza no queda texto: desactiva la limpieza para este vídeo.")

    folder, files, chapter_files = save_outputs(
        video_id=video_id, metadata=metadata, raw_snippets=raw_snippets, snippets=snippets,
        lang_desc=lang_desc, lang_code=lang_code, chapters=chapters, output_dir=Path(output_dir),
        formats=chosen, folder_pattern=folder_pattern, filename_pattern=filename_pattern,
        description=page["description"],
    )
    return {
        "video_id": video_id,
        "title": metadata["title"],
        "author": metadata["author"],
        "upload_date": metadata["upload_date"],
        "duration_seconds": metadata["duration_seconds"],
        "lang_desc": lang_desc,
        "total_snippets": len(raw_snippets),
        "chapters": chapters,
        "folder": folder,
        "files": files,
        "chapter_files": chapter_files,
        "warnings": page["warnings"],
    }


# ---------------------------------------------------------------- consola

def print_result(res: Dict[str, Any]) -> None:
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


def run_options(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Opciones de process_youtube_video a partir de la configuración."""
    return dict(
        preferred_languages=cfg["lang"], translate_to=cfg["translate"], formats=cfg["formats"],
        clean=cfg["clean"], folder_pattern=cfg["folder_pattern"], filename_pattern=cfg["filename_pattern"],
        retries=int(cfg["retry"]),
    )


def interactive_mode(cfg: Dict[str, Any], out_dir: Path):
    print("\n" + "=" * 65)
    print("   EXTRACTOR DE TRANSCRIPCIONES DE YOUTUBE (Nativo)")
    print("=" * 65)
    print("Extrae la transcripción oficial con y sin marcas de tiempo.\n")

    while True:
        url_input = input("Introduce la URL o ID del vídeo de YouTube (o 'q' para salir): ").strip()
        if not url_input:
            continue
        if url_input.lower() in ("q", "quit", "exit", "salir"):
            print("Saliendo del programa.")
            break
        print("\nConectando con YouTube...")
        try:
            print_result(process_youtube_video(url_input, out_dir, **run_options(cfg)))
            print("-" * 65 + "\n")
        except Exception as e:
            print(f"[ERROR] {e}\n")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Extrae la transcripción oficial de un vídeo de YouTube (idioma original, con y sin tiempos).")
    p.add_argument("url", nargs="?", help="URL del vídeo (watch, youtu.be, shorts, embed) o ID")
    p.add_argument("-o", "--out-dir", default=None, help=f"Carpeta de salida (por defecto: {DEFAULT_OUT_DIR})")
    p.add_argument("-l", "--lang", nargs="+", default=None,
                   help="Forzar idioma(s) en orden de prioridad (ej. -l es en). Por defecto: el original del vídeo")
    p.add_argument("-t", "--translate", default=None, help="Traducir a este idioma (ej. -t es)")
    p.add_argument("-f", "--formats", nargs="+", default=None, choices=VALID_FORMATS,
                   help="Formatos extra además de los dos .txt: " + ", ".join(VALID_FORMATS))
    p.add_argument("--json", action="store_true", help="Atajo para añadir el formato json")
    p.add_argument("--clean", action="store_true", default=None, help="Quitar [Music], ♪ y >> del texto")
    p.add_argument("--keep", dest="clean", action="store_false", help="Mantener el texto tal cual (por defecto)")
    p.add_argument("--folder-pattern", default=None, help="Patrón de carpeta: {title} {channel} {date} {id}")
    p.add_argument("--filename-pattern", default=None, help="Patrón de archivo: {title} {channel} {date} {id}")
    p.add_argument("--retry", type=int, default=None, help="Reintentos ante fallos de red (por defecto 3)")
    p.add_argument("--delay", type=float, default=None, help="Segundos de espera entre vídeos del lote")
    p.add_argument("--proxy", default=None, help="Proxy HTTP/HTTPS: http://usuario:clave@host:puerto")
    p.add_argument("--config", default=None, help=f"Archivo de configuración JSON (por defecto {CONFIG_PATH.name})")
    p.add_argument("-b", "--batch", help="Archivo de texto con un vídeo por línea")
    p.add_argument("--overwrite", action="store_true", help="En lote: rehacer también los vídeos ya extraídos")
    return p


def resolve_config(args: argparse.Namespace) -> Dict[str, Any]:
    """Valores por defecto < config.json < opciones de consola."""
    cfg = load_config(args.config)
    for key, value in (("lang", args.lang), ("translate", args.translate), ("clean", args.clean),
                       ("folder_pattern", args.folder_pattern), ("filename_pattern", args.filename_pattern),
                       ("retry", args.retry), ("delay", args.delay), ("proxy", args.proxy),
                       ("output_dir", args.out_dir)):
        if value is not None:
            cfg[key] = value
    if args.formats is not None:
        cfg["formats"] = normalize_formats(args.formats)
    if args.json:
        cfg["formats"] = normalize_formats(cfg["formats"] + ["json"])
    return cfg


def main():
    args = build_parser().parse_args()
    try:
        cfg = resolve_config(args)
    except ValueError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    set_proxy(cfg["proxy"] or None)
    out_dir = Path(cfg["output_dir"] or DEFAULT_OUT_DIR).resolve()

    if not args.url and not args.batch:
        interactive_mode(cfg, out_dir)
        return

    if args.batch:
        batch_file = Path(args.batch)
        if not batch_file.exists():
            print(f"[ERROR] No existe el archivo de lista: {batch_file}")
            sys.exit(1)
        urls = [l.strip() for l in batch_file.read_text(encoding="utf-8").splitlines()
                if l.strip() and not l.startswith("#")]
        print(f"Procesando {len(urls)} vídeos desde {batch_file.name}...")
        for i, u in enumerate(urls, 1):
            print(f"\n[{i}/{len(urls)}] {u}")
            try:
                if not args.overwrite and already_extracted(out_dir, extract_video_id(u)):
                    print("    = Ya extraído (usa --overwrite para rehacerlo)")
                    continue
                res = process_youtube_video(u, out_dir, **run_options(cfg))
                print(f"    ✓ '{res['title']}' ({res['total_snippets']} segmentos, {len(res['chapters'])} capítulos)")
                for w in res["warnings"]:
                    print(f"    [AVISO] {w}")
            except Exception as e:
                print(f"    ✗ Falló: {e}")
            if cfg["delay"] and i < len(urls):
                time.sleep(float(cfg["delay"]))
        return

    try:
        print_result(process_youtube_video(args.url, out_dir, **run_options(cfg)))
    except Exception as e:
        print(f"\n[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
