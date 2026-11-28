"""
Construcción de los formatos de salida a partir de los segmentos de la transcripción:
texto con/sin tiempos, Markdown, SRT, VTT y un archivo por capítulo. Sin red ni disco.
"""

import bisect
import json
import re
from typing import Any, Dict, List, Optional, Tuple

Snippet = Dict[str, Any]
Chapter = Dict[str, Any]
Section = Tuple[Optional[Chapter], List[Snippet]]

SENTENCE_END = (".", "?", "!", "…", '"', "”", "♪")


# Nombres que Windows reserva para dispositivos (da igual la extensión o las mayúsculas)
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in "123456789¹²³"}


def sanitize_filename(name: str, max_length: int = 100) -> str:
    """Elimina caracteres ilegales en Windows/Linux y evita los nombres reservados de Windows."""
    sanitized = re.sub(r'[\\/*?:"<>|\x00-\x1f\x7f]', "", name)
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length].rstrip()
    if sanitized.split(".")[0].strip().upper() in _RESERVED:
        sanitized = "_" + sanitized
    return sanitized or "video"


def format_timestamp(seconds: float, force_hours: bool = False) -> str:
    """Segundos → MM:SS o HH:MM:SS."""
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    if hours > 0 or force_hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def video_url(video_id: str, seconds: Optional[float] = None) -> str:
    """Enlace al vídeo; con `seconds`, al instante indicado."""
    if seconds is None:
        return f"https://www.youtube.com/watch?v={video_id}"
    return f"https://youtu.be/{video_id}?t={int(seconds)}"


# ---------------------------------------------------------------- limpieza opcional

_SOUND_TAG = re.compile(r"\[[^\[\]\n]{1,40}\]")          # [Music] [Música] [Applause] [♪♪]
_SPEAKER_MARK = re.compile(r"(?:&gt;|>){2,}\s*")         # >> cambio de hablante
_NOTES = re.compile(r"[♪♫]+")


def clean_text(text: str) -> str:
    text = _SOUND_TAG.sub(" ", text)
    text = _SPEAKER_MARK.sub("", text)
    text = _NOTES.sub(" ", text)
    text = re.sub(r"^-\s+", "", text.strip())
    return re.sub(r"\s+", " ", text).strip()


def clean_snippets(snippets: List[Snippet]) -> List[Snippet]:
    """Quita etiquetas de sonido ([Music]…), notas ♪ y marcas >>; descarta los segmentos que quedan vacíos."""
    cleaned = []
    for s in snippets:
        text = clean_text(s["text"])
        if text:
            cleaned.append({**s, "text": text})
    return cleaned


# ---------------------------------------------------------------- estructura

def normalize_chapters(chapters: List[Chapter]) -> List[Chapter]:
    ordered = sorted(chapters, key=lambda c: c["start"])
    if ordered and ordered[0]["start"] > 0:
        ordered.insert(0, {"start": 0, "title": "Inicio"})
    return ordered


def split_sections(snippets: List[Snippet], chapters: Optional[List[Chapter]]) -> List[Section]:
    """Reparte los segmentos por capítulo según su tiempo. Sin capítulos: una sección sin título."""
    if not chapters:
        return [(None, list(snippets))]
    ordered = normalize_chapters(chapters)
    starts = [c["start"] for c in ordered]
    buckets: List[List[Snippet]] = [[] for _ in ordered]
    for s in snippets:
        buckets[max(bisect.bisect_right(starts, s["start"]) - 1, 0)].append(s)
    return [(c, b) for c, b in zip(ordered, buckets, strict=True) if b]


def reading_sections(sections: List[Section]) -> List[Section]:
    """
    Versión para leer: si un capítulo acaba con una frase sin cerrar (subtítulos con puntuación),
    esa frase se pasa al capítulo siguiente, donde continúa. Con subtítulos automáticos (sin
    puntuación) no se toca nada. La versión con tiempos conserva siempre el corte exacto.
    """
    out = [(c, list(g)) for c, g in sections]
    for i in range(len(out) - 1):
        chapter, group = out[i]
        next_chapter, next_group = out[i + 1]
        if chapter is None or len(group) < 2 or group[-1]["text"].endswith(SENTENCE_END):
            continue
        cut = None
        for j in range(len(group) - 2, -1, -1):
            if group[j]["text"].endswith(SENTENCE_END):
                cut = j + 1
                break
        if cut is None:
            continue
        dangling = group[cut:]
        if len(dangling) > 3 or next_group[0]["start"] - dangling[0]["start"] > 8:
            continue
        out[i] = (chapter, group[:cut])
        out[i + 1] = (next_chapter, dangling + next_group)
    return out


