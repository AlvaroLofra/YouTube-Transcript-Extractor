"""Pruebas que NO usan internet: páginas sintéticas, transcripciones falsas y archivos temporales."""
import json
import urllib.request

import pytest
from youtube_transcript_api import TranscriptsDisabled

import extractor
import formatos
import ytpage
from conftest import CHAPTERS, SNIPPETS, VIDEO_ID, make_page


# ------------------------------------------------------------------ página de YouTube

def test_analyze_page_reads_chapters_and_metadata():
    info = ytpage.analyze_watch_page(make_page())
    assert info["chapters"] == CHAPTERS
    assert info["upload_date"] == "2024-02-03"
    assert info["duration_seconds"] == 60
    assert info["views"] == 1234
    assert info["title"] == "Curso de prueba" and info["author"] == "Canal Test"
    assert "};" in info["description"]          # el JSON se lee entero aunque el texto tenga llaves
    assert info["warnings"] == []


def test_analyze_page_falls_back_to_description_chapters():
    desc = "Índice:\n0:00 Inicio\n1:30 Segundo\n3:00 Tercero"
    info = ytpage.analyze_watch_page(make_page(chapters=[], description=desc))
    assert [c["title"] for c in info["chapters"]] == ["Inicio", "Segundo", "Tercero"]
    assert info["chapters"][1]["start"] == 90


def test_analyze_page_warnings():
    empty = ytpage.analyze_watch_page("")
    assert empty["chapters"] == [] and "No se pudo leer la página" in empty["warnings"][0]
    changed = ytpage.analyze_watch_page("<html>nada conocido</html>")
    assert changed["chapters"] == [] and "cambiado" in changed["warnings"][0]


def test_proxy_is_used_for_requests(monkeypatch):
    seen = {}

    class FakeOpener:
        def open(self, req, timeout=None):
            seen["opened"] = True
            return "respuesta"

    def fake_build_opener(handler):
        seen["proxies"] = handler.proxies
        return FakeOpener()

    monkeypatch.setattr(urllib.request, "build_opener", fake_build_opener)
    ytpage.set_proxy("http://proxy.local:8080")
    try:
        assert ytpage.open_url(urllib.request.Request("https://example.com")) == "respuesta"
    finally:
        ytpage.set_proxy(None)
    assert seen["proxies"] == {"http": "http://proxy.local:8080", "https": "http://proxy.local:8080"}
    assert ytpage.get_proxy() is None


# ------------------------------------------------------------------ formatos

def test_clean_snippets_removes_noise_and_empty_segments():
    raw = [{"start": 0, "duration": 1, "text": t} for t in
           ["[Music]", ">> Hola", "♪ la la ♪", "[Aplausos] Gracias", "&gt;&gt; Adiós", "♪♪", "- Sí"]]
    assert [s["text"] for s in formatos.clean_snippets(raw)] == ["Hola", "la la", "Gracias", "Adiós", "Sí"]


def test_srt_and_vtt_have_no_overlaps():
    snips = [{"start": 0.0, "duration": 5.0, "text": "uno"}, {"start": 3.0, "duration": 2.0, "text": "dos"}]
    srt = formatos.build_srt(snips)
    assert srt.startswith("1\n00:00:00,000 --> 00:00:03,000\nuno\n\n2\n00:00:03,000 --> 00:00:05,000\ndos")
    vtt = formatos.build_vtt(snips)
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:03.000\nuno")


def test_markdown_has_frontmatter_index_and_time_links():
    meta = {"title": 'Curso "X"', "author": "Canal", "upload_date": "2024-02-03", "duration_seconds": 60}
    md = formatos.build_markdown(SNIPPETS, meta, VIDEO_ID, "es", CHAPTERS)
    assert md.startswith('---\ntitle: "Curso \\"X\\""\n')
    assert "upload_date: 2024-02-03" in md and "chapters: 3" in md
    assert f"- [00:20](https://youtu.be/{VIDEO_ID}?t=20) Enlaces" in md
    assert "## Índice" in md and "## Enlaces" in md


