"""Free up space (v0.4.94): what the app keeps on disk that no project needs, and the finished videos.

Two lists:

- categories: cache (previews and drawings the app makes again when needed), leftover work folders,
  old job records, old safety copies, and files no project uses any more. Ticked by default.
- videos: every finished render and re-cut, with its project, date and size. Never ticked by default:
  the producer ticks the ones to delete.

Never touched: the projects, their footage, guides, timings, voice files and settings, the Whisper
model, the sample project's files, and anything a project, its undo history, its Case desk, a kept
render or a safety copy still names. Nothing is deleted while a job is running (the caller checks).
"""
import json
import re
import shutil
import time
from pathlib import Path

UID = re.compile(r"[0-9a-f]{16}")
KEEP_BACKUP_DAYS = 7  # safety copies and browser-session records newer than this stay
FRESH_SECONDS = 3600  # a file written in the last hour may be an upload in progress: kept

LABELS = {
    "cache": ("Previews and cached drawings", "Picture previews, motion graphic frames, prepared sound effects and soundbites. The app makes them again when it needs them."),
    "work": ("Leftover work folders", "Downloads, voice files and re-cuts that stopped half-way."),
    "jobs": ("Old job records", "The log of finished jobs (renders, downloads …). The latest one of each kind per project stays."),
    "backups": ("Old safety copies", f"Automatic safety copies of projects older than {KEEP_BACKUP_DAYS} days (the newest copy of each project stays)."),
    "unused": ("Files no project uses", "Uploads you removed from a project (and that its undo history no longer needs), and folders of deleted projects."),
}
ORDER = ("cache", "work", "jobs", "backups", "unused")


def size_of(path):
    path = Path(path)
    try:
        if path.is_symlink():
            return 0
        if path.is_file():
            return path.stat().st_size
        if path.is_dir():
            return sum(f.stat().st_size for f in path.rglob("*") if f.is_file() and not f.is_symlink())
    except OSError:
        pass
    return 0


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _inside(data, path):
    """True when `path` is a real file or folder inside the data folder (never follows a link out)."""
    try:
        return not Path(path).is_symlink() and Path(path).resolve().is_relative_to(Path(data).resolve())
    except (OSError, ValueError):
        return False


def _projects(data):
    out = {}
    for f in (Path(data) / "projects").glob("*.json"):
        p = _read_json(f)
        if isinstance(p, dict) and UID.fullmatch(f.stem):
            out[f.stem] = p
    return out


def _desk(data, pid):
    d = _read_json(Path(data) / "casedesk" / f"{pid}.json")
    return d if isinstance(d, dict) else {}


# --------------------------------------------------------------------------- what each category holds


def _cache_paths(data):
    data = Path(data)
    paths = [d for d in (data / "cache").iterdir()] if (data / "cache").is_dir() else []
    paths += [d for d in (data / "media").glob("*/sportsedit/cache") if d.is_dir()]
    return paths


def _work_paths(data):
    work = Path(data) / "fetch-work"
    return list(work.iterdir()) if work.is_dir() else []


def _job_paths(data, running_ids=()):
    """Finished job records except the newest of each kind per project."""
    newest, records = {}, []
    for f in (Path(data) / "jobs").glob("*.json"):
        j = _read_json(f)
        if not isinstance(j, dict):
            records.append((f, None, ""))
            continue
        if j.get("id") in running_ids or j.get("status") in ("queued", "running"):
            continue
        key = (j.get("project_id"), j.get("kind"))
        stamp = str(j.get("updated_at") or j.get("created_at") or "")
        records.append((f, key, stamp))
        if key not in newest or stamp > newest[key][1]:
            newest[key] = (f, stamp)
    keep = {v[0] for v in newest.values()}
    return [f for f, _, _ in records if f not in keep]


def _backup_paths(data, now=None):
    now = now or time.time()
    old = now - KEEP_BACKUP_DAYS * 86400
    data = Path(data)
    by_project = {}
    for f in (data / "recovery-backups").glob("*.json"):
        pid = f.name[:16]
        by_project.setdefault(pid, []).append(f)
    out = []
    for files in by_project.values():
        files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        out += [f for f in files[1:] if f.stat().st_mtime < old]
    out += [f for f in (data / "browser-sessions").glob("*.json") if f.stat().st_mtime < old]
    return out


