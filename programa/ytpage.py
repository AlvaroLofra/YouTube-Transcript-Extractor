"""
Lectura de la página pública de YouTube (sin API key): capítulos, metadatos, oEmbed y proxy.
Nunca lanza excepciones por fallos de red o de formato: devuelve vacío y avisos.
"""

import contextlib
import contextvars
import json
import re
import urllib.request
from typing import Any, Dict, Iterator, List, Optional

WATCH_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Cookie": "CONSENT=YES+1; SOCS=CAI",  # evita la pantalla de consentimiento europea
}

_UNSET = object()
_default_proxy: Optional[str] = None
_proxy_ctx: contextvars.ContextVar[Any] = contextvars.ContextVar("ytpage_proxy", default=_UNSET)


def set_proxy(url: Optional[str]) -> None:
    """Proxy HTTP/HTTPS/SOCKS por defecto para las peticiones propias (None o '' lo desactiva)."""
    global _default_proxy
    _default_proxy = url or None
    _proxy_ctx.set(_UNSET)


def get_proxy() -> Optional[str]:
    val = _proxy_ctx.get()
    return _default_proxy if val is _UNSET else val


@contextlib.contextmanager
def proxy_context(url: Optional[str]) -> Iterator[None]:
    """Aplica un proxy solo en el hilo/contexto actual sin interferir con otras peticiones concurrentes."""
    token = _proxy_ctx.set(url or None)
    try:
        yield
    finally:
        _proxy_ctx.reset(token)


def open_url(req: urllib.request.Request, timeout: float = 20):
    proxy_url = get_proxy()
    if proxy_url:
        proxy_lower = proxy_url.lower()
        if proxy_lower.startswith(("socks4://", "socks4a://", "socks5://", "socks5h://")):
            try:
                import socks
                import sockshandler
                from urllib.parse import urlparse
                parsed = urlparse(proxy_url)
                proxy_type = socks.PROXY_TYPE_SOCKS4 if "socks4" in parsed.scheme else socks.PROXY_TYPE_SOCKS5
                rdns = parsed.scheme in ("socks5h", "socks4a", "socks5")
                handler = sockshandler.SocksiPyHandler(
                    proxy_type,
                    parsed.hostname,
                    parsed.port or 1080,
                    rdns,
                    parsed.username,
                    parsed.password,
                )
                opener = urllib.request.build_opener(handler)
                return opener.open(req, timeout=timeout)
            except ImportError:
                raise RuntimeError("Se especificó un proxy SOCKS pero 'PySocks' no está instalado. "
                                   "Instálalo con: pip install PySocks")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


# Línea de descripción tipo "#3  00:15:15 images" o "00:01:56 VSCode download"
_DESC_CHAPTER_RE = re.compile(r"^\W*(?:#?\d+[.)]?\s+)?\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?[\s\-–—:]+(.+?)\s*$")


def timecode_to_seconds(code: str) -> int:
    seconds = 0
    for part in code.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def parse_description_chapters(description: str) -> List[Dict[str, Any]]:
    """
    Extrae capítulos de las marcas de tiempo de la descripción (mismas reglas que YouTube:
    al menos 3, la primera en 0:00 y en orden creciente).
    """
    found = []
    for line in description.splitlines():
        m = _DESC_CHAPTER_RE.match(line)
        if m:
            found.append({"start": timecode_to_seconds(m.group(1)), "title": m.group(2).strip()})
    if len(found) < 3 or found[0]["start"] != 0:
        return []
    if any(b["start"] <= a["start"] for a, b in zip(found, found[1:], strict=False)):
        return []
    return found