def test_chapter_files():
    meta = {"title": "T", "author": "A"}
    files = formatos.build_chapter_files(SNIPPETS, meta, CHAPTERS)
    assert [n for n, _ in files] == ["01 - Intro.txt", "02 - Enlaces.txt", "03 - Imágenes.txt"]
    assert "Capítulo 2 de 3" in files[1][1] and "Ahora los enlaces." in files[1][1]
    assert formatos.build_chapter_files(SNIPPETS, meta, []) == []


def test_reading_version_moves_unfinished_sentence_to_next_chapter():
    snips = [
        {"start": 0.0, "duration": 4.0, "text": "Primera frase."},
        {"start": 8.0, "duration": 4.0, "text": "Segunda frase."},
        {"start": 17.0, "duration": 3.0, "text": "y esta queda a medias"},
        {"start": 20.0, "duration": 4.0, "text": "continúa aquí."},
    ]
    chapters = [{"start": 0, "title": "A"}, {"start": 20, "title": "B"}]
    meta = {"title": "T", "author": "A"}
    con, sin = formatos.build_text_versions(snips, meta, VIDEO_ID, "es", chapters)
    assert sin.index("## B") < sin.index("y esta queda a medias continúa aquí.")   # lectura: la frase va junta
    assert con.index("y esta queda a medias") < con.index("## [00:20] B")           # con tiempos: corte exacto


def test_reading_version_only_moves_short_nearby_fragments():
    meta = {"title": "T", "author": "A"}
    chapters = [{"start": 0, "title": "A"}, {"start": 30, "title": "B"}]
    # Cola de 4 segmentos sin cerrar: demasiado larga para ser "la frase que continúa"
    long_tail = [{"start": 0.0, "duration": 2.0, "text": "Cerrada."}] + [
        {"start": 20.0 + i, "duration": 1.0, "text": f"suelto{i}"} for i in range(4)] + [
        {"start": 30.0, "duration": 2.0, "text": "otro tema."}]
    _, sin = formatos.build_text_versions(long_tail, meta, VIDEO_ID, "es", chapters)
    assert sin.index("suelto3") < sin.index("## B")
    # Cola corta pero a más de 8 s del siguiente capítulo: tampoco se mueve
    far = [{"start": 0.0, "duration": 2.0, "text": "Cerrada."}, {"start": 15.0, "duration": 2.0, "text": "abierta"},
           {"start": 30.0, "duration": 2.0, "text": "otro tema."}]
    _, sin = formatos.build_text_versions(far, meta, VIDEO_ID, "es", chapters)
    assert sin.index("abierta") < sin.index("## B")


def test_reading_version_leaves_unpunctuated_captions_alone():
    snips = [{"start": float(t), "duration": 3.0, "text": f"palabra{t}"} for t in (0, 5, 17, 20, 25)]
    chapters = [{"start": 0, "title": "A"}, {"start": 20, "title": "B"}]
    _, sin = formatos.build_text_versions(snips, {"title": "T", "author": "A"}, VIDEO_ID, "es", chapters)
    assert sin.index("palabra17") < sin.index("## B")


# ------------------------------------------------------------------ nombres y guardado

def test_build_names_patterns():
    meta = {"title": "Cómo: usar *esto*?", "author": "Canal/X", "upload_date": "2024-02-03"}
    assert extractor.build_names(meta, VIDEO_ID, "{title}", "[{channel}] {title}_{id}") == (
        "Cómo usar esto", f"[CanalX] Cómo usar esto_{VIDEO_ID}")
    assert extractor.build_names(meta, VIDEO_ID, "{date} - {title}", "{id}")[0] == "2024-02-03 - Cómo usar esto"
    assert extractor.build_names({"title": "Fin...", "author": "A"}, VIDEO_ID, "{title}", "{id}")[0] == "Fin"
    with pytest.raises(ValueError):
        extractor.build_names(meta, VIDEO_ID, "{inventado}", "{id}")


