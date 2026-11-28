#!/usr/bin/env python3
"""
Interfaz web local del Transcriptor de vídeos (para YouTube).
Sin dependencias extra: servidor http de la librería estándar, solo accesible desde este equipo.

Uso normal: doble clic en «Transcribir video de YouTube.bat» (raíz del proyecto), que llama a lanzador.py.
A mano: python interfaz.py [--no-browser] [--auto-close]
  --auto-close  se apaga solo tras EXTRACTOR_IDLE_SECONDS (900 por defecto) sin ninguna página abierta.

Páginas (carpeta web/): index.html (transcribir + biblioteca), lector.html (modo lectura), comun.js.
Biblioteca y lector: biblioteca.py.
"""

import json
import os
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import biblioteca
import extractor
from extractor import DEFAULT_OUT_DIR, VALID_FORMATS, load_config, process_youtube_video, run_options
from formatos import format_timestamp
from version import __version__
from ytpage import set_proxy

WEB_DIR = (
    Path(sys._MEIPASS) / "web"
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parent / "web"
)
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
APP_ID = "extractor-transcripciones"
PORT_FILE = extractor.APP_ROOT / ".puerto"     # lo lee lanzador.py para reutilizar una instancia abierta
DEFAULT_IDLE_SECONDS = 15 * 60
JOB_TTL_SECONDS = 10 * 60

STATIC = {  # ruta → (archivo en web/, tipo)
    "/": ("index.html", "text/html; charset=utf-8"),
    "/lector": ("lector.html", "text/html; charset=utf-8"),
    "/static/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
    "/static/comun.js": ("comun.js", "text/javascript; charset=utf-8"),
    "/favicon.ico": ("icono.ico", "image/x-icon"),
}


def out_dir() -> Path:
    """Carpeta de destino por defecto: transcripciones/ (u output_dir de config.json)."""
    return Path(load_config().get("output_dir") or DEFAULT_OUT_DIR).resolve()


# ---------------------------------------------------------------- carpetas de destino

# Carpetas elegidas en el selector nativo durante esta sesión. El navegador nunca envía rutas,
# solo la posición: 0 = carpeta por defecto, 1.. = estas. No se guardan al cerrar.
EXTRA_ROOTS: List[Path] = []
DIALOG_LOCK = threading.Lock()


def roots() -> List[Path]:
    return [out_dir()] + EXTRA_ROOTS


def root_dir(index: Any) -> Optional[Path]:
    try:
        i = int(index or 0)
    except (TypeError, ValueError):
        return None
    all_roots = roots()
    return all_roots[i] if 0 <= i < len(all_roots) else None


def register_root(path: Path) -> int:
    path = Path(path).resolve()
    all_roots = roots()
    if path in all_roots:
        return all_roots.index(path)
    EXTRA_ROOTS.append(path)
    return len(all_roots)


