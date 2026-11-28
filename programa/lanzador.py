"""
Arranque para el usuario final. Lo usan «Transcribir video de YouTube.bat» (raíz del proyecto) y Transcriptor.exe.

1. Si el programa ya está abierto, solo abre el navegador.
2. Si no:
   - con Python (.bat): arranca interfaz.py en otro proceso, sin ventana y con autocierre;
     espera a que responda y abre el navegador;
   - en el .exe: ejecuta la interfaz en este mismo proceso (el .exe no tiene ventana de consola).
3. Si algo falla, lo explica (consola o ventana de error) y deja los detalles en registro.log.

Uso: python lanzador.py [--no-browser]
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, List, Optional, Tuple

FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent


def _runtime_dir(base: Path) -> Path:
    """Carpeta donde escribir .puerto y registro.log; usa una alternativa si `base` es de solo lectura."""
    try:
        probe = base / ".write_probe"
        probe.write_text("", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return base
    except OSError:
        alt = (
            Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "Transcriptor"
            if sys.platform == "win32"
            else Path.home() / ".local" / "state" / "transcriptor"
        )
        try:
            alt.mkdir(parents=True, exist_ok=True)
            return alt
        except OSError:
            return Path(tempfile.gettempdir())


RUNTIME_DIR = _runtime_dir(HERE)
PORT_FILE = RUNTIME_DIR / ".puerto"
LOG_FILE = RUNTIME_DIR / "registro.log"
APP_ID = "extractor-transcripciones"
DEFAULT_PORT = 8765
START_TIMEOUT = 15.0

# Sin proxy: urlopen usaría el del sistema (redes de empresa o universidad) y no llegaría a este equipo.
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ping(port: int, timeout: float = 1.0) -> bool:
    """True si en ese puerto responde ESTE programa (no otro que use el mismo puerto)."""
    try:
        with _LOCAL_OPENER.open(f"http://127.0.0.1:{port}/api/ping", timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8")).get("app") == APP_ID
    except Exception:
        return False


def running_port() -> Optional[int]:
    candidates = []
    try:
        candidates.append(int(json.loads(PORT_FILE.read_text(encoding="utf-8"))["port"]))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if DEFAULT_PORT not in candidates:
        candidates.append(DEFAULT_PORT)
    return next((p for p in candidates if ping(p)), None)


def free_port() -> int:
    """El 8765 si está libre; si no, uno cualquiera libre."""
    for candidate in (DEFAULT_PORT, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", candidate))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("No hay ningún puerto libre en este equipo.")


def _acquire_startup_lock() -> Tuple[Any, bool]:
    """
    Evita arrancar dos instancias a la vez al hacer doble clic rápido en el .exe.
    Devuelve (manejador, ya_existía). En Windows usa un mutex con nombre; fuera de Windows, un archivo lock.
    """
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            kernel32.CreateMutexW.restype = wintypes.HANDLE   # sin esto, en 64 bits el manejador se recorta a int
            handle = kernel32.CreateMutexW(None, False, "Local\\TranscriptorDeVideosStartupLock")
            already = ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
            return handle, already
        except Exception:
            return None, False
    try:
        import fcntl
        lock_file = open(RUNTIME_DIR / ".arranque.lock", "w", encoding="utf-8")
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock_file, False
        except OSError:
            lock_file.close()
            return None, True
    except Exception:
        return None, False


def _release_startup_lock(handle: Any) -> None:
    if not handle:
        return
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            kernel32 = ctypes.WinDLL("kernel32")
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle(handle)
        except Exception:
            pass
    else:
        try:
            handle.close()
        except Exception:
            pass


def _wait_running_port(seconds: float = 4.0) -> Optional[int]:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        port = running_port()
        if port:
            return port
        time.sleep(0.2)
    return None


def spawn_server(port: int) -> subprocess.Popen:
    """interfaz.py en segundo plano, sin ventana, independiente de la consola del .bat."""
    env = dict(
        os.environ,
        EXTRACTOR_PORT=str(port),
        EXTRACTOR_PORT_FILE=str(PORT_FILE),
        PYTHONIOENCODING="utf-8",
        PYTHONUTF8="1",
    )
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    log = open(LOG_FILE, "w", encoding="utf-8")
    try:
        return subprocess.Popen(
            [sys.executable, str(HERE / "interfaz.py"), "--no-browser", "--auto-close"],
            cwd=str(HERE), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=flags, close_fds=True,
        )
    finally:
        log.close()  # el proceso hijo conserva su propia copia del archivo


def log_tail(lines: int = 15) -> str:
    try:
        return "\n".join(LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return "(no hay registro)"


def error_box(message: str) -> None:
    """Ventana de error de Windows (el .exe no tiene consola donde escribir)."""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "Transcriptor de vídeos", 0x10)
    except Exception:
        pass


def run_in_process(open_browser: bool = True) -> int:
    """Modo .exe: la interfaz corre en este proceso; la salida va a registro.log, junto al .exe."""
    old_out, old_err = sys.stdout, sys.stderr
    log = open(LOG_FILE, "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log
    try:
        os.environ["EXTRACTOR_PORT"] = str(free_port())
        os.environ["EXTRACTOR_PORT_FILE"] = str(PORT_FILE)
        import interfaz
        args: List[str] = ["--auto-close"] + ([] if open_browser else ["--no-browser"])
        interfaz.main(args)
        return 0
    except Exception:
        traceback.print_exc()
        error_box("El programa no ha podido arrancar.\n\nDetalles en:\n" + str(LOG_FILE))
        return 1
    finally:
        sys.stdout, sys.stderr = old_out, old_err
        log.close()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    open_browser = "--no-browser" not in argv

    port = running_port()
    if port:
        print("El programa ya estaba abierto: lo muestro en el navegador.")
    else:
        lock_handle, already_starting = _acquire_startup_lock()
        try:
            if already_starting:
                port = _wait_running_port(5.0)
            if not port:
                port = running_port()
            if port:
                print("El programa ya estaba abierto: lo muestro en el navegador.")
            elif FROZEN:
                # El candado se suelta al cerrarse el programa (run_in_process dura toda la sesión). No molesta:
                # un segundo doble clic ve el candado, espera a que aparezca .puerto y abre esa misma instancia.
                return run_in_process(open_browser)
            else:
                print("Abriendo el programa…")
                port = free_port()
                proc = spawn_server(port)
                deadline = time.monotonic() + START_TIMEOUT
                while not ping(port, timeout=0.5):
                    if proc.poll() is not None or time.monotonic() > deadline:
                        print("\n[ERROR] El programa no ha podido arrancar. Últimas líneas de registro.log:\n")
                        print(log_tail())
                        if proc.poll() is None:
                            proc.kill()
                        return 1
                    time.sleep(0.25)
        finally:
            _release_startup_lock(lock_handle)

    url = f"http://127.0.0.1:{port}/"
    if open_browser:
        webbrowser.open(url)
    print(f"Listo: {url}  (esta ventana se cierra sola)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