def test_process_offline_writes_everything(offline_video, tmp_path):
    res = extractor.process_youtube_video(
        VIDEO_ID, tmp_path, formats=["md", "srt", "vtt", "json", "capitulos", "descripcion"], clean=True)

    folder = tmp_path / "Curso de prueba"
    assert res["folder"] == folder
    assert set(res["files"]) == {"con_tiempos", "sin_tiempos", "md", "srt", "vtt", "json", "descripcion"}
    assert all(p.parent == folder and p.exists() for p in res["files"].values())
    assert len(res["chapter_files"]) == 3 and (folder / "capitulos" / "02 - Enlaces.txt").exists()
    assert res["warnings"] == [] and res["chapters"] == CHAPTERS

    con = res["files"]["con_tiempos"].read_text(encoding="utf-8")
    sin = res["files"]["sin_tiempos"].read_text(encoding="utf-8")
    assert "- Fecha de subida: 2024-02-03" in con and "- Duración: 01:00" in con
    assert "[Music]" not in con and "♪" not in sin and ">>" not in sin          # limpieza activada
    data = json.loads(res["files"]["json"].read_text(encoding="utf-8"))
    assert data["snippets"][0]["text"] == "[Music]"                              # el JSON conserva el original
    assert data["views"] == 1234 and len(data["chapters"]) == 3


def test_process_offline_default_keeps_text_and_only_two_txt(offline_video, tmp_path):
    res = extractor.process_youtube_video(VIDEO_ID, tmp_path)
    assert set(res["files"]) == {"con_tiempos", "sin_tiempos"}
    assert "[Music]" in res["files"]["con_tiempos"].read_text(encoding="utf-8")
    assert res["chapter_files"] == []


def test_same_title_different_video_gets_its_own_folder(offline_video, tmp_path):
    first = extractor.process_youtube_video("AAAAAAAAAAA", tmp_path)
    again = extractor.process_youtube_video("AAAAAAAAAAA", tmp_path)
    other = extractor.process_youtube_video("BBBBBBBBBBB", tmp_path)
    assert again["folder"] == first["folder"]
    assert other["folder"].name == "Curso de prueba (BBBBBBBBBBB)"
    assert extractor.already_extracted(tmp_path, "AAAAAAAAAAA") and extractor.already_extracted(tmp_path, "BBBBBBBBBBB")
    assert not extractor.already_extracted(tmp_path, "CCCCCCCCCCC")
    assert extractor.find_extracted(tmp_path, "BBBBBBBBBBB") == other["folder"]
    assert extractor.find_extracted(tmp_path, "CCCCCCCCCCC") is None
    assert extractor.find_extracted(tmp_path / "no-existe", "AAAAAAAAAAA") is None


def test_progress_steps_are_reported_in_order(offline_video, tmp_path):
    seen = []
    extractor.process_youtube_video(VIDEO_ID, tmp_path, progress=lambda *a: seen.append(a))
    assert seen == [(i, 4, label) for i, label in enumerate(extractor.PROGRESS_STEPS, 1)]


def test_preview_video_does_not_save_anything(offline_video, tmp_path):
    p = extractor.preview_video(f"https://youtu.be/{VIDEO_ID}")
    assert p["title"] == "Curso de prueba" and p["upload_date"] == "2024-02-03" and p["views"] == 1234
    assert p["chapters"] == CHAPTERS and p["transcript"]["ok"] and p["warnings"] == []
    with pytest.raises(ValueError):
        extractor.preview_video("https://google.com/x")


def test_results_go_next_to_the_program_folder():
    """El código vive en programa/; transcripciones/ queda en la carpeta principal del proyecto."""
    assert extractor.APP_ROOT.name == "programa" and extractor.CONFIG_PATH.parent == extractor.APP_ROOT
    assert extractor.DEFAULT_OUT_DIR == extractor.APP_ROOT.parent / "transcripciones"


