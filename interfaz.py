#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interfaz web local del Extractor de Transcripciones de YouTube.
Sin dependencias extra: servidor http de la librería estándar, solo accesible desde este equipo.
Uso: python interfaz.py   (o doble clic en INICIAR_INTERFAZ.bat)

Páginas (carpeta web/): index.html (transcribir + biblioteca), lector.html (modo lectura).
"""

import json
import os
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import extractor
from extractor import DEFAULT_OUT_DIR, VALID_FORMATS, load_config, process_youtube_video, run_options
from formatos import format_timestamp
from ytpage import set_proxy

WEB_DIR = (
    Path(sys._MEIPASS) / "web"
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parent / "web"
)
HOST = "127.0.0.1"
DEFAULT_PORT = 8765

STATIC = {  # ruta → (archivo en web/, tipo)
    "/": ("index.html", "text/html; charset=utf-8"),
    "/lector": ("lector.html", "text/html; charset=utf-8"),
    "/static/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
}

# Sufijo del archivo → clave. El orden importa (".md" va el último).
FILE_KINDS = [
    ("_CON_TIEMPOS.txt", "con_tiempos"), ("_SIN_TIEMPOS.txt", "sin_tiempos"),
    ("_DATOS.json", "json"), ("_DESCRIPCION.txt", "descripcion"),
    (".srt", "srt"), (".vtt", "vtt"), (".md", "md"),
]


def out_dir() -> Path:
    return Path(load_config().get("output_dir") or DEFAULT_OUT_DIR).resolve()


# ---------------------------------------------------------------- acceso seguro a archivos

def safe_folder(name: str) -> Optional[Path]:
    """Carpeta de vídeo dentro de la carpeta de salida; None si el nombre intenta salirse de ella."""
    base = out_dir()
    clean = Path(str(name)).name
    if not clean or clean in (".", "..") or clean != str(name):
        return None
    target = (base / clean).resolve()
    return target if target.parent == base and target.is_dir() else None


def safe_file(folder: str, name: str, sub: str = "") -> Optional[Path]:
    root = safe_folder(folder)
    if root is None or Path(str(name)).name != str(name) or not name:
        return None
    if sub:
        if sub != "capitulos":
            return None
        root = root / sub
    target = (root / name).resolve()
    return target if target.parent == root.resolve() and target.is_file() else None


# ---------------------------------------------------------------- biblioteca y lector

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


def library(query: str = "") -> List[Dict[str, Any]]:
    """Vídeos ya transcritos, el más reciente primero. Con `query`, busca en título, canal y texto."""
    base = out_dir()
    items = []
    if base.is_dir():
        for sub in base.iterdir():
            if sub.is_dir():
                info = describe_folder(sub)
                if info:
                    items.append(info)
    items.sort(key=lambda i: i["mtime"], reverse=True)
    q = query.strip().lower()
    if not q:
        return items
    results = []
    for info in items:
        text = (base / info["folder"] / info["files"]["sin_tiempos"]).read_text(encoding="utf-8", errors="replace") \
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

    times = {}
    for m in re.finditer(r"^## \[([\d:]+)\] (.+)$", timed, re.M):
        secs = 0
        for part in m.group(1).split(":"):
            secs = secs * 60 + int(part)
        times[m.group(2).strip()] = (m.group(1), secs)

    body = plain.split("=" * 70, 1)[-1]
    sections: List[Dict[str, Any]] = []
    current: Dict[str, Any] = {"title": None, "paragraphs": []}
    for block in re.split(r"\n\s*\n", body.strip()):
        block = block.strip()
        if block.startswith("## "):
            if current["paragraphs"] or current["title"]:
                sections.append(current)
            title = block[3:].strip()
            current = {"title": None if title.startswith("Transcripción Completa") else title, "paragraphs": []}
            if current["title"] and current["title"] in times:
                current["time"] = times[current["title"]][0]
                current["url"] = f"https://youtu.be/{video_id}?t={times[current['title']][1]}" if video_id else ""
        elif block:
            current["paragraphs"].append(block)
    if current["paragraphs"] or current["title"]:
        sections.append(current)

    words = sum(len(p.split()) for s in sections for p in s["paragraphs"])
    return {**{k: info[k] for k in ("folder", "title", "channel", "lang", "date", "duration", "url", "files")},
            "sections": sections, "words": words, "minutes": max(1, round(words / 230))}


# ---------------------------------------------------------------- servidor

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # sin ruido en consola

    def _send(self, status, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        try:
            self._get()
        except Exception as e:  # nunca dejar la conexión colgada
            self._json(500, {"error": f"Error interno: {e}"})

    def _get(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        arg = lambda k: q.get(k, [""])[0]  # noqa: E731

        if url.path in STATIC:
            name, ctype = STATIC[url.path]
            self._send(200, (WEB_DIR / name).read_bytes(), ctype)
        elif url.path == "/file":
            target = safe_file(arg("folder"), arg("name"), arg("sub"))
            if target is None:
                self._send(404, "No encontrado", "text/plain; charset=utf-8")
                return
            ctype = "application/json; charset=utf-8" if target.suffix == ".json" else "text/plain; charset=utf-8"
            self._send(200, target.read_bytes(), ctype)
        elif url.path == "/api/config":
            try:
                cfg = load_config()
            except ValueError as e:
                self._json(400, {"error": str(e)})
                return
            self._json(200, {"formats": cfg["formats"], "clean": cfg["clean"], "valid_formats": list(VALID_FORMATS)})
        elif url.path == "/api/library":
            self._json(200, {"items": library(arg("q"))})
        elif url.path == "/api/doc":
            folder = safe_folder(arg("folder"))
            doc = read_doc(folder) if folder else None
            if doc is None:
                self._json(404, {"error": "No se encontró esa transcripción."})
            else:
                self._json(200, doc)
        else:
            self._send(404, "No encontrado", "text/plain; charset=utf-8")

    def do_POST(self):
        # Exigir JSON obliga al navegador a hacer preflight CORS: otras webs no pueden llamar a esta API.
        if "application/json" not in self.headers.get("Content-Type", ""):
            self._json(415, {"error": "Se requiere application/json"})
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            self._json(400, {"error": "JSON no válido"})
            return
        try:
            if self.path == "/api/open-folder":
                self._open_folder(body)
            elif self.path == "/api/extract":
                self._extract(body)
            else:
                self._json(404, {"error": "No encontrado"})
        except Exception as e:
            self._json(500, {"error": f"Error interno: {e}"})

    def _open_folder(self, body):
        target = safe_folder(body.get("folder", "")) or out_dir()
        target.mkdir(parents=True, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(target)
        self._json(200, {"ok": True})

    def _extract(self, body):
        url = str(body.get("url", "")).strip()
        if not url:
            self._json(400, {"error": "Introduce un enlace de YouTube."})
            return
        try:
            cfg = load_config()
            if isinstance(body.get("formats"), list):
                cfg["formats"] = extractor.normalize_formats(body["formats"])
            if "clean" in body:
                cfg["clean"] = bool(body["clean"])
            set_proxy(cfg["proxy"])
            # Idioma: siempre el original del vídeo; la interfaz no traduce
            cfg["lang"], cfg["translate"] = None, None
            res = process_youtube_video(url, out_dir(), **run_options(cfg))
        except Exception as e:
            self._json(400, {"error": str(e)})
            return

        plain = res["files"]["sin_tiempos"].read_text(encoding="utf-8")
        total = res["duration_seconds"]
        has_hours = bool(total and total >= 3600) or bool(res["chapters"] and res["chapters"][-1]["start"] >= 3600)
        vid = res["video_id"]
        self._json(200, {
            "title": res["title"],
            "author": res["author"],
            "lang_desc": res["lang_desc"],
            "upload_date": res["upload_date"],
            "duration": format_timestamp(total, force_hours=has_hours) if total else "",
            "total_snippets": res["total_snippets"],
            "video_url": f"https://www.youtube.com/watch?v={vid}",
            "folder": res["folder"].name,
            "chapters": [{"time": format_timestamp(c["start"], force_hours=has_hours), "title": c["title"],
                          "url": f"https://youtu.be/{vid}?t={c['start']}"} for c in res["chapters"]],
            "files": {k: p.name for k, p in res["files"].items()},
            "chapter_files": res["chapter_files"],
            "warnings": res["warnings"],
            "preview": plain[:3000] + ("\n…" if len(plain) > 3000 else ""),
        })


def main():
    port = int(os.environ.get("EXTRACTOR_PORT", DEFAULT_PORT))
    try:
        server = ThreadingHTTPServer((HOST, port), Handler)
    except OSError:
        server = ThreadingHTTPServer((HOST, 0), Handler)  # puerto ocupado: usa uno libre
    url = f"http://{HOST}:{server.server_address[1]}/"
    print(f"Interfaz lista en {url}\nDeja esta ventana abierta mientras la uses. Ctrl+C para cerrar.")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")


if __name__ == "__main__":
    main()