def _take_foreground(hwnd: int) -> None:
    """
    Windows no deja que un proceso en segundo plano (este servidor) se ponga delante con el foco.
    Uniendo un momento su entrada a la de la ventana activa (el navegador) sí puede. Sin efecto fuera de Windows.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
        user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
        for fn in (user32.SetForegroundWindow, user32.BringWindowToTop):
            fn.argtypes = [wintypes.HWND]
        front = user32.GetForegroundWindow()
        front_thread = user32.GetWindowThreadProcessId(front, None) if front else 0
        me = kernel32.GetCurrentThreadId()
        attached = bool(front_thread and front_thread != me and user32.AttachThreadInput(me, front_thread, True))
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(me, front_thread, False)
    except Exception:  # sin foco el selector sigue apareciendo encima; basta con hacer clic en él
        pass


def choose_folder_dialog(initial: Path) -> Optional[str]:
    """Selector de carpetas nativo de Windows (tkinter), delante del navegador y con el foco. None si se cancela."""
    import tkinter as tk
    from tkinter import filedialog

    win = tk.Tk()
    try:
        # Ventana dueña invisible (no oculta: una ventana oculta no puede recibir el foco).
        win.overrideredirect(True)
        # El diálogo sale junto a esta ventana
        win.geometry(f"1x1+{win.winfo_screenwidth() // 3}+{win.winfo_screenheight() // 5}")
        win.attributes("-alpha", 0.0)
        win.attributes("-topmost", True)
        win.update()
        _take_foreground(int(win.wm_frame(), 16))
        chosen = filedialog.askdirectory(parent=win, initialdir=str(initial), mustexist=False,
                                         title="Elige dónde guardar la transcripción")
    finally:
        win.destroy()
    return chosen or None


# ---------------------------------------------------------------- acceso seguro a archivos

def safe_folder(name: str, root: Any = 0) -> Optional[Path]:
    """Carpeta de vídeo dentro de una carpeta de destino; None si el nombre intenta salirse de ella."""
    base = root_dir(root)
    clean = Path(str(name)).name
    if base is None or not clean or clean in (".", "..") or clean != str(name):
        return None
    target = (base / clean).resolve()
    return target if target.parent == base and target.is_dir() else None


def safe_file(folder: str, name: str, sub: str = "", root: Any = 0) -> Optional[Path]:
    base = safe_folder(folder, root)
    if base is None or Path(str(name)).name != str(name) or not name:
        return None
    if sub:
        if sub != "capitulos":
            return None
        base = base / sub
    target = (base / name).resolve()
    return target if target.parent == base.resolve() and target.is_file() else None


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


# ---------------------------------------------------------------- transcripciones en segundo plano

JOBS: Dict[str, Dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


def running_jobs() -> int:
    with JOBS_LOCK:
        return sum(1 for j in JOBS.values() if j["state"] == "running")


def _chapters_payload(chapters, vid: str, has_hours: bool) -> List[Dict[str, Any]]:
    return [{"time": format_timestamp(c["start"], force_hours=has_hours), "start": c["start"], "title": c["title"],
             "url": f"https://youtu.be/{vid}?t={c['start']}"} for c in chapters]


def _has_hours(total, chapters) -> bool:
    return bool(total and total >= 3600) or bool(chapters and chapters[-1]["start"] >= 3600)


def result_payload(res: Dict[str, Any], root: int) -> Dict[str, Any]:
    plain = res["files"]["sin_tiempos"].read_text(encoding="utf-8")
    total, vid = res["duration_seconds"], res["video_id"]
    hours = _has_hours(total, res["chapters"])
    return {
        "title": res["title"],
        "author": res["author"],
        "lang_desc": res["lang_desc"],
        "upload_date": res["upload_date"],
        "duration": format_timestamp(total, force_hours=hours) if total else "",
        "total_snippets": res["total_snippets"],
        "video_url": f"https://www.youtube.com/watch?v={vid}",
        "folder": res["folder"].name,
        "root": root,
        "path": str(res["folder"]),
        "chapters": _chapters_payload(res["chapters"], vid, hours),
        "files": {k: p.name for k, p in res["files"].items()},
        "chapter_files": res["chapter_files"],
        "warnings": res["warnings"],
        "preview": plain[:3000] + ("\n…" if len(plain) > 3000 else ""),
    }


def start_job(url: str, cfg: Dict[str, Any], root: int) -> str:
    job_id = uuid.uuid4().hex
    total = len(extractor.PROGRESS_STEPS)
    job = {"state": "running", "step": 0, "total": total, "label": "Empezando…", "created": time.monotonic()}
    with JOBS_LOCK:
        for old in [k for k, j in JOBS.items() if j["state"] != "running"
                    and time.monotonic() - j["created"] > JOB_TTL_SECONDS]:
            del JOBS[old]
        JOBS[job_id] = job
    base = root_dir(root)

    def progress(step: int, steps: int, label: str) -> None:
        with JOBS_LOCK:
            job.update(step=step, total=steps, label=label)

    def run():
        try:
            res = process_youtube_video(url, base, progress=progress, **run_options(cfg))
            payload = result_payload(res, root)
            with JOBS_LOCK:
                job.update(state="done", step=total, label="¡Listo!", result=payload)
        except Exception as e:  # el error llega a la página, no a la consola
            with JOBS_LOCK:
                job.update(state="error", error=str(e))

    threading.Thread(target=run, daemon=True).start()
    return job_id


def job_status(job_id: str) -> Optional[Dict[str, Any]]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return {k: v for k, v in job.items() if k != "created"} if job else None


def preview_payload(url: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    info = extractor.preview_video(url, retries=int(cfg["retry"]))
    vid, total = info["video_id"], info["duration_seconds"]
    hours = _has_hours(total, info["chapters"])
    existing = None
    for index, base in enumerate(roots()):
        found = extractor.find_extracted(base, vid)
        if found:
            existing = {"folder": found.name, "root": index, "path": str(found)}
            break
    return {
        "video_id": vid,
        "title": info["title"],
        "author": info["author"],
        "upload_date": info["upload_date"],
        "duration": format_timestamp(total, force_hours=hours) if total else "",
        "duration_seconds": total,
        "views": info["views"],
        "chapters": _chapters_payload(info["chapters"], vid, hours),
        "transcript": info["transcript"],
        "warnings": info["warnings"],
        "video_url": f"https://www.youtube.com/watch?v={vid}",
        "embed_url": f"https://www.youtube-nocookie.com/embed/{vid}",
        "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        "existing": existing,
    }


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
            ctype = "application/json; charset=utf-8" if target.suffix == ".json" else "text/plain; charset=utf-8"
            self._send(200, target.read_bytes(), ctype)
        elif url.path == "/api/config":
            try:
                cfg = load_config()
            except ValueError as e:
                self._json(400, {"error": str(e)})
                return
            self._json(200, {"formats": cfg["formats"], "clean": cfg["clean"], "valid_formats": list(VALID_FORMATS),
                             "dest_path": str(out_dir()), "version": __version__})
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
                set_proxy(cfg["proxy"])
                self._json(200, preview_payload(arg("url").strip(), cfg))
            except ValueError as e:
                self._json(400, {"error": str(e)})
        elif url.path == "/api/job":
            status = job_status(arg("id"))
            if status is None:
                self._json(404, {"error": "Esa transcripción ya no está en curso."})
            else:
                self._json(200, status)
        else:
            self._send(404, "No encontrado", "text/plain; charset=utf-8")

    def do_POST(self):
        if not self._host_ok():
            self._send(403, "Prohibido", "text/plain; charset=utf-8")
            return
        touch()
        # Exigir JSON (el tipo exacto, no un texto que lo contenga) obliga al navegador a hacer preflight CORS,
        # y el origen se comprueba aparte: otras webs no pueden llamar a esta API.
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            self._json(415, {"error": "Se requiere application/json"})
            return
        if not self._origin_ok():
            self._json(403, {"error": "Origen no permitido"})
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            self._json(400, {"error": "JSON no válido"})
            return
        if not isinstance(body, dict):
            self._json(400, {"error": "JSON no válido"})
            return
        routes = {"/api/open-folder": self._open_folder, "/api/extract": self._extract,
                  "/api/choose-folder": self._choose_folder, "/api/shutdown": self._shutdown}
        try:
            if self.path in routes:
                routes[self.path](body)
            else:
                self._json(404, {"error": "No encontrado"})
        except Exception as e:
            self._json(500, {"error": f"Error interno: {e}"})

    def _open_folder(self, body):
        target = safe_folder(body.get("folder", ""), body.get("root", 0)) or root_dir(body.get("root", 0)) or out_dir()
        target.mkdir(parents=True, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(target)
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

    def _extract(self, body):
        url = str(body.get("url", "")).strip()
        if not url:
            self._json(400, {"error": "Introduce un enlace de YouTube."})
            return
        root = body.get("dest", 0)
        try:
            cfg = load_config()
            if isinstance(body.get("formats"), list):
                cfg["formats"] = extractor.normalize_formats(body["formats"])
            if "clean" in body:
                cfg["clean"] = bool(body["clean"])
            extractor.extract_video_id(url)             # enlace no válido: error inmediato, sin crear trabajo
            if root_dir(root) is None:
                raise ValueError("La carpeta de destino ya no está disponible: elígela otra vez.")
        except ValueError as e:
            self._json(400, {"error": str(e)})
            return
        set_proxy(cfg["proxy"])
        cfg["lang"], cfg["translate"] = None, None      # idioma: siempre el original; la interfaz no traduce
        self._json(202, {"job": start_job(url, cfg, int(root or 0))})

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