def test_process_warns_when_page_unreadable(offline_video, tmp_path, monkeypatch):
    monkeypatch.setattr(ytpage, "fetch_watch_page", lambda vid: "")
    res = extractor.process_youtube_video(VIDEO_ID, tmp_path)
    assert res["chapters"] == [] and res["warnings"] and res["files"]["con_tiempos"].exists()


def test_title_falls_back_to_page_when_oembed_fails(offline_video, tmp_path, monkeypatch):
    monkeypatch.setattr(extractor, "get_video_metadata",
                        lambda vid: {"title": f"Video_{vid}", "author": "YouTube", "fallback": True})
    assert extractor.process_youtube_video(VIDEO_ID, tmp_path)["title"] == "Curso de prueba"


def test_empty_after_cleaning_is_an_error(offline_video, tmp_path, monkeypatch):
    monkeypatch.setattr(extractor, "fetch_transcript_data",
                        lambda *a, **k: ("es", "es", [{"start": 0, "duration": 1, "text": "[Music]"}]))
    with pytest.raises(RuntimeError, match="limpieza"):
        extractor.process_youtube_video(VIDEO_ID, tmp_path, clean=True)


# ------------------------------------------------------------------ transcripción (con API falsa)

class _Fetched:
    def __init__(self, texts):
        self.snippets = [type("S", (), {"start": i * 2.0, "duration": 2.0, "text": t})() for i, t in enumerate(texts)]


class _Tr:
    is_translatable = False

    def __init__(self, code, generated, texts=("hola", "mundo")):
        self.language_code, self.language, self.is_generated, self._texts = code, code.upper(), generated, texts

    def fetch(self):
        return _Fetched(self._texts)


class _TList(list):
    def find_transcript(self, langs):
        for t in self:
            if t.language_code in langs:
                return t
        raise extractor.NoTranscriptFound("x", langs, self)


class _Api:
    def __init__(self, transcripts=(), error=None):
        self.transcripts, self.error = _TList(transcripts), error

    def list(self, video_id):
        if self.error:
            raise self.error
        return self.transcripts


def test_fetch_uses_original_language_by_default(monkeypatch):
    api = _Api([_Tr("es-419", False), _Tr("en", False), _Tr("en", True)])
    monkeypatch.setattr(extractor, "_make_api", lambda: api)
    desc, code, snips = extractor.fetch_transcript_data(VIDEO_ID)
    assert code == "en" and "[Manual]" in desc and len(snips) == 2
    assert extractor.fetch_transcript_data(VIDEO_ID, preferred_languages=["es-419"])[1] == "es-419"


def test_fetch_maps_errors_to_friendly_messages(monkeypatch):
    monkeypatch.setattr(extractor, "_make_api", lambda: _Api(error=TranscriptsDisabled(VIDEO_ID)))
    with pytest.raises(RuntimeError, match="desactivadas"):
        extractor.fetch_transcript_data(VIDEO_ID)
    monkeypatch.setattr(extractor, "_make_api", lambda: _Api())
    with pytest.raises(RuntimeError, match="ninguna transcripción"):
        extractor.fetch_transcript_data(VIDEO_ID)


def test_original_transcript_info_for_preview(monkeypatch):
    api = _Api([_Tr("es-419", False), _Tr("en", True)])
    monkeypatch.setattr(extractor, "_make_api", lambda: api)
    info = extractor.original_transcript_info(VIDEO_ID)
    assert info == {"ok": True, "lang_desc": "EN (en) [Auto-generada]", "lang_code": "en"}
    monkeypatch.setattr(extractor, "_make_api", lambda: _Api(error=TranscriptsDisabled(VIDEO_ID)))
    info = extractor.original_transcript_info(VIDEO_ID)                              # no lanza: lo dice
    assert info["ok"] is False and "desactivadas" in info["error"]


