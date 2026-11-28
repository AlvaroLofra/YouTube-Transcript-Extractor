#!/usr/bin/env python3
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

import concurrent.futures
import json
import os
import re
import sys
import tempfile
import threading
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
import guardado
from guardado import (  # noqa: F401  (re-exportados: API pública del proyecto)
    OUTPUT_SUFFIXES,
    _WIN_SAFE_PATH,
    _fit_path_lengths,
    _folder_videos,
    _read_head,
    _remove_previous_outputs,
    _resolve_folder,
    already_extracted,
    build_names,
    find_extracted,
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
VALID_FORMATS = ("md", "docx", "srt", "vtt", "json", "capitulos", "descripcion")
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
    "check_updates": True,                         # aviso discreto si hay versión nueva en Releases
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


_WRITABLE_DIRS: Dict[str, bool] = {}


def fallback_config_path() -> Path:
    """config.json en la carpeta del usuario, para cuando la del programa es de solo lectura."""
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "Transcriptor" / "config.json"
    return Path.home() / ".config" / "transcriptor" / "config.json"


def dir_is_writable(folder: Path) -> bool:
    """Si se puede escribir en `folder` (se comprueba una vez por carpeta y sesión)."""
    key = str(Path(folder).resolve())
    if key not in _WRITABLE_DIRS:
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            probe = Path(folder) / ".cfg_probe"
            probe.write_text("", encoding="utf-8")
            probe.unlink(missing_ok=True)
            _WRITABLE_DIRS[key] = True
        except OSError:
            _WRITABLE_DIRS[key] = False
    return _WRITABLE_DIRS[key]


def user_config_path() -> Path:
    """Dónde se guardan los Ajustes de la web: junto al programa o, si es de solo lectura, en la del usuario."""
    return CONFIG_PATH if dir_is_writable(CONFIG_PATH.parent) else fallback_config_path()


def _resolve_config_path(path: Optional[Path] = None) -> Path:
    """El mismo archivo en el que guarda la web; si aún no existe, el config.json junto al programa."""
    if path:
        return Path(path)
    target = user_config_path()
    return target if target.is_file() else CONFIG_PATH


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    """Valores por defecto + config.json (si existe). Las claves que empiezan por '_' son comentarios."""
    cfg = dict(DEFAULT_CONFIG)
    p = _resolve_config_path(path)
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
_URL_ID_RE = re.compile(r"(?:[?&]v=|^/v/|^/embed/|^/shorts/|^/live/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")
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


_TRACKS_CACHE: Dict[Tuple[str, Optional[str]], Tuple[float, List[Dict[str, Any]]]] = {}


def _tracks_from_available(available: List[Any]) -> List[Dict[str, Any]]:
    return [
        {
            "code": t.language_code,
            "language": t.language,
            "is_generated": bool(t.is_generated),
            "is_translatable": bool(getattr(t, "is_translatable", False)),
            "label": describe_transcript(t),
        }
        for t in available
    ]


def list_transcript_tracks(video_id: str, retries: int = 3) -> List[Dict[str, Any]]:
    """Lista las pistas de subtítulos disponibles del vídeo para el selector opcional. No lanza excepciones."""
    try:
        _, available = _list_transcripts(video_id, retries)
    except RuntimeError:
        return []
    return _tracks_from_available(available)


def original_transcript_info(video_id: str, retries: int = 3) -> Dict[str, Any]:
    """Para la vista previa: qué pista se usaría (idioma original), sin descargar el texto. No lanza excepciones."""
    try:
        _, available = _list_transcripts(video_id, retries)
    except RuntimeError as e:
        return {"ok": False, "error": str(e)}
    chosen = pick_original_transcript(available)
    key = (video_id, get_proxy())
    with _PREVIEW_CACHE_LOCK:
        _TRACKS_CACHE[key] = (time.monotonic(), _tracks_from_available(available))
    return {"ok": True, "lang_desc": describe_transcript(chosen), "lang_code": chosen.language_code}


# ---------------------------------------------------------------- nombres y guardado (delegados en guardado.py)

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
    """Guarda todos los formatos solicitados en una carpeta propia del vídeo."""
    return guardado.save_outputs(
        video_id=video_id, metadata=metadata, raw_snippets=raw_snippets, snippets=snippets,
        lang_desc=lang_desc, lang_code=lang_code, chapters=chapters, output_dir=output_dir,
        formats=formats, folder_pattern=folder_pattern, filename_pattern=filename_pattern,
        description=description, normalize_fn=normalize_formats,
    )


_PREVIEW_CACHE: Dict[Tuple[str, Optional[str]], Tuple[float, Dict[str, Any], Dict[str, Any]]] = {}
_PREVIEW_CACHE_LOCK = threading.Lock()
_PREVIEW_CACHE_TTL = 300.0  # 5 minutos: evita descargar dos veces la página entre vista previa y transcribir


def clear_preview_cache() -> None:
    """Vacía la caché en memoria de vistas previas (útil en tests o tras cambiar configuración)."""
    with _PREVIEW_CACHE_LOCK:
        _PREVIEW_CACHE.clear()
        _TRACKS_CACHE.clear()


def _cache_get(video_id: str) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    key = (video_id, get_proxy())
    now = time.monotonic()
    with _PREVIEW_CACHE_LOCK:
        entry = _PREVIEW_CACHE.get(key)
        if not entry:
            return None
        ts, meta, page = entry
        if now - ts > _PREVIEW_CACHE_TTL:
            del _PREVIEW_CACHE[key]
            return None
        return dict(meta), dict(page, chapters=list(page["chapters"]), warnings=list(page["warnings"]))


def _cache_put(video_id: str, metadata: Dict[str, Any], page: Dict[str, Any]) -> None:
    key = (video_id, get_proxy())
    now = time.monotonic()
    with _PREVIEW_CACHE_LOCK:
        if len(_PREVIEW_CACHE) >= 16:
            oldest = min(_PREVIEW_CACHE, key=lambda k: _PREVIEW_CACHE[k][0])
            del _PREVIEW_CACHE[oldest]
        _PREVIEW_CACHE[key] = (
            now,
            dict(metadata),
            dict(page, chapters=list(page["chapters"]), warnings=list(page["warnings"])),
        )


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
    cached = _cache_get(video_id)
    metadata: Dict[str, Any] = dict(cached[0]) if cached else dict(get_video_metadata(video_id))
    step(2)
    warnings: List[str] = []
    lang_desc, lang_code, raw_snippets = fetch_transcript_data(
        video_id=video_id, preferred_languages=preferred_languages, translate_to=translate_to, retries=retries,
        warnings=warnings)

    step(3)
    if cached:
        page = cached[1]
    else:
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
    proxy = get_proxy()

    def _run_with_proxy(fn, *args):
        with ytpage.proxy_context(proxy):
            return fn(*args)

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_meta = pool.submit(_run_with_proxy, get_video_metadata, video_id)
        f_html = pool.submit(_run_with_proxy, ytpage.fetch_watch_page, video_id)
        f_sub = pool.submit(_run_with_proxy, original_transcript_info, video_id, retries)
        metadata: Dict[str, Any] = dict(f_meta.result())
        page = ytpage.analyze_watch_page(f_html.result())
        transcript_info = f_sub.result()

    _merge_page_metadata(metadata, page)
    if not page["warnings"]:  # una lectura fallida no se guarda: al transcribir se vuelve a intentar
        _cache_put(video_id, metadata, page)
    tracks: List[Dict[str, Any]] = []
    with _PREVIEW_CACHE_LOCK:
        t_entry = _TRACKS_CACHE.get((video_id, proxy))
        if t_entry and time.monotonic() - t_entry[0] <= _PREVIEW_CACHE_TTL:
            tracks = list(t_entry[1])
    if not tracks and transcript_info.get("ok"):
        tracks = [{
            "code": transcript_info.get("lang_code", ""),
            "language": transcript_info.get("lang_desc", ""),
            "is_generated": "[Auto-generada]" in transcript_info.get("lang_desc", ""),
            "is_translatable": True,
            "label": transcript_info.get("lang_desc", ""),
        }]
    return {
        "video_id": video_id,
        "title": metadata["title"],
        "author": metadata["author"],
        "upload_date": metadata["upload_date"],
        "duration_seconds": metadata["duration_seconds"],
        "views": metadata["views"],
        "chapters": page["chapters"],
        "transcript": transcript_info,
        "tracks": tracks,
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

