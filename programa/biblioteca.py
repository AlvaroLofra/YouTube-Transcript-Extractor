"""
Biblioteca y modo lectura: leen del disco las transcripciones ya guardadas (sin red).
Lo usa interfaz.py; aquí no hay nada del servidor web.
"""

import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Sufijo del archivo → clave. El orden importa (".md" va el último).
FILE_KINDS = [
    ("_CON_TIEMPOS.txt", "con_tiempos"), ("_SIN_TIEMPOS.txt", "sin_tiempos"),
    ("_DATOS.json", "json"), ("_DESCRIPCION.txt", "descripcion"),
    (".docx", "docx"), (".srt", "srt"), (".vtt", "vtt"), (".md", "md"),
]

_TIMED_LINE_RE = re.compile(r"^\[([\d:]+)\]\s*(.+)$")


def fold_text(text: str) -> str:
    """Normaliza a minúsculas sin tildes ni diacríticos para búsquedas amigables en español."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _fold_with_map(text: str) -> Tuple[str, List[int]]:
    """Versión sin tildes junto con el índice de cada carácter en el texto original."""
    chars: List[str] = []
    idx_map: List[int] = []
    for orig_idx, ch in enumerate(text):
        for piece in unicodedata.normalize("NFD", ch.lower()):
            if unicodedata.category(piece) != "Mn":
                chars.append(piece)
                idx_map.append(orig_idx)
    return "".join(chars), idx_map


def _header_meta(text: str) -> Dict[str, str]:
    meta = {}
    head = text[:1500]
    m = re.match(r"# Transcripción de YouTube: (.*)", head)
    meta["title"] = m.group(1).strip() if m else ""
    labels = (("channel", r"Canal / Autor"), ("lang", r"Idioma"), ("date", r"Fecha de subida"),
              ("duration", r"Duración(?: aproximada)?"), ("chapters", r"Capítulos"), ("url", r"URL del vídeo"))
    for key, label in labels:
        m = re.search(rf"^- {label}: (.*)$", head, re.M)
        meta[key] = m.group(1).strip() if m else ""
    return meta


def _read_head(path: Path, chars: int = 1500) -> str:
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        return fh.read(chars)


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
    meta = _header_meta(_read_head(folder / files["con_tiempos"], 1500))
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


def _hits(text: str, q_folded: str, limit: int = 3) -> List[str]:
    if not q_folded:
        return []
    found: List[str] = []
    folded, idx_map = _fold_with_map(text)
    start = 0
    while len(found) < limit:
        i = folded.find(q_folded, start)
        if i < 0:
            break
        orig_start = idx_map[i]
        end_pos = min(i + len(q_folded) - 1, len(idx_map) - 1)
        orig_end = idx_map[end_pos] + 1
        snippet = text[max(0, orig_start - 70):orig_end + 70].replace("\n", " ")
        context = re.sub(r"\s*#{2,}\s*", " — ", snippet)
        found.append("…" + re.sub(r"\s+", " ", context).strip() + "…")
        start = i + len(q_folded)
    return found


def library(roots: Sequence[Path], query: str = "") -> List[Dict[str, Any]]:
    """
    Vídeos ya transcritos en las carpetas de destino (`roots`), el más reciente primero.
    Cada elemento lleva `root` (posición de su carpeta en `roots`). Con `query`, busca en título, canal y texto
    sin distinguir mayúsculas ni tildes.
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
    q = fold_text(query.strip())
    if not q:
        return items
    results = []
    for info in items:
        folder = Path(roots[info["root"]]) / info["folder"]
        text = (folder / info["files"]["sin_tiempos"]).read_text(encoding="utf-8", errors="replace") \
            if "sin_tiempos" in info["files"] else ""
        in_title = q in fold_text(info["title"]) or q in fold_text(info["channel"])
        hits = _hits(text.split("=" * 70, 1)[-1], q)
        if in_title or hits:
            results.append({**info, "hits": hits})
    return results


def _clock_to_seconds(code: str) -> int:
    secs = 0
    for part in code.split(":"):
        secs = secs * 60 + int(part)
    return secs


def _parse_timed_sections(timed_body: str, video_id: str) -> List[Dict[str, Any]]:
    sections: List[Dict[str, Any]] = []
    current: Dict[str, Any] = {"title": None, "lines": []}
    for raw_line in timed_body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("## "):
            if current["lines"] or current["title"]:
                sections.append(current)
            m_ch = re.match(r"^## \[([\d:]+)\] (.+)$", line)
            if m_ch:
                secs = _clock_to_seconds(m_ch.group(1))
                current = {
                    "title": m_ch.group(2).strip(),
                    "time": m_ch.group(1),
                    "url": f"https://youtu.be/{video_id}?t={secs}" if video_id else "",
                    "lines": [],
                }
            else:
                heading = line[3:].strip()
                current = {
                    "title": None if heading.startswith("Transcripción con Marcas") else heading,
                    "lines": [],
                }
            continue
        m_line = _TIMED_LINE_RE.match(line)
        if m_line:
            t_str, txt = m_line.group(1), m_line.group(2).strip()
            secs = _clock_to_seconds(t_str)
            current["lines"].append({
                "time": t_str,
                "seconds": secs,
                "url": f"https://youtu.be/{video_id}?t={secs}" if video_id else "",
                "text": txt,
            })
    if current["lines"] or current["title"]:
        sections.append(current)
    return sections


def read_doc(folder: Path) -> Optional[Dict[str, Any]]:
    """Documento para el modo lectura: secciones sin tiempos, con tiempos clicables y capítulos."""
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
        times.append((m.group(2).strip(), m.group(1), _clock_to_seconds(m.group(1))))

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

    timed_sections = _parse_timed_sections(timed.split("=" * 70, 1)[-1], video_id)
    words = sum(len(p.split()) for s in sections for p in s["paragraphs"])
    return {
        **{k: info[k] for k in ("folder", "title", "channel", "lang", "date", "duration", "url", "files")},
        "sections": sections,
        "timed_sections": timed_sections,
        "words": words,
        "minutes": max(1, round(words / 230)),
    }
