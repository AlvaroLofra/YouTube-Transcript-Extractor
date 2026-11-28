"""Pruebas de la interfaz web local contra un servidor real en un puerto libre (sin internet)."""
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import extractor
import interfaz
import lanzador
from conftest import VIDEO_ID


def make_server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), interfaz.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, thread, f"http://127.0.0.1:{httpd.server_address[1]}"


@pytest.fixture
def server(tmp_path, monkeypatch, offline_video):
    salida = tmp_path / "salida"          # carpeta de salida; tmp_path (su padre) queda fuera de ella
    salida.mkdir()
    monkeypatch.setattr(interfaz, "out_dir", lambda: salida.resolve())
    monkeypatch.setattr(interfaz, "load_config", lambda: dict(extractor.DEFAULT_CONFIG, formats=["json"]))
    monkeypatch.setattr(interfaz, "EXTRA_ROOTS", [])
    httpd, _, base = make_server()
    yield base
    httpd.shutdown()
    httpd.server_close()


def call(base, path, body=None, content_type="application/json", headers=None):
    hdrs = dict(headers or {})
    if body is not None:
        hdrs["Content-Type"] = content_type
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers=hdrs)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers.get("Content-Type", "")


def jcall(base, path, body=None):
    status, data, _ = call(base, path, body)
    return status, json.loads(data)


def wait_job(base, job_id, timeout=10):
    deadline = time.monotonic() + timeout
    while True:
        status, job = jcall(base, "/api/job?id=" + job_id)
        assert status == 200
        if job["state"] != "running":
            return job
        assert time.monotonic() < deadline, "la transcripción no termina"
        time.sleep(0.02)


def extract(server, **extra):
    """Lanza la transcripción y espera al resultado, como hace la página."""
    status, d = jcall(server, "/api/extract", {"url": f"https://youtu.be/{VIDEO_ID}", **extra})
    if status != 202:
        return status, d
    job = wait_job(server, d["job"])
    return (200, job["result"]) if job["state"] == "done" else (400, {"error": job["error"]})


def q(path, **kw):
    return path + "?" + urllib.parse.urlencode(kw)


# ------------------------------------------------------------------ páginas, seguridad básica

def test_pages_are_served(server):
    for path, marker in (("/", b"Transcriptor de v"), ("/lector", b"Lector"),
                         ("/static/estilo.css", b"--red:"), ("/static/comun.js", b"/api/ping")):
        status, data, _ = call(server, path)
        assert status == 200 and marker in data
    assert call(server, "/web/index.html")[0] == 404 and call(server, "/interfaz.py")[0] == 404


def test_foreign_host_is_rejected(server):
    """Protección contra DNS rebinding: una web ajena que apunte a 127.0.0.1 no puede usar la API."""
    evil = {"Host": "evil.example:80"}
    assert call(server, "/", headers=evil)[0] == 403
    assert call(server, "/api/library", headers=evil)[0] == 403
    assert call(server, "/api/shutdown", {}, headers=evil)[0] == 403
    port = server.rsplit(":", 1)[1]
    assert call(server, "/api/ping", headers={"Host": f"localhost:{port}"})[0] == 200


def test_post_requires_json(server):
    assert call(server, "/api/extract", {"url": "x"}, content_type="text/plain")[0] == 415
    assert call(server, "/api/open-folder", {}, content_type="application/x-www-form-urlencoded")[0] == 415


def test_config_endpoint(server, tmp_path):
    status, cfg = jcall(server, "/api/config")
    assert status == 200 and cfg["formats"] == ["json"] and cfg["clean"] is False
    assert "capitulos" in cfg["valid_formats"] and cfg["dest_path"] == str((tmp_path / "salida").resolve())


# ------------------------------------------------------------------ vista previa