def fetch_watch_page(video_id: str) -> str:
    """HTML de la página del vídeo, o '' si no se pudo descargar."""
    req = urllib.request.Request(f"https://www.youtube.com/watch?v={video_id}", headers=WATCH_HEADERS)
    try:
        with open_url(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception:
        return ""


def _json_after(html: str, marker: str) -> Optional[Any]:
    """Primer objeto JSON válido que aparece justo después de `marker`."""
    decoder = json.JSONDecoder()
    pos = html.find(marker)
    while pos >= 0:
        start = pos + len(marker)
        if html[start:start + 1] == "{":
            try:
                return decoder.raw_decode(html, start)[0]
            except ValueError:
                pass
        pos = html.find(marker, start)
    return None


def _chapter_lists(node: Any, key: str = ""):
    """
    Cada lista de capítulos de la página como (clave, [chapterRenderer]). La clave es la del `markersMap`
    que la contiene ("DESCRIPTION_CHAPTERS", "AUTO_CHAPTERS"…), o "" si no hay.
    """
    if isinstance(node, dict):
        key = node["key"] if isinstance(node.get("key"), str) else key
        for v in node.values():
            yield from _chapter_lists(v, key)
    elif isinstance(node, list):
        renderers = [v["chapterRenderer"] for v in node if isinstance(v, dict) and "chapterRenderer" in v]
        if renderers:
            yield key, renderers
        for v in node:
            if not (isinstance(v, dict) and "chapterRenderer" in v):
                yield from _chapter_lists(v, key)


def _official_chapters(data: Any) -> List[Dict[str, Any]]:
    """Capítulos de una sola lista (la del autor si hay varias), en orden y sin repetidos."""
    lists = list(_chapter_lists(data))
    if not lists:
        return []
    renderers = next((r for k, r in lists if k == "DESCRIPTION_CHAPTERS"), lists[0][1])
    chapters, seen = [], set()
    for c in renderers:
        title = (c.get("title") or {}).get("simpleText", "").strip()
        if not title or "timeRangeStartMillis" not in c:
            continue
        start = int(c["timeRangeStartMillis"]) // 1000
        if start not in seen:
            seen.add(start)
            chapters.append({"start": start, "title": title})
    return sorted(chapters, key=lambda c: c["start"])


def analyze_watch_page(html: str) -> Dict[str, Any]:
    """
    Extrae de la página: capítulos (oficiales o de la descripción), fecha de subida, duración,
    vistas, descripción y título/canal. `warnings` explica lo que no se pudo leer.
    """
    info: Dict[str, Any] = {
        "chapters": [], "upload_date": None, "duration_seconds": None, "views": None,
        "description": "", "title": None, "author": None, "warnings": [],
    }
    if not html:
        info["warnings"].append(
            "No se pudo leer la página del vídeo (sin conexión o bloqueo de YouTube): "
            "se guarda sin capítulos ni metadatos extra."
        )
        return info

    data = _json_after(html, "var ytInitialData = ")
    player = _json_after(html, "ytInitialPlayerResponse = ")
    if data is None and player is None:
        info["warnings"].append(
            "YouTube parece haber cambiado el formato de su página: no se pudieron leer capítulos "
            "ni metadatos. Hay que actualizar ytpage.py."
        )
        return info

    if isinstance(player, dict):
        details = player.get("videoDetails", {})
        info["title"] = details.get("title")
        info["author"] = details.get("author")
        info["description"] = details.get("shortDescription", "") or ""
        if str(details.get("lengthSeconds", "")).isdigit():
            info["duration_seconds"] = int(details["lengthSeconds"])
        if str(details.get("viewCount", "")).isdigit():
            info["views"] = int(details["viewCount"])
        micro = player.get("microformat", {}).get("playerMicroformatRenderer", {})
        date = micro.get("publishDate") or micro.get("uploadDate")
        if date:
            info["upload_date"] = str(date)[:10]

    if data is not None:
        try:
            info["chapters"] = _official_chapters(data)
        except (TypeError, ValueError, AttributeError):  # formato inesperado: se prueba con la descripción
            info["chapters"] = []

    if not info["chapters"]:
        description = info["description"]
        if not description:
            m = re.search(r'"shortDescription":"((?:[^"\\]|\\.)*)"', html)
            if m:
                try:
                    description = json.loads('"' + m.group(1) + '"')
                except ValueError:
                    description = ""
            info["description"] = description
        info["chapters"] = parse_description_chapters(description)
    return info


def get_video_chapters(video_id: str) -> List[Dict[str, Any]]:
    """Capítulos del vídeo como [{"start": segundos, "title": str}, ...]; [] si no hay."""
    return analyze_watch_page(fetch_watch_page(video_id))["chapters"]


def get_video_metadata(video_id: str) -> Dict[str, Any]:
    """Título y canal vía oEmbed público. `fallback` es True si no respondió."""
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    req = urllib.request.Request(oembed_url, headers={"User-Agent": WATCH_HEADERS["User-Agent"]})
    try:
        with open_url(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "title": data.get("title", f"Video_{video_id}"),
                "author": data.get("author_name", "Canal_Desconocido"),
                "fallback": False,
            }
    except Exception:
        return {"title": f"Video_{video_id}", "author": "YouTube", "fallback": True}
