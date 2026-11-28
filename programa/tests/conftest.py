"""Fixtures compartidas: un vídeo falso completo (página + transcripción) para probar sin internet."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import extractor  # noqa: E402
import ytpage  # noqa: E402

VIDEO_ID = "AAAAAAAAAAA"

SNIPPETS = [
    {"start": 0.0, "duration": 4.0, "text": "[Music]"},
    {"start": 4.0, "duration": 4.0, "text": ">> Hola a todos."},
    {"start": 8.0, "duration": 4.0, "text": "Hoy empezamos con HTML."},
    {"start": 20.0, "duration": 4.0, "text": "Ahora los enlaces."},
    {"start": 24.0, "duration": 4.0, "text": "♪ Se hacen con la etiqueta a. ♪"},
    {"start": 45.0, "duration": 4.0, "text": "Y por último las imágenes."},
]

CHAPTERS = [
    {"start": 0, "title": "Intro"},
    {"start": 20, "title": "Enlaces"},
    {"start": 40, "title": "Imágenes"},
]


def make_page(chapters=CHAPTERS, description="Descripción con }; y llaves { raras"):
    """HTML mínimo con la misma forma que la página real de YouTube."""
    player = {
        "videoDetails": {"title": "Curso de prueba", "author": "Canal Test", "lengthSeconds": "60",
                         "viewCount": "1234", "shortDescription": description},
        "microformat": {"playerMicroformatRenderer": {"publishDate": "2024-02-03T00:00:00-08:00"}},
    }
    data = {"contents": {"panels": [
        {"chapterRenderer": {"title": {"simpleText": c["title"]}, "timeRangeStartMillis": c["start"] * 1000}}
        for c in chapters]}}
    return (f"<html><script>var ytInitialPlayerResponse = {json.dumps(player)};</script>"
            f"<script>var ytInitialData = {json.dumps(data)};</script></html>")


@pytest.fixture(autouse=True)
def no_real_windows(monkeypatch):
    """
    Ningún test abre ventanas reales: el selector de carpetas bloquearía la ejecución (en CI nadie puede
    cerrarlo) y abrir carpetas llenaría el escritorio. El test que necesite el selector lo simula él mismo.
    """
    import interfaz

    extractor.clear_preview_cache()

    def forbidden_dialog(initial):
        raise AssertionError("Un test ha intentado abrir el selector de carpetas real: simúlalo con monkeypatch.")

    monkeypatch.setattr(interfaz, "choose_folder_dialog", forbidden_dialog)
    monkeypatch.setattr(interfaz.os, "startfile", lambda path: None, raising=False)


@pytest.fixture
def offline_video(monkeypatch):
    """Sustituye todo lo que usa la red por datos locales."""
    monkeypatch.setattr(extractor, "get_video_metadata",
                        lambda vid: {"title": "Curso de prueba", "author": "Canal Test", "fallback": False})
    monkeypatch.setattr(extractor, "fetch_transcript_data",
                        lambda *a, **k: ("Spanish (es) [Manual]", "es", [dict(s) for s in SNIPPETS]))
    monkeypatch.setattr(ytpage, "fetch_watch_page", lambda vid: make_page())
    monkeypatch.setattr(extractor, "original_transcript_info",
                        lambda vid, retries=3: {"ok": True, "lang_desc": "Spanish (es) [Manual]", "lang_code": "es"})
    return VIDEO_ID