def group_paragraphs(snippets: List[Snippet]) -> List[Tuple[float, str]]:
    """
    Agrupa frases en párrafos por pausas (> 2.8 s), longitud tras puntuación (> 45 palabras)
    o cortes suaves en subtítulos automáticos sin puntuación (pausa > 1.5 s con >= 60 palabras
    o tope de 120 palabras). Devuelve (inicio, texto).
    """
    paragraphs: List[Tuple[float, str]] = []
    current: List[str] = []
    current_start = 0.0
    word_count = 0
    last_end = snippets[0]["start"] if snippets else 0.0

    for s in snippets:
        pause = s["start"] - last_end
        should_break = (
            pause > 2.8
            or (word_count > 45 and current[-1].endswith((".", "?", "!")))
            or (word_count >= 60 and pause > 1.5)
            or word_count >= 120
        ) if current else False
        if should_break:
            paragraphs.append((current_start, " ".join(current)))
            current, current_start, word_count = [s["text"]], s["start"], len(s["text"].split())
        else:
            if not current:
                current_start = s["start"]
            current.append(s["text"])
            word_count += len(s["text"].split())
        last_end = s["start"] + s["duration"]

    if current:
        paragraphs.append((current_start, " ".join(current)))
    return paragraphs


# ---------------------------------------------------------------- textos

def _durations(snippets: List[Snippet], metadata: Dict[str, Any]) -> Tuple[float, bool]:
    approx = snippets[-1]["start"] + snippets[-1]["duration"] if snippets else 0
    total = metadata.get("duration_seconds") or approx
    return total, total >= 3600


def _header(metadata: Dict[str, Any], video_id: str, lang_desc: str, snippets: List[Snippet],
            chapters: Optional[List[Chapter]]) -> str:
    total, has_hours = _durations(snippets, metadata)
    duration_label = "Duración" if metadata.get("duration_seconds") else "Duración aproximada"
    return (
        f"# Transcripción de YouTube: {metadata['title']}\n"
        f"- Canal / Autor: {metadata['author']}\n"
        f"- URL del vídeo: {video_url(video_id)}\n"
        f"- Idioma: {lang_desc}\n"
        + (f"- Fecha de subida: {metadata['upload_date']}\n" if metadata.get("upload_date") else "")
        + f"- {duration_label}: {format_timestamp(total, force_hours=has_hours)}\n"
        + (f"- Capítulos: {len(chapters)}\n" if chapters else "")
        + f"{'=' * 70}\n\n"
    )


def build_text_versions(
    snippets: List[Snippet],
    metadata: Dict[str, Any],
    video_id: str,
    lang_desc: str,
    chapters: Optional[List[Chapter]] = None,
) -> Tuple[str, str]:
    """
    1. con_tiempos: línea a línea con [MM:SS] o [HH:MM:SS].
    2. sin_tiempos: texto continuo en párrafos.
    Con capítulos, ambas se dividen en secciones `## título`.
    """
    _, has_hours = _durations(snippets, metadata)
    header = _header(metadata, video_id, lang_desc, snippets, chapters)
    strict = split_sections(snippets, chapters)
    reading = reading_sections(strict)

    timed = [header, "" if chapters else "## Transcripción con Marcas de Tiempo\n\n"]
    for chapter, group in strict:
        if chapter:
            timed.append(f"## [{format_timestamp(chapter['start'], force_hours=has_hours)}] {chapter['title']}\n\n")
        for s in group:
            timed.append(f"[{format_timestamp(s['start'], force_hours=has_hours)}] {s['text']}\n")
        if chapter:
            timed.append("\n")

    plain = [header, "" if chapters else "## Transcripción Completa (Texto Continuo)\n\n"]
    for chapter, group in reading:
        if chapter:
            plain.append(f"## {chapter['title']}\n\n")
        for _, text in group_paragraphs(group):
            plain.append(f"{text}\n\n")

    return "".join(timed), "".join(plain)