def test_preview_shows_video_before_transcribing(server):
    status, p = jcall(server, q("/api/preview", url=f"https://www.youtube.com/watch?v={VIDEO_ID}"))
    assert status == 200
    assert p["title"] == "Curso de prueba" and p["author"] == "Canal Test" and p["duration"] == "01:00"
    assert p["upload_date"] == "2024-02-03" and p["views"] == 1234
    assert [c["time"] for c in p["chapters"]] == ["00:00", "00:20", "00:40"]
    assert p["transcript"] == {"ok": True, "lang_desc": "Spanish (es) [Manual]", "lang_code": "es"}
    assert p["embed_url"].endswith("/embed/" + VIDEO_ID) and p["existing"] is None

    extract(server)
    p = jcall(server, q("/api/preview", url=VIDEO_ID))[1]
    assert p["existing"]["folder"] == "Curso de prueba" and p["existing"]["root"] == 0

    status, err = jcall(server, q("/api/preview", url="https://google.com/x"))
    assert status == 400 and "ID válido" in err["error"]


def test_preview_of_video_without_subtitles(server, monkeypatch):
    monkeypatch.setattr(extractor, "original_transcript_info",
                        lambda vid, retries=3: {"ok": False,
                                                "error": "El vídeo tiene las transcripciones desactivadas"})
    p = jcall(server, q("/api/preview", url=VIDEO_ID))[1]
    assert p["transcript"]["ok"] is False and "desactivadas" in p["transcript"]["error"]
    assert p["title"] == "Curso de prueba"


# ------------------------------------------------------------------ transcribir (trabajo en segundo plano)

def test_extract_returns_everything_the_page_needs(server, tmp_path):
    status, d = extract(server, formats=["md", "capitulos"], clean=True)
    assert status == 200
    assert d["title"] == "Curso de prueba" and d["folder"] == "Curso de prueba" and d["root"] == 0
    assert d["upload_date"] == "2024-02-03" and d["duration"] == "01:00"
    assert [c["title"] for c in d["chapters"]] == ["Intro", "Enlaces", "Imágenes"]
    assert d["chapters"][1]["url"] == f"https://youtu.be/{VIDEO_ID}?t=20"
    assert set(d["files"]) == {"con_tiempos", "sin_tiempos", "md"} and len(d["chapter_files"]) == 3
    assert (tmp_path / "salida" / "Curso de prueba" / d["files"]["md"]).exists() and d["warnings"] == []


def test_job_reports_progress_while_running(server, monkeypatch):
    gate, real = threading.Event(), interfaz.process_youtube_video

    def slow(url, base, progress=None, **kw):
        progress(2, 4, "Descargando la transcripción")
        gate.wait(5)
        return real(url, base, progress=progress, **kw)

    monkeypatch.setattr(interfaz, "process_youtube_video", slow)
    status, d = jcall(server, "/api/extract", {"url": VIDEO_ID})
    assert status == 202
    time.sleep(0.1)
    job = jcall(server, "/api/job?id=" + d["job"])[1]
    assert job["state"] == "running" and job["step"] == 2 and job["total"] == 4
    assert job["label"] == "Descargando la transcripción" and interfaz.running_jobs() == 1
    gate.set()
    job = wait_job(server, d["job"])
    assert job["state"] == "done" and job["step"] == 4 and job["label"] == "¡Listo!"
    assert jcall(server, "/api/job?id=no-existe")[0] == 404


def test_extract_errors_are_reported_not_crashes(server, monkeypatch):
    assert jcall(server, "/api/extract", {"url": ""})[0] == 400
    status, d = jcall(server, "/api/extract", {"url": "https://google.com/x"})
    assert status == 400 and "ID válido" in d["error"]
    assert extract(server, formats=["pdf"])[0] == 400
    status, d = jcall(server, "/api/extract", {"url": VIDEO_ID, "dest": 7})          # destino inexistente:
    assert status == 400 and "carpeta de destino" in d["error"]                      # se rechaza sin crear trabajo

    def boom(*a, **k):
        raise RuntimeError("El vídeo no está disponible")
    monkeypatch.setattr(interfaz, "process_youtube_video", boom)
    status, d = extract(server)
    assert status == 400 and "no está disponible" in d["error"]                     # el error llega a la página


