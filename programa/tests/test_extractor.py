"""Pruebas básicas del extractor. Las marcadas `live` necesitan conexión a YouTube."""
import pytest

from extractor import (
    extract_video_id,
    format_timestamp,
    sanitize_filename,
    build_text_versions,
    process_youtube_video,
    parse_description_chapters,
    get_video_chapters,
    pick_original_transcript,
    fetch_transcript_data,
)
from guardado import _fit_path_lengths, build_names


def test_extract_video_id():
    assert extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s&feature=share") == "dQw4w9WgXcQ"
    assert extract_video_id("https://youtu.be/dQw4w9WgXcQ?t=10") == "dQw4w9WgXcQ"
    assert extract_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_video_id("https://www.youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    with pytest.raises(ValueError):
        extract_video_id("https://google.com/not_youtube")


def test_format_timestamp():
    assert format_timestamp(8.0) == "00:08"
    assert format_timestamp(45.5) == "00:45"
    assert format_timestamp(125.0) == "02:05"
    assert format_timestamp(650.0) == "10:50"
    assert format_timestamp(3665.0) == "01:01:05"
    assert format_timestamp(45.0, force_hours=True) == "00:00:45"


def test_sanitize_filename():
    dirty = 'Video: ¿Cómo funciona? / "Prueba" * [100%] <Especial> | Final'
    clean = sanitize_filename(dirty)
    for char in r'\/*?:"<>|':
        assert char not in clean
    assert "Video ¿Cómo funciona Prueba" in clean


def test_build_text_versions():
    snippets = [
        {"start": 0.0, "duration": 5.0, "text": "Hola bienvenidos a este video de prueba."},
        {"start": 5.2, "duration": 4.0, "text": "Hoy vamos a analizar la actualidad."},
        {"start": 15.0, "duration": 5.0, "text": "Este es un párrafo completamente nuevo tras una pausa."},
    ]
    meta = {"title": "Vídeo de Test", "author": "Canal de Prueba"}
    with_times, without_times = build_text_versions(snippets, meta, "TEST1234567", "Español (es)")

    assert "[00:00] Hola bienvenidos a este video de prueba." in with_times
    assert "[00:05] Hoy vamos a analizar la actualidad." in with_times
    assert "[00:15] Este es un párrafo completamente nuevo" in with_times
    assert "[00:00]" not in without_times
    assert "Hola bienvenidos a este video de prueba. Hoy vamos a analizar la actualidad." in without_times
    assert "Este es un párrafo completamente nuevo tras una pausa." in without_times


def test_parse_description_chapters():
    desc = "#HTML\n\n⭐ TIME STAMPS ⭐\n#1 00:00:00 Intro 🌎\n      00:01:56 Setup\n#2  00:11:07 hyperlinks 👈\nfin"
    assert parse_description_chapters(desc) == [
        {"start": 0, "title": "Intro 🌎"},
        {"start": 116, "title": "Setup"},
        {"start": 667, "title": "hyperlinks 👈"},
    ]
    assert parse_description_chapters("0:00 a\n1:00 b") == []
    assert parse_description_chapters("0:10 a\n1:00 b\n2:00 c") == []
    assert parse_description_chapters("") == []


def test_build_text_versions_with_chapters():
    snippets = [
        {"start": 0.0, "duration": 5.0, "text": "Primera frase."},
        {"start": 5.0, "duration": 5.0, "text": "Segunda frase."},
        {"start": 20.0, "duration": 5.0, "text": "Tercera frase ya en otro capítulo."},
        {"start": 65.0, "duration": 5.0, "text": "Cuarta en el último."},
    ]
    chapters = [{"start": 0, "title": "Intro"}, {"start": 15, "title": "Medio"}, {"start": 60, "title": "Final"}]
    meta = {"title": "T", "author": "A"}
    con, sin = build_text_versions(snippets, meta, "TEST1234567", "es", chapters=chapters)

    assert "- Capítulos: 3" in con
    assert con.index("## [00:00] Intro") < con.index("[00:00] Primera") < con.index("## [00:15] Medio")
    assert con.index("[00:20] Tercera") < con.index("## [01:00] Final") < con.index("[01:05] Cuarta")
    assert sin.index("## Intro") < sin.index("Primera frase. Segunda frase.") < sin.index("## Medio")
    assert sin.index("Tercera") < sin.index("## Final") < sin.index("Cuarta")
    assert "[00:" not in sin

    con2, sin2 = build_text_versions(snippets, meta, "TEST1234567", "es")
    assert "## Transcripción con Marcas de Tiempo" in con2
    assert "## Transcripción Completa" in sin2 and "Capítulos" not in sin2


def test_chapters_before_first_chapter_get_inicio():
    snippets = [{"start": 0.0, "duration": 2.0, "text": "Hola."}, {"start": 30.0, "duration": 2.0, "text": "Adiós."}]
    con, _ = build_text_versions(snippets, {"title": "T", "author": "A"}, "TEST1234567", "es",
                                 chapters=[{"start": 20, "title": "Tema"}])
    assert "## [00:00] Inicio" in con and "## [00:20] Tema" in con


class _T:
    def __init__(self, code, generated):
        self.language_code, self.is_generated = code, generated


def test_pick_original_transcript():
    es_manual, en_manual, en_auto = _T("es-419", False), _T("en", False), _T("en", True)
    assert pick_original_transcript([es_manual, en_manual, en_auto]) is en_manual
    assert pick_original_transcript([es_manual, en_auto]) is en_auto
    assert pick_original_transcript([en_manual, es_manual]) is en_manual


# ------------------------------------------------------------------ con conexión a YouTube

@pytest.mark.live
def test_default_language_is_original():
    # Rick Astley tiene pistas manuales en es/de/ja/pt, pero el original es inglés
    _, code, _ = fetch_transcript_data("dQw4w9WgXcQ")
    assert code.split("-")[0] == "en"


@pytest.mark.live
def test_live_chapters_bro_code():
    chapters = get_video_chapters("HGTJBPNC-Gw")
    assert len(chapters) == 42
    assert chapters[0] == {"start": 0, "title": "1.Introduction to HTML"}
    assert chapters[1]["start"] == 116


@pytest.mark.live
def test_live_extraction_smoke(tmp_path):
    result = process_youtube_video(
        url_or_id="dQw4w9WgXcQ", output_dir=tmp_path, preferred_languages=["es", "en"], save_json=True)
    assert result["video_id"] == "dQw4w9WgXcQ"
    assert "Rick Astley" in result["author"]
    assert result["total_snippets"] > 0

    # Cada vídeo va en su propia carpeta con el título como nombre (recortado si la ruta sería demasiado larga
    # para Windows: la carpeta temporal de pytest ya es larga, así que se calcula igual que al guardar)
    assert result["folder"].parent == tmp_path
    folder_name, base = build_names(result, result["video_id"], "{title}", "[{channel}] {title}_{id}")
    expected_folder, _ = _fit_path_lengths(tmp_path, folder_name, base, result["video_id"])
    assert result["folder"].name == expected_folder
    assert expected_folder.startswith(sanitize_filename(result["title"], max_length=70)[:10])
    for key in ("con_tiempos", "sin_tiempos", "json"):
        assert result["files"][key].parent == result["folder"]
        assert result["files"][key].exists()

    content_times = result["files"]["con_tiempos"].read_text(encoding="utf-8")
    content_clean = result["files"]["sin_tiempos"].read_text(encoding="utf-8")
    assert len(content_times) > 100 and len(content_clean) > 100
    assert "[00:" in content_times
    assert "[00:" not in content_clean.split("## Transcripción Completa")[1]