def build_markdown(
    snippets: List[Snippet],
    metadata: Dict[str, Any],
    video_id: str,
    lang_desc: str,
    chapters: Optional[List[Chapter]] = None,
) -> str:
    """Markdown con frontmatter, índice de capítulos y enlaces de tiempo clicables."""
    total, has_hours = _durations(snippets, metadata)
    ts = lambda sec: format_timestamp(sec, force_hours=has_hours)  # noqa: E731
    front = [
        "---",
        f"title: {json.dumps(metadata['title'], ensure_ascii=False)}",
        f"channel: {json.dumps(metadata['author'], ensure_ascii=False)}",
        f"url: {video_url(video_id)}",
        f"video_id: {video_id}",
        f"language: {json.dumps(lang_desc, ensure_ascii=False)}",
    ]
    if metadata.get("upload_date"):
        front.append(f"upload_date: {metadata['upload_date']}")
    front.append(f"duration: {ts(total)}")
    if chapters:
        front.append(f"chapters: {len(chapters)}")
    front += ["---", ""]

    out = ["\n".join(front), f"# {metadata['title']}\n\n"]
    reading = reading_sections(split_sections(snippets, chapters))

    if chapters:
        out.append("## Índice\n\n")
        for c in normalize_chapters(chapters):
            out.append(f"- [{ts(c['start'])}]({video_url(video_id, c['start'])}) {c['title']}\n")
        out.append("\n")
    for chapter, group in reading:
        out.append(f"## {chapter['title']}\n\n" if chapter else "## Transcripción\n\n")
        for start, text in group_paragraphs(group):
            out.append(f"[{ts(start)}]({video_url(video_id, start)}) {text}\n\n")
    return "".join(out)


def build_chapter_files(
    snippets: List[Snippet],
    metadata: Dict[str, Any],
    chapters: Optional[List[Chapter]],
) -> List[Tuple[str, str]]:
    """Un texto por capítulo: [(nombre_de_archivo, contenido)]. Vacío si el vídeo no tiene capítulos."""
    if not chapters:
        return []
    _, has_hours = _durations(snippets, metadata)
    reading = reading_sections(split_sections(snippets, chapters))
    files = []
    for i, (chapter, group) in enumerate(reading, 1):
        body = "".join(f"{text}\n\n" for _, text in group_paragraphs(group))
        head = (
            f"# {chapter['title']}\n"
            f"- Vídeo: {metadata['title']} ({metadata['author']})\n"
            f"- Capítulo {i} de {len(reading)} · "
            f"empieza en {format_timestamp(chapter['start'], force_hours=has_hours)}\n"
            f"{'=' * 70}\n\n"
        )
        files.append((f"{i:02d} - {sanitize_filename(chapter['title'], 60)}.txt", head + body))
    return files


# ---------------------------------------------------------------- subtítulos

def _clock(seconds: float, sep: str) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def _cues(snippets: List[Snippet], sep: str) -> List[Tuple[str, str, str]]:
    cues = []
    for i, s in enumerate(snippets):
        end = max(s["start"] + s["duration"], s["start"] + 0.5)
        if i + 1 < len(snippets) and snippets[i + 1]["start"] > s["start"]:
            end = min(end, snippets[i + 1]["start"])  # sin solapes entre subtítulos
        cues.append((_clock(s["start"], sep), _clock(end, sep), s["text"]))
    return cues


def build_srt(snippets: List[Snippet]) -> str:
    return "".join(f"{i}\n{a} --> {b}\n{t}\n\n" for i, (a, b, t) in enumerate(_cues(snippets, ","), 1))


def build_vtt(snippets: List[Snippet]) -> str:
    return "WEBVTT\n\n" + "".join(f"{a} --> {b}\n{t}\n\n" for a, b, t in _cues(snippets, "."))