# ------------------------------------------------------------------ acceso a archivos y carpetas de destino

def test_files_are_only_served_from_inside_a_video_folder(server, tmp_path):
    _, d = extract(server, formats=["capitulos"])
    (tmp_path / "secreto.txt").write_text("fuera", encoding="utf-8")                       # fuera de la salida
    (tmp_path / "salida" / "suelto.txt").write_text("dentro pero sin carpeta", encoding="utf-8")

    assert call(server, q("/file", folder=d["folder"], name=d["files"]["sin_tiempos"]))[0] == 200
    assert call(server, q("/file", folder=d["folder"], name=d["chapter_files"][0], sub="capitulos"))[0] == 200
    for attack in (q("/file", folder="..", name="secreto.txt"), q("/file", folder=".", name="suelto.txt"),
                   q("/file", folder=d["folder"], name="../../secreto.txt"),
                   q("/file", folder=d["folder"], name="..\\..\\secreto.txt"),
                   q("/file", folder="../" + tmp_path.name, name="secreto.txt"),
                   q("/file", folder=str(tmp_path), name="secreto.txt"),
                   q("/file", folder="salida", name="suelto.txt"),
                   q("/file", folder=d["folder"], name=d["chapter_files"][0], sub="otra"),
                   q("/file", folder="", name=""), q("/file", folder=d["folder"], name="no-existe.txt"),
                   q("/file", folder=d["folder"], name=d["files"]["sin_tiempos"], root="1"),     # carpeta no elegida
                   q("/file", folder=d["folder"], name=d["files"]["sin_tiempos"], root="-1"),
                   q("/file", folder=d["folder"], name=d["files"]["sin_tiempos"], root="x")):
        assert call(server, attack)[0] == 404, attack


def test_chosen_folder_is_used_and_served(server, tmp_path, monkeypatch):
    otra = tmp_path / "otra carpeta"
    otra.mkdir()
    (tmp_path / "secreto.txt").write_text("fuera", encoding="utf-8")
    monkeypatch.setattr(interfaz, "choose_folder_dialog", lambda initial: str(otra))

    status, chosen = jcall(server, "/api/choose-folder", {})
    assert status == 200 and chosen == {"dest": 1, "path": str(otra.resolve())}
    assert jcall(server, "/api/choose-folder", {})[1]["dest"] == 1                  # la misma carpeta no se duplica

    status, d = extract(server, dest=1, formats=["capitulos"])
    assert status == 200 and d["root"] == 1 and d["path"] == str(otra.resolve() / "Curso de prueba")
    assert (otra / "Curso de prueba" / d["files"]["sin_tiempos"]).exists()
    assert not (tmp_path / "salida" / "Curso de prueba").exists()

    file_q = dict(folder=d["folder"], name=d["files"]["sin_tiempos"])
    assert call(server, q("/file", root=1, **file_q))[0] == 200
    assert call(server, q("/file", root=1, sub="capitulos", folder=d["folder"], name=d["chapter_files"][0]))[0] == 200
    assert call(server, q("/file", root=0, **file_q))[0] == 404
    assert call(server, q("/file", root=1, folder="..", name="secreto.txt"))[0] == 404
    assert jcall(server, q("/api/doc", root=1, folder=d["folder"]))[0] == 200
    assert jcall(server, q("/api/doc", root=0, folder=d["folder"]))[0] == 404
    items = jcall(server, "/api/library")[1]["items"]
    assert [(i["folder"], i["root"]) for i in items] == [("Curso de prueba", 1)]
    assert jcall(server, q("/api/preview", url=VIDEO_ID))[1]["existing"]["root"] == 1


