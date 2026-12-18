"""v0.6.4 Finished videos: one library of every finished video, which every page can use.

The library is read live from what Casefile already keeps, so it is never out of step:

  export:<id>          a guided Edit export or a Free edit export  (exports/<id>/documentary.mp4)
  recut:<pid>:<rid>    a Re-cut result                             (media/<pid>/recut/<rid>.mp4)
  autocut:<folder>     a NyRA AutoCut build                        (autocut/exports/<folder>/final-video.mp4)
  upload:<id>          a finished video you uploaded yourself      (library/uploads/<id>.<ext>)

Its own folder (DATA/library) only holds your uploads, the list of videos you removed from the
library (`state.json`), cached video details (`meta.json`) and thumbnails.

Using a library video in a project gives that project its own copy: a hard link to the same bytes
when the disk allows it (no extra space), otherwise a real copy. The copy's asset carries
`library: <key>`, so a permanent delete can find and remove every copy.

Deleting a project removes its exports and Re-cuts, so they leave the library by themselves.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

import renderer
import storage
from storage import atomic_json, now, uid

UID = re.compile(r"[a-f0-9]{16}")
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
AUTOCUT_FOLDER = re.compile(r"[A-Za-z0-9 ._-]{1,80}")
VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
SOURCES = {
    "edit": "Edit",
    "free": "Free edit",
    "recut": "Re-cut",
    "autocut": "NyRA AutoCut",
    "upload": "Uploaded",
}
_META_LOCK = threading.Lock()


def root(data=None) -> Path:
    return Path(data or storage.DATA) / "library"


def _read(path, default):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
        return value if isinstance(value, type(default)) else default
    except (OSError, ValueError):
        return default


def _projects(data):
    out = {}
    for f in (Path(data) / "projects").glob("*.json"):
        p = _read(f, {})
        if p and UID.fullmatch(f.stem):
            out[f.stem] = p
    return out


def _desk(data, pid):
    return _read(Path(data) / "casedesk" / f"{pid}.json", {})


def uploads(data) -> list:
    return _read(root(data) / "uploads.json", [])


def hidden(data) -> dict:
    return _read(root(data) / "state.json", {}).get("hidden") or {}


def set_hidden(data, key, on: bool):
    state = _read(root(data) / "state.json", {})
    marks = state.get("hidden") or {}
    if on:
        marks[key] = now()
    else:
        marks.pop(key, None)
    state["hidden"] = marks
    root(data).mkdir(parents=True, exist_ok=True)
    atomic_json(root(data) / "state.json", state)


# ----------------------------------------------------------------------------------- what is there


def _raw_entries(data, projects=None):
    """Every finished video on disk: (key, path, record). Newest first."""
    data = Path(data)
    projects = projects if projects is not None else _projects(data)
    out = []
    for pid, p in projects.items():
        title = p.get("title") or "Untitled"
        free = p.get("mode") == "free"
        for x in p.get("exports") or []:
            eid = str(x.get("id", ""))
            path = data / "exports" / eid / "documentary.mp4"
            if not SAFE_ID.fullmatch(eid) or not path.is_file():
                continue
            out.append((f"export:{eid}", path, {
                "source": "free" if free else "edit",
                "title": (x.get("title") or title) + (" (draft)" if x.get("draft") else ""),
                "project_id": pid, "project_title": title, "is_demo": bool(p.get("is_demo")),
                "created_at": x.get("created_at"), "download_url": x.get("url"),
            }))
        for r in _desk(data, pid).get("recuts") or []:
            rid = str(r.get("id", ""))
            path = data / "media" / pid / "recut" / f"{rid}.mp4"
            if not SAFE_ID.fullmatch(rid) or not path.is_file():
                continue
            out.append((f"recut:{pid}:{rid}", path, {
                "source": "recut", "title": f"{title} (re-cut)",
                "project_id": pid, "project_title": title, "is_demo": bool(p.get("is_demo")),
                "created_at": r.get("at"), "download_url": f"/api/projects/{pid}/recut/file/{rid}",
            }))
    builds = data / "autocut" / "exports"
    if builds.is_dir():
        for folder in builds.iterdir():
            path = folder / "final-video.mp4"
            if not AUTOCUT_FOLDER.fullmatch(folder.name) or not path.is_file():
                continue
            info = _read(folder / "build.json", {})
            out.append((f"autocut:{folder.name}", path, {
                "source": "autocut", "title": info.get("title") or f"AutoCut video {folder.name}",
                "project_id": None, "project_title": None, "is_demo": False,
                "created_at": info.get("created_at") or _mtime_iso(path),
            }))
    for u in uploads(data):
        vid = str(u.get("id", ""))
        path = root(data) / "uploads" / str(u.get("file", ""))
        if not UID.fullmatch(vid) or not path.is_file() or path.parent != root(data) / "uploads":
            continue
        out.append((f"upload:{vid}", path, {
            "source": "upload", "title": u.get("title") or "Uploaded video",
            "project_id": None, "project_title": None, "is_demo": False,
            "created_at": u.get("created_at"),
        }))
    out.sort(key=lambda e: str(e[2].get("created_at") or ""), reverse=True)
    return out


def _mtime_iso(path):
    import datetime
    return datetime.datetime.fromtimestamp(Path(path).stat().st_mtime, datetime.timezone.utc).isoformat()


def details(data, key, path) -> dict:
    """Duration, size and shape of a video: probed once, kept in meta.json until the file changes."""
    st = Path(path).stat()
    stamp = f"{st.st_size}:{int(st.st_mtime)}"
    meta_path = root(data) / "meta.json"
    with _META_LOCK:
        meta = _read(meta_path, {})
        hit = meta.get(key)
        if hit and hit.get("stamp") == stamp:
            return hit
    try:
        info = renderer.probe(Path(path))
    except Exception:  # an unreadable file still shows (and can be deleted)
        info = {}
    rec = {
        "stamp": stamp, "size": st.st_size,
        "duration": round(float(info.get("duration") or 0), 3),
        "width": int(info.get("width") or 0), "height": int(info.get("height") or 0),
        "has_audio": bool(info.get("has_audio")),
    }
    with _META_LOCK:
        meta = _read(meta_path, {})
        meta[key] = rec
        root(data).mkdir(parents=True, exist_ok=True)
        atomic_json(meta_path, meta)
    return rec


def aspect_of(width, height) -> str:
    if not width or not height:
        return ""
    r = width / height
    if abs(r - 16 / 9) < 0.05:
        return "16:9"
    if abs(r - 9 / 16) < 0.05:
        return "9:16"
    if abs(r - 1) < 0.05:
        return "1:1"
    return "landscape" if r > 1 else "portrait"


def thumb_url(key) -> str:
    from urllib.parse import quote
    return f"/api/library/thumb?key={quote(key, safe='')}"


def file_url(key) -> str:
    from urllib.parse import quote
    return f"/api/library/file?key={quote(key, safe='')}"


def listing(data, include_hidden=False) -> dict:
    data = Path(data)
    projects = _projects(data)
    marks = hidden(data)
    uses = uses_by_key(data, projects)
    videos = []
    for key, path, rec in _raw_entries(data, projects):
        if key in marks and not include_hidden:
            continue
        d = details(data, key, path)
        videos.append({
            "key": key, **rec, "source_label": SOURCES[rec["source"]],
            "duration": d["duration"], "width": d["width"], "height": d["height"],
            "aspect": aspect_of(d["width"], d["height"]), "size": d["size"], "has_audio": d["has_audio"],
            "hidden": key in marks, "thumb": thumb_url(key), "url": file_url(key),
            "used_in": uses.get(key, []),
        })
    return {"videos": videos, "removed": sum(1 for v in videos if v["hidden"]) if include_hidden else
            len(set(marks) & {e[0] for e in _raw_entries(data, projects)})}


def find(data, key):
    """(path, record) of a library video, or None."""
    for k, path, rec in _raw_entries(data):
        if k == key:
            return path, rec
    return None


def _thumb_name(key, path) -> str:
    st = Path(path).stat()
    return hashlib.sha1(f"{key}:{st.st_size}:{int(st.st_mtime)}".encode()).hexdigest()[:20] + ".jpg"


def thumbnail(data, key, path) -> Path:
    """A 480-wide (or 270-high) still that keeps the video's shape; made once."""
    out = root(data) / "thumbs" / _thumb_name(key, path)
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    at = min(1.0, max(0.0, details(data, key, path)["duration"] / 3))
    tmp = out.with_suffix(".part.jpg")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1",
         "-vf", "scale=480:270:force_original_aspect_ratio=decrease", "-q:v", "4", str(tmp)],
        capture_output=True, timeout=60, check=True,
    )
    tmp.replace(out)
    return out


