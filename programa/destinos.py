"""
Gestión segura de carpetas de destino, ajustes persistentes, papelera, descarga ZIP
y comprobación discreta de actualizaciones.

Separado de interfaz.py para mantener cada módulo acotado (D-13).
"""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Tuple

import biblioteca
import extractor
import ytpage

RELEASES_API = "https://api.github.com/repos/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest"
RELEASES_WEB = "https://github.com/AlvaroLofra/YouTube-Transcript-Extractor/releases/latest"

# Claves que el usuario puede modificar desde el panel de Ajustes de la interfaz web.
EDITABLE_SETTINGS = ("formats", "clean", "output_dir", "proxy", "check_updates")


# ---------------------------------------------------------------- selector nativo y explorador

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
    """Selector de carpetas nativo (tkinter), delante del navegador y con el foco. None si se cancela."""
    import tkinter as tk
    from tkinter import filedialog

    win = tk.Tk()
    try:
        win.overrideredirect(True)
        win.geometry(f"1x1+{win.winfo_screenwidth() // 3}+{win.winfo_screenheight() // 5}")
        win.attributes("-alpha", 0.0)
        win.attributes("-topmost", True)
        win.update()
        _take_foreground(int(win.wm_frame(), 16))
        chosen = filedialog.askdirectory(
            parent=win,
            initialdir=str(initial),
            mustexist=False,
            title="Elige dónde guardar la transcripción",
        )
    finally:
        win.destroy()
    return chosen or None


def open_in_file_manager(target: Path, startfile_fn: Any = None) -> None:
    """Abre una carpeta validada en el explorador de archivos del sistema operativo."""
    target.mkdir(parents=True, exist_ok=True)
    if startfile_fn is not None:
        startfile_fn(target)
    elif hasattr(os, "startfile"):
        os.startfile(target)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])


# ---------------------------------------------------------------- rutas seguras

def safe_folder_in(all_roots: Sequence[Path], name: str, root: Any = 0) -> Optional[Path]:
    """Carpeta de vídeo dentro de una carpeta de destino; None si el nombre intenta salirse de ella."""
    try:
        i = int(root or 0)
    except (TypeError, ValueError):
        return None
    if not (0 <= i < len(all_roots)):
        return None
    base = Path(all_roots[i]).resolve()
    clean = Path(str(name)).name
    if not clean or clean in (".", "..") or clean != str(name):
        return None
    target = (base / clean).resolve()
    return target if target.parent == base and target.is_dir() else None


def safe_file_in(all_roots: Sequence[Path], folder: str, name: str, sub: str = "", root: Any = 0) -> Optional[Path]:
    base = safe_folder_in(all_roots, folder, root)
    if base is None or Path(str(name)).name != str(name) or not name:
        return None
    if sub:
        if sub != "capitulos":
            return None
        base = base / sub
    target = (base / name).resolve()
    return target if target.parent == base.resolve() and target.is_file() else None


# ---------------------------------------------------------------- borrado seguro y descarga ZIP