def test_retries_network_errors_but_not_definitive_ones(monkeypatch):
    waits = []
    monkeypatch.setattr(extractor, "_sleep", waits.append)
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("red caída")
        return "ok"

    assert extractor._with_retries(flaky, retries=3) == "ok" and calls["n"] == 3 and waits == [1, 2]

    calls["n"] = 0

    def always_down():
        calls["n"] += 1
        raise ConnectionError("red caída")

    with pytest.raises(ConnectionError):
        extractor._with_retries(always_down, retries=2)
    assert calls["n"] == 3

    calls["n"] = 0

    def disabled():
        calls["n"] += 1
        raise TranscriptsDisabled(VIDEO_ID)

    with pytest.raises(TranscriptsDisabled):
        extractor._with_retries(disabled, retries=3)
    assert calls["n"] == 1


# ------------------------------------------------------------------ configuración y consola

def test_load_config_defaults_and_file(tmp_path):
    assert extractor.load_config(tmp_path / "no-existe.json") == extractor.DEFAULT_CONFIG | {"formats": ["json"]}
    cfg_file = tmp_path / "c.json"
    cfg_file.write_text(json.dumps({"_nota": "comentario", "lang": "es en", "formats": ["md", "srt"], "clean": True}),
                        encoding="utf-8")
    cfg = extractor.load_config(cfg_file)
    assert cfg["lang"] == ["es", "en"] and cfg["formats"] == ["md", "srt"] and cfg["clean"] is True


def test_example_config_is_valid_and_matches_defaults():
    example = extractor.CONFIG_PATH.parent / "config.ejemplo.json"
    assert extractor.load_config(example) == extractor.load_config(example.parent / "no-existe.json")