def test_folder_dialog_cancel_and_busy(server, monkeypatch):
    monkeypatch.setattr(interfaz, "choose_folder_dialog", lambda initial: None)
    assert jcall(server, "/api/choose-folder", {}) == (200, {"cancelled": True})
    assert interfaz.EXTRA_ROOTS == []
    with interfaz.DIALOG_LOCK:                                                       # ya hay un selector abierto
        assert jcall(server, "/api/choose-folder", {})[0] == 409


# ------------------------------------------------------------------ biblioteca y lector

def test_library_lists_and_searches(server):
    assert jcall(server, "/api/library")[1] == {"items": []}
    extract(server, formats=["md"])
    items = jcall(server, "/api/library")[1]["items"]
    assert len(items) == 1
    item = items[0]
    assert item["title"] == "Curso de prueba" and item["channel"] == "Canal Test" and item["chapters"] == 3
    assert item["date"] == "2024-02-03" and {"con_tiempos", "sin_tiempos", "md"} <= set(item["files"])
    assert item["root"] == 0

    by_text = jcall(server, "/api/library?q=" + urllib.parse.quote("etiqueta"))[1]["items"]
    assert len(by_text) == 1 and "etiqueta" in by_text[0]["hits"][0]
    assert len(jcall(server, "/api/library?q=canal+test")[1]["items"]) == 1       # por canal
    assert jcall(server, "/api/library?q=zzzinexistente")[1]["items"] == []


def test_reader_document(server):
    _, d = extract(server)
    status, doc = jcall(server, "/api/doc?folder=" + urllib.parse.quote(d["folder"]))
    assert status == 200 and doc["minutes"] >= 1 and doc["words"] > 5
    assert [s["title"] for s in doc["sections"]] == ["Intro", "Enlaces", "Imágenes"]
    assert doc["sections"][1]["time"] == "00:20" and doc["sections"][1]["url"].endswith("?t=20")
    assert "Ahora los enlaces." in doc["sections"][1]["paragraphs"][0]
    assert jcall(server, "/api/doc?folder=..")[0] == 404 and jcall(server, "/api/doc?folder=nada")[0] == 404


def test_reader_document_without_chapters(server, monkeypatch):
    import ytpage
    from conftest import make_page
    monkeypatch.setattr(ytpage, "fetch_watch_page", lambda vid: make_page(chapters=[], description=""))
    _, d = extract(server)
    doc = jcall(server, "/api/doc?folder=" + urllib.parse.quote(d["folder"]))[1]
    assert len(doc["sections"]) == 1 and doc["sections"][0]["title"] is None


# ------------------------------------------------------------------ cierre, autocierre y lanzador

def test_shutdown_button_stops_the_server():
    httpd, thread, base = make_server()
    status, d = jcall(base, "/api/shutdown", {})
    assert status == 200 and "cerrado" in d["message"]
    thread.join(5)
    assert not thread.is_alive()
    httpd.server_close()


def test_watchdog_closes_idle_server_but_not_during_a_transcription(monkeypatch):
    httpd, thread, _ = make_server()
    busy = {"n": 1}
    monkeypatch.setattr(interfaz, "running_jobs", lambda: busy["n"])
    interfaz.touch()
    interfaz.watchdog(httpd, limit=0.2, every=0.05)
    time.sleep(0.5)
    assert thread.is_alive()                                                         # hay una transcripción en marcha
    busy["n"] = 0
    thread.join(3)
    assert not thread.is_alive()
    httpd.server_close()


def test_launcher_detects_a_running_instance(server, tmp_path, monkeypatch):
    port = int(server.rsplit(":", 1)[1])
    assert interfaz.APP_ID == lanzador.APP_ID
    assert jcall(server, "/api/ping")[1] == {"app": interfaz.APP_ID, "version": interfaz.__version__}
    assert lanzador.ping(port) is True

    closed = lanzador.free_port()
    assert isinstance(closed, int) and lanzador.ping(closed, timeout=0.3) is False

    port_file = tmp_path / ".puerto"
    port_file.write_text(json.dumps({"port": port, "pid": 1}), encoding="utf-8")
    monkeypatch.setattr(lanzador, "PORT_FILE", port_file)
    monkeypatch.setattr(lanzador, "DEFAULT_PORT", closed)
    assert lanzador.running_port() == port
    port_file.write_text("basura", encoding="utf-8")
    assert lanzador.running_port() is None


