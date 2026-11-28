"""
Gestión de trabajos asíncronos (vídeo individual y cola de varios enlaces) y construcción de respuestas
de vista previa y resultado para la interfaz web local.

Separado de interfaz.py para mantener cada módulo acotado (D-13).
"""

import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

import extractor
import ytpage
from formatos import format_timestamp

JOB_TTL_SECONDS = 10 * 60
JOBS: Dict[str, Dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


def running_jobs() -> int:
    with JOBS_LOCK:
        return sum(1 for j in JOBS.values() if j["state"] == "running")


def _prune_old_jobs() -> None:
    now = time.monotonic()
    for old in [k for k, j in JOBS.items() if j["state"] != "running" and now - j["created"] > JOB_TTL_SECONDS]:
        del JOBS[old]


def chapters_payload(chapters, vid: str, has_hours: bool) -> List[Dict[str, Any]]:
    return [{"time": format_timestamp(c["start"], force_hours=has_hours), "start": c["start"], "title": c["title"],
             "url": f"https://youtu.be/{vid}?t={c['start']}"} for c in chapters]


def has_hours(total, chapters) -> bool:
    return bool(total and total >= 3600) or bool(chapters and chapters[-1]["start"] >= 3600)


def result_payload(res: Dict[str, Any], root: int) -> Dict[str, Any]:
    plain = res["files"]["sin_tiempos"].read_text(encoding="utf-8")
    body = plain.split("=" * 70, 1)[-1]
    words = len(body.split())
    total, vid = res["duration_seconds"], res["video_id"]
    hours = has_hours(total, res["chapters"])
    return {
        "title": res["title"],
        "author": res["author"],
        "lang_desc": res["lang_desc"],
        "upload_date": res["upload_date"],
        "duration": format_timestamp(total, force_hours=hours) if total else "",
        "total_snippets": res["total_snippets"],
        "words": words,
        "minutes": max(1, round(words / 230)),
        "video_url": f"https://www.youtube.com/watch?v={vid}",
        "folder": res["folder"].name,
        "root": root,
        "path": str(res["folder"]),
        "chapters": chapters_payload(res["chapters"], vid, hours),
        "files": {k: p.name for k, p in res["files"].items()},
        "chapter_files": res["chapter_files"],
        "warnings": res["warnings"],
        "preview": plain[:3000] + ("\n…" if len(plain) > 3000 else ""),
    }


def preview_payload(url: str, cfg: Dict[str, Any], all_roots: Sequence[Path]) -> Dict[str, Any]:
    info = extractor.preview_video(url, retries=int(cfg["retry"]))
    vid, total = info["video_id"], info["duration_seconds"]
    hours = has_hours(total, info["chapters"])
    existing = None
    for index, base in enumerate(all_roots):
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
        "chapters": chapters_payload(info["chapters"], vid, hours),
        "transcript": info["transcript"],
        "tracks": info.get("tracks", []),
        "warnings": info["warnings"],
        "video_url": f"https://www.youtube.com/watch?v={vid}",
        "embed_url": f"https://www.youtube-nocookie.com/embed/{vid}",
        "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        "existing": existing,
    }


def start_job(
    url: str,
    cfg: Dict[str, Any],
    base: Path,
    root: int,
    process_fn: Callable[..., Dict[str, Any]],
) -> str:
    job_id = uuid.uuid4().hex
    total = len(extractor.PROGRESS_STEPS)
    job = {"state": "running", "kind": "single", "step": 0, "total": total,
           "label": "Empezando…", "created": time.monotonic()}
    with JOBS_LOCK:
        _prune_old_jobs()
        JOBS[job_id] = job

    def progress(step: int, steps: int, label: str) -> None:
        with JOBS_LOCK:
            job.update(step=step, total=steps, label=label)

    def run():
        try:
            with ytpage.proxy_context(cfg.get("proxy")):
                res = process_fn(url, base, progress=progress, **extractor.run_options(cfg))
            payload = result_payload(res, root)
            with JOBS_LOCK:
                job.update(state="done", step=total, label="¡Listo!", result=payload)
        except Exception as e:
            with JOBS_LOCK:
                job.update(state="error", error=str(e))

    threading.Thread(target=run, daemon=True).start()
    return job_id


def start_batch_job(
    urls: List[str],
    cfg: Dict[str, Any],
    base: Path,
    root: int,
    process_fn: Callable[..., Dict[str, Any]],
    skip_existing: bool = True,
) -> str:
    job_id = uuid.uuid4().hex
    cancel_ev = threading.Event()
    items = [{"url": u, "video_id": extractor.extract_video_id(u), "state": "pending",
              "title": "", "error": "", "result": None} for u in urls]
    job: Dict[str, Any] = {
        "state": "running", "kind": "batch", "step": 0, "total": len(items),
        "label": f"Preparando {len(items)} vídeos…", "items": items,
        "created": time.monotonic(), "_cancel": cancel_ev,
    }
    with JOBS_LOCK:
        _prune_old_jobs()
        JOBS[job_id] = job
    delay = float(cfg.get("delay") or 0.0)

    def run():
        with ytpage.proxy_context(cfg.get("proxy")):
            for idx, item in enumerate(items):
                if cancel_ev.is_set():
                    with JOBS_LOCK:
                        for rest in items[idx:]:
                            rest["state"] = "cancelled"
                        job.update(state="cancelled", label="Cola cancelada.")
                    return
                with JOBS_LOCK:
                    item["state"] = "running"
                    job.update(step=idx, label=f"Transcribiendo vídeo {idx + 1} de {len(items)}…")
                try:
                    if skip_existing:
                        existing = extractor.find_extracted(base, item["video_id"])
                        if existing is not None:
                            with JOBS_LOCK:
                                item.update(state="skipped", title=existing.name)
                            continue
                    res = process_fn(item["url"], base, **extractor.run_options(cfg))
                    payload = result_payload(res, root)
                    with JOBS_LOCK:
                        item.update(state="done", title=payload["title"], result=payload)
                except Exception as e:
                    with JOBS_LOCK:
                        item.update(state="error", error=str(e))
                if delay > 0 and idx + 1 < len(items) and not cancel_ev.is_set():
                    cancel_ev.wait(delay)

        with JOBS_LOCK:
            done_n = sum(1 for i in items if i["state"] == "done")
            skip_n = sum(1 for i in items if i["state"] == "skipped")
            err_n = sum(1 for i in items if i["state"] == "error")
            summary = f"Terminado: {done_n} transcritos"
            if skip_n:
                summary += f", {skip_n} ya guardados"
            if err_n:
                summary += f", {err_n} con error"
            job.update(state="done", step=len(items), label=summary + ".")

    threading.Thread(target=run, daemon=True).start()
    return job_id


def cancel_job(job_id: str) -> bool:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or job["state"] != "running" or "_cancel" not in job:
            return False
        job["_cancel"].set()
        return True


def job_status(job_id: str) -> Optional[Dict[str, Any]]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return None
        out = {k: v for k, v in job.items() if k not in ("created", "_cancel")}
        if "items" in out:
            out["items"] = [dict(i) for i in out["items"]]
        return out
