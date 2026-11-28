#!/usr/bin/env python3
"""
Interfaz web local del Transcriptor de vídeos (para YouTube).
Sin dependencias extra: servidor http de la librería estándar, solo accesible desde este equipo.

Uso normal: doble clic en «Transcribir video de YouTube.bat» (raíz del proyecto), que llama a lanzador.py.
A mano: python interfaz.py [--no-browser] [--auto-close]
  --auto-close  se apaga solo tras EXTRACTOR_IDLE_SECONDS (900 por defecto) sin ninguna página abierta.

Páginas (carpeta web/): index.html (transcribir + biblioteca, con su lógica en index.js y paneles.js),
lector.html (modo lectura) y comun.js (utilidades compartidas).
Módulos de apoyo: biblioteca.py (biblioteca y lector) · destinos.py (carpetas seguras, ajustes, papelera y ZIP).
"""

import json
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, quote, urlparse

import biblioteca
import destinos
import extractor
import trabajos
import ytpage
from extractor import DEFAULT_OUT_DIR, VALID_FORMATS, load_config, process_youtube_video
from formatos import sanitize_filename
from version import __version__

WEB_DIR = (
    Path(sys._MEIPASS) / "web"
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parent / "web"
)
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
APP_ID = "extractor-transcripciones"
PORT_FILE = (
    Path(os.environ["EXTRACTOR_PORT_FILE"])
    if os.environ.get("EXTRACTOR_PORT_FILE")
    else extractor.APP_ROOT / ".puerto"
)
DEFAULT_IDLE_SECONDS = 15 * 60
JOB_TTL_SECONDS = 10 * 60
MAX_BODY_BYTES = 64 * 1024
MAX_BATCH_URLS = 20
_LANG_CODE_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")

STATIC = {  # ruta → (archivo en web/, tipo)
    "/": ("index.html", "text/html; charset=utf-8"),
    "/lector": ("lector.html", "text/html; charset=utf-8"),
    "/static/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
    "/static/comun.js": ("comun.js", "text/javascript; charset=utf-8"),
    "/static/index.js": ("index.js", "text/javascript; charset=utf-8"),
    "/static/paneles.js": ("paneles.js", "text/javascript; charset=utf-8"),
    "/favicon.ico": ("icono.ico", "image/x-icon"),
}