def _named(data, skip=()):
    """Every 16-character id that anything kept still names: projects, undo history, Case desk,
    render manifests, safety copies, browser-session records. `skip`: files about to be deleted."""
    data = Path(data)
    skip = {Path(s) for s in skip}
    names = set()
    sources = [data / "projects", data / "history", data / "casedesk", data / "recovery-backups", data / "browser-sessions"]
    files = [f for folder in sources for f in folder.glob("*.json")]
    files += list((data / "exports").glob("*/project.json"))
    for f in files:
        if f in skip or f.parent in skip:
            continue
        try:
            names.update(UID.findall(f.read_text(encoding="utf-8", errors="ignore")))
        except OSError:
            pass
    return names


def _unused_paths(data, projects, skip=(), now=None):
    """Folders of deleted projects, render folders no project lists, and uploads nothing names."""
    data = Path(data)
    now = now or time.time()
    named = _named(data, skip)
    out = []
    media = data / "media"
    if media.is_dir():
        for folder in media.iterdir():
            if not folder.is_dir() or not UID.fullmatch(folder.name):
                continue
            if folder.name not in projects:
                if folder.name not in named:
                    out.append(folder)
                continue
            if projects[folder.name].get("is_demo"):
                continue
            for f in folder.iterdir():
                m = UID.match(f.name)
                if not f.is_file() or not m or m.group(0) in named:
                    continue
                if now - f.stat().st_mtime < FRESH_SECONDS:
                    continue
                out.append(f)
    exports = data / "exports"
    listed = {str(x.get("id")) for p in projects.values() for x in (p.get("exports") or [])}
    if exports.is_dir():
        for folder in exports.iterdir():
            if folder.is_dir() and UID.fullmatch(folder.name) and folder.name not in listed and folder.name not in named:
                out.append(folder)
    return [p for p in out if Path(p) not in {Path(s) for s in skip}]


# --------------------------------------------------------------------------- finished videos


def videos(data, projects=None):
    """Every finished render and re-cut of a real (not sample) project, newest first."""
    data = Path(data)
    projects = projects if projects is not None else _projects(data)
    out = []
    for pid, p in projects.items():
        if p.get("is_demo"):
            continue
        title = p.get("title") or "Untitled"
        for x in p.get("exports") or []:
            eid = str(x.get("id", ""))
            folder = data / "exports" / eid
            if not UID.fullmatch(eid) or not folder.is_dir():
                continue
            out.append({
                "kind": "render", "project_id": pid, "project_title": title, "id": eid,
                "label": ("Draft render" if x.get("draft") else "Render"),
                "created_at": x.get("created_at"), "duration": x.get("duration"),
                "size": size_of(folder), "url": x.get("url"),
            })
        for r in _desk(data, pid).get("recuts") or []:
            rid = str(r.get("id", ""))
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", rid):
                continue
            files = [data / "media" / pid / "recut" / f"{rid}.mp4", data / "media" / pid / "recut" / f"{rid}-check"]
            size = sum(size_of(f) for f in files)
            if not size:
                continue
            out.append({
                "kind": "recut", "project_id": pid, "project_title": title, "id": rid, "label": "Re-cut",
                "created_at": r.get("at"), "duration": r.get("duration"), "size": size,
                "url": f"/api/projects/{pid}/recut/file/{rid}",
            })
    out.sort(key=lambda v: str(v.get("created_at") or ""), reverse=True)
    return out


def video_paths(data, kind, pid, vid):
    data = Path(data)
    if kind == "render":
        return [data / "exports" / vid]
    return [data / "media" / pid / "recut" / f"{vid}.mp4", data / "media" / pid / "recut" / f"{vid}-check"]


# --------------------------------------------------------------------------- scan and clean


def category_paths(data, running_ids=(), projects=None, skip=()):
    projects = projects if projects is not None else _projects(data)
    return {
        "cache": _cache_paths(data),
        "work": _work_paths(data),
        "jobs": _job_paths(data, running_ids),
        "backups": _backup_paths(data),
        "unused": _unused_paths(data, projects, skip),
    }


def scan(data, running_ids=()):
    projects = _projects(data)
    paths = category_paths(data, running_ids, projects)
    cats = []
    for key in ORDER:
        label, detail = LABELS[key]
        items = [p for p in paths[key] if _inside(data, p)]
        cats.append({"id": key, "label": label, "detail": detail, "count": len(items),
                     "bytes": sum(size_of(p) for p in items)})
    vids = videos(data, projects)
    total = size_of(data)
    return {"categories": cats, "videos": vids, "total_bytes": total,
            "kept_bytes": total - sum(c["bytes"] for c in cats) - sum(v["size"] for v in vids)}


def remove(data, paths):
    """Delete files and folders inside the data folder; returns the bytes freed."""
    freed = 0
    for p in paths:
        p = Path(p)
        if not p.exists() or not _inside(data, p):
            continue
        n = size_of(p)
        try:
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
            freed += n
        except OSError:
            pass
    return freed
