# -*- coding: utf-8 -*-
"""
Biblioteca y modo lectura: leen del disco las transcripciones ya guardadas (sin red).
Lo usa interfaz.py; aquí no hay nada del servidor web.
"""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# Sufijo del archivo → clave. El orden importa (".md" va el último).
FILE_KINDS = [
    ("_CON_TIEMPOS.txt", "con_tiempos"), ("_SIN_TIEMPOS.txt", "sin_tiempos"),
    ("_DATOS.json", "json"), ("_DESCRIPCION.txt", "descripcion"),
    (".srt", "srt"), (".vtt", "vtt"), (".md", "md"),
]


def _header_meta(text: str) -> Dict[str, str]:
    meta = {}
    head = text[:1500]
    m = re.match(r"# Transcripción de YouTube: (.*)", head)
    meta["title"] = m.group(1).strip() if m else ""
    for key, label in (("channel", r"Canal / Autor"), ("lang", r"Idioma"), ("date", r"Fecha de subida"),
                       ("duration", r"Duración(?: aproximada)?"), ("chapters", r"Capítulos"), ("url", r"URL del vídeo")):
        m = re.search(rf"^- {label}: (.*)$", head, re.M)
        meta[key] = m.group(1).strip() if m else ""
    return meta


def describe_folder(folder: Path) -> Optional[Dict[str, Any]]:
    files: Dict[str, str] = {}
    for f in folder.iterdir():
        if f.is_file():
            for suffix, kind in FILE_KINDS:
                if f.name.endswith(suffix):
                    files[kind] = f.name
                    break
    if "con_tiempos" not in files:
        return None
    meta = _header_meta((folder / files["con_tiempos"]).read_text(encoding="utf-8", errors="replace"))
    chapters_dir = folder / "capitulos"
    return {
        "folder": folder.name,
        "title": meta["title"] or folder.name,
        "channel": meta["channel"], "lang": meta["lang"], "date": meta["date"],
        "duration": meta["duration"], "url": meta["url"],
        "chapters": int(meta["chapters"]) if meta["chapters"].isdigit() else 0,
        "files": files,
        "chapter_files": sorted(p.name for p in chapters_dir.glob("*.txt")) if chapters_dir.is_dir() else [],
        "mtime": (folder / files["con_tiempos"]).stat().st_mtime,
    }


def _hits(text: str, q: str, limit: int = 3) -> List[str]:
    found, lowered, start = [], text.lower(), 0
    while len(found) < limit:
        i = lowered.find(q, start)
        if i < 0:
            break
        context = re.sub(r"\s*#{2,}\s*", " — ", text[max(0, i - 70):i + len(q) + 70].replace("\n", " "))
        found.append("…" + re.sub(r"\s+", " ", context).strip() + "…")
        start = i + len(q)
    return found


def library(roots: Sequence[Path], query: str = "") -> List[Dict[str, Any]]:
    """
    Vídeos ya transcritos en las carpetas de destino (`roots`), el más reciente primero.
    Cada elemento lleva `root` (posición de su carpeta en `roots`). Con `query`, busca en título, canal y texto.
    """
    items = []
    for index, base in enumerate(roots):
        try:
            subs = [s for s in Path(base).iterdir() if s.is_dir()] if Path(base).is_dir() else []
        except OSError:
            continue
        for sub in subs:
            try:
                info = describe_folder(sub)
            except OSError:  # carpeta sin permiso de lectura u otra cosa ajena al programa
                continue
            if info:
                items.append({**info, "root": index})
    items.sort(key=lambda i: i["mtime"], reverse=True)
    q = query.strip().lower()
    if not q:
        return items
    results = []
    for info in items:
        folder = Path(roots[info["root"]]) / info["folder"]
        text = (folder / info["files"]["sin_tiempos"]).read_text(encoding="utf-8", errors="replace") \
            if "sin_tiempos" in info["files"] else ""
        in_title = q in info["title"].lower() or q in info["channel"].lower()
        hits = _hits(text.split("=" * 70, 1)[-1], q)
        if in_title or hits:
            results.append({**info, "hits": hits})
    return results


def read_doc(folder: Path) -> Optional[Dict[str, Any]]:
    """Documento para el modo lectura: secciones y párrafos de la versión sin tiempos + capítulos."""
    info = describe_folder(folder)
    if not info or "sin_tiempos" not in info["files"]:
        return None
    plain = (folder / info["files"]["sin_tiempos"]).read_text(encoding="utf-8", errors="replace")
    timed = (folder / info["files"]["con_tiempos"]).read_text(encoding="utf-8", errors="replace")
    video_id = (re.search(r"v=([\w-]{11})", info["url"]) or [None, ""])[1]

    # Capítulos de la versión con tiempos, en orden: (título, "MM:SS", segundos). Se emparejan por posición,
    # no por título, porque dos capítulos pueden llamarse igual.
    times = []
    for m in re.finditer(r"^## \[([\d:]+)\] (.+)$", timed, re.M):
        secs = 0
        for part in m.group(1).split(":"):
            secs = secs * 60 + int(part)
        times.append((m.group(2).strip(), m.group(1), secs))

    def chapter_time(position: int, title: str):
        if position < len(times) and times[position][0] == title:
            return times[position][1:]
        return next((t[1:] for t in times if t[0] == title), None)

    body = plain.split("=" * 70, 1)[-1]
    sections: List[Dict[str, Any]] = []
    current: Dict[str, Any] = {"title": None, "paragraphs": []}
    position = 0
    for block in re.split(r"\n\s*\n", body.strip()):
        block = block.strip()
        if block.startswith("## "):
            if current["paragraphs"] or current["title"]:
                sections.append(current)
            title = block[3:].strip()
            current = {"title": None if title.startswith("Transcripción Completa") else title, "paragraphs": []}
            found = chapter_time(position, current["title"]) if current["title"] else None
            if current["title"]:
                position += 1
            if found:
                current["time"] = found[0]
                current["url"] = f"https://youtu.be/{video_id}?t={found[1]}" if video_id else ""
        elif block:
            current["paragraphs"].append(block)
    if current["paragraphs"] or current["title"]:
        sections.append(current)

    words = sum(len(p.split()) for s in sections for p in s["paragraphs"])
    return {**{k: info[k] for k in ("folder", "title", "channel", "lang", "date", "duration", "url", "files")},
            "sections": sections, "words": words, "minutes": max(1, round(words / 230))}