# ----------------------------------------------------------------------------------- copies in projects


def uses_by_key(data, projects=None) -> dict:
    """{library key: [{project_id, project_title, asset_id}]} for every project copy."""
    projects = projects if projects is not None else _projects(data)
    out = {}
    for pid, p in projects.items():
        for a in p.get("assets") or []:
            key = a.get("library")
            if isinstance(key, str) and key:
                out.setdefault(key, []).append({"project_id": pid, "project_title": p.get("title") or "Untitled", "asset_id": a.get("id")})
    return out


def link_or_copy(src: Path, dst: Path) -> str:
    """A hard link (same bytes, no extra space) when the disk allows it, else a copy."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
        return "link"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def add_upload(data, title, suffix) -> tuple[str, Path]:
    vid = uid()
    folder = root(data) / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    return vid, folder / f"{vid}{suffix}"


def record_upload(data, vid, path: Path, title: str):
    items = uploads(data)
    items.insert(0, {"id": vid, "file": path.name, "title": title[:180], "created_at": now()})
    atomic_json(root(data) / "uploads.json", items)


def forget_upload(data, vid):
    items = [u for u in uploads(data) if u.get("id") != vid]
    atomic_json(root(data) / "uploads.json", items)


def prune(data):
    """Forget removed-marks and cached details of videos that are gone (a deleted project, Free up space)."""
    live = {e[0] for e in _raw_entries(data)}
    state_path = root(data) / "state.json"
    state = _read(state_path, {})
    marks = state.get("hidden") or {}
    if any(k not in live for k in marks):
        state["hidden"] = {k: v for k, v in marks.items() if k in live}
        atomic_json(state_path, state)
    with _META_LOCK:
        meta = _read(root(data) / "meta.json", {})
        if any(k not in live for k in meta):
            atomic_json(root(data) / "meta.json", {k: v for k, v in meta.items() if k in live})
    thumbs = root(data) / "thumbs"
    if thumbs.is_dir():
        keep = {_thumb_name(key, path) for key, path, _ in _raw_entries(data)}
        for f in thumbs.iterdir():
            if f.is_file() and f.name not in keep:
                f.unlink(missing_ok=True)