FILE_MIME = {
    ".json": "application/json; charset=utf-8",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def out_dir() -> Path:
    """Carpeta de destino por defecto: transcripciones/ (u output_dir de config.json)."""
    return Path(load_config().get("output_dir") or DEFAULT_OUT_DIR).resolve()


# ---------------------------------------------------------------- carpetas de destino (delegadas en destinos.py)

EXTRA_ROOTS: List[Path] = []
ROOTS_LOCK = threading.Lock()
DIALOG_LOCK = threading.Lock()
choose_folder_dialog = destinos.choose_folder_dialog


def roots() -> List[Path]:
    with ROOTS_LOCK:
        return [out_dir()] + list(EXTRA_ROOTS)


def root_dir(index: Any) -> Optional[Path]:
    try:
        i = int(index or 0)
    except (TypeError, ValueError):
        return None
    all_roots = roots()
    return all_roots[i] if 0 <= i < len(all_roots) else None


def register_root(path: Path) -> int:
    path = Path(path).resolve()
    with ROOTS_LOCK:
        all_roots = [out_dir()] + list(EXTRA_ROOTS)
        if path in all_roots:
            return all_roots.index(path)
        EXTRA_ROOTS.append(path)
        return len(all_roots)


def safe_folder(name: str, root: Any = 0) -> Optional[Path]:
    return destinos.safe_folder_in(roots(), name, root)


def safe_file(folder: str, name: str, sub: str = "", root: Any = 0) -> Optional[Path]:
    return destinos.safe_file_in(roots(), folder, name, sub, root)


# ---------------------------------------------------------------- actividad y autocierre

ACTIVITY = {"last": time.monotonic()}


def touch() -> None:
    ACTIVITY["last"] = time.monotonic()


def idle_seconds() -> float:
    return time.monotonic() - ACTIVITY["last"]


def watchdog(server: ThreadingHTTPServer, limit: float, every: float = 5.0) -> threading.Thread:
    """Apaga el servidor tras `limit` segundos sin peticiones (las páginas abiertas hacen ping cada 30 s)."""
    def loop():
        while True:
            time.sleep(every)
            if idle_seconds() > limit and not running_jobs():
                print(f"Sin uso durante {int(limit)} s: cerrando.", flush=True)
                server.shutdown()
                return
    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    return thread


# ---------------------------------------------------------------- trabajos (delegados en trabajos.py)

JOBS = trabajos.JOBS
JOBS_LOCK = trabajos.JOBS_LOCK
running_jobs = trabajos.running_jobs
result_payload = trabajos.result_payload
job_status = trabajos.job_status
cancel_job = trabajos.cancel_job


def start_job(url: str, cfg: Dict[str, Any], root: int) -> str:
    return trabajos.start_job(url, cfg, root_dir(root), root, process_fn=process_youtube_video)


def start_batch_job(urls: List[str], cfg: Dict[str, Any], root: int, skip_existing: bool = True) -> str:
    return trabajos.start_batch_job(
        urls, cfg, root_dir(root), root, process_fn=process_youtube_video, skip_existing=skip_existing,
    )


def preview_payload(url: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    return trabajos.preview_payload(url, cfg, roots())


def _validate_lang(value: Any) -> Optional[str]:
    if value is None or value == "":
        return None
    code = str(value).strip()
    if not _LANG_CODE_RE.match(code):
        raise ValueError(f"Código de idioma no válido: '{code}'.")
    return code


# ---------------------------------------------------------------- servidor

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # sin ruido en consola

    def _send(self, status, body, ctype="application/json; charset=utf-8", extra_headers=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, ensure_ascii=False))

    def _host_ok(self) -> bool:
        """Contra DNS rebinding: solo se atiende a peticiones dirigidas a esta máquina por su nombre local."""
        port = self.server.server_address[1]
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _origin_ok(self) -> bool:
        """Contra peticiones enviadas por otras webs (CSRF): si el navegador indica el origen, debe ser esta página."""
        origin = self.headers.get("Origin")
        port = self.server.server_address[1]
        return origin is None or origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def do_GET(self):
        if not self._host_ok():
            self._send(403, "Prohibido", "text/plain; charset=utf-8")
            return
        touch()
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
        elif url.path == "/api/ping":
            self._json(200, {"app": APP_ID, "version": __version__})
        elif url.path == "/file":
            target = safe_file(arg("folder"), arg("name"), arg("sub"), arg("root"))
            if target is None:
                self._send(404, "No encontrado", "text/plain; charset=utf-8")
                return
            ctype = FILE_MIME.get(target.suffix.lower(), "text/plain; charset=utf-8")
            hdrs = {}
            if arg("download") == "1" or target.suffix.lower() == ".docx":
                safe_dl = sanitize_filename(target.stem, 80) + target.suffix
                hdrs["Content-Disposition"] = (
                    f"attachment; filename=\"{safe_dl.encode('ascii', 'replace').decode('ascii')}\"; "
                    f"filename*=UTF-8''{quote(target.name)}"
                )
            self._send(200, target.read_bytes(), ctype, extra_headers=hdrs)
        elif url.path == "/api/download-zip":
            folder = safe_folder(arg("folder"), arg("root"))
            data = destinos.zip_video_folder(folder) if folder else None
            if data is None:
                self._send(404, "No encontrado", "text/plain; charset=utf-8")
                return
            zip_name = sanitize_filename(folder.name, 80) + ".zip"
            hdrs = {
                "Content-Disposition": (
                    f"attachment; filename=\"{zip_name.encode('ascii', 'replace').decode('ascii')}\"; "
                    f"filename*=UTF-8''{quote(zip_name)}"
                )
            }
            self._send(200, data, "application/zip", extra_headers=hdrs)
        elif url.path == "/api/config":
            try:
                cfg = load_config()
            except ValueError as e:
                self._json(400, {"error": str(e)})
                return
            self._json(200, {
                "formats": cfg["formats"],
                "clean": cfg["clean"],
                "valid_formats": list(VALID_FORMATS),
                "dest_path": str(out_dir()),
                "default_dest_path": str(DEFAULT_OUT_DIR.resolve()),
                "is_custom_default_dest": bool(cfg.get("output_dir")),
                "proxy_configured": bool(cfg.get("proxy")),
                "check_updates": bool(cfg.get("check_updates", True)),
                "version": __version__,
            })
        elif url.path == "/api/library":
            self._json(200, {"items": biblioteca.library(roots(), arg("q"))})
        elif url.path == "/api/doc":
            folder = safe_folder(arg("folder"), arg("root"))
            doc = biblioteca.read_doc(folder) if folder else None
            if doc is None:
                self._json(404, {"error": "No se encontró esa transcripción."})
            else:
                self._json(200, doc)
        elif url.path == "/api/preview":
            try:
                cfg = load_config()
                with ytpage.proxy_context(cfg["proxy"]):
                    self._json(200, preview_payload(arg("url").strip(), cfg))
            except ValueError as e:
                self._json(400, {"error": str(e)})
        elif url.path == "/api/job":
            status = job_status(arg("id"))
            if status is None:
                self._json(404, {"error": "Esa transcripción ya no está en curso."})
            else:
                self._json(200, status)
        elif url.path == "/api/check-update":
            try:
                cfg = load_config()
                proxy = cfg.get("proxy")
            except ValueError:
                proxy = None
            self._json(200, destinos.check_latest_release(__version__, proxy=proxy))
        else:
            self._send(404, "No encontrado", "text/plain; charset=utf-8")

    def do_POST(self):
        if not self._host_ok():
            self._send(403, "Prohibido", "text/plain; charset=utf-8")
            return
        touch()
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            self._json(415, {"error": "Se requiere application/json"})
            return
        if not self._origin_ok():
            self._json(403, {"error": "Origen no permitido"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._json(400, {"error": "Content-Length no válido"})
            return
        if length < 0:
            self._json(400, {"error": "Content-Length no válido"})
            return
        if length > MAX_BODY_BYTES:
            self._json(413, {"error": "Petición demasiado grande"})
            return
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            self._json(400, {"error": "JSON no válido"})
            return
        if not isinstance(body, dict):
            self._json(400, {"error": "JSON no válido"})
            return
        routes = {
            "/api/open-folder": self._open_folder,
            "/api/extract": self._extract,
            "/api/extract-batch": self._extract_batch,
            "/api/job/cancel": self._cancel_job,
            "/api/choose-folder": self._choose_folder,
            "/api/settings": self._save_settings,
            "/api/delete": self._delete_folder,
            "/api/shutdown": self._shutdown,
        }
        try:
            if self.path in routes:
                routes[self.path](body)
            else:
                self._json(404, {"error": "No encontrado"})
        except Exception as e:
            self._json(500, {"error": f"Error interno: {e}"})

    def _open_folder(self, body):
        target = safe_folder(body.get("folder", ""), body.get("root", 0)) or root_dir(body.get("root", 0)) or out_dir()
        destinos.open_in_file_manager(target, startfile_fn=getattr(os, "startfile", None))
        self._json(200, {"ok": True})

    def _choose_folder(self, body):
        if not DIALOG_LOCK.acquire(blocking=False):
            self._json(409, {"error": "Ya hay un selector de carpetas abierto (puede estar detrás de otra ventana)."})
            return
        try:
            current = root_dir(body.get("root", 0)) or out_dir()
            try:
                chosen = choose_folder_dialog(current if current.is_dir() else current.parent)
            except ImportError:
                self._json(400, {"error": "Tu Python no incluye tkinter, necesario para elegir carpeta. "
                                          "Puedes fijarla en programa/config.json (output_dir)."})
                return
        finally:
            DIALOG_LOCK.release()
        if not chosen:
            self._json(200, {"cancelled": True})
            return
        index = register_root(Path(chosen))
        self._json(200, {"dest": index, "path": str(root_dir(index))})

    def _save_settings(self, body):
        updates: Dict[str, Any] = {}
        for key in ("formats", "clean", "check_updates"):
            if key in body:
                updates[key] = body[key]
        if "proxy" in body:
            updates["proxy"] = body["proxy"]
        if body.get("reset_dest"):
            updates["output_dir"] = None
        elif "save_dest_root" in body:
            chosen = root_dir(body["save_dest_root"])
            if chosen is None:
                self._json(400, {"error": "Carpeta de destino no válida."})
                return
            updates["output_dir"] = str(chosen)
        if "output_dir" in body:
            self._json(400, {"error": "La carpeta de destino solo se puede elegir desde el selector nativo."})
            return
        try:
            saved = destinos.save_user_config(updates)
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        extractor.clear_preview_cache()
        self._json(200, {
            "ok": True,
            "formats": saved["formats"],
            "clean": saved["clean"],
            "dest_path": str(out_dir()),
            "is_custom_default_dest": bool(saved.get("output_dir")),
            "proxy_configured": bool(saved.get("proxy")),
            "check_updates": bool(saved.get("check_updates", True)),
        })

    def _delete_folder(self, body):
        folder = safe_folder(body.get("folder", ""), body.get("root", 0))
        if folder is None or not destinos.delete_video_folder(folder):
            self._json(404, {"error": "No se encontró esa transcripción."})
            return
        self._json(200, {"ok": True})

    def _prepare_extract_cfg(self, body: Dict[str, Any]) -> Dict[str, Any]:
        cfg = load_config()
        if isinstance(body.get("formats"), list):
            cfg["formats"] = extractor.normalize_formats(body["formats"])
        if "clean" in body:
            cfg["clean"] = bool(body["clean"])
        lang = _validate_lang(body.get("lang"))
        translate = _validate_lang(body.get("translate"))
        cfg["lang"] = [lang] if lang else None
        cfg["translate"] = translate
        return cfg

    def _extract(self, body):
        url = str(body.get("url", "")).strip()
        if not url:
            self._json(400, {"error": "Introduce un enlace de YouTube."})
            return
        root = body.get("dest", 0)
        try:
            cfg = self._prepare_extract_cfg(body)
            extractor.extract_video_id(url)             # enlace no válido: error inmediato, sin crear trabajo
            if root_dir(root) is None:
                raise ValueError("La carpeta de destino ya no está disponible: elígela otra vez.")
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        self._json(202, {"job": start_job(url, cfg, int(root or 0))})

    def _extract_batch(self, body):
        raw_urls = body.get("urls")
        if not isinstance(raw_urls, list) or not raw_urls:
            self._json(400, {"error": "Pega al menos un enlace de YouTube (uno por línea)."})
            return
        urls = [str(u).strip() for u in raw_urls if str(u).strip()]
        if not urls:
            self._json(400, {"error": "Pega al menos un enlace de YouTube (uno por línea)."})
            return
        if len(urls) > MAX_BATCH_URLS:
            self._json(400, {"error": f"Máximo {MAX_BATCH_URLS} vídeos por cola."})
            return
        root = body.get("dest", 0)
        try:
            cfg = self._prepare_extract_cfg(body)
            if root_dir(root) is None:
                raise ValueError("La carpeta de destino ya no está disponible: elígela otra vez.")
            deduped: List[str] = []
            seen_ids = set()
            for u in urls:
                vid = extractor.extract_video_id(u)
                if vid not in seen_ids:
                    seen_ids.add(vid)
                    deduped.append(u)
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        skip_existing = bool(body.get("skip_existing", True))
        self._json(202, {"job": start_batch_job(deduped, cfg, int(root or 0), skip_existing=skip_existing)})

    def _cancel_job(self, body):
        if not cancel_job(str(body.get("job", ""))):
            self._json(404, {"error": "No se pudo cancelar ese trabajo."})
            return
        self._json(200, {"ok": True})

    def _shutdown(self, body):
        self._json(200, {"ok": True, "message": "Programa cerrado. Ya puedes cerrar esta pestaña."})
        threading.Thread(target=self.server.shutdown, daemon=True).start()


# ---------------------------------------------------------------- arranque

def _write_port_file(port: int) -> None:
    try:
        PORT_FILE.write_text(json.dumps({"port": port, "pid": os.getpid()}), encoding="utf-8")
    except OSError:
        pass


def _remove_port_file(port: int) -> None:
    try:
        if json.loads(PORT_FILE.read_text(encoding="utf-8")).get("port") == port:
            PORT_FILE.unlink()
    except (OSError, ValueError):
        pass


def main(argv: Optional[List[str]] = None):
    argv = sys.argv[1:] if argv is None else argv
    port = int(os.environ.get("EXTRACTOR_PORT", DEFAULT_PORT))
    try:
        server = ThreadingHTTPServer((HOST, port), Handler)
    except OSError:
        server = ThreadingHTTPServer((HOST, 0), Handler)  # puerto ocupado: usa uno libre
    port = server.server_address[1]
    url = f"http://{HOST}:{port}/"
    _write_port_file(port)
    print(f"Interfaz lista en {url}", flush=True)
    if "--auto-close" in argv:
        limit = float(os.environ.get("EXTRACTOR_IDLE_SECONDS", DEFAULT_IDLE_SECONDS))
        watchdog(server, limit, every=min(5.0, max(limit / 5, 0.5)))
        print(f"Se cerrará sola tras {int(limit)} s sin ninguna página abierta.", flush=True)
    else:
        print("Deja esta ventana abierta mientras la uses. Ctrl+C para cerrar.", flush=True)
    if "--no-browser" not in argv:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        _remove_port_file(port)
        print("Cerrado.", flush=True)


if __name__ == "__main__":
    main()
