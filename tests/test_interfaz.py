"""Pruebas de la interfaz web local contra un servidor real en un puerto libre (sin internet)."""
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import extractor
import interfaz
from conftest import VIDEO_ID


@pytest.fixture
def server(tmp_path, monkeypatch, offline_video):
    salida = tmp_path / "salida"          # carpeta de salida; tmp_path (su padre) queda fuera de ella
    salida.mkdir()
    monkeypatch.setattr(interfaz, "out_dir", lambda: salida.resolve())
    monkeypatch.setattr(interfaz, "load_config", lambda: dict(extractor.DEFAULT_CONFIG, formats=["json"]))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), interfaz.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def call(base, path, body=None, content_type="application/json"):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": content_type} if body is not None else {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers.get("Content-Type", "")


def jcall(base, path, body=None):
    status, data, _ = call(base, path, body)
    return status, json.loads(data)


def extract(server, **extra):
    return jcall(server, "/api/extract", {"url": f"https://youtu.be/{VIDEO_ID}", **extra})


def test_pages_are_served(server):
    for path, marker in (("/", b"Extractor de Transcripciones"), ("/lector", b"Lector"), ("/static/estilo.css", b"--accent")):
        status, data, _ = call(server, path)
        assert status == 200 and marker in data
    assert call(server, "/web/index.html")[0] == 404 and call(server, "/interfaz.py")[0] == 404


def test_extract_returns_everything_the_page_needs(server, tmp_path):
    status, d = extract(server, formats=["md", "capitulos"], clean=True)
    assert status == 200
    assert d["title"] == "Curso de prueba" and d["folder"] == "Curso de prueba"
    assert d["upload_date"] == "2024-02-03" and d["duration"] == "01:00"
    assert [c["title"] for c in d["chapters"]] == ["Intro", "Enlaces", "Imágenes"]
    assert d["chapters"][1]["url"] == f"https://youtu.be/{VIDEO_ID}?t=20"
    assert set(d["files"]) == {"con_tiempos", "sin_tiempos", "md"} and len(d["chapter_files"]) == 3
    assert (tmp_path / "salida" / "Curso de prueba" / d["files"]["md"]).exists() and d["warnings"] == []


def test_extract_errors_are_reported_not_crashes(server):
    assert jcall(server, "/api/extract", {"url": ""})[0] == 400
    status, d = jcall(server, "/api/extract", {"url": "https://google.com/x"})
    assert status == 400 and "ID válido" in d["error"]
    assert extract(server, formats=["pdf"])[0] == 400


def test_post_requires_json(server):
    assert call(server, "/api/extract", {"url": "x"}, content_type="text/plain")[0] == 415
    assert call(server, "/api/open-folder", {}, content_type="application/x-www-form-urlencoded")[0] == 415


def test_files_are_only_served_from_inside_a_video_folder(server, tmp_path):
    _, d = extract(server, formats=["capitulos"])
    (tmp_path / "secreto.txt").write_text("fuera", encoding="utf-8")                       # fuera de la salida
    (tmp_path / "salida" / "suelto.txt").write_text("dentro pero sin carpeta", encoding="utf-8")
    q = lambda **kw: "/file?" + urllib.parse.urlencode(kw)  # noqa: E731

    assert call(server, q(folder=d["folder"], name=d["files"]["sin_tiempos"]))[0] == 200
    assert call(server, q(folder=d["folder"], name=d["chapter_files"][0], sub="capitulos"))[0] == 200
    for attack in (q(folder="..", name="secreto.txt"), q(folder=".", name="suelto.txt"),
                   q(folder=d["folder"], name="../../secreto.txt"), q(folder=d["folder"], name="..\\..\\secreto.txt"),
                   q(folder="../" + tmp_path.name, name="secreto.txt"), q(folder=str(tmp_path), name="secreto.txt"),
                   q(folder="salida", name="suelto.txt"),
                   q(folder=d["folder"], name=d["chapter_files"][0], sub="otra"),
                   q(folder="", name=""), q(folder=d["folder"], name="no-existe.txt")):
        assert call(server, attack)[0] == 404, attack


def test_library_lists_and_searches(server):
    assert jcall(server, "/api/library")[1] == {"items": []}
    extract(server, formats=["md"])
    items = jcall(server, "/api/library")[1]["items"]
    assert len(items) == 1
    item = items[0]
    assert item["title"] == "Curso de prueba" and item["channel"] == "Canal Test" and item["chapters"] == 3
    assert item["date"] == "2024-02-03" and {"con_tiempos", "sin_tiempos", "md"} <= set(item["files"])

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


def test_config_endpoint(server):
    status, cfg = jcall(server, "/api/config")
    assert status == 200 and cfg["formats"] == ["json"] and cfg["clean"] is False
    assert "capitulos" in cfg["valid_formats"]
