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
Módulos: ytpage.py (página de YouTube) · formatos.py (formatos de salida) · cli.py (consola)
· interfaz.py + biblioteca.py (web local) · lanzador.py (arranque para el usuario final).
"""

import sys
import re
import json
import time
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any, Iterable, Callable
from urllib.parse import urlparse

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

# El código vive en programa/; los resultados, en transcripciones/ junto a programa/ (en la raíz del proyecto).
# En el .exe compilado, config.json y transcripciones/ van junto al .exe.
FROZEN = getattr(sys, "frozen", False)
APP_ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
PROJECT_ROOT = APP_ROOT if FROZEN else APP_ROOT.parent
CONFIG_PATH = APP_ROOT / "config.json"
DEFAULT_OUT_DIR = PROJECT_ROOT / "transcripciones"
VALID_FORMATS = ("md", "srt", "vtt", "json", "capitulos", "descripcion")
PROGRESS_STEPS = ("Leyendo datos del vídeo", "Descargando la transcripción", "Buscando capítulos", "Guardando archivos")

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

_YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")
_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")
# Tras el ID no puede seguir otro carácter válido de ID: así un ID con letras de más no se recorta en silencio
_URL_ID_RE = re.compile(r"(?:[?&]v=|^/v/|^/embed/|^/shorts/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")
_SHORT_ID_RE = re.compile(r"^/([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")      # youtu.be/<ID>


def extract_video_id(url_or_id: str) -> str:
    """
    Extrae el ID de 11 caracteres de cualquier formato de URL de YouTube.
    Soporta URLs estándar, acortadas (youtu.be), Shorts, incrustadas y IDs directos.
    """
    url_or_id = url_or_id.strip()
    if _ID_RE.fullmatch(url_or_id):
        return url_or_id
    parsed = urlparse(url_or_id if "://" in url_or_id else "https://" + url_or_id)
    host = (parsed.hostname or "").lower()
    if any(host == d or host.endswith("." + d) for d in _YOUTUBE_HOSTS):
        target = parsed.path if host == "youtu.be" else parsed.path + "?" + parsed.query
        match = (_SHORT_ID_RE if host == "youtu.be" else _URL_ID_RE).search(target)
        if match:
            return match.group(1)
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
    warnings: Optional[List[str]] = None,
) -> Tuple[str, str, List[Dict[str, Any]]]:
    """
    Obtiene los segmentos de la transcripción. Sin `preferred_languages`, el idioma original.
    Retorna (descripcion_idioma, codigo_idioma, snippets). Si se da `warnings`, añade ahí los avisos.
    """
    warnings = warnings if warnings is not None else []
    transcript_list, available = _list_transcripts(video_id, retries)

    if preferred_languages:
        try:
            transcript = transcript_list.find_transcript(preferred_languages)
        except NoTranscriptFound:
            transcript = pick_original_transcript(available)
            warnings.append(f"No hay subtítulos en {', '.join(preferred_languages)}: "
                            f"se usa el idioma original ({transcript.language_code}).")
    else:
        transcript = pick_original_transcript(available)

    if translate_to:
        if transcript.is_translatable:
            transcript = transcript.translate(translate_to)
        else:
            warnings.append(f"YouTube no permite traducir estos subtítulos a {translate_to}: se guardan sin traducir.")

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

    return describe_transcript(transcript), transcript.language_code, snippets


def describe_transcript(transcript: Any) -> str:
    return f"{transcript.language} ({transcript.language_code})" + (
        " [Auto-generada]" if transcript.is_generated else " [Manual]")


def _list_transcripts(video_id: str, retries: int = 3) -> Tuple[Any, List[Any]]:
    """Pistas de subtítulos del vídeo. Traduce los errores de la librería a mensajes claros (RuntimeError)."""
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
    return transcript_list, available


def original_transcript_info(video_id: str, retries: int = 3) -> Dict[str, Any]:
    """Para la vista previa: qué pista se usaría (idioma original), sin descargar el texto. No lanza excepciones."""
    try:
        _, available = _list_transcripts(video_id, retries)
    except RuntimeError as e:
        return {"ok": False, "error": str(e)}
    chosen = pick_original_transcript(available)
    return {"ok": True, "lang_desc": describe_transcript(chosen), "lang_code": chosen.language_code}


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


def find_extracted(output_dir: Path, video_id: str) -> Optional[Path]:
    """Carpeta donde ya se guardó este vídeo dentro de output_dir, o None."""
    output_dir = Path(output_dir)
    if not output_dir.is_dir():
        return None
    needle = f"v={video_id}\n"
    for sub in output_dir.iterdir():
        if sub.is_dir() and any(needle in h for h in _folder_videos(sub)):
            return sub
    return None


def already_extracted(output_dir: Path, video_id: str) -> bool:
    return find_extracted(output_dir, video_id) is not None


# Archivos que genera el programa: base + sufijo (el orden no importa). Los de capítulo, "NN - título.txt".
OUTPUT_SUFFIXES = ("_CON_TIEMPOS.txt", "_SIN_TIEMPOS.txt", "_DATOS.json", "_DESCRIPCION.txt", ".md", ".srt", ".vtt")
_CHAPTER_FILE_RE = re.compile(r"^\d{2,} - .+\.txt$")


def _remove_previous_outputs(folder: Path, video_id: str) -> None:
    """
    Al transcribir otra vez un vídeo, borra lo que se guardó la vez anterior (también capitulos/), para que
    no se mezclen versiones. Solo toca archivos con los nombres que genera el programa para ESE vídeo.
    """
    bases = []
    for f in folder.glob("*_CON_TIEMPOS.txt"):
        try:
            if f"v={video_id}\n" in f.read_text(encoding="utf-8")[:1200]:
                bases.append(f.name[:-len("_CON_TIEMPOS.txt")])
        except OSError:
            pass
    if not bases:
        return
    for base in bases:
        for suffix in OUTPUT_SUFFIXES:
            (folder / (base + suffix)).unlink(missing_ok=True)
    chapters_dir = folder / "capitulos"
    if chapters_dir.is_dir():
        for f in chapters_dir.iterdir():
            if f.is_file() and _CHAPTER_FILE_RE.match(f.name):
                f.unlink()
        if not any(chapters_dir.iterdir()):
            chapters_dir.rmdir()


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
    Si el vídeo ya estaba guardado en output_dir, se reutiliza su carpeta y se sustituyen sus archivos.
    """
    formats = set(normalize_formats(formats))
    folder_name, base = build_names(metadata, video_id, folder_pattern, filename_pattern)
    folder = find_extracted(output_dir, video_id) or _resolve_folder(output_dir, folder_name, video_id)
    folder.mkdir(parents=True, exist_ok=True)
    _remove_previous_outputs(folder, video_id)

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
    progress: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """
    Pipeline integral para un vídeo. `save_json=True` equivale a añadir "json" a `formats`.
    `progress(paso, total, texto)`, si se da, se llama al empezar cada uno de los PROGRESS_STEPS.
    """
    def step(n: int) -> None:
        if progress:
            progress(n, len(PROGRESS_STEPS), PROGRESS_STEPS[n - 1])

    chosen = normalize_formats(formats)
    if save_json and "json" not in chosen:
        chosen.append("json")

    step(1)
    video_id = extract_video_id(url_or_id)
    metadata: Dict[str, Any] = dict(get_video_metadata(video_id))
    step(2)
    warnings: List[str] = []
    lang_desc, lang_code, raw_snippets = fetch_transcript_data(
        video_id=video_id, preferred_languages=preferred_languages, translate_to=translate_to, retries=retries,
        warnings=warnings)

    step(3)
    page = ytpage.analyze_watch_page(ytpage.fetch_watch_page(video_id))
    _merge_page_metadata(metadata, page)
    chapters = page["chapters"]

    snippets = clean_snippets(raw_snippets) if clean else raw_snippets
    if not snippets:
        raise RuntimeError("Tras la limpieza no queda texto: desactiva la limpieza para este vídeo.")

    step(4)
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
        "warnings": warnings + page["warnings"],
    }