# ------------------------------------------------------------------ revisión de código 2026-11-28

def test_post_rejects_disguised_content_type_and_foreign_origin(server, monkeypatch):
    """Una web ajena no puede saltarse la exigencia de JSON ni enviar órdenes desde otro origen."""
    monkeypatch.setattr(interfaz, "choose_folder_dialog", lambda initial: None)
    port = server.rsplit(":", 1)[1]
    assert call(server, "/api/shutdown", {}, content_type="text/plain;x=application/json")[0] == 415
    assert call(server, "/api/shutdown", {}, headers={"Origin": "https://evil.example"})[0] == 403
    assert call(server, "/api/open-folder", {}, headers={"Origin": "null"})[0] == 403
    assert jcall(server, "/api/extract", [])[0] == 400                               # cuerpo que no es un objeto
    ok = call(server, "/api/choose-folder", {}, headers={"Origin": f"http://localhost:{port}"})[0]
    assert ok != 403


def test_launcher_ping_ignores_system_proxy(server, monkeypatch):
    """Con un proxy del sistema configurado, la comprobación local no debe salir por él."""
    port = int(server.rsplit(":", 1)[1])
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.setattr(urllib.request, "_opener", None)
    assert lanzador.ping(port) is True


def test_reader_links_duplicate_chapter_titles_to_their_own_time(server, monkeypatch):
    import ytpage
    from conftest import make_page
    chapters = [{"start": 0, "title": "Demo"}, {"start": 20, "title": "Pausa"}, {"start": 40, "title": "Demo"}]
    monkeypatch.setattr(ytpage, "fetch_watch_page", lambda vid: make_page(chapters=chapters))
    _, d = extract(server)
    doc = jcall(server, "/api/doc?folder=" + urllib.parse.quote(d["folder"]))[1]
    expected = [("Demo", "00:00"), ("Pausa", "00:20"), ("Demo", "00:40")]
    assert [(s["title"], s["time"]) for s in doc["sections"]] == expected


def test_favicon_is_served(server):
    status, data, ctype = call(server, "/favicon.ico")
    assert status == 200 and ctype == "image/x-icon" and data[:4] == b"\x00\x00\x01\x00"


def test_exe_mode_runs_the_interface_in_process(tmp_path, monkeypatch):
    """En el .exe no hay consola: la interfaz corre en el mismo proceso y la salida va a registro.log."""
    seen = {}

    def fake_main(argv):
        seen["argv"] = argv
        seen["port"] = os.environ["EXTRACTOR_PORT"]
        print("Interfaz lista")

    monkeypatch.setattr(interfaz, "main", fake_main)
    monkeypatch.setattr(lanzador, "LOG_FILE", tmp_path / "registro.log")
    monkeypatch.setattr(lanzador, "free_port", lambda: 54321)
    monkeypatch.delenv("EXTRACTOR_PORT", raising=False)
    assert lanzador.run_in_process(open_browser=False) == 0
    assert seen == {"argv": ["--auto-close", "--no-browser"], "port": "54321"}
    assert "Interfaz lista" in (tmp_path / "registro.log").read_text(encoding="utf-8")

    def broken(argv):
        raise OSError("puerto ocupado")
    monkeypatch.setattr(interfaz, "main", broken)
    monkeypatch.setattr(lanzador, "error_box", lambda msg: seen.setdefault("box", msg))
    assert lanzador.run_in_process() == 1
    assert "registro.log" in seen["box"]
    assert "puerto ocupado" in (tmp_path / "registro.log").read_text(encoding="utf-8")