def _send_to_recycle_bin_win(path: Path) -> bool:
    """Intenta enviar una carpeta a la Papelera de Windows mediante SHFileOperationW."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("wFunc", wintypes.UINT),
                ("pFrom", wintypes.LPCWSTR),
                ("pTo", wintypes.LPCWSTR),
                ("fFlags", ctypes.c_uint16),
                ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", wintypes.LPCWSTR),
            ]

        FO_DELETE = 3
        FOF_SILENT = 0x0004
        FOF_NOCONFIRMATION = 0x0010
        FOF_ALLOWUNDO = 0x0040
        FOF_NOERRORUI = 0x0400

        op = SHFILEOPSTRUCTW()
        op.wFunc = FO_DELETE
        op.pFrom = str(path.resolve()) + "\0\0"
        op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
        res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        return res == 0 and not op.fAnyOperationsAborted and not path.exists()
    except Exception:
        return False


def delete_video_folder(folder: Path, use_recycle_bin: bool = True) -> bool:
    """
    Elimina una carpeta de transcripciones validada (comprobando antes que pertenece al programa).
    En Windows intenta enviarla a la Papelera; si no es posible, la borra del disco.
    Devuelve True si se borró, False si la carpeta no contenía una transcripción del programa.
    """
    if not folder.is_dir() or biblioteca.describe_folder(folder) is None:
        return False
    if use_recycle_bin and _send_to_recycle_bin_win(folder):
        return True
    shutil.rmtree(folder)
    return True


def zip_video_folder(folder: Path) -> Optional[bytes]:
    """Empaqueta los archivos de una carpeta de transcripción en un .zip en memoria."""
    info = biblioteca.describe_folder(folder)
    if not info:
        return None
    buf = io.BytesIO()
    prefix = Path(folder.name)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for fname in info["files"].values():
            fp = folder / fname
            if fp.is_file():
                zf.write(fp, str(prefix / fname))
        chapters_dir = folder / "capitulos"
        for cname in info["chapter_files"]:
            cp = chapters_dir / cname
            if cp.is_file():
                zf.write(cp, str(prefix / "capitulos" / cname))
    return buf.getvalue()


# ---------------------------------------------------------------- ajustes persistentes (config.json)

def writable_config_path(preferred: Optional[Path] = None) -> Path:
    """Devuelve `config.json` junto al programa, o en una carpeta de usuario si no hay permiso de escritura."""
    if not preferred:
        return extractor.user_config_path()      # la misma ruta que lee load_config()
    target = Path(preferred)
    return target if extractor.dir_is_writable(target.parent) else extractor.fallback_config_path()


def save_user_config(updates: Dict[str, Any], path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Guarda en config.json los ajustes editables desde la web de forma atómica y validada.
    Conserva comentarios (`_...`) y opciones avanzadas de consola ya presentes en el archivo.
    """
    unknown = [k for k in updates if k not in EDITABLE_SETTINGS]
    if unknown:
        raise ValueError(f"Ajustes no admitidos: {', '.join(unknown)}")

    cfg_path = writable_config_path(path)
    # Si aún no existe (p. ej. primera vez en la carpeta del usuario), parte del config.json junto al programa
    source = cfg_path if cfg_path.is_file() or path else extractor.CONFIG_PATH
    raw: Dict[str, Any] = {}
    if source.is_file():
        try:
            loaded = json.loads(source.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                raw = loaded
        except ValueError:
            raw = {}

    if "formats" in updates:
        if not isinstance(updates["formats"], list):
            raise ValueError("formats debe ser una lista.")
        raw["formats"] = extractor.normalize_formats(updates["formats"])
    if "clean" in updates:
        raw["clean"] = bool(updates["clean"])
    if "check_updates" in updates:
        raw["check_updates"] = bool(updates["check_updates"])
    if "proxy" in updates:
        proxy = str(updates["proxy"] or "").strip()
        if proxy and not re.match(r"^(https?|socks4a?|socks5h?)://\S+$", proxy, re.I):
            raise ValueError("El proxy debe empezar por http://, https://, socks4:// o socks5://.")
        raw["proxy"] = proxy or None
    if "output_dir" in updates:
        out = updates["output_dir"]
        raw["output_dir"] = str(Path(out).resolve()) if out else None

    # Se escribe en un temporal, se valida con load_config y solo entonces sustituye al config.json (atómico)
    payload = json.dumps(raw, ensure_ascii=False, indent=2) + "\n"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cfg_path.with_suffix(".json.tmp")
    tmp_path.write_text(payload, encoding="utf-8")
    try:
        saved = extractor.load_config(tmp_path)
    except ValueError:
        tmp_path.unlink(missing_ok=True)
        raise
    os.replace(tmp_path, cfg_path)
    return saved


# ---------------------------------------------------------------- comprobación de actualizaciones

def parse_semver(tag: str) -> Optional[Tuple[int, int, int]]:
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", str(tag).strip())
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def check_latest_release(
    current_version: str,
    proxy: Optional[str] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Consulta la última Release en GitHub sin lanzar excepciones si no hay conexión."""
    req = urllib.request.Request(
        RELEASES_API,
        headers={
            "User-Agent": f"TranscriptorDeVideos/{current_version}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with ytpage.proxy_context(proxy):
            with ytpage.open_url(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        tag = str(data.get("tag_name") or "").strip()
        latest_ver = parse_semver(tag)
        curr_ver = parse_semver(current_version)
        if not latest_ver or not curr_ver:
            return {"ok": False, "current": current_version}
        latest_str = f"{latest_ver[0]}.{latest_ver[1]}.{latest_ver[2]}"
        html_url = str(data.get("html_url") or "")
        # Solo se enlaza a páginas de este repositorio en GitHub (la respuesta viene de fuera)
        if not html_url.startswith(RELEASES_WEB.rsplit("/latest", 1)[0] + "/"):
            html_url = RELEASES_WEB
        return {
            "ok": True,
            "current": current_version,
            "latest": latest_str,
            "has_update": latest_ver > curr_ver,
            "url": html_url,
        }
    except Exception:
        return {"ok": False, "current": current_version, "url": RELEASES_WEB}