def _merge_page_metadata(metadata: Dict[str, Any], page: Dict[str, Any]) -> None:
    """Completa los metadatos de oEmbed con los de la página (fecha, duración, vistas; título si oEmbed falló)."""
    if metadata.pop("fallback", False) and page["title"]:
        metadata["title"], metadata["author"] = page["title"], page["author"] or metadata["author"]
    for key in ("upload_date", "duration_seconds", "views"):
        metadata[key] = page[key]


def preview_video(url_or_id: str, retries: int = 3) -> Dict[str, Any]:
    """
    Datos para enseñar el vídeo antes de transcribirlo: título, canal, fecha, duración, vistas, capítulos
    y qué subtítulos se usarían. No descarga el texto ni guarda nada.
    Solo lanza ValueError si el enlace no es de YouTube; un vídeo sin subtítulos se indica en `transcript`.
    """
    video_id = extract_video_id(url_or_id)
    metadata: Dict[str, Any] = dict(get_video_metadata(video_id))
    page = ytpage.analyze_watch_page(ytpage.fetch_watch_page(video_id))
    _merge_page_metadata(metadata, page)
    return {
        "video_id": video_id,
        "title": metadata["title"],
        "author": metadata["author"],
        "upload_date": metadata["upload_date"],
        "duration_seconds": metadata["duration_seconds"],
        "views": metadata["views"],
        "chapters": page["chapters"],
        "transcript": original_transcript_info(video_id, retries),
        "warnings": page["warnings"],
    }


def run_options(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Opciones de process_youtube_video a partir de la configuración."""
    return dict(
        preferred_languages=cfg["lang"], translate_to=cfg["translate"], formats=cfg["formats"],
        clean=cfg["clean"], folder_pattern=cfg["folder_pattern"], filename_pattern=cfg["filename_pattern"],
        retries=int(cfg["retry"]),
    )


# ---------------------------------------------------------------- consola y CLI
def build_parser():
    from cli import build_parser as _fn
    return _fn()


def resolve_config(args):
    from cli import resolve_config as _fn
    return _fn(args)


def print_result(res: Dict[str, Any]) -> None:
    from cli import print_result as _fn
    return _fn(res)


def interactive_mode(cfg: Dict[str, Any], out_dir: Path):
    from cli import interactive_mode as _fn
    return _fn(cfg, out_dir)


def get_clipboard_text() -> str:
    from cli import get_clipboard_text as _fn
    return _fn()


def main():
    from cli import main as _fn
    return _fn()


if __name__ == "__main__":
    main()

