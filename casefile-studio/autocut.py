"""NyRA AutoCut inside Casefile (v0.6.3).

The desktop app (autocut/, Electron) talks to its main process through 16 IPC
handlers. In Casefile the same React interface talks to these /api/autocut
routes instead, through a small browser shim of `window.electronAPI`
(web/src/autocut/electronApi.js). The work itself is unchanged:

* Captions: the desktop's own caption-engine/align_engine.py, as a
  subprocess, with its NYRA_PROGRESS lines and tqdm "Align: N%" output parsed
  exactly as main.js does.
* Prepare scenes: the desktop's own src/scenePlannerCore.js, run with Node
  (autocut/server/planner.mjs), so the scene count and boundaries are the
  desktop app's, never a re-implementation.
* Build video: the desktop's own remotion/scripts/buildFromElectron.js with
  Node, Remotion and the headless Chrome installed in the image.

Browser-forced differences: files are uploaded into Casefile storage (under
CASEFILE_DATA_DIR/autocut) instead of picked from disk; "folders" are made by
the server; finished files are downloaded. Every path the browser sends back
must resolve inside that AutoCut folder.
"""

from __future__ import annotations

import base64
import datetime as _dt
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from fastapi import File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse

import storage
from storage import ROOT, atomic_json, now, uid

AUTOCUT_ROOT = ROOT / "autocut"
NAME = "NyRA AutoCut"
VERSION = "1.0.2"  # the desktop app this copy came from (autocut/package.json)

# -- where things live -------------------------------------------------------


def data_root() -> Path:
    """AutoCut's storage, inside Casefile's (honours CASEFILE_DATA_DIR)."""
    return storage.DATA / "autocut"  # read each time: follows CASEFILE_DATA_DIR (and the tests' folder)


def node_modules_root() -> Path:
    """The runtime packages buildFromElectron.js needs (fs-extra, Remotion)."""
    configured = os.environ.get("NYRA_NODE_MODULES")
    if configured:
        return Path(configured)
    return AUTOCUT_ROOT / "runtime-resources" / "node_modules"


def node_executable() -> str | None:
    return os.environ.get("NYRA_NODE") or shutil.which("node")


def browser_executable() -> str | None:
    """The headless Chrome `npx remotion browser ensure` put in the image.

    Remotion keeps its browser under the nearest package.json's node_modules,
    but buildFromElectron.js renders from a fresh temporary workspace, where
    that cache is empty, so the path is handed over explicitly."""
    configured = os.environ.get("NYRA_BROWSER_EXECUTABLE")
    if configured:
        return configured if Path(configured).exists() else None
    cache = node_modules_root() / ".remotion"
    if not cache.is_dir():
        return None
    for name in ("chrome-headless-shell", "headless_shell", "chrome"):
        for found in sorted(cache.rglob(name)):
            if found.is_file() and os.access(found, os.X_OK):
                return str(found)
    return None


def caption_engine_script() -> Path:
    return AUTOCUT_ROOT / "caption-engine" / "align_engine.py"


def caption_engine_available() -> bool:
    """stable-ts (with its PyTorch) is optional, as Whisper is in Casefile."""
    configured = os.environ.get("NYRA_CAPTION_PYTHON")
    if configured:
        return Path(configured).exists()
    try:
        import importlib.util

        return importlib.util.find_spec("stable_whisper") is not None
    except (ImportError, ValueError):
        return False


def caption_python() -> str:
    return os.environ.get("NYRA_CAPTION_PYTHON") or sys.executable


def inside(path, *, must_exist=True, kind="file") -> Path:
    """A path the browser sent back, which must be in AutoCut's storage."""
    if not isinstance(path, str) or not path.strip():
        raise HTTPException(422, "Choose the file again.")
    root = data_root().resolve()
    resolved = Path(path).expanduser()
    resolved = (resolved if resolved.is_absolute() else root / resolved).resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise HTTPException(422, "That file is not in AutoCut's workspace. Choose it again.")
    if must_exist:
        if kind == "folder" and not resolved.is_dir():
            raise HTTPException(422, f"The folder was not found: {resolved.name}. Choose it again.")
        if kind == "file" and not resolved.is_file():
            raise HTTPException(422, f"The file was not found: {resolved.name}. Choose it again.")
    return resolved


