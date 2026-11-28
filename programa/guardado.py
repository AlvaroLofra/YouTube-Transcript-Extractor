"""
Nombres de archivo/carpeta, detección de vídeos ya extraídos, protección de rutas largas en Windows
y guardado en disco de todos los formatos de salida.

Separado de extractor.py para mantener cada módulo acotado (D-13).
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from docx_export import build_docx
from formatos import (
    build_chapter_files,
    build_markdown,
    build_srt,
    build_text_versions,
    build_vtt,
    sanitize_filename,
)

# Archivos que genera el programa: base + sufijo (el orden no importa). Los de capítulo, "NN - título.txt".
OUTPUT_SUFFIXES = (
    "_CON_TIEMPOS.txt", "_SIN_TIEMPOS.txt", "_DATOS.json", "_DESCRIPCION.txt",
    ".md", ".docx", ".srt", ".vtt",
)
_CHAPTER_FILE_RE = re.compile(r"^\d{2,} - .+\.txt$")
_MAX_SUFFIX_LEN = max(len(s) for s in OUTPUT_SUFFIXES)
_WIN_SAFE_PATH = 240  # margen cómodo por debajo de MAX_PATH (260) en Windows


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


def _read_head(path: Path, chars: int = 1200) -> str:
    """Lee solo la cabecera de un archivo sin cargarlo entero en memoria."""
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        return fh.read(chars)


def _folder_videos(folder: Path) -> List[str]:
    """Cabeceras de las transcripciones guardadas en una carpeta (para saber de qué vídeo son)."""
    heads = []
    for f in folder.glob("*_CON_TIEMPOS.txt"):
        try:
            heads.append(_read_head(f, 1200))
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


def _fit_path_lengths(output_dir: Path, folder_name: str, base_name: str, video_id: str) -> Tuple[str, str]:
    """
    Evita superar el límite clásico de 260 caracteres en Windows cuando el usuario guarda en rutas largas
    (p. ej. OneDrive o Descargas). En rutas cortas no modifica nada.
    """
    out_len = len(str(Path(output_dir).resolve()))
    budget = _WIN_SAFE_PATH - out_len - _MAX_SUFFIX_LEN - 2
    if len(folder_name) + len(base_name) <= budget:
        return folder_name, base_name
    if budget < 24:
        return video_id, video_id
    max_folder = max(len(video_id), min(len(folder_name), budget // 2))
    max_base = max(len(video_id), budget - max_folder)

    def trim(name: str, limit: int, preserve_id: bool) -> str:
        if len(name) <= limit:
            return name
        suffix = f"_{video_id}" if preserve_id and name.endswith(f"_{video_id}") else ""
        cut = max(1, limit - len(suffix))
        head = name[:cut].rstrip(". _-")
        return (head + suffix).rstrip(". ") or video_id

    return trim(folder_name, max_folder, preserve_id=False), trim(base_name, max_base, preserve_id=True)


def _remove_previous_outputs(folder: Path, video_id: str) -> None:
    """
    Al transcribir otra vez un vídeo, borra lo que se guardó la vez anterior (también capitulos/), para que
    no se mezclen versiones. Solo toca archivos con los nombres que genera el programa para ESE vídeo.
    """
    bases = []
    for f in folder.glob("*_CON_TIEMPOS.txt"):
        try:
            if f"v={video_id}\n" in _read_head(f, 1200):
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
    normalize_fn: Any = None,
) -> Tuple[Path, Dict[str, Path], List[str]]:
    """
    Guarda todo en una carpeta propia del vídeo. `raw_snippets` va al JSON; `snippets` (limpios o no)
    a los demás formatos. Devuelve (carpeta, archivos, nombres de los archivos por capítulo).
    Si el vídeo ya estaba guardado en output_dir, se reutiliza su carpeta y se sustituyen sus archivos.
    """
    chosen = set(normalize_fn(formats) if normalize_fn else (str(f).lower() for f in formats))
    folder_name, base = build_names(metadata, video_id, folder_pattern, filename_pattern)
    folder_name, base = _fit_path_lengths(output_dir, folder_name, base, video_id)
    folder = find_extracted(output_dir, video_id) or _resolve_folder(output_dir, folder_name, video_id)
    if len(str(folder)) + len(base) + _MAX_SUFFIX_LEN + 1 > _WIN_SAFE_PATH:
        _, base = _fit_path_lengths(folder.parent, folder.name, base, video_id)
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
    if "md" in chosen:
        files["md"] = write(f"{base}.md", build_markdown(snippets, metadata, video_id, lang_desc, chapters))
    if "docx" in chosen:
        docx_path = folder / f"{base}.docx"
        docx_path.write_bytes(build_docx(snippets, metadata, video_id, lang_desc, chapters))
        files["docx"] = docx_path
    if "srt" in chosen:
        files["srt"] = write(f"{base}.srt", build_srt(snippets))
    if "vtt" in chosen:
        files["vtt"] = write(f"{base}.vtt", build_vtt(snippets))
    if "descripcion" in chosen and description:
        files["descripcion"] = write(f"{base}_DESCRIPCION.txt", description.strip() + "\n")
    if "json" in chosen:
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
    if "capitulos" in chosen:
        chapters_dir = folder / "capitulos"
        chapters_dir.mkdir(exist_ok=True)
        for name, content in build_chapter_files(snippets, metadata, chapters):
            (chapters_dir / name).write_text(content, encoding="utf-8")
            chapter_names.append(name)
    return folder, files, chapter_names