def test_load_config_rejects_bad_values(tmp_path):
    bad = tmp_path / "c.json"
    for content, message in (('{"formatos": 1}', "desconocidas"), ('{"formats": ["pdf"]}', "Formato desconocido"),
                             ("{no es json", "JSON válido")):
        bad.write_text(content, encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            extractor.load_config(bad)


def test_command_line_overrides_config(tmp_path):
    cfg_file = tmp_path / "c.json"
    cfg_file.write_text(json.dumps({"formats": ["md"], "clean": True, "retry": 5}), encoding="utf-8")
    parse = extractor.build_parser().parse_args

    cfg = extractor.resolve_config(parse(["x", "--config", str(cfg_file)]))
    assert cfg["formats"] == ["md"] and cfg["clean"] is True and cfg["retry"] == 5

    cfg = extractor.resolve_config(parse(["x", "--config", str(cfg_file), "-f", "srt", "vtt", "--keep", "--json",
                                          "--retry", "1", "--proxy", "http://p:1"]))
    assert cfg["formats"] == ["srt", "vtt", "json"] and cfg["clean"] is False
    assert cfg["retry"] == 1 and cfg["proxy"] == "http://p:1"


# ------------------------------------------------------------------ CLI, portapapeles y SOCKS

def test_cli_parser_clipboard_option():
    parser = extractor.build_parser()
    args = parser.parse_args(["--clipboard"])
    assert args.clipboard is True
    args_short = parser.parse_args(["-c"])
    assert args_short.clipboard is True


def test_cli_get_clipboard_text_returns_string():
    text = extractor.get_clipboard_text()
    assert isinstance(text, str)


def test_socks_proxy_configuration(monkeypatch):
    seen = {}

    class FakeOpener:
        def open(self, req, timeout=None):
            seen["opened"] = True
            return "ok"

    def fake_build_opener(handler):
        seen["handler"] = handler
        return FakeOpener()

    monkeypatch.setattr(urllib.request, "build_opener", fake_build_opener)
    ytpage.set_proxy("socks5://user:pass@proxy.socks:1080")
    try:
        res = ytpage.open_url(urllib.request.Request("https://example.com"))
        assert res == "ok"
    finally:
        ytpage.set_proxy(None)

    assert "handler" in seen
    # Handler debe ser de tipo SocksiPyHandler
    assert hasattr(seen["handler"], "args")
    args = seen["handler"].args
    assert args[1] == "proxy.socks" and args[2] == 1080 and args[4] == "user" and args[5] == "pass"


def test_cli_clipboard_detects_url(monkeypatch):
    import cli
    monkeypatch.setattr(cli, "get_clipboard_text", lambda: "https://www.youtube.com/watch?v=12345678901")
    called = {}

    def fake_process(url, out_dir, **kwargs):
        called["url"] = url
        return {
            "title": "Clip Test", "author": "Canal", "lang_desc": "es", "chapters": [],
            "folder": "test_folder", "files": {}, "chapter_files": [], "warnings": []
        }

    monkeypatch.setattr(extractor, "process_youtube_video", fake_process)
    monkeypatch.setattr(cli, "print_result", lambda res: None)
    monkeypatch.setattr("sys.argv", ["extractor.py", "--clipboard"])

    cli.main()
    assert called["url"] == "https://www.youtube.com/watch?v=12345678901"



# ------------------------------------------------------------------ revisión de código 2026-11-28

def test_extract_video_id_is_strict():
    """Solo enlaces de YouTube; un ID con caracteres de más no se recorta en silencio."""
    for good in ("https://m.youtube.com/watch?app=desktop&v=dQw4w9WgXcQ", "youtube.com/watch?v=dQw4w9WgXcQ",
                 "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ", "https://music.youtube.com/watch?v=dQw4w9WgXcQ"):
        assert extractor.extract_video_id(good) == "dQw4w9WgXcQ", good
    for bad in ("https://example.com/?dev=dQw4w9WgXcQ", "https://example.com/watch?v=dQw4w9WgXcQ",
                "https://www.youtube.com/watch?v=dQw4w9WgXcQx", "https://youtu.be/dQw4w9WgXcQxyz", "dQw4w9WgXcQx"):
        with pytest.raises(ValueError):
            extractor.extract_video_id(bad)


def test_requested_language_missing_uses_original_and_warns(monkeypatch):
    api = _Api([_Tr("es-419", False), _Tr("en", False), _Tr("en", True)])
    monkeypatch.setattr(extractor, "_make_api", lambda: api)
    warnings = []
    _, code, _ = extractor.fetch_transcript_data(VIDEO_ID, preferred_languages=["de"], warnings=warnings)
    assert code == "en"                                          # el original (manual en el idioma hablado)
    assert len(warnings) == 1 and "de" in warnings[0]


def test_sanitize_filename_avoids_windows_reserved_names_and_control_chars():
    assert formatos.sanitize_filename("Con") == "_Con"
    assert formatos.sanitize_filename("aux.txt") == "_aux.txt"
    assert formatos.sanitize_filename("COM1") == "_COM1"
    assert formatos.sanitize_filename("Concierto") == "Concierto"
    assert formatos.sanitize_filename("a\x00b\x07c\x1fd") == "abcd"


def test_page_chapters_use_one_list_without_duplicates():
    """Si la página trae los capítulos del autor y los automáticos, se usan solo los del autor."""
    def renderer(start, title):
        return {"chapterRenderer": {"title": {"simpleText": title}, "timeRangeStartMillis": start * 1000}}
    data = {"markersMap": [
        {"key": "AUTO_CHAPTERS", "value": {"chapters": [renderer(0, "Auto A"), renderer(30, "Auto B")]}},
        {"key": "DESCRIPTION_CHAPTERS", "value": {"chapters": [renderer(0, "Intro"), renderer(20, "Medio"),
                                                               renderer(20, "Medio")]}},
    ]}
    html = make_page(chapters=[]).replace('var ytInitialData = {"contents": {"panels": []}}',
                                          "var ytInitialData = " + json.dumps(data))
    expected = [{"start": 0, "title": "Intro"}, {"start": 20, "title": "Medio"}]
    assert ytpage.analyze_watch_page(html)["chapters"] == expected


def test_retranscribing_replaces_previous_files(offline_video, tmp_path, monkeypatch):
    first = extractor.process_youtube_video(VIDEO_ID, tmp_path, formats=["srt", "capitulos"])
    folder = first["folder"]
    (folder / "mis notas.txt").write_text("del usuario", encoding="utf-8")
    old_chapters = set((folder / "capitulos").iterdir())
    assert len(old_chapters) == 3

    other = [{"start": 0, "title": "Uno"}, {"start": 30, "title": "Dos"}]
    monkeypatch.setattr(ytpage, "fetch_watch_page", lambda vid: make_page(chapters=other))
    monkeypatch.setattr(extractor, "get_video_metadata",
                        lambda vid: {"title": "Curso renombrado", "author": "Canal Test", "fallback": False})
    again = extractor.process_youtube_video(VIDEO_ID, tmp_path, formats=["capitulos"])

    assert again["folder"] == folder                              # misma carpeta aunque cambie el título
    names = sorted(p.name for p in folder.iterdir() if p.is_file())
    assert names == sorted([again["files"]["con_tiempos"].name, again["files"]["sin_tiempos"].name, "mis notas.txt"])
    assert sorted(p.name for p in (folder / "capitulos").iterdir()) == ["01 - Uno.txt", "02 - Dos.txt"]


def test_batch_file_with_bom_comments_and_exit_code(offline_video, tmp_path, monkeypatch, capsys):
    import cli
    lista = tmp_path / "lista.txt"
    lista.write_text(f"{VIDEO_ID}\n   # comentario con espacios\nhttps://google.com/x\n", encoding="utf-8-sig")
    monkeypatch.setattr("sys.argv", ["extractor", "-b", str(lista), "-o", str(tmp_path / "out")])
    with pytest.raises(SystemExit) as end:
        cli.main()
    out = capsys.readouterr().out
    assert end.value.code == 1                                   # un vídeo falló
    assert "Procesando 2 vídeos" in out and "✓ 'Curso de prueba'" in out


# ------------------------------------------------------------------ mejoras v1.1 / v1.2 (sin red)

def test_extract_video_id_supports_live_urls():
    assert extractor.extract_video_id(f"https://www.youtube.com/live/{VIDEO_ID}") == VIDEO_ID
    assert extractor.extract_video_id(f"https://youtube.com/live/{VIDEO_ID}?si=abc") == VIDEO_ID
    with pytest.raises(ValueError):
        extractor.extract_video_id(f"https://www.youtube.com/live/{VIDEO_ID}extra")
    with pytest.raises(ValueError):
        extractor.extract_video_id(f"https://example.com/live/{VIDEO_ID}")


def test_long_windows_output_dir_trims_names_safely(offline_video, tmp_path):
    deep = tmp_path / ("carpeta_muy_larga_" * 6)
    folder, base = extractor._fit_path_lengths(
        deep,
        "Un título de vídeo extremadamente largo que superaría el límite clásico de rutas",
        f"[UnCanalConNombreLargo] Un título extremadamente largo_{VIDEO_ID}",
        VIDEO_ID,
    )
    max_file = len(str(deep.resolve())) + 1 + len(folder) + 1 + len(base) + len("_CON_TIEMPOS.txt")
    assert max_file <= extractor._WIN_SAFE_PATH
    assert base.endswith(f"_{VIDEO_ID}") or base == VIDEO_ID


def test_group_paragraphs_breaks_unpunctuated_auto_captions():
    # 260 palabras seguidas sin puntuación ni pausas largas (típico de subtítulos automáticos)
    snips = [{"start": i * 2.0, "duration": 2.0, "text": "palabra uno dos tres cuatro cinco seis siete ocho nueve"}
             for i in range(26)]
    paras = formatos.group_paragraphs(snips)
    assert len(paras) >= 2
    assert all(len(text.split()) <= 130 for _, text in paras)


def test_preview_cache_avoids_duplicate_watch_page_fetch(offline_video, tmp_path, monkeypatch):
    calls = {"page": 0, "meta": 0}
    orig_page = ytpage.fetch_watch_page
    orig_meta = extractor.get_video_metadata

    def counted_page(vid):
        calls["page"] += 1
        return orig_page(vid)

    def counted_meta(vid):
        calls["meta"] += 1
        return orig_meta(vid)

    monkeypatch.setattr(ytpage, "fetch_watch_page", counted_page)
    monkeypatch.setattr(extractor, "get_video_metadata", counted_meta)
    extractor.clear_preview_cache()

    extractor.preview_video(VIDEO_ID)
    extractor.process_youtube_video(VIDEO_ID, tmp_path)
    assert calls["page"] == 1 and calls["meta"] == 1

    extractor.clear_preview_cache()
    extractor.process_youtube_video(VIDEO_ID, tmp_path)
    assert calls["page"] == 2 and calls["meta"] == 2


def test_preview_cache_ignores_failed_page_read(offline_video, tmp_path, monkeypatch):
    """Si la vista previa no pudo leer la página, al transcribir se vuelve a intentar (no se pierden capítulos)."""
    calls = {"page": 0}
    orig_page = ytpage.fetch_watch_page

    def flaky_page(vid):
        calls["page"] += 1
        return "" if calls["page"] == 1 else orig_page(vid)

    monkeypatch.setattr(ytpage, "fetch_watch_page", flaky_page)
    extractor.clear_preview_cache()
    assert extractor.preview_video(VIDEO_ID)["warnings"]
    res = extractor.process_youtube_video(VIDEO_ID, tmp_path)
    assert calls["page"] == 2 and res["chapters"]
    extractor.clear_preview_cache()


def test_docx_export_builds_valid_ooxml_with_escaped_xml(offline_video, tmp_path, monkeypatch):
    import xml.etree.ElementTree as ET
    import zipfile

    monkeypatch.setattr(extractor, "get_video_metadata",
                        lambda vid: {"title": 'Curso <HTML> & "CSS" \x07🚀', "author": "A & B", "fallback": False})
    res = extractor.process_youtube_video(VIDEO_ID, tmp_path, formats=["docx"])
    docx_path = res["files"]["docx"]
    assert docx_path.exists() and docx_path.suffix == ".docx"

    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        assert {"[Content_Types].xml", "_rels/.rels", "word/styles.xml", "word/document.xml"} <= names
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)  # falla si el XML no está bien formado
    text = "".join(root.itertext())
    assert 'Curso <HTML> & "CSS"' in text and "A & B" in text
    assert "[00:20] Enlaces" in text and "Ahora los enlaces." in text


def test_accent_insensitive_search_in_library(offline_video, tmp_path):
    import biblioteca

    extractor.process_youtube_video(VIDEO_ID, tmp_path)
    hits_acc = biblioteca.library([tmp_path], "imagenes")
    assert len(hits_acc) == 1 and hits_acc[0]["hits"]
    assert "imágenes" in hits_acc[0]["hits"][0].lower()
    assert len(biblioteca.library([tmp_path], "IMÁGENES")) == 1


def test_winget_manifest_generator(tmp_path):
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parent.parent / "herramientas" / "winget" / "generar_manifiesto.py"
    spec = importlib.util.spec_from_file_location("generar_manifiesto", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    sha = "a" * 64
    out = mod.generate(sha, tmp_path)
    assert (out / f"{mod.PKG_ID}.yaml").is_file()
    inst = (out / f"{mod.PKG_ID}.installer.yaml").read_text(encoding="utf-8")
    assert sha.upper() in inst and "Transcriptor.exe" in inst
    with pytest.raises(ValueError):
        mod.generate("corto", tmp_path)