def _stamp() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H.%M.%S") + " " + uuid.uuid4().hex[:4]


def new_folder(kind: str) -> Path:
    folder = data_root() / kind / _stamp()
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def one_of(value, allowed, default):
    """`allowed.has(value) ? value : default` (a list or object is never in the set)."""
    return value if isinstance(value, str) and value in allowed else default


# -- settings (main.js readSettings / writeSettings) ------------------------

DEFAULT_SETTINGS = {
    "defaultExportFolder": "",
    "startupWorkspace": "build",
    "appearanceTheme": "dark",
    "interfaceSize": "standard",
}
WORKSPACE_MODES = {"captions", "prepare", "build"}
APPEARANCE_THEMES = {"dark", "light"}
INTERFACE_SIZES = {"standard", "comfortable", "large"}


def settings_path() -> Path:
    return data_root() / "settings.json"


def read_settings() -> dict:
    try:
        saved = json.loads(settings_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return dict(DEFAULT_SETTINGS)
    if not isinstance(saved, dict):
        saved = {}
    out = {**DEFAULT_SETTINGS, **saved}
    out["startupWorkspace"] = one_of(saved.get("startupWorkspace"), WORKSPACE_MODES, "build")
    out["appearanceTheme"] = one_of(saved.get("appearanceTheme"), APPEARANCE_THEMES, "dark")
    out["interfaceSize"] = one_of(saved.get("interfaceSize"), INTERFACE_SIZES, "standard")
    return out


def write_settings(settings) -> dict:
    settings = settings if isinstance(settings, dict) else {}
    folder = settings.get("defaultExportFolder")
    safe = {
        "defaultExportFolder": folder if isinstance(folder, str) else "",
        "startupWorkspace": one_of(settings.get("startupWorkspace"), WORKSPACE_MODES, "build"),
        "appearanceTheme": one_of(settings.get("appearanceTheme"), APPEARANCE_THEMES, "dark"),
        "interfaceSize": one_of(settings.get("interfaceSize"), INTERFACE_SIZES, "standard"),
    }
    if safe["defaultExportFolder"]:
        # a browser can only "choose" a folder the server made; a stale one is dropped
        try:
            inside(safe["defaultExportFolder"], kind="folder")
        except HTTPException:
            safe["defaultExportFolder"] = ""
    settings_path().parent.mkdir(parents=True, exist_ok=True)
    atomic_json(settings_path(), safe)
    return safe


# -- render options (main.js createRenderOptions, line for line) -------------

FONT_FAMILIES = {
    "Arial", "Arial Black", "Druk Wide", "Avenir Next", "Avenir Next Condensed", "Futura",
    "Helvetica Neue", "Gill Sans", "Copperplate", "Verdana", "Trebuchet MS", "Georgia", "Impact",
}
MOTIONS = {
    "none", "alternate", "zoom-in", "zoom-out", "pan-left", "pan-right",
    "pan-up", "pan-down", "zoom-in-left", "zoom-in-right",
}
EFFECTS = {"none", "cinematic", "warm", "monochrome", "vivid", "cool", "vintage", "dreamy", "noir", "soft"}
MOTION_STRENGTHS = {"gentle", "normal", "strong"}
TRANSITIONS = {
    "none", "alternate", "crossfade", "mix", "black-fade", "slide-left", "slide-right",
    "slide-up", "slide-down", "wipe-left", "wipe-right", "page-left", "page-right",
    "zoom-through", "blur-dissolve", "white-flash",
}
DEFAULT_MOTION_ORDER = ["zoom-in", "pan-left", "zoom-out", "pan-right"]
DEFAULT_TRANSITION_ORDER = ["crossfade", "mix", "page-left", "wipe-left"]
POSITIONS = {"top", "center", "bottom"}
ASPECT_RATIOS = {"16:9", "9:16"}  # Casefile addition; the desktop app is 16:9 only


def js_number(value) -> float:
    """JavaScript's Number(value), for the inputs a form can send."""
    if value is None:
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return 0.0
        try:
            if re.fullmatch(r"[+-]?0[xX][0-9a-fA-F]+", text):
                return float(int(text, 16))
            if re.fullmatch(r"[+-]?(Infinity|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)", text):
                return float(text.replace("Infinity", "inf"))
        except ValueError:
            pass
        return math.nan
    return math.nan


def clamp_number(value, minimum, maximum, fallback):
    if value is _MISSING:
        return fallback
    parsed = js_number(value)
    if not math.isfinite(parsed):
        return fallback
    out = min(maximum, max(minimum, parsed))
    return int(out) if float(out).is_integer() else out


_MISSING = object()


def _get(mapping, key):
    """`mapping.key` in JavaScript: undefined (here _MISSING) when absent."""
    return mapping.get(key, _MISSING) if isinstance(mapping, dict) else _MISSING


def safe_color(value, fallback):
    return value if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else fallback


def _order(value, allowed, default):
    if isinstance(value, list):
        picked = [v for v in value if one_of(v, allowed, None) and v != "alternate"][:12]
        if picked:
            return picked
    return list(default)


def create_render_options(data) -> dict:
    data = data if isinstance(data, dict) else {}
    subtitle = data.get("subtitleStyle") or {}
    visual = data.get("visualStyle") or {}
    subtitle = subtitle if isinstance(subtitle, dict) else {}
    visual = visual if isinstance(visual, dict) else {}
    tracks = []
    for track in data.get("backgroundTracks") if isinstance(data.get("backgroundTracks"), list) else []:
        if not isinstance(track, dict) or not isinstance(track.get("path"), str) or not track["path"].strip():
            continue
        start = clamp_number(_get(track, "startSeconds"), 0, 86_400, 0)
        end_raw = _get(track, "endSeconds")
        has_end = end_raw not in ("", None, _MISSING)
        end = clamp_number(end_raw, 0, 86_400, start) if has_end else None
        if end is not None and end <= start:
            raise ValueError(f'Background audio "{Path(track["path"]).name}" must end after it starts.')
        tracks.append(
            {
                "sourcePath": track["path"],
                "startSeconds": start,
                "endSeconds": end,
                "volume": clamp_number(_get(track, "volume"), 0, 100, 15) / 100,
                "loop": track.get("loop") is not False,
            }
        )
    custom_font = subtitle.get("customFontPath")
    return {
        "displaySubtitleFile": data.get("displaySubtitleFile") if isinstance(data.get("displaySubtitleFile"), str) else "",
        "subtitleStyle": {
            "fontFamily": one_of(subtitle.get("fontFamily"), FONT_FAMILIES, "Arial"),
            "customFontPath": custom_font if isinstance(custom_font, str) else "",
            "fontSize": clamp_number(_get(subtitle, "fontSize"), 24, 120, 64),
            "color": safe_color(subtitle.get("color"), "#ffffff"),
            "strokeWidth": clamp_number(_get(subtitle, "strokeWidth"), 0, 12, 4),
            "strokeColor": safe_color(subtitle.get("strokeColor"), "#000000"),
            "position": one_of(subtitle.get("position"), POSITIONS, "bottom"),
            "backgroundOpacity": clamp_number(_get(subtitle, "backgroundOpacity"), 0, 1, 0),
        },
        "visualStyle": {
            "aspectRatio": one_of(visual.get("aspectRatio"), ASPECT_RATIOS, "16:9"),
            "motion": one_of(visual.get("motion"), MOTIONS, "alternate"),
            "motionOrder": _order(visual.get("motionOrder"), MOTIONS, DEFAULT_MOTION_ORDER),
            "motionStrength": one_of(visual.get("motionStrength"), MOTION_STRENGTHS, "normal"),
            "fadeSeconds": clamp_number(_get(visual, "fadeSeconds"), 0, 1.5, 0),
            "effect": one_of(visual.get("effect"), EFFECTS, "none"),
            "transition": one_of(visual.get("transition"), TRANSITIONS, "none"),
            "transitionOrder": _order(visual.get("transitionOrder"), TRANSITIONS, DEFAULT_TRANSITION_ORDER),
            "transitionSeconds": clamp_number(_get(visual, "transitionSeconds"), 0.1, 1.5, 0.45),
        },
        "backgroundTracks": tracks,
    }


# -- uploads ("Choose" in the desktop app) ----------------------------------

UPLOAD_KINDS = {
    # kind: (allowed suffixes, several files?)
    "images": ({".png", ".jpg", ".jpeg"}, True),
    "srt": ({".srt"}, False),
    "script": ({".txt", ".md"}, False),
    "audio": ({".mp3"}, False),
    "background": ({".mp3", ".wav", ".m4a", ".aac", ".ogg"}, True),
    "font": ({".otf", ".ttf", ".woff", ".woff2"}, False),
}
KIND_LABELS = {
    "images": "PNG or JPG images",
    "srt": "an SRT subtitle file",
    "script": "a TXT or MD script",
    "audio": "an MP3",
    "background": "MP3, WAV, M4A, AAC or OGG audio",
    "font": "an OTF, TTF, WOFF or WOFF2 font",
}


def safe_name(name: str, fallback: str) -> str:
    name = Path(str(name or "").replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f/]", "", name).strip().lstrip(".")
    return name[:180] or fallback


async def save_upload(file: UploadFile, target: Path, limit_bytes: int):
    size = 0
    with open(target, "wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > limit_bytes:
                out.close()
                target.unlink(missing_ok=True)
                raise HTTPException(413, f"{target.name} is larger than the upload limit.")
            out.write(chunk)


# -- jobs (progress events, kept in Casefile's job list) ----------------------

EVENTS: dict[str, list] = {}
PLANS: dict[str, dict] = {}
BUSY = {"autocut-captions": threading.Lock(), "autocut-build": threading.Lock()}


def _app_info(version: str) -> dict:
    machine = platform.machine().lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine, machine or "unknown")
    return {
        "name": NAME,
        "version": VERSION,
        "platform": sys.platform,
        "architecture": arch,
        "electronVersion": "",
        "host": f"Casefile Studio v{version}",
    }


def install(app, JOBS, job_update, LOCK, max_upload_mb):
    """Add the /api/autocut routes (call before the app's catch-all route)."""

    def start_job(kind, work):
        lock = BUSY[kind]
        if not lock.acquire(blocking=False):
            what = "Captions are" if kind == "autocut-captions" else "A video is"
            raise HTTPException(409, f"{what} already being made in AutoCut. Wait for it to finish.")
        job_id = uid()
        with LOCK:
            JOBS[job_id] = {
                "id": job_id,
                "project_id": "autocut",
                "kind": kind,
                "status": "running",
                "progress": 0,
                "message": "Starting",
                "cancel_requested": False,
                "created_at": now(),
                "updated_at": now(),
            }
        EVENTS[job_id] = []
        job_update(job_id)
        last_write = [0.0]

        def emit(event):
            EVENTS[job_id].append(event)
            percent = event.get("percent", event.get("progress"))
            fields = {}
            if isinstance(percent, (int, float)):
                fields["progress"] = round(float(percent), 1)
            if event.get("stage"):
                fields["message"] = str(event["stage"])[:300]
            moment = time.time()
            if event.get("type") in ("error", "complete") or moment - last_write[0] >= 1.0:
                last_write[0] = moment
                job_update(job_id, **fields)
            else:
                with LOCK:
                    JOBS[job_id].update(fields)

        def run():
            try:
                result = work(emit)
            except Exception as error:  # the desktop app returns {success:false, message}
                result = {"success": False, "message": str(error)}
            finally:
                lock.release()
            job_update(
                job_id,
                status="done" if result.get("success") else "error",
                progress=100 if result.get("success") else JOBS[job_id].get("progress", 0),
                message="Complete" if result.get("success") else str(result.get("message") or "Failed")[:1600],
                result=result,
            )
            # keep only the newest few finished jobs' events in memory
            finished = [k for k in EVENTS if k != job_id and JOBS.get(k, {}).get("status") not in ("running", "queued")]
            for old in finished[:-20]:
                EVENTS.pop(old, None)

        threading.Thread(target=run, name=f"{kind}-{job_id}", daemon=True).start()
        return {"job_id": job_id}

    @app.get("/api/autocut/info")
    def autocut_info():
        info = _app_info(app.version)
        info.update(
            {
                "captionEngine": caption_engine_available(),
                "node": bool(node_executable()),
                "renderer": node_modules_root().joinpath("@remotion", "renderer").is_dir(),
                "browser": bool(browser_executable()),
            }
        )
        return info

    @app.get("/api/autocut/settings")
    def autocut_get_settings():
        return read_settings()

    @app.post("/api/autocut/settings")
    async def autocut_save_settings(request: Request):
        try:
            body = await request.json()
        except ValueError:
            body = {}
        try:
            return {"success": True, "settings": write_settings(body)}
        except Exception as error:
            return {"success": False, "message": str(error)}

    @app.post("/api/autocut/folder")
    def autocut_folder(kind: str = Query(default="exports")):
        """'Choose folder' for outputs: the server makes a fresh folder."""
        if kind not in ("exports", "captions"):
            raise HTTPException(422, "Unknown folder kind.")
        return {"path": str(new_folder(kind))}

    @app.post("/api/autocut/upload")
    async def autocut_upload(
        kind: str = Form(...),
        files: list[UploadFile] = File(...),
        folder: str = Form(default=""),
    ):
        if kind not in UPLOAD_KINDS:
            raise HTTPException(422, "Unknown upload kind.")
        allowed, several = UPLOAD_KINDS[kind]
        files = [f for f in files if f.filename]
        if kind == "images":
            files = [f for f in files if Path(f.filename).suffix.lower() in allowed]
            if not files:
                raise HTTPException(422, "This folder has no PNG or JPG images.")
            if len(files) > 5000:
                raise HTTPException(422, "Choose a folder with at most 5000 images.")
        else:
            if not files:
                raise HTTPException(422, "Choose a file.")
            if not several and len(files) > 1:
                raise HTTPException(422, "Choose one file.")
            if len(files) > 50:
                raise HTTPException(422, "Choose at most 50 files at a time.")
            for f in files:
                if Path(f.filename).suffix.lower() not in allowed:
                    raise HTTPException(422, f"{safe_name(f.filename, 'This file')} is not {KIND_LABELS[kind]}.")
        base = data_root() / "uploads" / _stamp()
        limit = max_upload_mb * 1024 * 1024
        if kind == "images":
            target_dir = base / safe_name(folder, "images")
            target_dir.mkdir(parents=True, exist_ok=True)
            names = set()
            for f in files:
                name = safe_name(f.filename, "image.jpg")
                if name.lower() in names:
                    continue
                names.add(name.lower())
                await save_upload(f, target_dir / name, limit)
            return {"path": str(target_dir), "count": len(names)}
        base.mkdir(parents=True, exist_ok=True)
        paths = []
        for index, f in enumerate(files):
            target_dir = base if len(files) == 1 else base / f"{index + 1:03d}"
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / safe_name(f.filename, f"file{Path(f.filename).suffix.lower()}")
            await save_upload(f, target, limit)
            paths.append(str(target))
        return {"paths": paths} if several else {"path": paths[0]}

    @app.get("/api/autocut/file")
    def autocut_file(path: str = Query(...)):
        """'Export folder' in the browser: download a finished file."""
        target = inside(path)
        media = {
            ".mp4": "video/mp4",
            ".srt": "application/x-subrip",
            ".json": "application/json",
        }.get(target.suffix.lower(), "application/octet-stream")
        return FileResponse(target, media_type=media, filename=target.name)

    @app.get("/api/autocut/jobs/{job_id}")
    def autocut_job(job_id: str, after: int = Query(default=0, ge=0)):
        job = JOBS.get(job_id)
        if not job or job.get("project_id") != "autocut":
            raise HTTPException(404, "This AutoCut job was not found. The server may have restarted.")
        events = EVENTS.get(job_id, [])
        return {
            "status": job["status"],
            "message": job.get("message", ""),
            "events": events[after:],
            "next": len(events),
            "result": job.get("result") if job["status"] not in ("running", "queued") else None,
        }

    # -- 1. Captions -----------------------------------------------------------

    @app.post("/api/autocut/captions")
    async def autocut_captions(request: Request):
        body = await request.json()
        body = body if isinstance(body, dict) else {}
        audio, script, output = body.get("audioFile"), body.get("scriptFile"), body.get("outputFolder")
        model = body.get("model") or "small.en"
        language = body.get("language") or "en"
        if not audio or not script or not output:
            return {"success": False, "message": "Select the narration audio, exact story script, and caption output folder."}
        if not caption_engine_script().exists():
            return {"success": False, "message": f"Caption engine was not found:\n{caption_engine_script()}"}
        if not caption_engine_available():
            return {
                "success": False,
                "message": "The local caption engine is not installed. CapCut SRT and the original NyRA workflow are still available.",
            }
        audio_path, script_path = inside(audio), inside(script)
        output_path = inside(output, must_exist=False)
        if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,40}", str(model)) or not re.fullmatch(r"[A-Za-z\-]{1,12}", str(language)):
            return {"success": False, "message": "Unknown caption model or language."}
        output_path.mkdir(parents=True, exist_ok=True)
        command = [
            caption_python(), str(caption_engine_script()),
            "--audio", str(audio_path), "--script", str(script_path), "--output", str(output_path),
            "--model", str(model), "--language", str(language),
        ]
        return start_job("autocut-captions", lambda emit: run_caption_engine(command, emit))

    # -- 2. Prepare scenes ------------------------------------------------------

    @app.post("/api/autocut/prepare")
    async def autocut_prepare(request: Request):
        body = await request.json()
        body = body if isinstance(body, dict) else {}
        if not body.get("srtFile") or not body.get("scriptFile"):
            return {"success": False, "message": "Select the original CapCut SRT and complete story script."}
        try:
            srt = inside(body["srtFile"]).read_text(encoding="utf-8")
            script = inside(body["scriptFile"]).read_text(encoding="utf-8")
            out = run_planner({"op": "plan", "srt": srt, "script": script})
        except HTTPException as error:
            return {"success": False, "message": error.detail}
        except Exception as error:
            return {"success": False, "message": str(error)}
        if not out.get("success"):
            return {"success": False, "message": out.get("message") or "Scene analysis failed."}
        plan_id = str(uuid.uuid4())
        PLANS[plan_id] = {"captions": out["captions"], "createdAt": time.time()}
        for old in list(PLANS)[:-50]:  # the desktop keeps plans for the app's lifetime
            PLANS.pop(old, None)
        return {
            "success": True,
            "planId": plan_id,
            "originalCaptionCount": len(out["captions"]),
            "originalCaptions": out["captions"],
            "scenes": out["scenes"],
        }

    @app.post("/api/autocut/export-plan")
    async def autocut_export_plan(request: Request):
        body = await request.json()
        body = body if isinstance(body, dict) else {}
        plan = PLANS.get(str(body.get("planId") or ""))
        if not plan:
            return {"success": False, "message": "This scene review session expired. Analyse the source files again."}
        try:
            # never trust scene times or text from the browser: rebuilt from the stored captions
            out = run_planner({"op": "export", "captions": plan["captions"], "ranges": body.get("ranges")})
            if not out.get("success"):
                raise ValueError(out.get("message") or "Scene export failed.")
            folder = new_folder("scenes")
            srt_path = folder / "scene-captions.srt"
            manifest_path = folder / "scene-captions.json"
            srt_path.write_text(out["srt"], encoding="utf-8")
            manifest_path.write_text(json.dumps(out["manifest"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception as error:
            return {"success": False, "message": str(error)}
        return {"success": True, "srtPath": str(srt_path), "manifestPath": str(manifest_path), "sceneCount": out["sceneCount"]}

    # -- 3. Build video ---------------------------------------------------------

    @app.post("/api/autocut/build")
    async def autocut_build(request: Request):
        body = await request.json()
        body = body if isinstance(body, dict) else {}
        try:
            options = create_render_options(body)
        except ValueError as error:
            return {"success": False, "message": str(error)}
        try:
            images = inside(body.get("imagesFolder"), kind="folder")
            srt = inside(body.get("srtFile"))
            audio = inside(body["audioFile"]) if body.get("audioFile") else None
            output = inside(body.get("outputFolder"), must_exist=False)
            if options["displaySubtitleFile"]:
                options["displaySubtitleFile"] = str(inside(options["displaySubtitleFile"]))
            if options["subtitleStyle"]["customFontPath"]:
                options["subtitleStyle"]["customFontPath"] = str(inside(options["subtitleStyle"]["customFontPath"]))
            for track in options["backgroundTracks"]:
                track["sourcePath"] = str(inside(track["sourcePath"]))
        except HTTPException as error:
            return {"success": False, "message": error.detail}
        project = AUTOCUT_ROOT / "remotion"
        script = project / "scripts" / "buildFromElectron.js"
        modules = node_modules_root()
        node = node_executable()
        if not project.exists():
            return {"success": False, "message": f"Remotion project was not found:\n{project}"}
        if not script.exists():
            return {"success": False, "message": f"Build script was not found:\n{script}"}
        if not node:
            return {"success": False, "message": "Node.js was not found, so AutoCut cannot build videos on this computer."}
        if not modules.exists():
            return {"success": False, "message": f"Application dependencies were not found:\n{modules}"}
        if not (modules / "fs-extra" / "package.json").exists():
            return {"success": False, "message": f"The fs-extra dependency was not packaged:\n{modules / 'fs-extra' / 'package.json'}"}
        output.mkdir(parents=True, exist_ok=True)
        encoded = base64.b64encode(json.dumps(options).encode("utf-8")).decode("ascii")
        command = [node, str(script), str(images), str(srt), str(audio) if audio else "", str(output), encoded]
        env = child_environment()
        title = Path(audio or srt).stem.strip() or None  # v0.6.4 the finished videos library shows this name
        return start_job("autocut-build", lambda emit: run_build(command, project, env, output, emit, title=title))


def child_environment() -> dict:
    modules = str(node_modules_root())
    existing = os.environ.get("NODE_PATH", "")
    env = {
        **os.environ,
        "NODE_PATH": f"{modules}{os.pathsep}{existing}" if existing else modules,
        "NYRA_NODE_MODULES": modules,
    }
    browser = browser_executable()
    if browser:
        env["NYRA_BROWSER_EXECUTABLE"] = browser
    return env


def run_planner(request: dict) -> dict:
    node = node_executable()
    if not node:
        raise RuntimeError("Node.js was not found, so AutoCut cannot prepare scenes on this computer.")
    done = subprocess.run(
        [node, str(AUTOCUT_ROOT / "server" / "planner.mjs")],
        input=json.dumps(request),
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "NODE_NO_WARNINGS": "1"},
    )
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise RuntimeError((done.stderr or "The scene planner did not answer.").strip()[-1600:])


def _parse_marker(line: str, marker: str):
    position = line.find(marker)
    if position == -1:
        return None
    try:
        return json.loads(line[position + len(marker):])
    except ValueError:
        return None


def run_build(command, cwd, env, output_folder: Path, emit, title=None) -> dict:
    """main.js 'build-video': spawn buildFromElectron.js, relay REMOTION_PROGRESS."""
    try:
        child = subprocess.Popen(
            command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
    except OSError as error:
        emit({"type": "error", "stage": "Could not start build", "message": str(error)})
        return {"success": False, "message": str(error)}
    error_output = []

    def read_stderr():
        for line in child.stderr:
            line = line.rstrip("\n")
            error_output.append(line + "\n")
            event = _parse_marker(line, "REMOTION_PROGRESS:")
            if event is not None:
                emit(event)

    reader = threading.Thread(target=read_stderr, daemon=True)
    reader.start()
    for line in child.stdout:
        event = _parse_marker(line.rstrip("\n"), "REMOTION_PROGRESS:")
        if event is not None:
            emit(event)
    exit_code = child.wait()
    reader.join(timeout=5)
    if exit_code == 0:
        try:  # v0.6.4 a name and date for the finished videos library
            (output_folder / "build.json").write_text(json.dumps({
                "title": title or f"AutoCut video {output_folder.name}",
                "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            }), encoding="utf-8")
        except OSError:
            pass
        return {"success": True, "outputPath": str(output_folder / "final-video.mp4")}
    message = "".join(error_output).strip()[-6000:] or f"Video build failed with exit code {exit_code}."
    emit({"type": "error", "stage": "Video build failed", "message": message})
    return {"success": False, "message": message}


ALIGN_PERCENT = re.compile(r"Align:\s*(\d{1,3})%")


def run_caption_engine(command, emit) -> dict:
    """main.js 'generate-captions': spawn align_engine.py and relay its progress."""
    started = time.time()
    env = {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        # Whisper's model download lands in Casefile's storage, so it is made once
        "XDG_CACHE_HOME": os.environ.get("NYRA_MODEL_CACHE") or str(data_root() / "models"),
    }
    try:
        child = subprocess.Popen(
            command, cwd=str(caption_engine_script().parent), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except OSError as error:
        emit({"type": "error", "stage": "Could not start caption engine", "message": str(error)})
        return {"success": False, "message": str(error)}
    state = {"completion": None, "last_align": -1, "buffer": ""}
    error_output = []

    def parse_line(line):
        event = _parse_marker(line, "NYRA_PROGRESS:")
        if event is None:
            return
        if event.get("type") == "complete":
            event = {**event, "alignPercent": 100, "elapsedSeconds": time.time() - started, "remainingSeconds": 0}
            state["completion"] = event
        emit(event)

    def parse_alignment(text):
        state["buffer"] = (state["buffer"] + text)[-8192:]
        matches = ALIGN_PERCENT.findall(state["buffer"])
        if not matches:
            return
        percent = max(0, min(100, int(matches[-1])))
        if percent <= state["last_align"]:
            return
        state["last_align"] = percent
        elapsed = time.time() - started
        emit(
            {
                "type": "progress",
                "stage": "Aligning script to narration",
                "progress": 15 + percent * 0.67,
                "alignPercent": percent,
                "elapsedSeconds": elapsed,
                "remainingSeconds": (elapsed / percent) * (100 - percent) if percent > 0 else None,
            }
        )

    def read_stderr():
        while True:
            chunk = child.stderr.read1(65536) if hasattr(child.stderr, "read1") else child.stderr.read(4096)
            if not chunk:
                break
            text = chunk.decode("utf-8", errors="replace")
            parse_alignment(text)
            for line in re.split(r"[\r\n]+", text):
                if line:
                    parse_line(line)
            if "Align:" not in text and "Adjustment:" not in text:
                error_output.append(text)

    reader = threading.Thread(target=read_stderr, daemon=True)
    reader.start()
    for raw in child.stdout:
        parse_line(raw.decode("utf-8", errors="replace").rstrip("\r\n"))
    exit_code = child.wait()
    reader.join(timeout=5)
    completion = state["completion"]
    if exit_code == 0 and completion:
        return {"success": True, **completion, "captionCount": (completion.get("report") or {}).get("captionCount") or 0}
    message = "".join(error_output).strip()[-6000:] or f"Caption generation failed with exit code {exit_code}."
    emit({"type": "error", "stage": "Caption generation failed", "message": message})
    return {"success": False, "message": message}
