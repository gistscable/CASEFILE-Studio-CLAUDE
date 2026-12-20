from __future__ import annotations
import asyncio, base64, copy, hmac, json, os, re, shutil, subprocess, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse
import httpx
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image, ImageOps
import ai, renderer, editorial, production, episode, fetcher, casedesk, cleanup, captionfix, discovery, voicegen, autotiming, recut, colabvoice, voicepace, captionstyle, effects, cta, watermark, cutaways, basefill, picture, stickers, history
import cinelines
import freeedit
import autocut  # v0.6.3 NyRA AutoCut sub-app
import library  # v0.6.4 Finished videos library
import grading
import motion as motiongfx
import sfxlib
import presets as presetlib
import favourites as favlib
import niches
import thumbnails
import sportsedit
import sound as sfxplan
import music as musiclib
import musicbank
import soundbites
from storage import (
    ROOT,
    DATA,
    asset_reference,
    resolve_asset,
    LOCK,
    now,
    uid,
    atomic_json,
    get_project,
    save_project,
    projects,
    new_project,
    build_scenes,
    checkpoint,
    add_message,
    seed,
)

seed()
app = FastAPI(title="Casefile Studio", version="0.6.4", docs_url="/api/docs")

# v0.5.2 The largest file you can upload, in MB (per file). This one line is the limit: the browser reads it from
# /api/bootstrap, so its checks and labels follow. Change the number here, or set CASEFILE_MAX_UPLOAD_MB in the
# environment (for example CASEFILE_MAX_UPLOAD_MB=20480 for 20 GB) without editing the code.
MAX_UPLOAD_MB = 10240
try:
    MAX_UPLOAD_MB = max(1, int(os.environ.get("CASEFILE_MAX_UPLOAD_MB") or MAX_UPLOAD_MB))
except ValueError:
    pass


def upload_limit_text(mb=None):
    """'10 GB' / '512 MB': the limit as people read it."""
    mb = MAX_UPLOAD_MB if mb is None else mb
    return f"{mb / 1024:g} GB" if mb >= 1024 and mb % 1024 == 0 else (f"{mb / 1024:.1f} GB" if mb >= 1024 else f"{mb} MB")


@app.middleware("http")
async def optional_basic_auth(request: Request, call_next):
    """Password gate for public hosting.

    Inactive unless both BASIC_AUTH_USER and BASIC_AUTH_PASSWORD are set in
    the environment (e.g. on Render). Protects every route, including the
    static frontend and media files.
    """
    user = os.environ.get("BASIC_AUTH_USER", "")
    password = os.environ.get("BASIC_AUTH_PASSWORD", "")
    if user and password:
        expected = "Basic " + base64.b64encode(
            f"{user}:{password}".encode("utf-8")
        ).decode("ascii")
        provided = request.headers.get("authorization", "")
        if not hmac.compare_digest(
            provided.encode("utf-8"), expected.encode("ascii")
        ):
            return JSONResponse(
                {"detail": "Authentication required."},
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Casefile Studio"'},
            )
    return await call_next(request)


POOL = ThreadPoolExecutor(max_workers=4)
RENDER_LOCK = threading.Semaphore(1)
SESSIONS = {}
JOBS = {}
for path in (DATA / "jobs").glob("*.json"):
    try:
        j = json.loads(path.read_text())
        if j["status"] in ("queued", "running"):
            j.update(
                status="interrupted",
                message="Server restarted. Please run this operation again.",
            )
            atomic_json(path, j)
        JOBS[j["id"]] = j
    except (ValueError, KeyError):
        pass


@app.middleware("http")
async def session(request: Request, call_next):
    # An opaque browser-session header also works inside cross-site live-preview
    # iframes where third-party cookies are blocked. It never contains the API key.
    sid = request.headers.get("x-casefile-session") or request.cookies.get(
        "casefile_session"
    )
    fresh = not sid or not re.fullmatch(r"[a-f0-9]{32}", sid)
    if fresh:
        sid = uuid.uuid4().hex
    request.state.session = sid
    if (
        request.method in ("POST", "PATCH", "DELETE")
        and re.match(r"^/api/projects/[a-f0-9]{16}(?:/|$)", request.url.path)
        and not request.url.path.endswith("/production-plan")
    ):
        project_id = request.url.path.split("/")[3]
        if any(
            j["project_id"] == project_id
            and j["status"] in ("queued", "running")
            and j["kind"] != "render"
            for j in list(JOBS.values())
        ):
            return JSONResponse(
                {
                    "detail": "This project is read-only while its current AI/production operation runs. Wait for it to finish or cancel it."
                },
                status_code=409,
            )
    response = await call_next(request)
    if fresh and request.url.path.startswith("/api"):
        secure = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
        response.set_cookie(
            "casefile_session",
            sid,
            httponly=True,
            samesite="strict",
            secure=secure,
            max_age=86400,
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def project_or_404(id):
    try:
        return get_project(id)
    except FileNotFoundError:
        raise HTTPException(404, "Project not found.")


def config(request):
    cfg = SESSIONS.get(request.state.session)
    if not cfg or not cfg.get("key"):
        raise HTTPException(
            412,
            "Connect an AI API key in Settings first. Local editing and video rendering do not need one.",
        )
    return copy.deepcopy(cfg)


def public_config(request):
    cfg = SESSIONS.get(request.state.session, {})
    return {
        "connected": bool(cfg.get("key")),
        "model": cfg.get("model", "gpt-4.1"),
        "research_model": cfg.get("research_model", "gpt-4.1"),
        "speech_model": cfg.get("speech_model", "gpt-4o-mini-tts"),
        "voice": cfg.get("voice", "onyx"),
        "max_upload_mb": MAX_UPLOAD_MB,  # v0.5.2 the per-file upload limit (the browser checks against it)
    }


def job_update(id, **fields):
    with LOCK:
        JOBS[id].update(fields, updated_at=now())
        atomic_json(DATA / "jobs" / f"{id}.json", JOBS[id])


def spawn(project_id, kind, work):
    with LOCK:
        if any(
            j["project_id"] == project_id and j["status"] in ("running", "queued")
            for j in JOBS.values()
        ):
            raise HTTPException(
                409,
                "An operation is already running for this project. Wait for it to finish or cancel it.",
            )
        id = uid()
        JOBS[id] = {
            "id": id,
            "project_id": project_id,
            "kind": kind,
            "status": "queued",
            "progress": 0,
            "message": "Queued",
            "cancel_requested": False,
            "created_at": now(),
            "updated_at": now(),
        }
        job_update(id)

    def run():
        try:
            job_update(id, status="running", message="Starting")
            def progress(percent, message, **extra):
                job_update(id, progress=percent, message=message, **extra)
            cancelled = lambda: JOBS[id].get("cancel_requested", False)
            result = work(progress, cancelled)
            if cancelled():
                job_update(
                    id,
                    status="cancelled",
                    message="Cancelled. Completed AI requests may still incur charges.",
                )
            else:
                job_update(
                    id,
                    status="done",
                    progress=100,
                    message="Complete",
                    result=result or {},
                )
        except Exception as e:
            message = str(e)
            job_update(
                id,
                status="cancelled" if JOBS[id].get("cancel_requested") else "error",
                message=message[:1600],
            )

    POOL.submit(run)
    return {"job_id": id}


def sanitize_scene(scene, asset_ids):
    out = {
        "id": scene.get("id")
        if re.fullmatch(r"[a-f0-9]{16}", str(scene.get("id", "")))
        else uid()
    }
    out.update(
        {
            k: str(scene.get(k, ""))[: (12000 if k == "narration" else 180)]
            for k in ["title", "chapter", "narration"]
        }
    )
    try:
        minimum = 1 / renderer.FPS if "guide_gap" in scene else 0.5
        # v0.5.3 full source clips and soundbites support long takes (up to six hours).
        longest = 21600 if scene.get("insert_audio") is True or scene.get("direct_clip") is True else 600
        out["duration"] = round(
            min(longest, max(minimum, float(scene.get("duration", 5)))), 3
        )
        out["trim_start"] = max(0, min(21600, float(scene.get("trim_start", 0))))
        out["audio_start"] = max(0, min(21600, float(scene.get("audio_start", 0))))
        out["audio_duration"] = max(
            0.04, min(longest, float(scene.get("audio_duration", out["duration"])))
        )
    except (ValueError, TypeError):
        raise HTTPException(422, "Scene timing must be a number.")
    if not isinstance(scene.get("source_ids", []), list):
        raise HTTPException(
            422, "Scene source references must be a list of S1-style IDs."
        )
    out["source_ids"] = list(
        dict.fromkeys(
            [
                str(ref).upper()
                for ref in scene.get("source_ids", [])
                if re.fullmatch(r"S\d+", str(ref), re.I)
            ]
            + editorial.source_ids(out["narration"])
        )
    )[:40]
    out["narration"] = editorial.strip_references(out["narration"])
    out["asset_id"] = (
        scene.get("asset_id") if scene.get("asset_id") in asset_ids else None
    )
    if scene.get("direct_clip") is True and out["asset_id"]:
        out["direct_clip"] = True
        try:
            out["clip_volume"] = max(0.0, min(2.0, float(scene.get("clip_volume", 1.0))))
        except (ValueError, TypeError):
            raise HTTPException(422, "Clip volume must be a number.")
    out["motion"] = (
        scene.get("motion")
        if scene.get("motion")
        in effects.MOTIONS
        else "slow-zoom"
    )
    out["transition"] = (
        scene.get("transition")
        if scene.get("transition") in list(effects.TRANSITIONS) + list(effects.LEGACY)
        else "none"
    )
    out["transition_duration"] = max(
        0.0, min(600.0, float(scene.get("transition_duration", 0) or 0))
    )
    out["show_title"] = bool(scene.get("show_title", True))
    # v0.4.49: how the picture fills the frame, and your own camera keyframes.
    if scene.get("fit") in picture.FITS:
        out["fit"] = scene["fit"]
    keys = picture.normalise_keyframes(scene.get("keyframes"), out["duration"])
    if keys:
        out["keyframes"] = keys
    grade = grading.normalise(scene.get("grade"))  # v0.5.5 this clip's colour grade (nothing stored when neutral)
    if grade:
        out["grade"] = grade
    if scene.get("cta") is True:
        out["cta"] = True
    if scene.get("replaced") is True:
        out["replaced"] = True
    lower = effects.normalise_lower_third(scene.get("lower_third"))
    if lower:
        out["lower_third"] = lower
    out["timing"] = scene.get("timing", "estimated")[:30]
    for field in ("guide_cue_id", "guide_source_id", "source_label"):
        if field in scene:
            out[field] = str(scene[field] or "")[:240]
    if "guide_gap" in scene:
        out["guide_gap"] = bool(scene["guide_gap"])
    for field in ("inspection_only", "guide_unreviewed", "guide_alternative"):
        if field in scene:
            out[field] = scene[field] is True
    if scene.get("insert_audio") is True:
        out["insert_audio"] = True
        if re.fullmatch(r"[a-f0-9]{12}", str(scene.get("soundbite_id") or "")):
            out["soundbite_id"] = scene["soundbite_id"]  # v0.4.91 a soundbite from the Edit page
    if scene.get("direct_clip") is True and scene.get("direct_script"):
        out["direct_script"] = str(scene["direct_script"])[:200000]
    if isinstance(scene.get("base_fill"), dict):
        fill = scene["base_fill"]
        out["base_fill"] = {
            "bucket": str(fill.get("bucket", ""))[:1],
            "tags": [str(t)[:40] for t in (fill.get("tags") or [])][:12],
            "asset_name": str(fill.get("asset_name", ""))[:240],
            "tier": str(fill.get("tier", ""))[:40],
            "hint": str(fill.get("hint", ""))[:120],
            "reason": str(fill.get("reason", ""))[:30],
            "notes": [str(n)[:160] for n in (fill.get("notes") or [])][:6],
        }
    if isinstance(scene.get("sports_fill"), dict):  # v0.4.79 a shot the sports engine chose for an empty scene
        out["sports_fill"] = sportsedit.clean_fill(scene["sports_fill"])
    if "guide_primary_source_id" in scene:
        out["guide_primary_source_id"] = str(scene["guide_primary_source_id"])[:30]
    if "source_window_basis" in scene:
        out["source_window_basis"] = str(scene["source_window_basis"])[:240]
    if "source_crop_end" in scene:
        try:
            out["source_crop_end"] = max(0.0, float(scene["source_crop_end"]))
        except (ValueError, TypeError):
            out["source_crop_end"] = None
    out["captions_exact"] = scene.get("captions_exact") is True
    out["captions"] = []
    for c in scene.get("captions", [])[: (20000 if scene.get("insert_audio") is True or scene.get("direct_clip") is True else 500)]:
        try:
            out["captions"].append(
                {
                    "start": max(0, float(c["start"])),
                    "end": max(0, float(c["end"])),
                    "text": str(c["text"])[:2000],
                }
            )
        except (ValueError, TypeError, KeyError):
            raise HTTPException(422, "Invalid caption timing.")
    return out


@app.get("/healthz")
def healthz():
    """Cheap liveness probe for hosting platforms; never touches media."""
    return {"ok": True, "version": app.version, "render": bool(shutil.which("ffmpeg"))}


@app.get("/api/bootstrap")
def bootstrap(request: Request):
    return {
        "projects": projects(),
        "config": public_config(request),
        "capabilities": {
            "render": bool(shutil.which("ffmpeg")),
            "ai_requires_key": True,
            "single_workspace": True,
        },
    }


@app.get("/api/config")
def get_config(request: Request):
    return public_config(request)


@app.post("/api/config")
async def set_config(request: Request):
    data = await request.json()
    old = SESSIONS.get(request.state.session, {})
    key = str(data.get("key") or old.get("key", "")).strip()
    if not key:
        raise HTTPException(
            422, "Enter an API key in the private connection field, not in chat."
        )
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            result = await client.get(
                ai.BASE + "/models", headers={"Authorization": "Bearer " + key}
            )
        if result.status_code != 200:
            raise HTTPException(
                400,
                "The key could not be verified. Check the API key, account permissions, and provider billing.",
            )
    except httpx.HTTPError:
        raise HTTPException(
            502, "The AI provider could not be reached. Try again later."
        )
    cfg = {"key": key}
    for field, default in [
        ("model", "gpt-4.1"),
        ("research_model", "gpt-4.1"),
        ("speech_model", "gpt-4o-mini-tts"),
        ("voice", "onyx"),
    ]:
        val = str(data.get(field, old.get(field, default))).strip()
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,100}", val):
            raise HTTPException(422, "Invalid model or voice name.")
        cfg[field] = val
    SESSIONS[request.state.session] = cfg
    return public_config(request)


@app.delete("/api/config")
def disconnect(request: Request):
    SESSIONS.pop(request.state.session, None)
    return public_config(request)


class NewProject(BaseModel):
    title: str = Field(default="Untitled documentary", max_length=180)
    mode: Literal["topic", "script", "narration", "footage", "free"] = "topic"  # v0.6.0 "free": Free edit
    target_minutes: int = Field(default=25, ge=20, le=40)
    niche: str | None = Field(default=None, max_length=40)  # v0.4.76 (niches.py); None: true crime, as before


@app.post("/api/projects")
def create_project(data: NewProject):
    if data.niche is not None and data.niche not in niches.BY_KEY:
        raise HTTPException(422, "Unknown documentary niche.")
    if data.mode == "free":  # v0.6.0 no niche, script or guide: just import and edit
        title = data.title.strip()
        return new_project("" if title == "Untitled documentary" else title, "free")
    return new_project(data.title.strip(), data.mode, data.target_minutes, niche=data.niche)


@app.get("/api/niches")
def niche_catalog():
    """v0.4.76 The kinds of documentary, with what each one sets up (graphics, sound, music, look)."""
    return niches.catalog()


@app.get("/api/niches/{key}/starter.md")
def niche_starter(key: str, download: bool = False):
    """v0.4.84 The niche's script starter: structure and questions only, as a Markdown outline."""
    if key not in niches.BY_KEY:
        raise HTTPException(404, "Unknown documentary niche.")
    headers = {"Content-Disposition": f'attachment; filename="{key}-script-starter.md"'} if download else {}
    return PlainTextResponse(niches.starter_markdown(key), media_type="text/markdown; charset=utf-8", headers=headers)


@app.get("/api/thumbnails")
def thumbnail_catalog():
    """v0.4.84 The thumbnail templates (three per niche: the default first)."""
    return thumbnails.catalog()


@app.get("/api/projects/{id}/thumbnail.png")
def thumbnail_png(
    id: str,
    template: str = Query(thumbnails.DEFAULT, max_length=40),
    asset: str = Query("", max_length=64),
    t: float = Query(0.0, ge=0, le=36000),
    l: list[str] = Query(default=[]),
    w: int = Query(thumbnails.W, ge=160, le=thumbnails.W),
    download: bool = False,
):
    """v0.4.84 The thumbnail with one of this project's own photos (or a still of one of its clips) and your words.
    Nothing is generated or fetched; without a photo the template's plain background is used."""
    from fastapi.responses import Response
    import io

    p = project_or_404(id)
    if template not in thumbnails.BY_ID:
        raise HTTPException(422, "Unknown thumbnail template.")
    photo = None
    if asset:
        a = next((x for x in p.get("assets", []) if x.get("id") == asset and x.get("kind") in ("image", "video")), None)
        if not a:
            raise HTTPException(404, "Not a photo or clip in this project.")
        try:
            photo = thumbnails.photo_of(a, renderer.asset_path(a), t, DATA / "cache" / "thumbnail" / id)
        except (ValueError, OSError) as e:
            raise HTTPException(404, str(e) or "That picture cannot be read.")
    im = thumbnails.render(template, photo, l[:2], w)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=False)
    headers = {"Cache-Control": "no-store"}
    if download:
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", p.get("title") or "thumbnail").strip("-")[:60] or "thumbnail"
        headers["Content-Disposition"] = f'attachment; filename="{name}-thumbnail.png"'
    return Response(buf.getvalue(), media_type="image/png", headers=headers)


@app.get("/api/projects/{id}")
def get_one(id: str):
    return _with_lines(project_or_404(id))


def _with_lines(p):
    """v0.4.97 A cinematic graphic saved before its lines were listed gets them in what the editor reads (derived from
    its own words; nothing saved, nothing about the graphic changed)."""
    items = ((p.get("motion") or {}).get("items")) or []
    if not any(isinstance(x, dict) and x.get("template") == "cinematic" and "lines" not in x for x in items):
        return p
    p = dict(p, motion=dict(p["motion"], items=[dict(x) if isinstance(x, dict) else x for x in items]))
    for x in p["motion"]["items"]:
        if isinstance(x, dict) and x.get("template") == "cinematic" and "lines" not in x:
            try:
                x["lines"] = cinelines.public(cinelines.lines(x))
            except Exception:  # noqa: BLE001 — a malformed old item just lists no lines
                x["lines"] = []
    return p


@app.get("/api/projects/{id}/media-status")
def media_status(id: str):
    p = project_or_404(id)
    result = []
    for asset in p.get("assets", []):
        try:
            exists = resolve_asset(asset.get("path")).is_file()
        except (OSError, ValueError):
            exists = False
        result.append(
            {key: asset.get(key) for key in ("id", "name", "size", "kind", "has_audio")}
            | {"exists": exists}
        )
    return {"assets": result}


@app.post("/api/projects/{id}/recover-empty")
async def recover_empty(id: str, request: Request):
    body = await request.json()
    if not re.fullmatch(r"[a-f0-9]{16}", id):
        raise HTTPException(422, "Invalid recovery project ID.")
    with LOCK:
        try:
            return get_project(id)
        except FileNotFoundError:
            pass
        mode = body.get("mode", "narration")
        if mode not in ("topic", "script", "narration", "footage"):
            mode = "narration"
        try:
            minutes = min(40, max(20, int(body.get("target_minutes", 25))))
        except (ValueError, TypeError):
            minutes = 25
        return new_project(
            str(body.get("title") or "Recovered working session")[:180],
            mode,
            minutes,
            project_id=id,
        )


@app.post("/api/projects/{id}/recovery-checkpoint")
def recovery_checkpoint(id: str):
    p = project_or_404(id)
    token = now().replace(":", "-").replace("+", "_")
    atomic_json(DATA / "recovery-backups" / f"{id}-{token}.json", p)
    return {"saved": True}


@app.post("/api/projects/{id}/reuse-timings")
async def reuse_timings(id: str, request: Request):
    body = await request.json()
    fingerprint = str(body.get("hash", ""))
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise HTTPException(422, "Invalid timing fingerprint.")
    with LOCK:
        p = project_or_404(id)
        for path in (DATA / "projects").glob("*.json"):
            try:
                candidate = (
                    json.loads(path.read_text()).get("episode", {}).get("timings", {})
                )
            except (OSError, ValueError, AttributeError):
                continue
            if candidate.get("hash") == fingerprint:
                checkpoint(p, "Reuse timings")
                e = copy.deepcopy(episode.state(p))
                e["timings"] = copy.deepcopy(candidate)
                e.pop("timing_reviewed_digest", None)
                e.pop("transcript_reviewed_digest", None)
                p["episode"] = e
                p["review"]["picture"] = False
                return episode_result(p)
    raise HTTPException(
        404, "The original timing export is needed; no word clock was guessed."
    )


@app.post("/api/browser-session")
async def browser_session(request: Request):
    raw = await request.body()
    if len(raw) > 16000000:
        raise HTTPException(413, "Session diagnostic too large.")
    try:
        body = json.loads(raw)
    except ValueError:
        raise HTTPException(422, "Invalid session diagnostic.")
    if not isinstance(body, dict):
        raise HTTPException(422, "Invalid session diagnostic object.")
    source = body.get("snapshot")
    snapshot = None
    if isinstance(source, dict) and re.fullmatch(
        r"[a-f0-9]{16}", str(source.get("id", ""))
    ):
        keys = {
            "id",
            "title",
            "updated_at",
            "mode",
            "target_minutes",
            "script",
            "script_origin",
            "episode",
            "narration_id",
            "music_id",
            "music_volume",
            "music",
            "look",
            "captions",
            "review",
            "scenes",
            "sources",
            "assets",
            "exports",
        }
        snapshot = {key: source[key] for key in keys if key in source}
        snapshot["assets"] = [
            {
                key: item.get(key)
                for key in (
                    "id",
                    "name",
                    "size",
                    "kind",
                    "duration",
                    "video_duration",
                    "has_audio",
                    "license",
                    "url",
                    "available_on_server",
                )
            }
            for item in source.get("assets", [])
            if isinstance(item, dict)
        ]
    parsed = urlparse(str(body.get("origin", "")))
    origin = (
        f"{parsed.scheme}://{parsed.netloc}"
        if parsed.scheme in ("http", "https") and parsed.netloc and not parsed.username
        else ""
    )
    record = {
        "observed_at": now(),
        "origin": origin,
        "frontend_version": str(body.get("version", ""))[:30],
        "backend_version": app.version,
        "snapshot": snapshot,
    }
    atomic_json(DATA / "browser-sessions" / f"{request.state.session}.json", record)
    if origin and not any(x in origin for x in ("127.0.0.1", "localhost")):
        print("Browser editor connected from " + origin, flush=True)
    return {"received": True, "backend_version": app.version}


@app.patch("/api/projects/{id}")
async def update_project(id: str, request: Request):
    changes = await request.json()
    with LOCK:
        p = project_or_404(id)
        allowed = {
            "title",
            "topic",
            "target_minutes",
            "script",
            "scenes",
            "look",
            "captions",
            "free_captions",
            "narration_context",
            "music_volume",
            "narration_volume",
            "narration_id",
            "music_id",
            "review",
            "caption_style",
            "effects",
            "aspect",
            "vertical_fit",
            "cta",
            "name_cards",
            "watermark",
            "stickers",
            "motion",
            "sound",
            "music",
            "niche",
            "thumbnail_design",
            "grade",
            "timeline",
        }
        if set(changes) - allowed:
            raise HTTPException(422, "Unsupported project field.")
        if "timeline" in changes:  # v0.6.0 a free edit's multitrack timeline (freeedit.py)
            if not freeedit.is_free(p):
                raise HTTPException(422, "Only a free-edit project has a multitrack timeline.")
            try:
                changes["timeline"] = freeedit.normalise(
                    changes["timeline"], p["assets"], {l["id"] for l in p.get("luts") or [] if isinstance(l, dict)})
            except ValueError as e:
                raise HTTPException(422, str(e))
        if "free_captions" in changes and not freeedit.is_free(p):
            raise HTTPException(422, "Whole-timeline captions are only available in a free edit.")
        # v0.4.51: every edit can be undone (an edit that changes nothing makes no step).
        checkpoint(p)
        old_script = p["script"]
        old_story = [
            (x["id"], x["narration"], x.get("source_ids", [])) for x in p["scenes"]
        ]
        old_narration = {s["id"]: s["narration"] for s in p["scenes"]}
        for field in ["title", "topic", "script"]:
            if field in changes:
                p[field] = str(changes[field])[: 200000 if field == "script" else 180]
        if p["script"] != old_script:
            p["script_dirty"] = "scenes" not in changes
            p["review"]["facts"] = False
            p["script_approved_hash"] = None
        if "target_minutes" in changes:
            p["target_minutes"] = min(40, max(20, int(changes["target_minutes"])))
        if "scenes" in changes:
            if not isinstance(changes["scenes"], list) or len(changes["scenes"]) > 400:
                raise HTTPException(422, "A project can have up to 400 scenes.")
            before = p["scenes"]
            p["scenes"] = [
                sanitize_scene(s, {a["id"] for a in p["assets"]})
                for s in changes["scenes"]
            ]
            by_id = {a["id"]: a for a in p["assets"]}
            if any(s.get("direct_clip") and by_id.get(s.get("asset_id"), {}).get("kind") != "video" for s in p["scenes"]):
                raise HTTPException(422, "A timeline clip must reference an imported video.")
            if p.get("episode") and p["episode"].get("guide"):
                # v0.4.33: the rebuild below regenerates guide scenes; keep the
                # producer's choices (transition, replaced picture, name card…).
                episode.record_overrides(p, before, p["scenes"])
            rewritten = any(
                s["id"] in old_narration and s["narration"] != old_narration[s["id"]]
                for s in p["scenes"]
            )
            if rewritten:
                p["review"]["facts"] = False
                if "narration_id" not in changes:
                    p["narration_id"] = None
            if old_story != [
                (x["id"], x["narration"], x.get("source_ids", [])) for x in p["scenes"]
            ]:
                p["script_approved_hash"] = None
                if not p.get("script_dirty") or "script" in changes:
                    p["script"] = editorial.script_from_scenes(p["scenes"])
                    p["script_dirty"] = False
            p["review"]["picture"] = False
        if "look" in changes:
            if changes["look"] not in effects.LOOKS:
                raise HTTPException(422, "Unknown visual look.")
            p["look"] = changes["look"]
        if "grade" in changes:  # v0.5.5 the whole video's colour grade
            g = grading.normalise(changes["grade"], {l["id"] for l in p.get("luts") or []})
            if g:
                p["grade"] = g
            else:
                p.pop("grade", None)
        if "timeline" in changes:
            p["timeline"] = changes["timeline"]
        if "captions" in changes:
            p["captions"] = bool(changes["captions"])
        if "free_captions" in changes:
            p["free_captions"] = freeedit.normalise_captions(changes["free_captions"])
        if "narration_context" in changes:
            if not freeedit.is_free(p):
                raise HTTPException(422, "Free-edit narration context is only available on a free edit.")
            p["narration_context"] = str(changes["narration_context"] or "")[:200000]
        if "name_cards" in changes:
            p["name_cards"] = effects.normalise_name_cards(changes["name_cards"])
        if "cta" in changes:
            old = cta.normalise(p.get("cta"))
            new = cta.normalise(
                changes["cta"],
                {x["id"] for x in p["assets"] if x.get("kind") == "image"},
                {x["id"] for x in p["assets"] if x.get("kind") == "video"},
            )
            if new["asset_id"] and new["asset_id"] != old["asset_id"]:
                # A new banner: find its SUBSCRIBE button.
                banner = next(x for x in p["assets"] if x["id"] == new["asset_id"])
                try:
                    new["button"] = cta.detect_button(renderer.asset_path(banner))
                except (ValueError, OSError):
                    new["button"] = None
            p["cta"] = new
        if "stickers" in changes:
            p["stickers"] = stickers.normalise(changes["stickers"], {x["id"] for x in p["assets"] if x.get("kind") == "image"})
        if "motion" in changes:
            p["motion"] = motiongfx.normalise(changes["motion"], {x["id"] for x in p["assets"] if x.get("kind") == "image"})
        if "thumbnail_design" in changes:  # v0.4.84 the thumbnail maker's choices (never the timeline)
            p["thumbnail_design"] = thumbnails.normalise(changes["thumbnail_design"], {x["id"] for x in p["assets"] if x.get("kind") in ("image", "video")})
        if "niche" in changes:  # v0.4.76: the kind of documentary (sets defaults; never changes what is placed)
            try:
                p["niche"] = niches.normalise(changes["niche"])
            except ValueError as e:
                raise HTTPException(422, str(e))
        if "music" in changes:  # v0.4.58: where the music plays and how it loops (never the timeline)
            p["music"] = musiclib.normalise(changes["music"])
        if "sound" in changes:  # v0.4.56: one edited sound leaves the rest of the plan as it is
            p["sound"] = sfxplan.normalise(changes["sound"])
        if "watermark" in changes:
            p["watermark"] = watermark.normalise(changes["watermark"], {x["id"] for x in p["assets"] if x.get("kind") == "image"})
        if "aspect" in changes:
            if changes["aspect"] not in effects.FORMATS:
                raise HTTPException(422, "Choose 16:9 or 9:16.")
            p["aspect"] = changes["aspect"]
        if "vertical_fit" in changes:
            if changes["vertical_fit"] not in effects.FITS:
                raise HTTPException(422, "Choose blurred background or crop.")
            p["vertical_fit"] = changes["vertical_fit"]
        if "effects" in changes:
            p["effects"] = effects.normalise_effects(changes["effects"])
        if "caption_style" in changes:
            p["caption_style"] = captionstyle.normalise(changes["caption_style"])
        if "music_volume" in changes:
            p["music_volume"] = min(0.5, max(0, float(changes["music_volume"])))
        if "narration_volume" in changes:  # v0.4.57: 0..2 (100% = as recorded)
            p["narration_volume"] = renderer.narration_volume({"narration_volume": changes["narration_volume"]})
        for field in ["narration_id", "music_id"]:
            if field in changes:
                value = changes[field]
                if value is not None and not any(
                    a["id"] == value and a.get("has_audio", a["kind"] == "audio")
                    for a in p["assets"]
                ):
                    raise HTTPException(422, "Select an asset with an audio track.")
                other = "music_id" if field == "narration_id" else "narration_id"
                if value is not None and value == changes.get(other, p.get(other)):
                    # v0.4.68: one file is never both the narration and the music
                    raise HTTPException(422, "Narration and music must be different files.")
                if value is not None:  # the file you choose for a role is sorted under it
                    a = next(a for a in p["assets"] if a["id"] == value)
                    a["audio_role"] = field[:-3]
                    a.pop("sfx", None)
                if value != p.get(field):
                    p[field] = value
                    if field == "narration_id" and value:
                        # v0.4.92 a soundbite keeps its place: the narration does not run on under it
                        soundbites.retime_for_new_voice(p["scenes"], soundbites.stored(p))
                    p["review"]["picture"] = False
        if "review" in changes:
            p["review"] = {
                k: bool(changes["review"].get(k, False))
                for k in ["facts", "rights", "disclosure", "picture"]
            }
        # Auto-rebuild the inspection timeline when scenes change on a
        # guide-driven project, so manual source assignments via the dropdown
        # are picked up without requiring a separate "Build" click.
        if "scenes" in changes and p.get("episode") and p["episode"].get("guide"):
            try:
                episode.build(p, allow_placeholders=True, inspection=True)
            except (ValueError, TypeError, KeyError):
                pass
        return save_project(p)


@app.post("/api/projects/{id}/undo")
def undo(id: str):
    """v0.4.51 Undo the last step (any edit); it can be redone."""
    with LOCK:
        p = project_or_404(id)
        name = history.undo(p)
        if name is None:
            save_project(p)
            raise HTTPException(400, "Nothing to undo yet. Your edits create history.")
        if not editorial.script_approved(p):
            p["script_approved_hash"] = None
        return save_project(p, follow=False)


@app.post("/api/projects/{id}/redo")
def redo(id: str):
    """v0.4.51 Redo the last undone step (until a new edit is made)."""
    with LOCK:
        p = project_or_404(id)
        name = history.redo(p)
        if name is None:
            save_project(p)
            raise HTTPException(400, "Nothing to redo.")
        if not editorial.script_approved(p):
            p["script_approved_hash"] = None
        return save_project(p, follow=False)


@app.post("/api/projects/{id}/assemble")
def assemble(id: str):
    with LOCK:
        p = project_or_404(id)
        if (p.get("episode") or {}).get("guide"):
            raise HTTPException(
                400,
                "Use Episode setup to rebuild this guide-driven timeline. Generic filename/rotation assignment is disabled.",
            )
        checkpoint(p, "Build timeline")
        try:
            # An amended script must not silently retain an out-of-date voice.
            if p["scenes"] and renderer.plain(p["script"]) != renderer.plain(
                "\n\n".join(s["narration"] for s in p["scenes"])
            ):
                p["narration_id"] = None
            scenes = build_scenes(p)
        except ValueError as e:
            raise HTTPException(400, str(e))
        p["scenes"] = scenes
        p["script_dirty"] = False
        p["review"]["picture"] = False
        add_message(
            p,
            "assistant",
            f"Assembled {len(scenes)} scenes from your script. Visuals use filename matching and rotation; review assignments and estimated caption timing before export.",
        )
        return save_project(p)


@app.post("/api/projects/{id}/upload")
async def upload(
    id: str,
    files: list[UploadFile] = File(...),
    episode_role: Literal["narration", "music", "sources", "sfx"] | None = Form(default=None),
    audio_role: Literal["narration", "music", "sfx"] | None = Form(default=None),
):
    p = project_or_404(id)
    # v0.4.68: the Edit page's Audio tab imports into one kind of audio (narration, music or a
    # sound effect). It only sorts the file: no episode, no timeline rebuild. "sfx" is the
    # v0.4.56 sound-effect upload.
    if audio_role == "sfx":
        episode_role = episode_role or "sfx"
    role_upload = audio_role in ("narration", "music") and not episode_role
    # v0.4.56: "sfx" = your own short sound effect for the sound design: added to the media only
    # (never rebuilds the timeline, never becomes narration or music)
    sfx_upload = episode_role == "sfx"
    if len(files) > 30:
        raise HTTPException(422, "Upload up to 30 files at a time.")
    folder = DATA / "media" / id
    folder.mkdir(parents=True, exist_ok=True)
    added = []
    script = None
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if episode_role and suffix in (".md", ".txt"):
            raise HTTPException(
                422,
                "This card accepts media only. Import script and guide documents in their separate cards.",
            )
        if suffix in (".md", ".txt") and freeedit.is_free(p):
            raise HTTPException(422, "A free edit imports photos, videos and sound only (no script or guide).")
        if suffix in (".md", ".txt") and p.get("episode"):
            raise HTTPException(
                422,
                "Use Episode setup's separate Script and Editing guide inputs; documents must not silently replace each other.",
            )
        allowed = {
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".mp4",
            ".mov",
            ".webm",
            ".gif",
            ".mkv",
            ".mp3",
            ".wav",
            ".m4a",
            ".aac",
            ".ogg",
            ".flac",
            ".txt",
            ".md",
        }
        if suffix not in allowed:
            raise HTTPException(
                422,
                f"{file.filename}: unsupported format. Use images, video, audio, TXT, or Markdown.",
            )
        name = uid() + suffix
        path = folder / name
        size = 0
        try:
            with path.open("wb") as out:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_MB * 1024 * 1024:
                        raise ValueError(
                            f"Each file must be smaller than {upload_limit_text()} (MAX_UPLOAD_MB in app.py)."
                        )
                    out.write(chunk)
            if suffix in [".txt", ".md"]:
                if size > 1000000:
                    raise ValueError("Text imports must be smaller than 1 MB.")
                script = path.read_text(encoding="utf-8-sig")[:200000]
                path.unlink()
                continue
            asset = {
                "id": uid(),
                "name": (file.filename or name)[:180],
                "path": asset_reference(path),
                "url": f"/media/{id}/{name}",
                "size": size,
                "generated": False,
                "license": "",
                "thumbnail": None,
            }
            if suffix in [".png", ".jpg", ".jpeg", ".webp"]:
                with Image.open(path) as image:
                    image = ImageOps.exif_transpose(image)
                    image.load()
                    if image.width * image.height > 60000000:
                        raise ValueError(
                            "Image is too large. Resize it below 60 megapixels."
                        )
                    asset.update(
                        kind="image",
                        width=image.width,
                        height=image.height,
                        duration=0,
                        has_audio=False,
                    )
                    thumb = folder / (path.stem + "-thumb.jpg")
                    ImageOps.fit(image.convert("RGB"), (480, 270)).save(
                        thumb, quality=82
                    )
                asset["thumbnail"] = f"/media/{id}/{thumb.name}"
            else:
                info = await __import__("asyncio").to_thread(renderer.probe, path)
                asset.update(info, kind="video" if info["has_video"] else "audio")
                if info["duration"] > 21600:
                    raise ValueError("Media longer than six hours is not supported.")
                if asset["kind"] == "video":
                    thumb = folder / (path.stem + "-thumb.jpg")
                    await __import__("asyncio").to_thread(
                        renderer.thumbnail, path, thumb
                    )
                    asset["thumbnail"] = f"/media/{id}/{thumb.name}"
                    # v0.4.47: a transparent .MOV (ProRes, Animation…) does not play in the browser;
                    # short ones (likely a CTA animation) get preview stills right away.
                    if renderer.needs_preview(info) and info["duration"] <= 60:
                        await __import__("asyncio").to_thread(make_preview, id, asset, path)
                if info["has_audio"]:
                    asset["waveform"] = await __import__("asyncio").to_thread(
                        renderer.waveform, path
                    )
            if episode_role in ("narration", "music") and not asset.get("has_audio"):
                raise ValueError(
                    "Narration and music require an actual audio track, not an image or silent video."
                )
            if sfx_upload and (asset.get("kind") != "audio" or float(asset.get("duration") or 0) > 30):
                raise ValueError("A sound effect must be an audio file (WAV, MP3, M4A, OGG, FLAC) of up to 30 seconds.")
            if sfx_upload:
                asset["sfx"] = True
                asset["audio_role"] = "sfx"
            if role_upload and not asset.get("has_audio"):
                raise ValueError(f"{AUDIO_ROLE_NAMES[audio_role].capitalize()} must be an audio file (or a video with sound).")
            if role_upload or episode_role in ("narration", "music"):
                asset["audio_role"] = audio_role if role_upload else episode_role
            if episode_role == "sources" and asset["kind"] not in ("image", "video"):
                raise ValueError(
                    "The source-file input accepts uploaded images and videos. Keep music and narration in their own cards."
                )
            added.append(asset)
        except Exception as e:
            path.unlink(missing_ok=True)
            # Keep previously accepted files when a later file fails.
            with LOCK:
                latest = project_or_404(id)
                latest["assets"].extend(added)
                if script is not None:
                    latest["script"] = script
                save_project(latest)
            raise HTTPException(422, str(e)[:400])
        finally:
            await file.close()
    with LOCK:
        p = project_or_404(id)
        p["assets"].extend(added)
        if sfx_upload or role_upload:
            return save_project(p)
        if episode_role and not p.get("episode"):
            p["episode"] = copy.deepcopy(episode.state(p))
        if script is not None:
            checkpoint(p, "Upload")
            p["script"] = script
            p["script_dirty"] = True
            p["script_origin"] = "user"
            p["script_approved_hash"] = None
            p["review"]["facts"] = False
        # Auto-rebuild the inspection timeline when media lands, so uploaded
        # source files are matched to gap scenes and cue crops are inherited.
        # No manual "First draft" click required.
        if p.get("episode") and p["episode"].get("guide"):
            try:
                episode.build(p, allow_placeholders=True, inspection=True)
            except (ValueError, TypeError, KeyError):
                # A failed rebuild must not block the upload itself. Assets are
                # already saved; the user can run First draft manually.
                pass
        return save_project(p)


def make_preview(project_id, asset, path):
    """v0.4.47 Give a video the browser cannot play (a transparent .MOV) WebP stills for the edit preview."""
    folder = path.with_name(path.stem + "-frames")
    try:
        info = renderer.preview_frames(path, folder)
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        asset["preview_error"] = str(e)[:300]
        return asset
    asset.pop("preview_error", None)
    asset["preview_frames"] = {**info, "base": f"/media/{project_id}/{folder.name}/"}
    return asset


@app.post("/api/projects/{id}/assets/{asset_id}/preview")
async def asset_preview(id: str, asset_id: str):
    """v0.4.47 Check a video uploaded before v0.4.47 and make its preview stills if the browser
    cannot play it. Returns the asset (with `codec`, so the page asks only once).
    v0.4.50: stills from before v0.4.50 (640 px, soft) are made again, sharp."""
    with LOCK:
        p = project_or_404(id)
        asset = copy.deepcopy(next((a for a in p["assets"] if a["id"] == asset_id), None))
    if not asset or asset.get("kind") != "video":
        raise HTTPException(404, "Video not found.")
    if (asset.get("preview_frames") or {}).get("version", 1) >= renderer.PREVIEW_VERSION:
        return asset
    try:
        path = renderer.asset_path(asset)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if not asset.get("codec"):
        info = await asyncio.to_thread(renderer.probe, path)
        asset.update(codec=info["codec"], alpha=info["alpha"])
    if renderer.needs_preview(asset):
        await asyncio.to_thread(make_preview, id, asset, path)
    with LOCK:
        p = project_or_404(id)
        for a in p["assets"]:
            if a["id"] == asset_id:
                for k in ("codec", "alpha", "preview_frames", "preview_error"):
                    if k in asset:
                        a[k] = asset[k]
                    else:
                        a.pop(k, None)
                save_project(p)
    if asset.get("preview_error"):
        raise HTTPException(422, asset["preview_error"])
    return asset


# ---------------------------------------------------------------- v0.5.5 colour grading

MAX_LUTS = 40


def _lut_entry(p, lut_id):
    lut = next((l for l in p.get("luts") or [] if l.get("id") == lut_id), None)
    if not lut:
        raise HTTPException(404, "LUT not found.")
    return lut


@app.post("/api/projects/{id}/luts")
async def upload_lut(id: str, file: UploadFile = File(...)):
    """Import a .cube LUT (3D, or 1D) for the colour grade. It is checked when it arrives; the
    browser gets a small summary of it for the live preview."""
    project_or_404(id)
    name = Path(file.filename or "LUT.cube").name
    if Path(name).suffix.lower() != ".cube":
        raise HTTPException(422, "Import a .cube LUT file.")
    data = await file.read(grading.MAX_CUBE_BYTES + 1)
    try:
        table = await asyncio.to_thread(grading.parse_cube, data.decode("utf-8", errors="replace"))
        preview = await asyncio.to_thread(grading.lut_preview, table)
    except ValueError as e:
        raise HTTPException(422, f"{name}: {e}")
    folder = DATA / "media" / id
    folder.mkdir(parents=True, exist_ok=True)
    lut_id = uid()[:12]
    path = folder / f"lut-{lut_id}.cube"
    path.write_bytes(data)
    entry = {"id": lut_id, "name": Path(name).stem[:80] or "LUT", "path": asset_reference(path),
             "size": int(table.shape[0]), "preview": preview}
    with LOCK:
        p = project_or_404(id)
        luts = [l for l in p.get("luts") or [] if isinstance(l, dict)]
        if len(luts) >= MAX_LUTS:
            path.unlink(missing_ok=True)
            raise HTTPException(422, f"A project holds up to {MAX_LUTS} LUTs. Remove one first.")
        p["luts"] = luts + [entry]
        save_project(p)
    return {"lut": entry, "project": p}


@app.delete("/api/projects/{id}/luts/{lut_id}")
def delete_lut(id: str, lut_id: str):
    """Remove a LUT; any grade using it keeps its sliders and loses the LUT."""
    with LOCK:
        p = project_or_404(id)
        lut = _lut_entry(p, lut_id)
        p["luts"] = [l for l in p["luts"] if l.get("id") != lut_id]
        keep = {l["id"] for l in p["luts"]}
        if p.get("grade"):
            g = grading.normalise(p["grade"], keep)
            p["grade"] = g
            if not g:
                p.pop("grade")
        for s in p.get("scenes", []):
            if s.get("grade"):
                g = grading.normalise(s["grade"], keep)
                if g:
                    s["grade"] = g
                else:
                    s.pop("grade")
        freeedit.drop_lut(p.get("timeline"), keep)  # v0.6.0 and a free edit's clips
        save_project(p)
    try:
        resolve_asset(lut.get("path")).unlink(missing_ok=True)
    except (ValueError, OSError):
        pass
    return p


@app.get("/api/projects/{id}/scenes/{scene_id}/frame.jpg")
def graded_frame(id: str, scene_id: str, t: float = Query(0.0, ge=0, le=36000),
                 w: int = Query(960, ge=160, le=1920), grade: bool = True):
    """The exact export picture of a scene at `t` seconds into it (crop, fit, HDR tone mapping,
    look and colour grade, without titles or graphics), for checking a grade against the live
    preview's approximation. `grade=false`: the same frame without the grade (before/after)."""
    from fastapi.responses import Response

    p = project_or_404(id)
    scene = next((s for s in p.get("scenes", []) if s.get("id") == scene_id), None)
    if not scene:
        raise HTTPException(404, "Scene not found.")
    project = p if grade else {**p, "grade": None}
    if not grade:
        scene = {**scene, "grade": None}
    try:
        data = renderer.graded_still(project, scene, t, w)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        raise HTTPException(422, str(e)[:300])
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/projects/{id}/clips/{clip_id}/frame.jpg")
def free_clip_frame(id: str, clip_id: str, t: float = Query(0.0, ge=0, le=36000),
                    w: int = Query(960, ge=160, le=1920), grade: bool = True):
    """v0.6.0 A free-edit clip's exact export picture (fit, HDR tone mapping, look and grade), for
    the colour grade's "Exact frame" before/after."""
    from fastapi.responses import Response

    p = project_or_404(id)
    try:
        data = freeedit.clip_frame(p, clip_id, t, w, grade)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        raise HTTPException(422, str(e)[:300])
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


_PROXY_LOCKS: dict[str, asyncio.Lock] = {}


@app.post("/api/projects/{id}/assets/{asset_id}/preview-proxy")
async def asset_preview_proxy(id: str, asset_id: str):
    """Build a smaller, browser-friendly editing copy. Final renders still use the original."""
    # v0.5.4 one copy per video at a time: a second tab, or a reload during a long conversion, waits
    # for the first instead of starting another full transcode into the same temporary file
    async with _PROXY_LOCKS.setdefault(f"{id}/{asset_id}", asyncio.Lock()):
        return await _asset_preview_proxy(id, asset_id)


async def _asset_preview_proxy(id: str, asset_id: str):
    with LOCK:
        p = project_or_404(id)
        asset = copy.deepcopy(next((a for a in p["assets"] if a["id"] == asset_id), None))
    if not asset or asset.get("kind") != "video":
        raise HTTPException(404, "Video not found.")
    try:
        source = renderer.asset_path(asset)
        proxy = source.with_name(source.stem + "-preview.mp4")
        if asset.get("preview_proxy_url") and proxy.exists():
            return asset
        await asyncio.to_thread(renderer.make_preview_proxy, source, proxy)
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as e:
        raise HTTPException(422, f"Could not make the preview copy: {str(e)[:250]}")
    asset["preview_proxy_path"] = asset_reference(proxy)
    asset["preview_proxy_url"] = f"/media/{id}/{proxy.name}"
    with LOCK:
        p = project_or_404(id)
        for current in p["assets"]:
            if current["id"] == asset_id:
                current.update({k: asset[k] for k in ("preview_proxy_path", "preview_proxy_url")})
                save_project(p)
                break
    return asset


AUDIO_ROLE_NAMES = {"narration": "narration", "music": "music", "sfx": "a sound effect"}


def set_audio_role(p, asset, role):
    """v0.4.68 Sort an audio file as narration, music or a sound effect (None: not sorted).
    The file a role uses now cannot move to another kind: narration, music and sound
    effects stay separate files."""
    if role not in (None, "narration", "music", "sfx"):
        raise HTTPException(422, "Choose narration, music or a sound effect.")
    if not asset.get("has_audio", asset.get("kind") == "audio"):
        raise HTTPException(422, "Only a file with sound can be narration, music or a sound effect.")
    for field, own in (("narration_id", "narration"), ("music_id", "music")):
        if p.get(field) == asset["id"] and role != own:
            raise HTTPException(422, f"This file is your {own} now. Stop using it as {own} first.")
    if role == "sfx" and (asset.get("kind") != "audio" or float(asset.get("duration") or 0) > 30):
        raise HTTPException(422, "A sound effect must be an audio file of up to 30 seconds.")
    if role:
        asset["audio_role"] = role
    else:
        asset.pop("audio_role", None)
    if role == "sfx":
        asset["sfx"] = True
    else:
        asset.pop("sfx", None)


@app.patch("/api/projects/{id}/assets/{asset_id}")
async def update_asset(id: str, asset_id: str, request: Request):
    body = await request.json()
    with LOCK:
        p = project_or_404(id)
        asset = next((a for a in p["assets"] if a["id"] == asset_id), None)
        if not asset:
            raise HTTPException(404, "Media not found.")
        checkpoint(p)  # v0.4.51: a crop, a rename… can be undone
        for key in ["name", "license"]:
            if key in body:
                asset[key] = str(body[key])[: 1000 if key == "license" else 180]
                p["review"]["rights"] = False
        if "audio_role" in body:
            set_audio_role(p, asset, body["audio_role"])
        if "sticker" in body and asset.get("kind") == "image":
            asset["sticker"] = body["sticker"] is True  # v0.4.49: listed under Stickers · Yours
        if "crop" in body:
            # v0.4.49: keep only the real photo; every scene using this file gets it.
            if asset.get("kind") not in ("image", "video"):
                raise HTTPException(422, "Only pictures and clips can be cropped.")
            box = picture.normalise_crop(body["crop"])
            if box:
                asset["crop"] = box
            else:
                asset.pop("crop", None)
            p["review"]["picture"] = False
        return save_project(p)


@app.post("/api/projects/{id}/assets/{asset_id}/autocrop")
def auto_crop(id: str, asset_id: str):
    """v0.4.49 Suggest a crop that cuts away black bars and plain borders (not saved)."""
    with LOCK:
        p = project_or_404(id)
        asset = copy.deepcopy(next((a for a in p["assets"] if a["id"] == asset_id), None))
    if not asset or asset.get("kind") not in ("image", "video"):
        raise HTTPException(404, "Picture not found.")
    try:
        path = renderer.asset_path(asset)
        if asset["kind"] == "image":
            box = picture.detect_crop(path)
        else:
            box = picture.detect_crop_video(path, asset.get("duration") or asset.get("video_duration"), DATA / "cache" / "autocrop" / asset_id)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        raise HTTPException(422, f"Could not look at this picture: {e}")
    return {"crop": box or [0.0, 0.0, 1.0, 1.0], "found": bool(box)}


@app.get("/api/stickers/{kind}/{frame}.png")
def sticker_frame(kind: str, frame: int, text: str | None = None, ratio: float | None = None, l: list[str] | None = Query(None)):
    """v0.4.49 A built-in sticker drawn by the export's own code, for the preview.
    v0.4.72 `text` (your words) and `ratio` (width / height) for the stickers that have them.
    v0.4.73 `l` (repeated): a text template's paragraphs, in order."""
    try:
        path = stickers.preview_frame(kind, frame, DATA / "cache" / "stickers", text, ratio, l)
    except KeyError:
        raise HTTPException(404, "Unknown sticker.")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


# ------------------------------------------------------------------ v0.4.52 motion graphics

def _motion_photo(p, item):
    """The picture behind a graphic: your photo or a still from your footage (v0.4.53)."""
    return motiongfx.background_path(p, item, DATA, renderer.asset_path)


@app.get("/api/projects/{id}/motion/narration")
def motion_narration(id: str):
    """Timed selection units for graphics: SRT cues in Free Edit, narrated sentences otherwise."""
    p = project_or_404(id)
    words = motiongfx.timeline_words(p)
    cues = freeedit.is_free(p)
    sentences = motiongfx.sentences(words)
    return {"sentences": [{"text": s["text"], "start": round(s["t"], 3), "end": round(s["e"], 3), "scene": s["scene"],
                            **({"cue": s["cue"]} if "cue" in s else {})}
                          for s in sentences],
            "exact": bool(((p.get("episode") or {}).get("timings") or {}).get("words")),
            "source": "captions" if cues and p.get("free_captions") else "none" if cues else "script"}


@app.get("/api/motion/catalog")
def motion_catalog():
    """v0.4.62 The story-aware (cinematic) graphics: the collections (niches) and their categories."""
    import cinematic
    return cinematic.catalog()


@app.post("/api/projects/{id}/motion/options")
async def motion_options(id: str, request: Request):
    """v0.4.62 Which cinematic categories the passage between `start` and `end` supports, best first."""
    import cinematic
    body = await request.json()
    p = project_or_404(id)
    try:
        start, end = float(body["start"]), float(body["end"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "Choose a passage of the narration.")
    opts, win = cinematic.options(p, start, end, body.get("collection") or niches.collection(p))
    return {"options": [{k: v for k, v in o.items() if k != "beat"} for o in opts], "sentences": list(win) if win else None}


@app.post("/api/projects/{id}/motion/draft")
async def motion_draft(id: str, request: Request):
    """A graphic made from the narration between `start` and `end` (not saved: the editor adds it)."""
    body = await request.json()
    p = project_or_404(id)
    if body.get("template") not in ("cinematic", "sports") and body.get("template") not in motiongfx.TEMPLATES:
        raise HTTPException(422, "Choose a template.")
    try:
        start, end = float(body["start"]), float(body["end"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "Choose a passage of the narration.")
    if body["template"] == "sports":  # v0.4.79 the strongest sports graphic the passage supports (or the kind asked for)
        import sportsgfx
        if not sportsedit.eligible(p):
            raise HTTPException(422, "Sports graphics are for football, boxing & MMA and wrestling projects.")
        try:
            item = sportsgfx.draft(p, start, end, str(body.get("family") or "auto"), item_id=body.get("id") or None)
        except ValueError as e:
            raise HTTPException(422, str(e))
        if not item:
            raise HTTPException(422, "The passage's words could not be timed.")
        return {"item": item}
    if body["template"] == "cinematic":  # v0.4.62: the story-aware engine reads the passage and picks (or checks) the category
        import cinematic
        prev = next((x for x in motiongfx.normalise(p.get("motion"))["items"] if body.get("id") and x["id"] == body["id"]), None)
        try:
            item, opts = cinematic.draft(p, start, end, body.get("collection") or niches.collection(p),
                                         body.get("category") or "auto", item_id=body.get("id") or None, prev=prev,
                                         window=body.get("window") if isinstance(body.get("window"), list) else None)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"item": item, "options": opts}
    item = motiongfx.draft(p, body["template"], start, end, item_id=body.get("id") or None)
    if not item:
        raise HTTPException(422, "There is no narration in this passage.")
    if not body.get("id"):  # v0.4.53: a new graphic of a template you already use gets another layout
        others = motiongfx.normalise(p.get("motion"))["items"]
        item = motiongfx.vary_layout(item, others, motiongfx._is_tall(p))
    return {"item": item}


@app.post("/api/projects/{id}/motion/cinematic/new")
async def motion_cinematic_new(id: str, request: Request):
    """v0.5.0 A new cinematic graphic from scratch at `at` (timeline seconds): the design with nothing typed yet, for
    your own words (not saved: the editor adds it)."""
    import cinematic
    try:
        body = await request.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    p = project_or_404(id)
    try:
        at = max(0.0, float(body.get("at") or 0.0))
    except (TypeError, ValueError):
        raise HTTPException(422, "Choose where it comes up.")
    try:
        item = cinematic.scratch(str(body.get("collection") or niches.collection(p)), str(body.get("category") or ""), at)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return {"item": item}


@app.post("/api/projects/{id}/motion/cinematic/retype")
async def motion_cinematic_retype(id: str, request: Request):
    """v0.5.0 A cinematic graphic with your words (`payload`, line times `at`) or shown with another layout of the same
    words (`collection`/`category`); not saved: the editor puts it in place."""
    import cinematic
    body = await request.json()
    project_or_404(id)
    item = cinematic.normalise_item(body.get("item") if isinstance(body, dict) else None)
    if not item:
        raise HTTPException(422, "Not a cinematic graphic.")
    try:
        out = cinematic.retype(item, collection=body.get("collection") or None, category=body.get("category") or None,
                               payload=body.get("payload") if isinstance(body.get("payload"), dict) else None,
                               at=body.get("at") if isinstance(body.get("at"), dict) else None)
    except (ValueError, KeyError) as e:
        raise HTTPException(422, str(e))
    for k in ("id", "status", "source", "hide_captions", "look", "fx", "photos"):
        if k in item:
            out[k] = item[k]
    return {"item": cinematic.normalise_item(out) or out}


@app.post("/api/projects/{id}/motion/try")
async def motion_try(id: str, request: Request):
    """v0.4.90 A type of graphic to preview before adding it (nothing is saved): the passage you chose, else the
    passage of your narration nearest the playhead (`near`) it can be made from, else a labelled made-up example."""
    import motiontry
    try:
        body = await request.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    p = project_or_404(id)
    template = body.get("template")
    if template == "sports" and not sportsedit.eligible(p):
        raise HTTPException(422, "Sports graphics are for football, boxing & MMA and wrestling projects.")
    try:
        start = float(body["start"]) if body.get("start") is not None else None
        end = float(body["end"]) if body.get("end") is not None else None
        near = float(body.get("near") or 0)
    except (TypeError, ValueError):
        raise HTTPException(422, "Choose a passage of the narration.")
    try:
        return motiontry.sample(p, str(template or ""), body.get("collection") or niches.collection(p),
                                str(body.get("category") or "auto"), str(body.get("family") or "auto"), start, end, near)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/projects/{id}/motion/suggest")
async def motion_suggest(id: str, request: Request):
    """Read the whole narration and propose graphics (replaces the earlier suggestions you have not
    approved or edited; can be undone). v0.4.62: {"engine": "cinematic", "collection": ...} places the
    story-aware graphics instead (replacing only earlier cinematic suggestions). v0.4.97 {"use_guide": true} (or the
    project's ticked box) also reads the editing guide for where a graphic goes and which type; the words stay the
    narration's."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    engine = body.get("engine") if body.get("engine") in ("cinematic", "sports") else "classic"
    cine = engine == "cinematic"
    with LOCK:
        p = project_or_404(id)
        if engine == "sports" and not sportsedit.eligible(p):
            raise HTTPException(422, "Sports graphics are for football, boxing & MMA and wrestling projects.")
        checkpoint(p)
        cur = motiongfx.normalise(p.get("motion"))
        report = {}
        kind = lambda x: x["template"] if x["template"] in ("cinematic", "sports") else "classic"
        keep = [x for x in cur["items"] if x["status"] != "suggested" or kind(x) != engine]
        if engine == "sports":  # v0.4.79 the sports editorial graphics, placed on the narration's words
            import sportsgfx
            new = sportsgfx.suggest(p, keep, sportsedit.settings(p)["style"])
        elif cine:
            import cinematic
            use_guide = body["use_guide"] is True if "use_guide" in body else cur.get("use_guide") is True
            if use_guide:
                cur["use_guide"] = True
            else:
                cur.pop("use_guide", None)
            try:
                new = cinematic.suggest(p, keep, body.get("collection") or niches.collection(p), use_guide=use_guide, report=report)
            except ValueError as e:
                raise HTTPException(422, str(e))
        else:
            new = motiongfx.suggest(p, keep)
        p["motion"] = motiongfx.normalise({"enabled": cur["enabled"], "items": keep + new, "look": cur.get("look"),  # v0.4.63 keeps the look
                                           "present": cur.get("present"), "use_guide": cur.get("use_guide")})  # v0.4.97 and the boxes
        p = save_project(p)
    return {"project": p, "added": len(new), **report}


@app.post("/api/projects/{id}/motion/present")
async def motion_present(id: str, request: Request):
    """v0.4.65 How each cinematic graphic could be presented (full screen, over the footage, partial), from its
    design, the shots under it and the production script's chapter and shot notes. Without "apply" it only
    proposes (nothing saved); {"apply": [ids]} applies those proposals as each graphic's own look (can be undone)."""
    import presentation
    try:
        body = await request.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    ids = body.get("apply")

    def proposals(p):  # v0.4.96 each also checked for faces, your logo, name cards, captions and stickers under it
        return presentation.propose(p, asset_path=renderer.asset_path, files_of=lambda it: _motion_photo(p, it))
    if not isinstance(ids, list):
        p = project_or_404(id)
        return {"proposals": proposals(p)}
    ids = {str(x) for x in ids}
    with LOCK:
        p = project_or_404(id)
        props = {x["id"]: x for x in proposals(p) if x["id"] in ids and not x["same"]}
        if props:
            checkpoint(p)
            cur = motiongfx.normalise(p.get("motion"))
            for k, it in enumerate(cur["items"]):
                if it["id"] in props:
                    it["look"] = presentation.apply(it.get("look"), props[it["id"]])
                    if "delay_to" in props[it["id"]]:  # v0.4.96 delayed past a name card (its words stay in sync)
                        import cinematic
                        cur["items"][k] = cinematic.retime(it, start=props[it["id"]]["delay_to"])
            p["motion"] = motiongfx.normalise(cur, {x["id"] for x in p["assets"] if x.get("kind") == "image"})
            p = save_project(p)
    return {"project": p, "applied": len(props), "proposals": proposals(p)}


@app.post("/api/projects/{id}/motion/plan")
async def motion_plan(id: str, request: Request):
    """The preview frames of one graphic (the editor plays them; drawn in the background)."""
    body = await request.json()
    p = project_or_404(id)
    item = motiongfx.normalise_item(body.get("item"))
    if not item:
        raise HTTPException(422, "Not a motion graphic.")
    if item["template"] == "cinematic":  # v0.4.63: drawn with its look over the project look the editor has now
        import cinematic
        images = {x["id"] for x in p.get("assets") or [] if x.get("kind") == "image"}
        look = (cinematic.normalise_look(body.get("look"), project=True, image_assets=images) if "look" in body
                else motiongfx.normalise(p.get("motion")).get("look"))
        item["style"] = cinematic.style_of(item, look)
    try:
        out = motiongfx.preview_plan(DATA, p, item, _motion_photo(p, item))
    except (OSError, ValueError) as e:
        raise HTTPException(422, f"Could not prepare the preview: {e}")
    if item["template"] == "cinematic" and item.get("typed"):  # v0.5.0 what is still to be typed for it to be drawn
        import cinetyped
        out["missing"] = cinetyped.missing(item["collection"], item["category"], item["payload"])
        out["typed_at"] = item["typed"].get("at") or {}
    motiongfx.warm(DATA, out["hash"], out["unique"], paused=lambda: RENDER_LOCK._value == 0)
    return out


@app.get("/api/motion/{h}/{k}.webp")
def motion_frame(h: str, k: int):
    try:
        path = motiongfx.preview_frame(DATA, h, k)
    except (KeyError, FileNotFoundError, ValueError):
        raise HTTPException(404, "Not prepared.")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})


# ------------------------------------------------------------------ v0.4.56 sound design

# v0.4.75 your saved presets (stickers & text templates with their moves, picture moves, caption styles):
# one list for the whole app, so a preset made in one project is there in every project.
class PresetIn(BaseModel):
    kind: Literal["sticker", "move", "caption"]
    name: str = Field(default="", max_length=200)
    data: dict


class PresetRename(BaseModel):
    name: str = Field(max_length=200)


@app.get("/api/presets")
def presets_list():
    return {"presets": presetlib.load()}


@app.post("/api/presets")
def presets_add(body: PresetIn):
    try:
        return presetlib.add(body.kind, body.name, body.data)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.patch("/api/presets/{pid}")
def presets_rename(pid: str, body: PresetRename):
    try:
        return presetlib.rename(pid, body.name)
    except KeyError:
        raise HTTPException(404, "That preset is gone.")


@app.delete("/api/presets/{pid}")
def presets_delete(pid: str):
    try:
        presetlib.remove(pid)
    except KeyError:
        raise HTTPException(404, "That preset is gone.")
    return {"ok": True}


# v0.4.89 your favourites (transitions, filters, effects, stickers, caption styles, music, sound effects):
# one list for the whole app, so a star given in one project is there in every project.
class FavouriteIn(BaseModel):
    id: str = Field(max_length=200)
    on: bool = True


@app.get("/api/favourites")
def favourites_list():
    return {"favourites": favlib.load()}


@app.put("/api/favourites/{kind}")
def favourites_set(kind: str, body: FavouriteIn):
    try:
        return {"favourites": favlib.set_favourite(kind, body.id, body.on)}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/sound/catalog")
def sound_catalog():
    """The built-in library (made by sfxlib on this computer; nothing is downloaded)."""
    return {"sounds": sfxlib.catalog(), "categories": sfxlib.CATEGORIES, "version": sfxlib.LIB_VERSION}


@app.post("/api/projects/{id}/sound/import")
async def import_library_sound(id: str, request: Request):
    """Copy one built-in SFX into a free-edit project so it can be placed on an audio track."""
    p = project_or_404(id)
    if not freeedit.is_free(p):
        raise HTTPException(422, "The free-edit sound library is only available on a free edit.")
    try:
        body = await request.json()
    except ValueError:
        body = {}
    sid = str((body or {}).get("sound_id") or "")
    if sid not in sfxlib.BY_ID:
        raise HTTPException(422, "Choose a sound from the built-in effects library.")
    with LOCK:
        p = project_or_404(id)
        existing = next((a for a in p.get("assets", []) if a.get("library_sound_id") == sid), None)
        if existing:
            return {"project": p, "asset": existing}
    try:
        manifest = sfxlib.ensure(DATA, [sid])[sid]
        source = sfxlib.path_of(DATA, sid)
        folder = DATA / "media" / id
        folder.mkdir(parents=True, exist_ok=True)
        name = f"sfx-{uid()}.wav"
        path = folder / name
        await asyncio.to_thread(shutil.copyfile, source, path)
        meta = next(x for x in sfxlib.catalog() if x["id"] == sid)
        asset = {
            "id": uid(), "name": f"{meta['label']} (SFX)", "path": asset_reference(path),
            "url": f"/media/{id}/{name}", "size": path.stat().st_size, "generated": True,
            "license": manifest.get("license", "Made by Casefile Studio; free to use, change and publish."),
            "kind": "audio", "duration": manifest["seconds"], "has_audio": True, "has_video": False,
            "audio_role": "sfx", "sfx": True, "library_sound_id": sid,
        }
        try:
            asset["waveform"] = await asyncio.to_thread(renderer.waveform, path)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        with LOCK:
            p = project_or_404(id)
            existing = next((a for a in p.get("assets", []) if a.get("library_sound_id") == sid), None)
            if existing:
                path.unlink(missing_ok=True)
                return {"project": p, "asset": existing}
            checkpoint(p, "Add a sound effect")
            p["assets"].append(asset)
            return {"project": save_project(p), "asset": asset}
    except HTTPException:
        raise
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError) as e:
        try:
            path.unlink(missing_ok=True)
        except (UnboundLocalError, OSError):
            pass
        raise HTTPException(422, f"This sound could not be added: {str(e)[:240]}")


@app.get("/api/sound/lib/{sid}.wav")
def sound_file(sid: str):
    if sid not in sfxlib.BY_ID:
        raise HTTPException(404, "Unknown sound.")
    sfxlib.ensure(DATA, [sid])
    return FileResponse(sfxlib.path_of(DATA, sid), media_type="audio/wav", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/projects/{id}/sound/custom/{asset_id}.wav")
def sound_custom_file(id: str, asset_id: str):
    p = project_or_404(id)
    try:
        path = sfxplan.custom_file(p, DATA, f"a:{asset_id}")
    except (OSError, ValueError, subprocess.CalledProcessError):
        path = None
    if not path:
        raise HTTPException(404, "That sound file could not be read.")
    return FileResponse(path, media_type="audio/wav")


@app.get("/api/projects/{id}/sound/plan")
def sound_plan(id: str):
    """Where every sound falls on the timeline now, what was left silent and why."""
    p = project_or_404(id)
    return sfxplan.overview(p, DATA)


@app.get("/api/projects/{id}/sound/duck")
def sound_duck(id: str):
    """v0.4.57 The effects' gain over time under the voice, exactly as the export ducks them, for the
    editor preview ({status: none | working | ready}; made in the background, cached)."""
    p = project_or_404(id)
    return sfxplan.duck_curve(p, DATA)


@app.post("/api/projects/{id}/sound/generate")
def sound_generate(id: str):
    """Plan again from the timeline (your own sounds, edits and removals stay; can be undone)."""
    with LOCK:
        p = project_or_404(id)
        checkpoint(p)
        cur = sfxplan.normalise(p.get("sound"))
        mine = [it for it in cur["items"] if it["source"] == "manual" or it["edited"] or it["status"] == "removed"]
        fresh, info = sfxplan.plan(p, cur, keep={it["anchor"] for it in mine}, held=sfxplan._held(p, mine))
        p["sound"] = {**cur, "items": mine + fresh}
        p = save_project(p)
    return {"project": p, "added": len(fresh), "silenced": len(info["silenced"])}


def drop_asset_uses(p, asset_id):
    """Take an asset out of a project: its record, the scenes using it, narration/music, free-edit clips."""
    p["assets"] = [a for a in p["assets"] if a["id"] != asset_id]
    for s in p["scenes"]:
        if s.get("asset_id") == asset_id:
            s["asset_id"] = None
    for key in ["narration_id", "music_id"]:
        if p.get(key) == asset_id:
            p[key] = None
    freeedit.drop_asset(p.get("timeline"), asset_id)  # v0.6.0 a free edit's clips of this file go too


@app.delete("/api/projects/{id}/assets/{asset_id}")
def delete_asset(id: str, asset_id: str):
    with LOCK:
        p = project_or_404(id)
        if any(
            j["project_id"] == id and j["status"] in ("running", "queued")
            for j in JOBS.values()
        ):
            raise HTTPException(
                409, "Wait for the current operation before deleting media."
            )
        checkpoint(p, "Delete media")
        asset = next((a for a in p["assets"] if a["id"] == asset_id), None)
        if not asset:
            raise HTTPException(404, "Media not found.")
        drop_asset_uses(p, asset_id)
        # Keep bytes for undo references and existing exported project manifests.
        p["review"]["picture"] = False
        return save_project(p)


@app.post("/api/projects/{id}/sources")
async def add_source(id: str, request: Request):
    data = await request.json()
    with LOCK:
        p = project_or_404(id)
        url = str(data.get("url", "")).strip()
        if url and (
            urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc
        ):
            raise HTTPException(
                422,
                "Use a complete http or https source URL, or leave it empty for an offline source.",
            )
        title = str(data.get("title", "")).strip()[:250]
        if not title:
            raise HTTPException(422, "Give the source a title.")
        n = (
            max(
                [
                    int(s["id"][1:])
                    for s in p["sources"]
                    if re.fullmatch(r"S\d+", s["id"])
                ]
                + [0]
            )
            + 1
        )
        p["sources"].append(
            {
                "id": f"S{n}",
                "title": title,
                "url": url[:2000],
                "notes": str(data.get("notes", ""))[:20000],
                "type": str(data.get("type", "Producer source"))[:80],
                "reviewed": False,
            }
        )
        p["review"]["facts"] = False
        return save_project(p)


@app.patch("/api/projects/{id}/sources/{source_id}")
async def patch_source(id: str, source_id: str, request: Request):
    data = await request.json()
    with LOCK:
        p = project_or_404(id)
        source = next((s for s in p["sources"] if s["id"] == source_id), None)
        if not source:
            raise HTTPException(404, "Source not found.")
        changed = False
        for field in ["title", "notes"]:
            if field in data:
                value = str(data[field])[:20000]
                changed = changed or value != source.get(field, "")
                source[field] = value
        if changed:
            source["reviewed"] = False
        if "reviewed" in data:
            source["reviewed"] = bool(data["reviewed"])
        if not editorial.script_approved(p):
            p["script_approved_hash"] = None
        p["review"]["facts"] = False
        return save_project(p)


@app.post("/api/projects/{id}/research")
def research(id: str, request: Request):
    p = project_or_404(id)
    cfg = config(request)
    if p.get("is_demo"):
        raise HTTPException(
            400,
            "Start a new project for real case research. The sample is intentionally fictional.",
        )
    if not p["topic"].strip():
        raise HTTPException(
            400, "Enter a case name, place, and any identifying context first."
        )

    def work(progress, cancelled):
        result = ai.research(cfg, p, progress)
        if not cancelled():
            with LOCK:
                latest = project_or_404(id)
                # Remap new source IDs and retain producer-added/previously reviewed sources.
                existing = latest["sources"]
                base = max(
                    [
                        int(s["id"][1:])
                        for s in existing
                        if re.fullmatch(r"S\d+", s["id"])
                    ]
                    + [0]
                )
                for n, source in enumerate(result["sources"]):
                    source["id"] = f"S{base + n + 1}"
                latest["research_report"] = result["research_report"]
                latest["sources"] = existing + result["sources"]
                latest["review"]["facts"] = False
                add_message(
                    latest,
                    "assistant",
                    "Research brief saved with source leads. Open the originals, add verified notes, and mark sources reviewed before drafting.",
                )
                save_project(latest)
        return {"sources": len(result["sources"])}

    return spawn(id, "research", work)


@app.post("/api/projects/{id}/draft")
def draft(id: str, request: Request):
    p = project_or_404(id)
    if (p.get("episode") or {}).get("guide"):
        raise HTTPException(
            400,
            "This guide-driven project preserves your supplied script and voice. Use Episode setup; destructive script/voice/transcript generation is disabled.",
        )
    cfg = config(request)
    if not any(s.get("reviewed") for s in p["sources"]):
        raise HTTPException(
            400,
            "Review at least one source in Research before drafting a factual script.",
        )

    def work(progress, cancelled):
        result = ai.draft_script(cfg, p, progress)
        if not cancelled():
            with LOCK:
                latest = project_or_404(id)
                checkpoint(latest, "Draft script")
                latest["script"] = result["script"]
                latest["script_origin"] = "ai"
                latest["script_approved_hash"] = None
                latest["narration_id"] = None
                latest["scenes"] = build_scenes(latest)
                latest["script_dirty"] = False
                latest["review"]["facts"] = False
                latest["review"]["picture"] = False
                add_message(
                    latest,
                    "assistant",
                    result.get(
                        "note",
                        "Draft ready. Review every claim and scene before publication.",
                    ),
                )
                save_project(latest)
        return {"draft_ready": True}

    return spawn(id, "script", work)


@app.post("/api/projects/{id}/narrate")
def narrate(id: str, request: Request):
    p = project_or_404(id)
    if (p.get("episode") or {}).get("guide"):
        raise HTTPException(
            400,
            "This guide-driven project preserves your supplied script and voice. Use Episode setup; destructive script/voice/transcript generation is disabled.",
        )
    cfg = config(request)
    if not p["scenes"]:
        raise HTTPException(400, "Build a timeline first.")
    if message := editorial.narration_gate(p):
        raise HTTPException(400, message)

    def work(progress, cancelled):
        asset, scenes = ai.generate_narration(cfg, p, progress, cancelled)
        if not cancelled():
            with LOCK:
                latest = project_or_404(id)
                checkpoint(latest, "Narration")
                asset["audio_role"] = "narration"
                latest["assets"].append(asset)
                latest.update(narration_id=asset["id"], scenes=scenes)
                latest["review"]["disclosure"] = False
                latest["review"]["picture"] = False
                add_message(
                    latest,
                    "assistant",
                    "AI narration generated and aligned by scene. Caption timing inside each scene is estimated; transcribe the voice track for tighter timing. Disclose synthetic narration to viewers.",
                )
                save_project(latest)
        return {"narration_ready": True}

    return spawn(id, "narration", work)


@app.post("/api/projects/{id}/transcribe/{asset_id}")
def transcribe(id: str, asset_id: str, request: Request):
    p = project_or_404(id)
    if (p.get("episode") or {}).get("guide"):
        raise HTTPException(
            400,
            "This guide-driven project preserves your supplied script and voice. Use Episode setup; destructive script/voice/transcript generation is disabled.",
        )
    cfg = config(request)
    asset = next((a for a in p["assets"] if a["id"] == asset_id), None)
    if not asset:
        raise HTTPException(404, "Media not found.")

    def work(progress, cancelled):
        segments = ai.transcribe(cfg, p, asset, progress, cancelled)
        scenes = production.transcript_scenes(p, asset, segments)
        if not cancelled():
            with LOCK:
                latest = project_or_404(id)
                checkpoint(latest, "Transcription")
                latest.update(
                    scenes=scenes,
                    script="\n\n".join(s["narration"] for s in scenes),
                    script_dirty=False,
                    script_origin="transcript",
                    script_approved_hash=None,
                    narration_id=asset_id,
                )
                latest["review"]["picture"] = False
                latest["review"]["facts"] = False
                add_message(
                    latest,
                    "assistant",
                    "Transcription assembled into a source-aligned timeline. This replaces the previous timeline (Undo is available). Review recognition accuracy and every cut.",
                )
                save_project(latest)
        return {"scenes": len(scenes)}

    return spawn(id, "transcription", work)


def caption_chunks(words, max_chars=42, max_seconds=5.0):
    """Group timestamped words into readable caption blocks, keeping each time local to the clip."""
    captions, line, start, end = [], [], None, None
    for word in words:
        text = str(word.get("word", "")).strip()
        if not text:
            continue
        a, b = max(0.0, float(word["start"])), max(0.0, float(word["end"]))
        candidate = " ".join([*line, text])
        if line and (len(candidate) > max_chars or a - start > max_seconds):
            captions.append({"start": round(start, 3), "end": round(max(start + 0.08, end), 3), "text": " ".join(line)})
            line, start = [], None
        if start is None:
            start = a
        line.append(text)
        end = b
    if line:
        captions.append({"start": round(start, 3), "end": round(max(start + 0.08, end), 3), "text": " ".join(line)})
    return captions[:20000]


@app.get("/api/transcription/status")
def transcription_status():
    """Availability and supported model choices for local Whisper transcription."""
    return {"whisper": {"ready": autotiming.available(), "models": list(autotiming.MODELS), "error": autotiming.unavailable_reason()}}


def project_caption_script(p, id):
    """The producer's canonical script, if one is loaded (never inferred from raw footage)."""
    if p.get("episode"):
        sources = narration_sources(p, id)
        return sources.get("script") or sources.get("locked") or p.get("script") or ""
    return p.get("script") or ""


@app.post("/api/projects/{id}/assets/{asset_id}/local-captions")
async def local_captions(id: str, asset_id: str, request: Request):
    """Transcribe audio or video locally; optionally align its words to the project's narration script."""
    with LOCK:
        p = project_or_404(id)
        asset = copy.deepcopy(next((a for a in p["assets"] if a["id"] == asset_id), None))
        scenes = copy.deepcopy(p.get("scenes") or [])
        narration_id = p.get("narration_id")
        script = project_caption_script(p, id)
        free_project = freeedit.is_free(p)
    if not asset or not asset.get("has_audio"):
        raise HTTPException(422, "Choose an uploaded audio or video file that contains an audio track.")
    if not autotiming.available():
        raise HTTPException(503, f"Local speech recognition is unavailable: {autotiming.unavailable_reason() or 'rebuild the app image'}")
    body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
    model = str(body.get("model") or "base")
    if model not in autotiming.MODELS:
        raise HTTPException(422, "Choose a supported local speech model.")
    scene = next((s for s in scenes if s.get("id") == body.get("scene_id")), None) if body.get("scene_id") and not free_project else None
    if free_project and body.get("scene_id"):
        raise HTTPException(422, "Free-edit captions transcribe the whole media file; they do not use a guided scene.")
    if not free_project and body.get("scene_id") and (not scene or not scene.get("direct_clip")):
        raise HTTPException(422, "Select a direct timeline clip before applying captions.")
    use_script = body.get("use_script") is True
    if use_script and not str(script).strip():
        raise HTTPException(422, "Import or add the narration script first, or turn off script alignment to transcribe what was heard.")
    try:
        source = renderer.asset_path(asset)
        cache = DATA / "cache" / "captions"
        cache.mkdir(parents=True, exist_ok=True)
        cache_file = cache / f"{asset_id}-{source.stat().st_size}-{source.stat().st_mtime_ns}-{model}.json"
        cache_hit = cache_file.exists()
        if cache_hit:
            heard = json.loads(cache_file.read_text(encoding="utf-8"))
        else:
            heard = await asyncio.to_thread(autotiming.transcribe, source, model, str(DATA / "models"))
            atomic_json(cache_file, heard)
    except Exception as e:
        raise HTTPException(422, f"Local transcription failed: {str(e)[:300]}")
    words, report = heard, None
    if use_script:
        try:
            words, report = autotiming.align(str(script), heard)
        except ValueError as e:
            raise HTTPException(422, str(e))
        if report["match"] < 0.6:
            raise HTTPException(422, f"Only {report['match'] * 100:.0f}% of the script matched this audio. Use the footage/audio transcript as heard, or select the matching script/recording.")
    source_start = 0.0
    clip_duration = None
    if scene:
        clip_duration = float(scene.get("duration") or 0)
        if asset_id == scene.get("asset_id"):
            source_start = max(0.0, float(scene.get("trim_start") or 0))
        elif asset_id == narration_id:
            if scene.get("audio_start") is not None:
                source_start = max(0.0, float(scene["audio_start"]))
            else:
                scene_index = next((i for i, item in enumerate(scenes) if item.get("id") == scene.get("id")), 0)
                source_start = sum(max(0.0, float(item.get("duration") or 0)) for item in scenes[:scene_index])
    window_end = source_start + clip_duration if clip_duration is not None else None
    applied_words = []
    for word in words:
        a, b = float(word["start"]), float(word["end"])
        if window_end is not None and (b <= source_start or a >= window_end):
            continue
        local_a = max(source_start, a) - source_start
        local_b = min(window_end, b) - source_start if window_end is not None else b
        if local_b <= local_a:
            continue
        applied_words.append({**word, "start": local_a, "end": local_b})
    captions = caption_chunks(applied_words)
    srt = autotiming.to_srt(applied_words) if applied_words else ""
    return {
        "captions": captions,
        "srt": srt,
        "script_text": " ".join(str(w.get("word", "")).strip() for w in applied_words) if use_script else "",
        "script_aligned": bool(use_script),
        "match": report["match"] if report else None,
        "differences": report["difference_count"] if report else 0,
        "model": model,
        "local": True,
        "cached": cache_hit,
        "source_name": asset.get("name", "audio"),
    }


@app.post("/api/projects/{id}/scenes/{scene_id}/captions/import-srt")
async def import_scene_srt(id: str, scene_id: str, request: Request):
    """Import an SRT into one direct clip, optionally using the project script's spelling and word clock."""
    body = await request.json()
    srt_text = body.get("srt")
    if not isinstance(srt_text, str) or len(srt_text) > 40_000_000:
        raise HTTPException(422, "Upload an SRT file up to 40 MB.")
    with LOCK:
        p = project_or_404(id)
        scene = copy.deepcopy(next((s for s in p.get("scenes", []) if s.get("id") == scene_id), None))
        script = project_caption_script(p, id)
    if not scene or not scene.get("direct_clip"):
        raise HTTPException(422, "Select a direct timeline clip before importing captions.")
    try:
        _, lines, cues = captionfix.parse_srt(srt_text)
        if not cues:
            raise ValueError("No SRT cues found (number, a time line with -->, then the caption text).")
        source_start = max(0.0, float(scene.get("trim_start") or 0))
        source_end = source_start + float(scene.get("duration") or 0)
        heard = []
        srt_captions = []
        for cue in cues:
            time_line = lines[cue["time_line"]]
            parts = time_line.split("-->", 1)
            def parse_stamp(value):
                match = re.search(r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})", value.strip())
                if not match:
                    raise ValueError("An SRT cue has an invalid timestamp.")
                ms = int((match.group(4) + "000")[:3])
                return int(match.group(1)) * 3600 + int(match.group(2)) * 60 + int(match.group(3)) + ms / 1000
            if len(parts) != 2:
                raise ValueError("An SRT cue needs a start and end timestamp.")
            a, b = parse_stamp(parts[0]), parse_stamp(parts[1])
            if b <= a:
                raise ValueError("An SRT cue ends before it starts.")
            text = re.sub(r"<[^>]+>", "", " ".join(lines[n] for n in cue["text"])).strip()
            text = re.sub(r"\s+", " ", text)
            if not text or b <= source_start or a >= source_end:
                continue
            aa, bb = max(a, source_start), min(b, source_end)
            srt_captions.append({"start": aa - source_start, "end": bb - source_start, "text": text})
            token_list = re.findall(r"\S+", text)
            weights = [max(1, len(re.sub(r"\W", "", token))) for token in token_list]
            total_weight = sum(weights) or 1
            t = aa
            for token, weight in zip(token_list, weights):
                e = t + (bb - aa) * weight / total_weight
                heard.append({"word": token, "start": t, "end": max(t + 0.01, e)})
                t = e
        if not srt_captions:
            raise ValueError("No SRT captions overlap the selected clip's current trim.")
        script_words, report = None, None
        if body.get("use_script") is True:
            if not str(script).strip():
                raise ValueError("Import or add the narration script first, or turn off script alignment.")
            script_words, report = autotiming.align(str(script), heard)
            if report["match"] < 0.6:
                raise ValueError(f"Only {report['match'] * 100:.0f}% of the script matched this SRT. Choose the matching script or import without script alignment.")
            local_words = [{**w, "start": max(source_start, float(w["start"])) - source_start,
                            "end": min(source_end, float(w["end"])) - source_start}
                           for w in script_words if float(w["end"]) > source_start and float(w["start"]) < source_end]
            captions = caption_chunks(local_words)
            direct_script = " ".join(str(w.get("word", "")).strip() for w in local_words)
            out_srt = autotiming.to_srt(local_words)
        else:
            captions, direct_script, out_srt = srt_captions, "", srt_text
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(422, str(e))
    return {"captions": captions[:20000], "direct_script": direct_script,
            "script_aligned": bool(body.get("use_script")), "match": report["match"] if report else None,
            "srt": out_srt, "cue_count": len(srt_captions)}


def apply_plan(p, plan, ai_generated=False):
    if (p.get("episode") or {}).get("guide"):
        for op in plan.get("operations", []):
            if op.get("op") in ("move_scene", "delete_scene") or (
                op.get("op") == "update_scene"
                and set(op.get("fields", {}))
                - {"title", "show_title", "motion", "source_ids"}
            ):
                raise ValueError(
                    "This edit would change the preserved narration or guide timing. Change cue positions and source ranges in Episode setup, then rebuild. Look, caption, music-level, and source-annotation edits are supported without changing your voice."
                )
    checkpoint(p, "Direct your edit")
    narration_changed = False
    story_changed = False
    for op in plan.get("operations", [])[:500]:
        kind = op.get("op")
        if kind == "set_look" and op.get("value") in effects.LOOKS:
            p["look"] = op["value"]
        elif kind == "set_captions":
            p["captions"] = bool(op.get("value"))
        elif kind == "set_music_volume":
            value = float(op.get("value"))
            if not __import__("math").isfinite(value) or not 0 <= value <= 0.5:
                raise ValueError("Music level must be between 0% and 50%.")
            p["music_volume"] = value
        elif kind in ("update_scene", "move_scene", "delete_scene"):
            scene = next(
                (s for s in p["scenes"] if s["id"] == op.get("scene_id")), None
            )
            if not scene:
                raise ValueError(
                    "The edit plan referenced a scene that does not exist. No edit was saved."
                )
            if kind == "delete_scene":
                story_changed = True
                p["scenes"].remove(scene)
            elif kind == "move_scene":
                story_changed = True
                p["scenes"].remove(scene)
                p["scenes"].insert(
                    min(len(p["scenes"]), max(0, int(op.get("index", 0)))), scene
                )
            else:
                fields = {
                    k: v
                    for k, v in op.get("fields", {}).items()
                    if k
                    in [
                        "title",
                        "chapter",
                        "duration",
                        "narration",
                        "show_title",
                        "motion",
                        "transition",
                        "asset_id",
                        "trim_start",
                        "source_ids",
                    ]
                }
                if "narration" in fields and fields["narration"] != scene["narration"]:
                    narration_changed = True
                    story_changed = True
                    fields["captions"] = []
                    fields["timing"] = "estimated"
                if "source_ids" in fields and fields["source_ids"] != scene.get(
                    "source_ids", []
                ):
                    story_changed = True
                scene.update(fields)
                scene.update(sanitize_scene(scene, {a["id"] for a in p["assets"]}))
        else:
            raise ValueError(
                "The AI requested an unsupported operation. No changes were saved."
            )
    if narration_changed:
        p["narration_id"] = None
        p["review"]["facts"] = False
    if story_changed:
        if p.get("script_dirty"):
            raise ValueError(
                "Apply or undo your unapplied script edits before making story-changing commands."
            )
        p["script"] = editorial.script_from_scenes(p["scenes"])
        p["script_dirty"] = False
        p["script_approved_hash"] = None
        if ai_generated:
            p["script_origin"] = "ai"
    p["review"]["picture"] = False
    return narration_changed


def local_plan(instruction, p):
    text = instruction.strip().lower()
    ops = []
    message = ""
    if re.search(r"(hide|disable|turn off|remove).*(caption|subtitle)", text):
        ops = [{"op": "set_captions", "value": False}]
        message = "Captions are off."
    elif re.search(r"(show|enable|turn on).*(caption|subtitle)", text):
        ops = [{"op": "set_captions", "value": True}]
        message = "Captions are on."
    elif re.search(r"(hide|remove|show|enable).*(all )?titles", text):
        show = bool(re.search(r"^(show|enable)", text))
        ops = [
            {"op": "update_scene", "scene_id": s["id"], "fields": {"show_title": show}}
            for s in p["scenes"]
        ]
        message = ("Showing" if show else "Hiding") + " scene titles."
    elif re.search(r"(archive|noir|natural) (look|style)", text) or re.search(
        r"(look|style).*\b(archive|noir|natural)\b", text
    ):
        look = next(x for x in ("archive", "noir", "natural") if x in text)
        ops = [{"op": "set_look", "value": look}]
        message = f"Applied the {look} look."
    elif match := re.search(r"(?:music|background).*?(\d+(?:\.\d+)?)\s*%", text):
        level = float(match[1])
        if not 0 <= level <= 50:
            raise ValueError("Music level must be between 0% and 50%.")
        ops = [{"op": "set_music_volume", "value": level / 100}]
        message = f"Music level is {level:g}%. It still ducks under narration; listen to the actual MP4."
    elif match := re.search(
        r"scene\s+(\d+).*?(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s)\b", text
    ):
        index, duration = int(match[1]) - 1, float(match[2])
        if not 0 <= index < len(p["scenes"]):
            raise ValueError("That scene number does not exist.")
        ops = [
            {
                "op": "update_scene",
                "scene_id": p["scenes"][index]["id"],
                "fields": {"duration": duration},
            }
        ]
        message = f"Scene {index + 1} is now {duration:g} seconds. Existing voice audio is trimmed or padded to fit; check the cut."
    elif match := re.search(r"move scene (\d+) to (?:position )?(\d+)", text):
        src, dest = int(match[1]) - 1, int(match[2]) - 1
        if not 0 <= src < len(p["scenes"]) or not 0 <= dest < len(p["scenes"]):
            raise ValueError("That scene position does not exist.")
        ops = [{"op": "move_scene", "scene_id": p["scenes"][src]["id"], "index": dest}]
        message = f"Moved scene {src + 1} to position {dest + 1}, including its narration slice."
    if not ops:
        return None
    return {"operations": ops, "message": message}


@app.post("/api/projects/{id}/command")
async def command(id: str, request: Request):
    data = await request.json()
    instruction = str(data.get("instruction", "")).strip()[:3000]
    if not instruction:
        raise HTTPException(422, "Enter an editing instruction.")
    p = project_or_404(id)
    try:
        plan = local_plan(instruction, p)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if plan:
        with LOCK:
            p = project_or_404(id)
            try:
                apply_plan(p, plan)
            except (ValueError, TypeError) as e:
                raise HTTPException(400, str(e))
            add_message(p, "user", instruction)
            add_message(p, "assistant", plan["message"])
            return {"project": save_project(p)}
    cfg = config(request)

    def work(progress, cancelled):
        plan = ai.edit_plan(cfg, p, instruction, progress)
        if not cancelled():
            with LOCK:
                latest = project_or_404(id)
                changed = apply_plan(latest, plan, ai_generated=True)
                add_message(latest, "user", instruction)
                note = plan.get("message", "Edit plan applied.")
                if changed:
                    note += " Narration text changed: the previous voice track was detached. Re-record or regenerate it before export."
                add_message(latest, "assistant", note)
                save_project(latest)
        return {"edit_applied": True}

    return spawn(id, "direction", work)


class ExportOptions(BaseModel):
    resolution: Literal["480p", "720p", "1080p", "1440p", "2160p"] = "720p"  # v0.4.96 2K and 4K
    draft: bool = True
    captions: bool = True
    allow_guided_gaps: bool = False
    allow_inspection: bool = False
    allow_preflight_override: bool = False
    fps: Literal[24, 25, 30, 50, 60] = 24  # v0.5.5 the picture's frame rate (the timeline stays on 24)
    quality: Literal["standard", "high"] = "standard"  # v0.5.5 high: lower CRF, slower preset


@app.post("/api/projects/{id}/render")
def export(id: str, options: ExportOptions):
    p = project_or_404(id)
    if freeedit.is_free(p):
        # v0.6.0 a free edit has no preflight, sign-off or narration rules: it renders what is on its timeline
        if not freeedit.duration(p.get("timeline")):
            raise HTTPException(400, "The timeline is empty. Add a clip first.")
        return spawn(id, "render", lambda progress, cancelled: write_free_export(p, options.model_dump(), progress, cancelled))
    if ((p.get("episode") or {}).get("plan") or {}).get("mode") == "inspection":
        if not options.draft or not options.allow_inspection:
            raise HTTPException(
                400,
                "This is an unreviewed inspection plan. Explicitly choose an inspection draft; final export requires actual reviews and a reviewed-plan rebuild.",
            )
    report = editorial.inspect(p)
    issues = [
        i
        for i in report["issues"]
        if (i["blocks_draft"] or (not options.draft and i["blocks_final"]))
        and not options.allow_preflight_override
    ]
    if issues:
        raise HTTPException(
            400, " ".join(i["title"] + ": " + i["detail"] for i in issues[:2])
        )
    if (
        options.draft
        and (p.get("episode") or {}).get("guide")
        and any(not s.get("asset_id") for s in p["scenes"])
        and not options.allow_guided_gaps
    ):
        raise HTTPException(
            400,
            "This guide plan has missing visual coverage. Explicitly allow marked gap cards for an internal review-only video; CASEFILE will not substitute or loop unrelated footage.",
        )
    return spawn(
        id,
        "render",
        lambda progress, cancelled: write_export(
            p, options.model_dump(), progress, cancelled
        ),
    )


def with_machine_note(progress):
    """v0.4.48: progress messages say so when the render runs as translated Intel
    code (an amd64 image on an Apple-silicon Mac) or with only 1-2 CPUs."""
    note = renderer.machine_note()
    if not note:
        return progress
    return lambda percent, message, **extra: progress(percent, message + note, **extra)


def write_export(project, options, progress, cancelled):
    progress = with_machine_note(progress)
    export_id = uid()
    folder = DATA / "exports" / export_id
    folder.mkdir(parents=True, exist_ok=True)
    with RENDER_LOCK:
        try:
            if cancelled():
                raise RuntimeError("Render cancelled before it started.")
            out = folder / "documentary.mp4"
            info = renderer.render(project, options, out, progress, cancelled)
            if cancelled():
                raise RuntimeError("Render cancelled. No output was published.")
            # v0.4.48: where the time went, for "why is my render slow?"
            timing = info.pop("timing", None)
            if timing:
                (folder / "render-report.txt").write_text(renderer.timing_report(timing))
                info["render_seconds"] = timing["total"]
                info["render_report_url"] = f"/exports/{export_id}/render-report.txt"
            report = editorial.inspect(project)
            if options.get("allow_preflight_override"):
                active_blockers = [
                    {"code": i["code"], "title": i["title"], "detail": i["detail"]}
                    for i in report.get("issues", [])
                    if i.get("blocks_draft") or (not options.get("draft", True) and i.get("blocks_final"))
                ]
                report["render_overrides"] = {
                    "accepted": True,
                    "blockers": active_blockers,
                    "note": "Producer explicitly attempted this render despite the listed preflight blockers. Findings remain unresolved; the export may be incomplete or fail if required media or timeline data is unavailable.",
                }
            (folder / "captions.srt").write_text(renderer.project_srt(project))
            (folder / "sources.md").write_text(source_notes(project))
            preflight_text = editorial.report_markdown(project, report)
            if options.get("allow_preflight_override"):
                preflight_text += (
                    "\n\n## Render override\n\n"
                    "Producer explicitly attempted this render despite the preflight blockers. The findings "
                    "remain unresolved; the export may be incomplete or fail if required media or timeline "
                    "data is unavailable.\n"
                )
            (folder / "preflight.md").write_text(preflight_text)
            (folder / "chapters.txt").write_text(editorial.chapter_text(project))
            (folder / "publication-notes.md").write_text(
                editorial.publication_notes(project)
            )
            if project.get("episode"):
                (folder / "episode-plan.md").write_text(episode.markdown(project))
            atomic_json(folder / "preflight.json", report)
            atomic_json(
                folder / "project.json",
                {k: v for k, v in project.items() if k not in ("undo", "history")},
            )
            record = {
                "id": export_id,
                "title": project["title"],
                "created_at": now(),
                "draft": options["draft"],
                "preflight_override": options.get("allow_preflight_override", False),
                "url": f"/exports/{export_id}/documentary.mp4",
                "captions_url": f"/exports/{export_id}/captions.srt",
                "sources_url": f"/exports/{export_id}/sources.md",
                "preflight_url": f"/exports/{export_id}/preflight.md",
                "chapters_url": f"/exports/{export_id}/chapters.txt",
                "publication_url": f"/exports/{export_id}/publication-notes.md",
                **info,
            }
            if project.get("episode"):
                record["episode_plan_url"] = f"/exports/{export_id}/episode-plan.md"
                record["marked_gaps_allowed"] = options.get("allow_guided_gaps", False)
                record["inspection_only"] = (
                    (project.get("episode") or {}).get("plan") or {}
                ).get("mode") == "inspection"
            with LOCK:
                latest = project_or_404(project["id"])
                latest["exports"].insert(0, record)
                save_project(latest)
            return record
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise


def write_free_export(project, options, progress, cancelled):
    """v0.6.0 A free edit's export: the video, its render report and the project as it was rendered
    (no captions, sources, preflight or publication notes: nothing of the guided page's checks)."""
    progress = with_machine_note(progress)
    export_id = uid()
    folder = DATA / "exports" / export_id
    folder.mkdir(parents=True, exist_ok=True)
    with RENDER_LOCK:
        try:
            if cancelled():
                raise RuntimeError("Render cancelled before it started.")
            out = folder / "documentary.mp4"  # the same name as every export: download, clean-up and Re-cut find it
            info = freeedit.render(project, options, out, progress, cancelled)
            if cancelled():
                raise RuntimeError("Render cancelled. No output was published.")
            timing = info.pop("timing", None)
            if timing:
                (folder / "render-report.txt").write_text(renderer.timing_report(timing))
                info["render_seconds"] = timing["total"]
                info["render_report_url"] = f"/exports/{export_id}/render-report.txt"
            atomic_json(folder / "project.json", {k: v for k, v in project.items() if k not in ("undo", "history")})
            record = {
                "id": export_id,
                "title": project["title"],
                "created_at": now(),
                "draft": options["draft"],
                "url": f"/exports/{export_id}/documentary.mp4",
                "quality": options.get("quality", "standard"),
                **info,
            }
            with LOCK:
                latest = project_or_404(project["id"])
                latest["exports"].insert(0, record)
                save_project(latest)
            return record
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise


class ProductionOptions(BaseModel):
    allow_paid: bool = False
    generate_voice: bool = False
    auto_assign_visuals: bool = True
    allow_placeholders: bool = False
    allow_silent: bool = False
    render: bool = True
    resolution: Literal["480p", "720p", "1080p", "1440p", "2160p"] = "720p"  # v0.4.96 2K and 4K
    source_asset_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{16}$")
    max_voice_characters: int = Field(default=45000, ge=1000, le=90000)


@app.post("/api/projects/{id}/production-plan")
def production_plan(id: str, options: ProductionOptions, request: Request):
    p = project_or_404(id)
    if (p.get("episode") or {}).get("guide"):
        raise HTTPException(
            400,
            "Use Episode setup for this guide-driven project; generic footage rotation is disabled.",
        )
    return production.plan(
        p,
        production.Options(**options.model_dump()),
        public_config(request)["connected"],
    )


@app.post("/api/projects/{id}/produce")
def auto_produce(id: str, options: ProductionOptions, request: Request):
    p = project_or_404(id)
    if (p.get("episode") or {}).get("guide"):
        raise HTTPException(
            400,
            "This project follows an editing guide. Use Episode setup to build and render; generic footage rotation is disabled.",
        )
    cfg = copy.deepcopy(SESSIONS.get(request.state.session))
    opts = production.Options(**options.model_dump())
    return spawn(
        id,
        "production",
        lambda progress, cancelled: production.run(
            id, opts, cfg, progress, cancelled, write_export
        ),
    )


@app.post("/api/projects/{id}/approve-script")
async def approve_script(id: str, request: Request):
    body = await request.json()
    if body.get("acknowledge") is not True:
        raise HTTPException(
            400, "Explicitly confirm that you reviewed the script against its sources."
        )
    with LOCK:
        p = project_or_404(id)
        problems = editorial.script_problems(p)
        if not p.get("script", "").strip():
            raise HTTPException(400, "There is no script to approve.")
        if problems["unresolved"] or problems["unknown_sources"]:
            raise HTTPException(
                400,
                "Resolve unverified markers and broken source references before approving the AI script.",
            )
        if p.get("script_origin") == "ai" and not any(
            s.get("reviewed") for s in p.get("sources", [])
        ):
            raise HTTPException(
                400,
                "Review the original sources before approving an AI-generated factual script.",
            )
        used = {s["id"]: s for s in p.get("sources", [])}
        if any(
            not used[ref].get("reviewed")
            for ref in problems["references"]
            if ref in used
        ):
            raise HTTPException(
                400, "Review all cited sources before approving the script."
            )
        checkpoint(p, "Approve script")
        p["script_approved_hash"] = editorial.approval_fingerprint(p)
        add_message(
            p,
            "assistant",
            "Producer approved the script text for narration. This approval does not independently verify case facts or clear media rights.",
        )
        return save_project(p)


@app.get("/api/projects/{id}/preflight")
def preflight(id: str):
    return editorial.inspect(project_or_404(id))


@app.get("/api/projects/{id}/preflight.md")
def preflight_download(id: str):
    return PlainTextResponse(
        editorial.report_markdown(project_or_404(id)),
        headers={"Content-Disposition": 'attachment; filename="preflight.md"'},
    )


@app.get("/api/projects/{id}/chapters.txt")
def chapters_download(id: str):
    return PlainTextResponse(
        editorial.chapter_text(project_or_404(id)),
        headers={"Content-Disposition": 'attachment; filename="chapters.txt"'},
    )


def source_notes(p):
    text = f"# {p['title']}\n\nExported {now()}\n\n"
    if p.get("is_demo"):
        text += "**FICTIONAL DEMONSTRATION. All sample imagery is AI-generated illustration, not real evidence.**\n\n"
    text += "## Sources\n\n"
    for s in p["sources"]:
        text += f"### [{s['id']}] {s['title']}\n{s.get('url', 'Offline source')}\n\nReviewed: {s.get('reviewed', False)}\n\n{s.get('notes', '')}\n\n"
    text += "## Scene references\n\n"
    for n, scene in enumerate(p.get("scenes", [])):
        refs = ", ".join(scene.get("source_ids", [])) or "Not linked"
        text += f"- Scene {n + 1}: {scene.get('title', '')} — {refs}\n"
    text += "\n## Media rights notes\n\n"
    for a in p["assets"]:
        text += f"- {a['name']}: {a.get('license') or 'RIGHTS NOT DOCUMENTED'}\n"
    text += "\n## Editorial checklist\n\n" + "\n".join(
        f"- {k}: {v}" for k, v in p["review"].items()
    )
    text += "\n\nThis file records producer review, not independent legal clearance or fact verification.\n"
    return text


@app.get("/api/projects/{id}/captions.srt")
def captions_download(id: str):
    p = project_or_404(id)
    return PlainTextResponse(
        renderer.project_srt(p),
        headers={"Content-Disposition": 'attachment; filename="captions.srt"'},
    )


@app.get("/api/projects/{id}/sources.md")
def sources_download(id: str):
    return PlainTextResponse(
        source_notes(project_or_404(id)),
        headers={"Content-Disposition": 'attachment; filename="source-notes.md"'},
    )


@app.get("/api/projects/{id}/project.json")
def project_download(id: str):
    p = project_or_404(id)
    p.pop("undo", None)
    p.pop("history", None)
    return JSONResponse(
        p,
        headers={"Content-Disposition": 'attachment; filename="casefile-project.json"'},
    )


class ClearSessionOptions(BaseModel):
    confirm_download_saved: bool = False


@app.delete("/api/projects/{id}/session")
def clear_session(id: str, options: ClearSessionOptions):
    """Explicit post-save cleanup. Never follows client paths or touches originals."""
    if not options.confirm_download_saved:
        raise HTTPException(
            422,
            "Confirm that you saved and checked the output/backups you need before clearing this temporary session.",
        )
    with LOCK:
        p = project_or_404(id)
        if p.get("is_demo"):
            raise HTTPException(
                400, "The shared fictional sample is not a user session to clear."
            )
        if any(
            j.get("project_id") == id and j.get("status") in ("running", "queued")
            for j in JOBS.values()
        ):
            raise HTTPException(
                409, "Finish or cancel the current job before clearing this session."
            )
        removals = []
        media = DATA / "media" / id
        if media.exists():
            if media.is_symlink() or not media.resolve().is_relative_to(
                (DATA / "media").resolve()
            ):
                raise HTTPException(
                    409, "Unsafe session media path; no files were cleared."
                )
            removals.append(media)
        for record in p.get("exports", []):
            eid = str(record.get("id", ""))
            if not re.fullmatch(r"[a-f0-9]{16}", eid):
                continue
            folder = DATA / "exports" / eid
            if not folder.exists():
                continue
            if folder.is_symlink() or not folder.resolve().is_relative_to(
                (DATA / "exports").resolve()
            ):
                raise HTTPException(409, "Unsafe export path; no files were cleared.")
            manifest = folder / "project.json"
            try:
                owner = json.loads(manifest.read_text()).get("id")
            except (OSError, ValueError):
                owner = None
            if owner == id:
                removals.append(folder)
        owned_jobs = [key for key, job in JOBS.items() if job.get("project_id") == id]
        for folder in removals:
            shutil.rmtree(folder)
        for key in owned_jobs:
            if re.fullmatch(r"[a-f0-9]{16}", key):
                (DATA / "jobs" / f"{key}.json").unlink(missing_ok=True)
            JOBS.pop(key, None)
        for file in (DATA / "recovery-backups").glob(f"{id}-*.json"):
            file.unlink(missing_ok=True)
        for file in (DATA / "browser-sessions").glob("*.json"):
            try:
                record = json.loads(file.read_text())
                if (record.get("snapshot") or {}).get("id") == id:
                    file.unlink(missing_ok=True)
            except (OSError, ValueError, AttributeError):
                pass
        (DATA / "projects" / f"{id}.json").unlink()
        return {
            "deleted": True,
            "project_id": id,
            "folders_removed": len(removals),
            "jobs_removed": len(owned_jobs),
            "original_computer_files": "untouched; only this server's working copies were cleared",
        }


@app.api_route(
    "/api/projects/{id}/exports/{export_id}/download", methods=["GET", "HEAD"]
)
def download_export(id: str, export_id: str):
    """Save a completed export; never render again, approve it or delete it."""
    p = project_or_404(id)
    if not re.fullmatch(r"[a-f0-9]{16}", export_id):
        raise HTTPException(404, "Rendered video not found.")
    record = next(
        (item for item in p.get("exports", []) if item.get("id") == export_id), None
    )
    if record is None:
        raise HTTPException(
            404, "This completed export does not belong to the selected project."
        )
    folder = (DATA / "exports" / export_id).resolve()
    if not folder.is_relative_to((DATA / "exports").resolve()):
        raise HTTPException(404, "Rendered video is unavailable.")
    file = (folder / "documentary.mp4").resolve()
    if not file.is_relative_to(folder) or not file.is_file():
        raise HTTPException(
            404,
            "The render record exists, but its MP4 is not available on this server. A project JSON backup does not contain the video bytes. Nothing was deleted by this download request.",
        )
    title = (
        re.sub(r"[^A-Za-z0-9 _-]", "", str(p.get("title", "Casefile-video"))).strip()[
            :110
        ]
        or "Casefile-video"
    )
    suffix = (
        "-unreviewed-inspection"
        if record.get("inspection_only")
        else "-review-draft"
        if record.get("draft")
        else ""
    )
    return FileResponse(
        file,
        media_type="video/mp4",
        filename=title + suffix + ".mp4",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


class SignOffOptions(BaseModel):
    confirmed: bool = False


@app.post("/api/projects/{id}/signoff")
def producer_signoff(id: str, options: SignOffOptions):
    """One explicit producer action replacing the itemized review checklist.

    Marks every research source reviewed, records a reuse-responsibility note
    on each linked file, approves each placement using the windows currently
    in the plan, and ticks the four attestations. The producer attests in one
    click; the app verifies nothing and the record says exactly that.
    """
    if not options.confirmed:
        raise HTTPException(422, "Confirm the sign-off to apply it.")
    with LOCK:
        p = project_or_404(id)
        if p.get("is_demo"):
            raise HTTPException(400, "The fictional sample cannot be signed off.")
        e = episode.state(p)
        if not (e.get("guide") or {}).get("cues"):
            raise HTTPException(422, "This project has no editing guide to sign off.")
        checkpoint(p, "Producer sign-off")
        assets = {a["id"]: a for a in p.get("assets", [])}
        day = now()[:10]
        note = f"Producer sign-off {day}: responsibility taken in bulk; not independently verified."
        for s in p.get("sources", []):
            s["reviewed"] = True
            if not str(s.get("notes", "")).strip():
                s["notes"] = f"Producer sign-off {day}: bulk confirmation."
        in_use = {b.get("asset_id") for b in (e.get("bindings") or {}).values()}
        in_use |= {p.get("narration_id"), p.get("music_id")}
        # Base images the producer supplied for this episode get the same
        # bulk-responsibility record as other linked files (same explicit click).
        in_use |= {item["id"] for item in episode.basefill.pool(p)}
        # v0.4.99 every file the cut actually shows or plays: pictures you replaced, soundbite clips…
        in_use |= {sc.get("asset_id") for sc in p.get("scenes", [])} - {None}
        for a in p.get("assets", []):
            if a.get("id") in in_use and not str(a.get("license", "")).strip():
                a["license"] = note
        confirmed = 0
        for src in (e.get("guide") or {}).get("sources", []):
            binding = (e.get("bindings") or {}).get(src["id"], {})
            asset = assets.get(binding.get("asset_id"))
            if not asset or asset.get("kind") not in ("image", "video"):
                continue
            if not str(asset.get("license", "")).strip():
                episode.bind_source(p, src["id"], {"license": note})
            episode.bind_source(p, src["id"], {"rights_confirmed": True})
            confirmed += 1
        windows = {}
        for s in p.get("scenes", []):
            if (
                s.get("asset_id")
                and s.get("guide_cue_id")
                and not s.get("base_fill")
                and not s.get("insert_audio")
            ):
                windows.setdefault(
                    s["guide_cue_id"],
                    (float(s.get("trim_start", 0) or 0), s.get("source_crop_end")),
                )
        reviewed, skipped = 0, []
        reviewed_ids = set()
        for cue in e["guide"]["cues"]:
            if cue.get("fill_only"):
                continue
            resolved = episode.resolve_cue(p, cue)
            binding = (
                (episode.state(p).get("bindings") or {}).get(resolved["source_id"], {})
            )
            asset = assets.get(binding.get("asset_id"))
            fields = {"reviewed": True}
            if asset and asset.get("kind") == "video":
                window = windows.get(cue["id"])
                if not window or window[1] is None:
                    skipped.append(cue["id"])
                    continue
                fields["in"] = window[0]
                fields["out"] = window[1]
            try:
                episode.review_cue(p, cue["id"], fields)
                reviewed += 1
                reviewed_ids.add(cue["id"])
            except ValueError:
                skipped.append(cue["id"])
        # A sub-quarter-second lead-in before the first placement is a caption
        # quantization artifact, not missing coverage: start the first approved
        # placement at 0:00 so the final export is not blocked by four frames.
        lead = 0.0
        for s in p.get("scenes", []):
            if s.get("guide_cue_id") or s.get("asset_id"):
                break
            lead += float(s.get("duration", 0))
        lead_in_covered = False
        if 0 < lead <= 0.25:
            first_cue = next(
                (
                    s.get("guide_cue_id")
                    for s in p.get("scenes", [])
                    if s.get("guide_cue_id") in reviewed_ids
                ),
                None,
            )
            if first_cue:
                try:
                    episode.review_cue(p, first_cue, {"narration_start": 0})
                    lead_in_covered = True
                except ValueError:
                    pass
        # One action, complete: rebuild as a reviewed plan (this resets the
        # picture attestation), confirm the timing/transcript review digests,
        # then set the attestations last.
        try:
            episode.build(p, allow_placeholders=True)
        except (ValueError, TypeError, KeyError) as error:
            raise HTTPException(422, f"Signed-off reviews saved, but the reviewed rebuild failed: {error}")
        e = episode.state(p)
        report = episode.analyze(p)
        if report["has_voice"] and not report["errors"]:
            if report["has_script"] and report["has_guide"]:
                e["timing_reviewed_digest"] = episode.input_digest(p)
            e["transcript_reviewed_digest"] = episode.input_digest(p)
            p["episode"] = e
        p["review"] = {key: True for key in ("facts", "rights", "disclosure", "picture")}
        # v0.4.99 everything still blocking that a sign-off can accept is signed off, exactly as worded
        # now: it stays listed as a warning. A check that is new or changed later blocks again and asks
        # for this sign-off again. What a sign-off cannot fix (episode.PRODUCER_HARD) keeps blocking.
        p["episode"] = {k: v for k, v in episode.state(p).items() if k != "producer_signoff"}
        before = editorial.inspect(p)
        accepted = [
            i for i in before["issues"]
            if (i.get("blocks_final") or i.get("blocks_draft")) and i["code"] not in episode.PRODUCER_HARD
        ]
        if accepted:
            p["episode"]["producer_signoff"] = {
                "at": now(),
                "items": [[i["code"], i["detail"]] for i in accepted],
                "titles": [i["title"] for i in accepted],
            }
        save_project(p)
        report = editorial.inspect(p)
        blockers = [i["title"] for i in report["issues"] if i.get("blocks_final")]
        return {
            "signed_blockers": [i["title"] for i in accepted],
            "signed_off": True,
            "sources_confirmed": confirmed,
            "placements_reviewed": reviewed,
            "placements_skipped": skipped,
            "lead_in_covered": lead_in_covered,
            "plan_mode": (p.get("episode") or {}).get("plan", {}).get("mode"),
            "ready_for_final": not blockers,
            "remaining_blockers": blockers,
            "note": note,
        }


@app.get("/api/projects/{id}/jobs")
def get_jobs(id: str):
    project_or_404(id)
    jobs = sorted(
        [copy.deepcopy(j) for j in JOBS.values() if j["project_id"] == id],
        key=lambda j: j["created_at"],
        reverse=True,
    )[:25]
    moment = time.time()
    for j in jobs:  # seconds since each file last moved (for "stalled")
        for f in (j.get("files") or {}).values():
            f["idle"] = round(max(0.0, moment - float(f.get("at") or moment)), 1)
    return jobs


@app.post("/api/jobs/{id}/cancel")
def cancel(id: str):
    if id not in JOBS:
        raise HTTPException(404, "Job not found.")
    if JOBS[id]["status"] not in ("running", "queued"):
        raise HTTPException(400, "This operation has already finished.")
    job_update(
        id,
        cancel_requested=True,
        message="Cancellation requested; waiting for the current step to stop.",
    )
    return JOBS[id]


async def episode_json(request):
    try:
        data = await request.json()
    except ValueError:
        raise HTTPException(422, "Send a JSON object.")
    if not isinstance(data, dict):
        raise HTTPException(422, "Send a JSON object.")
    return data


class EpisodeDocument(BaseModel):
    role: Literal["script", "guide", "timings"]
    text: str = Field(max_length=32000000)
    filename: str = Field(default="document.md", max_length=200)


def episode_result(p):
    return {"project": save_project(p), "analysis": episode.analyze(p)}


@app.post("/api/projects/{id}/episode/restore-scene")
async def episode_restore_scene(id: str, request: Request):
    """Undo "Replace picture" on a guide scene: the guide's own choice comes back."""
    body = await episode_json(request)
    with LOCK:
        p = project_or_404(id)
        scene = next((s for s in p["scenes"] if s["id"] == body.get("scene_id")), None)
        if not scene or not (p.get("episode") or {}).get("guide"):
            raise HTTPException(404, "That scene is not part of a guide edit.")
        checkpoint(p, "Restore guide picture")
        ov = p["episode"].setdefault("overrides", {})
        key = episode.scene_key(scene)
        for field in ("asset_id", "trim_start", "replaced", "source_label"):
            (ov.get(key) or {}).pop(field, None)
        if key in ov and not ov[key]:
            del ov[key]
        try:
            episode.build(p, allow_placeholders=True, inspection=True)
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        return save_project(p)


@app.get("/api/projects/{id}/episode")
def episode_analysis(id: str):
    return episode.analyze(project_or_404(id))


@app.post("/api/projects/{id}/episode/import")
def episode_import(id: str, body: EpisodeDocument):
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Import guide document")
        try:
            episode.import_document(p, body.role, body.text, body.filename)
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        return episode_result(p)


@app.patch("/api/projects/{id}/episode/source/{source_id}")
async def episode_source(id: str, source_id: str, request: Request):
    body = await episode_json(request)
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Link source")
        try:
            episode.bind_source(p, source_id, body)
            episode.resolve_automatic_source_links(p)
            # Auto-rebuild the inspection timeline after a source binding
            # changes, so assigned media is reflected in the plan and the
            # source_label stays aligned with the cue.
            if p.get("episode") and p["episode"].get("guide"):
                try:
                    episode.build(p, allow_placeholders=True, inspection=True)
                except (ValueError, TypeError, KeyError):
                    pass
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        return episode_result(p)


@app.patch("/api/projects/{id}/episode/cue/{cue_id}")
async def episode_cue(id: str, cue_id: str, request: Request):
    body = await episode_json(request)
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Review cue")
        try:
            episode.review_cue(p, cue_id, body)
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        return episode_result(p)


@app.patch("/api/projects/{id}/episode/choice/{cue_id}")
async def episode_choice(id: str, cue_id: str, request: Request):
    body = await episode_json(request)
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Choose source")
        try:
            episode.choose_source(p, cue_id, body)
            # Auto-rebuild the inspection timeline after a source choice
            # changes, so the selected media is reflected in the plan and the
            # source_label stays aligned with the cue.
            if p.get("episode") and p["episode"].get("guide"):
                try:
                    episode.build(p, allow_placeholders=True, inspection=True)
                except (ValueError, TypeError, KeyError):
                    pass
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        return episode_result(p)


@app.patch("/api/projects/{id}/episode/options")
async def episode_options(id: str, request: Request):
    body = await episode_json(request)
    if not isinstance(body, dict) or set(body) - {
        "brief",
        "narration_id",
        "music_id",
        "music_volume",
        "music",
        "narration_volume",
        "captions",
        "confirm_timing",
        "confirm_transcript",
        "clear_timings",
        "base_fill",
        "base_seed",
        "reshuffle",
        "base_hold",
        "base_label",
    }:
        raise HTTPException(422, "Unsupported episode option.")
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Episode options")
        e = copy.deepcopy(episode.state(p))
        if body.get("clear_timings") is True:
            e.pop("timings", None)
            e.pop("timing_reviewed_digest", None)
        if "brief" in body:
            e["brief"] = str(body["brief"])[:5000]
        for role in ("narration_id", "music_id"):
            if role in body:
                asset = next(
                    (
                        a
                        for a in p["assets"]
                        if a["id"] == body[role]
                        and a.get("has_audio", a["kind"] == "audio")
                    ),
                    None,
                )
                if body[role] is not None and not asset:
                    raise HTTPException(
                        422, "Choose an uploaded file with an audio track."
                    )
                if body[role] is not None and body[role] in {
                    b.get("asset_id") for b in e.get("bindings", {}).values()
                }:
                    raise HTTPException(
                        422,
                        "Keep source footage audio muted. Choose a separate finished narration/music file.",
                    )
                if p.get(role) != body[role]:
                    e.pop("timing_reviewed_digest", None)
                    if role == "narration_id":
                        for review in e.get("reviews", {}).values():
                            review.pop("narration_start", None)
                            if "narration_end" in review:
                                review.pop("narration_end", None)
                                review["reviewed"] = False
                p[role] = body[role]
                if asset:  # v0.4.68 sorted under the role you chose
                    asset["audio_role"] = role[:-3]
                    asset.pop("sfx", None)
        if p.get("narration_id") and p.get("narration_id") == p.get("music_id"):
            raise HTTPException(422, "Narration and music must be different files.")
        if "music_volume" in body:
            try:
                value = float(body["music_volume"])
                if not __import__("math").isfinite(value) or not 0 <= value <= 0.5:
                    raise ValueError()
                p["music_volume"] = value
            except (TypeError, ValueError):
                raise HTTPException(422, "Music level must be between 0 and 0.5.")
        if "music" in body:  # v0.4.58 placement / loop / fades / ducking (never the timeline)
            if not isinstance(body["music"], dict):
                raise HTTPException(422, "Music settings must be an object.")
            p["music"] = musiclib.normalise(body["music"])
        if "narration_volume" in body:
            try:
                value = float(body["narration_volume"])
                if not 0 <= value <= 2:  # NaN fails the comparison too
                    raise ValueError()
                p["narration_volume"] = round(value, 3)
            except (TypeError, ValueError):
                raise HTTPException(422, "Narration level must be between 0 and 2.")
        if "captions" in body:
            p["captions"] = body["captions"] is True
        base_changed = False
        if "base_fill" in body:
            e["base_fill"] = body["base_fill"] is not False
            base_changed = True
        if "base_label" in body:
            e["base_label"] = body["base_label"] is not False
            base_changed = True
        if "base_hold" in body:
            try:
                hold = float(body["base_hold"])
                if not __import__("math").isfinite(hold) or not 3 <= hold <= 12:
                    raise ValueError()
                e["base_hold"] = hold
            except (TypeError, ValueError):
                raise HTTPException(422, "Longest base-image shot must be 3 to 12 seconds.")
            base_changed = True
        if "base_seed" in body:
            try:
                e["base_seed"] = max(1, min(10**6, int(body["base_seed"])))
            except (TypeError, ValueError):
                raise HTTPException(422, "The base-image shuffle number must be a whole number.")
            base_changed = True
        if body.get("reshuffle") is True:
            e["base_seed"] = int(e.get("base_seed") or 1) + 1
            base_changed = True
        p["episode"] = e
        if base_changed and e.get("guide") and e.get("script"):
            # Rebuild the same kind of plan so the new shuffle/settings show at once.
            mode = (e.get("plan") or {}).get("mode")
            try:
                episode.build(p, allow_placeholders=True, inspection=mode == "inspection")
            except (ValueError, TypeError, KeyError):
                pass
        if body.get("confirm_timing") is True:
            report = episode.analyze(p)
            if (
                not report["has_voice"]
                or report["errors"]
                or not report["has_script"]
                or not report["has_guide"]
            ):
                raise HTTPException(
                    422,
                    "Upload the matching narration and resolve cue matching/timing errors before confirming.",
                )
            e["timing_reviewed_digest"] = episode.input_digest(p)
        elif "confirm_timing" in body:
            e.pop("timing_reviewed_digest", None)
        if body.get("confirm_transcript") is True:
            report = episode.analyze(p)
            if not report["has_voice"] or report["errors"]:
                raise HTTPException(
                    422,
                    "Upload the exact matching narration and resolve timing errors before confirming transcript review.",
                )
            e["transcript_reviewed_digest"] = episode.input_digest(p)
        elif "confirm_transcript" in body:
            e.pop("transcript_reviewed_digest", None)
        p["review"]["picture"] = False
        return episode_result(p)


def link_filenames(p):
    """Bind every unbound guide source whose file name matches (Match filenames)."""
    for source_id, asset_id in episode.suggestions(p).items():
        if not episode.state(p).get("bindings", {}).get(source_id, {}).get("asset_id"):
            episode.bind_source(p, source_id, {"asset_id": asset_id})
    episode.resolve_automatic_source_links(p)


@app.post("/api/projects/{id}/episode/autolink")
def episode_autolink(id: str):
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Auto-link sources")
        link_filenames(p)
        return episode_result(p)


# ---------------------------------------------------------------------------
# Fetch from guide (v0.4.19): download the guide's YouTube sources and base
# clips/frames with yt-dlp (or an optional Apify actor), save them under the
# exact names the guide gives, and add them to Footage & photos. Fetching only
# gets files: reuse basis, rights notes and audio clearance stay manual.
# ---------------------------------------------------------------------------

FETCH_NOTICE = (
    "Downloading from YouTube may break YouTube's Terms of Service, and copyright "
    "is a separate question. You are responsible for having the right to download "
    "and use every video. Fetching records where each file came from; it does not "
    "clear rights, record a reuse basis or tick any approval."
)


class FileProgress:
    """Each file's own progress in a fetch job (v0.4.27), saved on the job as
    `files`: {id: {save_as, status, done, total, speed, attempt, error, at}}.
    `at` changes only when something moves, so the page can say "stalled"."""

    def __init__(self, job_progress, items):
        self.job_progress = job_progress
        self.files = {i["id"]: {"save_as": i["save_as"], "status": "waiting", "at": time.time()} for i in items}
        self.lock = threading.Lock()
        self.last = 0.0
        self.message = "Starting"
        self.pct = 0

    def __call__(self, item_id, **state):
        with self.lock:
            f = self.files.get(item_id)
            if f is None:
                return
            before = (f.get("status"), f.get("done"), f.get("phase"), f.get("secs"))
            if state.get("status") != "downloading" or "attempt" in state:
                for k in ("done", "total", "speed", "phase", "part", "secs", "secs_total"):
                    f.pop(k, None)
            if (state.get("done") is not None or state.get("secs") is not None) and "phase" not in state and f.get("phase") == "starting":
                f.pop("phase", None)  # bytes are moving: "starting" is over
            f.update({k: v for k, v in state.items() if v is not None})
            if state.get("status") == "failed":
                f.pop("speed", None)
            if (f.get("status"), f.get("done"), f.get("phase"), f.get("secs")) != before:
                f["at"] = time.time()
            changed = f["status"] != before[0]
            now_ = time.time()
            if changed or now_ - self.last > 0.4:
                self.last = now_
                self.job_progress(self.pct, self.message, files=copy.deepcopy(self.files))

    def overall(self, pct, message):
        with self.lock:
            self.pct, self.message = pct, message
            self.job_progress(pct, message, files=copy.deepcopy(self.files))

    def finish(self):
        with self.lock:
            for f in self.files.values():
                if f["status"] in ("waiting", "downloading", "saving"):
                    f.update(status="stopped", at=time.time())
            return copy.deepcopy(self.files)


def fetch_downloaders(request, body=None):
    body = body or {}
    cfg = SESSIONS.setdefault(request.state.session, {})
    if str(body.get("apify_token") or "").strip():
        cfg["apify_token"] = str(body["apify_token"]).strip()[:200]
    if str(body.get("apify_actor") or "").strip():
        cfg["apify_actor"] = str(body["apify_actor"]).strip()[:120]
    try:
        height = min(2160, max(360, int(body.get("max_height") or fetcher.DEFAULT_HEIGHT)))
    except (TypeError, ValueError):
        height = fetcher.DEFAULT_HEIGHT
    return {
        "yt-dlp": fetcher.YtDlp(max_height=height),
        "apify": fetcher.Apify(cfg.get("apify_token"), cfg.get("apify_actor")),
    }


@app.get("/api/projects/{id}/fetch")
def fetch_plan(id: str, request: Request):
    p = project_or_404(id)
    plan = fetcher.plan(p, include_unused=request.query_params.get("include_unused") == "1")
    downloaders = fetch_downloaders(request)
    cfg = SESSIONS.get(request.state.session, {})
    return {
        **plan,
        "backends": {name: d.status() for name, d in downloaders.items()},
        "apify_actor": downloaders["apify"].actor,
        "apify_token_saved": bool(cfg.get("apify_token") or os.environ.get("APIFY_TOKEN")),
        "notice": FETCH_NOTICE,
        "acknowledged": bool((p.get("episode") or {}).get("fetch_ack")),
    }


def import_fetched(id, path, item, record):
    """Add one fetched file to the project exactly as an upload would."""
    folder = DATA / "media" / id
    folder.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    stored = folder / (uid() + suffix)
    shutil.move(str(path), stored)
    asset = {
        "id": uid(),
        "name": item["save_as"][:180],
        "path": asset_reference(stored),
        "url": f"/media/{id}/{stored.name}",
        "size": stored.stat().st_size,
        "generated": False,
        "license": "",
        "thumbnail": None,
        "fetched": record,
    }
    try:
        if suffix in (".png", ".jpg", ".jpeg", ".webp"):
            with Image.open(stored) as image:
                image = ImageOps.exif_transpose(image)
                image.load()
                asset.update(kind="image", width=image.width, height=image.height, duration=0, has_audio=False)
                thumb = folder / (stored.stem + "-thumb.jpg")
                ImageOps.fit(image.convert("RGB"), (480, 270)).save(thumb, quality=82)
            asset["thumbnail"] = f"/media/{id}/{thumb.name}"
        else:
            info = renderer.probe(stored)
            if not info["has_video"]:
                raise ValueError("The download has no picture.")
            asset.update(info, kind="video")
            thumb = folder / (stored.stem + "-thumb.jpg")
            renderer.thumbnail(stored, thumb)
            asset["thumbnail"] = f"/media/{id}/{thumb.name}"
            if info["has_audio"]:
                asset["waveform"] = renderer.waveform(stored)
    except Exception:
        stored.unlink(missing_ok=True)
        raise
    with LOCK:
        p = project_or_404(id)
        if any(a.get("name", "").lower() == asset["name"].lower() for a in p["assets"]):
            stored.unlink(missing_ok=True)
            raise ValueError(f"{asset['name']} is already in the project; kept the existing file.")
        p["assets"].append(asset)
        if not p.get("episode"):
            p["episode"] = copy.deepcopy(episode.state(p))
        save_project(p)
    return asset


# ---------------------------------------------------------------------------
# Case Desk (v0.4.20): the script workflow's gates, checked in code, plus free
# YouTube footage discovery. No AI model and no paid service is used here.
# ---------------------------------------------------------------------------

DESK_LOCK = threading.Lock()


def desk_view(id):
    project_or_404(id)
    view = casedesk.analyze(casedesk.load(DATA, id))
    setup = view["setup"]
    view["suggested_searches"] = discovery.suggest(view["case"]["name"], setup["victims"], setup["suspects"])
    view["search_ready"] = bool(discovery.binary())
    view["kinds"] = list(discovery.KINDS)
    return view


@app.get("/api/projects/{id}/casedesk")
def desk_get(id: str):
    return desk_view(id)


@app.patch("/api/projects/{id}/casedesk/case")
async def desk_case(id: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        for key in ("name", "channel"):
            if key in body:
                state["case"][key] = str(body[key])[:200]
        for key, low, high in (("target_words", 100, 20000), ("wpm", 90, 220), ("share", 0, 80)):
            if key in body:
                try:
                    state["case"][key] = min(high, max(low, int(body[key])))
                except (TypeError, ValueError):
                    raise HTTPException(422, f"{key} must be a number.")
        if "minutes" in body:  # v0.4.87: finished minutes; 0 = plan in target words
            try:
                m = float(body["minutes"] or 0)
            except (TypeError, ValueError):
                raise HTTPException(422, "minutes must be a number.")
            state["case"]["minutes"] = 0 if m <= 0 else round(min(180.0, max(1.0, m)), 1)
        casedesk.save(DATA, id, state)
    return desk_view(id)


@app.post("/api/projects/{id}/casedesk/gate/{gate}")
async def desk_submit(id: str, gate: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    try:
        with DESK_LOCK:
            state = casedesk.load(DATA, id)
            if "text" in body:
                state = casedesk.submit(state, gate, str(body.get("text") or ""), str(body.get("filename") or ""), body.get("chapter"))
            if "review" in body:
                state = casedesk.submit_review(state, gate, str(body.get("review") or ""), body.get("chapter"))
            if body.get("status"):
                state = casedesk.set_status(state, gate, str(body["status"]), body.get("chapter"), str(body.get("override") or ""))
            casedesk.save(DATA, id, state)
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e))
    return desk_view(id)


@app.post("/api/projects/{id}/casedesk/packet")
async def desk_packet(id: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    try:
        if body.get("kind") == "reviewer_prompt":
            return {"text": casedesk.prompt("gate_reviewer.md")}
        if body.get("kind") == "sources":
            return {"text": casedesk.sources_block(casedesk.load(DATA, id)) or "No approved uploads yet."}
        if body.get("kind") == "captions_prompt":
            return {"text": casedesk.prompt("srt_json_fix.md")}
        if body.get("kind") == "guide_prompt":
            return {"text": casedesk.prompt("guide_writer.md")}
        if body.get("kind") == "editor_script":
            state = casedesk.load(DATA, id)
            text = state["gates"]["G8"]["text"] or state["gates"]["G7"]["text"]
            if not text:
                raise ValueError("Paste the locked script at gate 8 first.")
            return {"text": casedesk.editor_script(text)}
        return {"text": casedesk.packet(casedesk.load(DATA, id), str(body.get("gate")), str(body.get("kind")), body.get("chapter"))}
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(422, str(e) or "Unknown packet.")


# ---------------------------------------------------------------------------
# After recording: captions (v0.4.87). "6 SRT/JSON" Prompt 1 done in code, or a
# chat's corrected copies checked. Only caption text changes; every timestamp,
# cue, timing value, ID and track stays as CapCut wrote it.
# ---------------------------------------------------------------------------


def caption_script(p, id):
    desk = casedesk.load(DATA, id)
    locked = desk["gates"]["G8"]["text"] or desk["gates"]["G7"]["text"]
    if locked:
        return casedesk.narration(casedesk.editor_script(locked))
    return casedesk.narration(((p.get("episode") or {}).get("script") or {}).get("text") or "")


def _caption_text(body, key, limit=40_000_000):
    value = body.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise HTTPException(422, f"{key} must be the text of the file (at most {limit // 1_000_000} MB).")
    return value


@app.post("/api/projects/{id}/casedesk/captions/correct")
async def desk_captions_correct(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    try:
        result = await asyncio.to_thread(captionfix.correct, caption_script(p, id), _caption_text(body, "srt"), _caption_text(body, "json"))
    except ValueError as e:
        raise HTTPException(422, str(e))
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["captions"] = {"at": now(), "route": "app", "fixes": len(result["fixes"]), "unresolved": len(result["unresolved"]),
                             "ok": result["check"]["ok"], "used": False}
        casedesk.save(DATA, id, state)
    return result


@app.post("/api/projects/{id}/casedesk/captions/check")
async def desk_captions_check(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    srt_old, srt_new = _caption_text(body, "srt_old"), _caption_text(body, "srt_new")
    json_old, json_new = _caption_text(body, "json_old"), _caption_text(body, "json_new")
    if not ((srt_old and srt_new) or (json_old and json_new)):
        raise HTTPException(422, "Load an original and its corrected copy: the SRT pair, the JSON pair, or both.")
    result = await asyncio.to_thread(captionfix.check, caption_script(p, id), srt_old, srt_new, json_old, json_new)
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["captions"] = {"at": now(), "route": "chat", "ok": result["ok"], "used": False}
        casedesk.save(DATA, id, state)
    return result


@app.post("/api/projects/{id}/casedesk/captions/use")
async def desk_captions_use(id: str, request: Request):
    """Load corrected captions into the project, the same way Episode setup's
    "Choose SRT / word-timing JSON" does."""
    body = await episode_json(request)
    srt, js = _caption_text(body, "srt"), _caption_text(body, "json")
    if not (srt or js):
        raise HTTPException(422, "There are no corrected files to load.")
    with LOCK:
        p = project_or_404(id)
        try:
            if js:
                episode.import_document(p, "timings", js, str(body.get("json_name") or "draft_info_corrected.json")[:200])
            if srt:
                episode.import_document(p, "timings", srt, str(body.get("srt_name") or "captions_corrected.srt")[:200])
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        save_project(p)
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["captions"] = {**(state.get("captions") or {}), "used": True, "used_at": now()}
        casedesk.save(DATA, id, state)
    return {"ok": True, "summary": "The corrected captions are loaded into the project (Episode setup → timings)."}


@app.post("/api/projects/{id}/casedesk/recut-list")
async def desk_recut_list(id: str, request: Request):
    """The editing guide's ## Soundbites section (or an old recut_list.md): compared with the locked plan (gate 8),
    then put on the Re-cut page (the same list its "Load list" keeps)."""
    body = await episode_json(request)
    project_or_404(id)
    text = str(body.get("text") or "")[:100000]
    try:
        inserts = recut.parse(text) if text.strip() else []
    except (ValueError, TypeError, KeyError) as e:
        raise HTTPException(422, str(e))
    if not inserts:
        raise HTTPException(422, "No inserts could be read. Paste the whole editing guide or its ## Soundbites section (an old recut_list.md also works).")
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        findings = casedesk.compare_recut_list(inserts, state["gates"]["G8"]["text"])
        state["recut_list"] = text
        casedesk.save(DATA, id, state)
    return {"inserts": len(inserts), "findings": findings,
            "summary": f"{len(inserts)} inserts are on the Re-cut page."}


@app.post("/api/projects/{id}/casedesk/search")
async def desk_search(id: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    queries = [re.sub(r"\s+", " ", str(q)).strip()[:120] for q in (body.get("queries") or []) if str(q).strip()][:24]
    if not queries:
        raise HTTPException(422, "Type at least one search phrase.")
    if not discovery.binary():
        raise HTTPException(422, "yt-dlp is not installed in this container. Rebuild the Docker image.")
    try:
        per = min(40, max(5, int(body.get("per_query") or 15)))
    except (TypeError, ValueError):
        per = 15

    def work(progress, cancelled):
        added, errors = 0, []
        for i, q in enumerate(queries):
            if cancelled():
                break
            progress(int(95 * i / len(queries)), f"Searching YouTube: {q}")
            try:
                found = discovery.search(q, per)
            except Exception as e:
                errors.append(f"{q}: {str(e)[:200]}")
                continue
            with DESK_LOCK:
                state = casedesk.load(DATA, id)
                setup = casedesk.context(state)["setup"]
                terms = [w for n in setup["victims"] + setup["suspects"] for w in n.split() if len(w) > 2]
                added += discovery.merge(state["candidates"], found, q, terms)
                state["searches"].append({"query": q, "found": len(found), "at": casedesk.now()})
                casedesk.save(DATA, id, state)
        return {"added": added, "errors": errors,
                "summary": f"{added} new videos from {len(queries)} searches" + (f"; {len(errors)} searches failed." if errors else ".")}

    return spawn(id, "discovery", work)


@app.patch("/api/projects/{id}/casedesk/candidate/{vid}")
async def desk_candidate(id: str, vid: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    try:
        with DESK_LOCK:
            state = casedesk.load(DATA, id)
            c = discovery.decide(state["candidates"], vid, body.get("status"), body.get("kind"), body.get("note"))
            if body.get("inspect") and not c.get("upload_date"):
                try:
                    c.update(discovery.details(vid))
                except Exception as e:
                    c["inspect_error"] = str(e)[:200]
            casedesk.save(DATA, id, state)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return desk_view(id)


# ---------------------------------------------------------------------------
# Voice and timing (v0.4.21). Two choices each, in every mode:
#   voice  = upload your own recording, OR generate it in your cloned voice
#            with a local speech server (VoiceStudio);
#   timing = upload CapCut's SRT/JSON, OR let local Whisper hear the audio and
#            take the spelling from the script.
# Everything generated can be downloaded. Nothing here uses a paid service.
# ---------------------------------------------------------------------------


def narration_sources(p, id):
    desk = casedesk.load(DATA, id)
    locked = desk["gates"]["G8"]["text"] or desk["gates"]["G7"]["text"]
    out = {}
    if locked:
        out["locked"] = voicegen.spoken_text(casedesk.editor_script(locked))
    script = ((p.get("episode") or {}).get("script") or {}).get("text") or ""
    if script.strip():
        out["script"] = voicegen.spoken_text(script)
    return {k: v for k, v in out.items() if v.strip()}


def voice_server(id):
    cfg = casedesk.load(DATA, id)["voice"]
    return voicegen.SpeechServer(cfg["base"] or None, cfg["key"] or None, cfg["model"] or None, cfg["voice"] or None), cfg


def voice_view(id):
    p = project_or_404(id)
    server, cfg = voice_server(id)
    status = server.status()
    sources = narration_sources(p, id)
    narration = next((a for a in p["assets"] if a["id"] == p.get("narration_id")), None)
    desk = casedesk.load(DATA, id)
    timing = (p.get("episode") or {}).get("timings")
    return {
        "server": status,
        "voices": server.voices() if status["ready"] else [],
        "settings": {"base": cfg["base"] or voicegen.DEFAULT_BASE, "model": cfg["model"], "voice": cfg["voice"], "key_saved": bool(cfg["key"] or os.environ.get("OMNIVOICE_API_KEY"))},
        "sources": {k: {"words": len(v.split()), "preview": v[:160]} for k, v in sources.items()},
        "narration": {"name": narration["name"], "url": f"/api/projects/{id}/voice/file/narration", "duration": narration.get("duration"), "generated": bool(narration.get("voiced"))} if narration else None,
        "whisper": {"ready": autotiming.available(), "models": list(autotiming.MODELS), "error": autotiming.unavailable_reason()},
        "has_timing": bool(timing),
        "made_timing": desk["timing"] or None,
        "colab": colab_view(id, desk),
    }


def colab_view(id, desk):
    c = desk["colab"]
    sample = DATA / "media" / id / "voice" / "sample.wav"
    pack = DATA / "media" / id / "voice" / "pack.zip"
    return {
        "settings": colabvoice.settings(c.get("emotion"), c.get("pace"), c.get("seed"), c.get("wpm")),
        "plan_wpm": desk["case"].get("wpm") or 145,  # v0.4.98 the Case desk's words a minute: the speed offered first
        "last_pace": c.get("last_pace"),
        "sample": {"name": c.get("sample") or "your clip", "seconds": c.get("sample_seconds") or 0,
                   "url": f"/api/projects/{id}/voice/colab/sample.wav"} if sample.is_file() else None,
        "pack": {"url": f"/api/projects/{id}/voice/colab/pack.zip", **(c.get("pack") or {})} if pack.is_file() else None,
        "notebook_url": "/api/voice/colab-notebook",
    }


@app.get("/api/projects/{id}/voice")
def voice_get(id: str):
    return voice_view(id)


@app.patch("/api/projects/{id}/voice")
async def voice_settings(id: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        if any(k in body for k in ("emotion", "pace", "seed", "wpm")):
            c = state["colab"]
            c.update(colabvoice.settings(body.get("emotion", c.get("emotion")), body.get("pace", c.get("pace")), body.get("seed", c.get("seed"))))
            if "wpm" in body:  # v0.4.98 a set speed in words a minute; null/0 turns it off
                c["wpm"] = voicepace.clean_wpm(body["wpm"])
        for key in ("base", "model", "voice", "key"):
            if key in body:
                value = str(body[key] or "").strip()[:300]
                if key == "base" and value and urlparse(value).scheme not in ("http", "https"):
                    raise HTTPException(422, "The voice server address must start with http:// or https://.")
                state["voice"][key] = value
        casedesk.save(DATA, id, state)
    return voice_view(id)


def import_audio(id, path, name, extra):
    folder = DATA / "media" / id
    folder.mkdir(parents=True, exist_ok=True)
    stored = folder / (uid() + path.suffix.lower())
    shutil.move(str(path), stored)
    info = renderer.probe(stored)
    if not info["has_audio"]:
        stored.unlink(missing_ok=True)
        raise ValueError("The generated file has no sound.")
    with LOCK:
        p = project_or_404(id)
        names = {a["name"] for a in p["assets"]}
        base, n, final = Path(name).stem, 1, name
        while final in names:
            n += 1
            final = f"{base}-{n}{Path(name).suffix}"
        asset = {"id": uid(), "name": final, "path": asset_reference(stored), "url": f"/media/{id}/{stored.name}",
                 "size": stored.stat().st_size, "generated": False, "license": "", "thumbnail": None,
                 "kind": "audio", **info, "waveform": renderer.waveform(stored), **extra, "audio_role": "narration"}
        p["assets"].append(asset)
        e = p.setdefault("episode", copy.deepcopy(episode.state(p)))
        if p.get("narration_id") != asset["id"]:
            e.pop("timing_reviewed_digest", None)
            for review in e.get("reviews", {}).values():
                review.pop("narration_start", None)
                if "narration_end" in review:
                    review.pop("narration_end", None)
                    review["reviewed"] = False
        p["narration_id"] = asset["id"]
        save_project(p)
    return asset


@app.get("/api/projects/{id}/voice/file/{name}")
def voice_file(id: str, name: str):
    """Download the narration audio or a timing file under a plain name."""
    p = project_or_404(id)
    if name == "narration":
        a = next((a for a in p["assets"] if a["id"] == p.get("narration_id")), None)
        if not a:
            raise HTTPException(404, "This project has no narration audio yet.")
        return FileResponse(renderer.asset_path(a), filename=a["name"])
    if name not in ("captions.srt", "word_timings.json", "differences.txt"):
        raise HTTPException(404, "Unknown file.")
    path = DATA / "media" / id / "timing" / name
    if not path.is_file():
        raise HTTPException(404, "Make the timing first.")
    return FileResponse(path, filename=name)


@app.post("/api/projects/{id}/voice/generate")
async def voice_generate(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    source = str(body.get("source") or "")
    if source == "text":
        text = voicegen.spoken_text(str(body.get("text") or "")[:200000])
    else:
        text = narration_sources(p, id).get(source, "")
    if not text.strip():
        raise HTTPException(422, "There is no narration text to read. Lock the script in the Case desk, add the script in Episode setup, or paste the narration.")
    server, cfg = voice_server(id)
    if not server.voice:
        raise HTTPException(422, "Choose which voice to use first.")
    ready = server.status()
    if not ready["ready"]:
        raise HTTPException(422, ready["detail"])

    def work(progress, cancelled):
        work_dir = DATA / "fetch-work" / f"voice-{id}"
        try:
            out = work_dir / "narration.mp3"
            made = voicegen.narrate(text, server, work_dir, out, progress, cancelled)
            progress(97, "Adding the narration to the project")
            asset = import_audio(id, out, "narration-cloned-voice.mp3",
                                 {"voiced": {"voice": server.voice, "model": server.model, "at": now(), "words": made["words"], "source": source}})
        except voicegen.VoiceError as e:
            raise RuntimeError(str(e))
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
        secs = round(made["seconds"])
        return {"asset_id": asset["id"], "name": asset["name"], "url": asset["url"], "seconds": made["seconds"],
                "summary": f"Narration made: {secs // 60}:{secs % 60:02d}, {made['words']} words. It is set as this project's narration."}

    return spawn(id, "voice", work)


@app.post("/api/projects/{id}/voice/timing")
async def voice_timing(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    narration = next((a for a in p["assets"] if a["id"] == p.get("narration_id")), None)
    if not narration:
        raise HTTPException(422, "Add the narration audio first: upload your recording or generate it.")
    sources = narration_sources(p, id)
    script = sources.get("script") or sources.get("locked") or ""
    if not script.strip():
        raise HTTPException(422, "Add the script first, so the timing can use its spelling.")
    if not autotiming.available():
        raise HTTPException(422, "Whisper cannot load in this container (" + (autotiming.unavailable_reason() or "not installed")
                            + "). Rebuild the Docker image, or upload the SRT and JSON from CapCut.")
    return start_timing(id, narration, script, str(body.get("model") or "base.en"), body.get("apply") is not False)


def start_timing(id, narration, script, model="base.en", apply=True):
    def work(progress, cancelled):
        heard = autotiming.transcribe(renderer.asset_path(narration), model, str(DATA / "models"), progress, cancelled)
        words, report = autotiming.align(script, heard)
        if report["match"] < 0.6:
            raise RuntimeError(f"Only {report['match'] * 100:.0f}% of the script was heard in this audio. Is it the right recording for this script?")
        folder = DATA / "media" / id / "timing"
        folder.mkdir(parents=True, exist_ok=True)
        srt, js = autotiming.to_srt(words), autotiming.to_json(words)
        (folder / "captions.srt").write_text(srt, encoding="utf-8")
        (folder / "word_timings.json").write_text(js, encoding="utf-8")
        (folder / "differences.txt").write_text(autotiming.differences_text(report), encoding="utf-8")
        applied = False
        if apply:
            progress(96, "Loading the timing into the project")
            with LOCK:
                latest = project_or_404(id)
                episode.import_document(latest, "timings", js, "whisper_word_timings.json")
                episode.import_document(latest, "timings", srt, "whisper_captions.srt")
                save_project(latest)
            applied = True
        made = {"at": now(), "model": model, "match": report["match"], "differences": report["difference_count"],
                "duration": report["duration"], "applied": applied, "narration": narration["name"],
                "files": {k: f"/api/projects/{id}/voice/file/{k}" for k in ("captions.srt", "word_timings.json", "differences.txt")},
                "examples": report["differences"][:8]}
        with DESK_LOCK:
            state = casedesk.load(DATA, id)
            state["timing"] = made
            casedesk.save(DATA, id, state)
        return {**made, "summary": f"Timing made: {report['match'] * 100:.0f}% of the script matched, {report['difference_count']} places to check."
                + (" Loaded into the project." if applied else "")}

    return spawn(id, "timing", work)


# ---------------------------------------------------------------------------
# Free Google Colab (v0.4.23): Casefile makes a voice pack, the Colab notebook
# makes the MP3 on Google's free GPU, and the MP3 comes back here. Casefile
# never connects to Colab itself (the free tier forbids that).
# ---------------------------------------------------------------------------


@app.get("/api/voice/colab-notebook")
def colab_notebook():
    return PlainTextResponse(json.dumps(colabvoice.notebook(), indent=1, ensure_ascii=False), media_type="application/x-ipynb+json",
                    headers={"Content-Disposition": f'attachment; filename="{colabvoice.NOTEBOOK_NAME}"'})


@app.post("/api/projects/{id}/voice/colab/sample")
async def colab_sample(id: str, files: list[UploadFile] = File(...)):
    project_or_404(id)
    file = files[0]
    folder = DATA / "media" / id / "voice"
    folder.mkdir(parents=True, exist_ok=True)
    raw = folder / ("upload" + (Path(file.filename or "").suffix.lower()[:6] or ".bin"))
    with raw.open("wb") as out:
        size = 0
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > 60 << 20:
                raw.unlink(missing_ok=True)
                raise HTTPException(422, "The voice clip is too big. 10 to 20 seconds of audio is all it needs.")
            out.write(chunk)
    try:
        seconds = colabvoice.prepare_sample(raw, folder / "sample.wav")
    except colabvoice.ColabError as e:
        raise HTTPException(422, str(e))
    finally:
        raw.unlink(missing_ok=True)
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["colab"].update(sample=Path(file.filename or "voice clip").name[:120], sample_seconds=round(seconds, 1))
        casedesk.save(DATA, id, state)
    return voice_view(id)


@app.post("/api/projects/{id}/voice/colab/pack")
async def colab_pack(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    source = body.get("source") or "script"
    if source == "text":
        text = str(body.get("text") or "")[:300000]
    else:
        text = narration_sources(p, id).get(source, "")
    desk = casedesk.load(DATA, id)
    folder = DATA / "media" / id / "voice"
    try:
        data, meta = colabvoice.make_pack(text, folder / "sample.wav", desk["colab"], p.get("title") or "")
    except colabvoice.ColabError as e:
        raise HTTPException(422, str(e))
    tmp = folder / "pack.zip.part"
    tmp.write_bytes(data)
    tmp.replace(folder / "pack.zip")
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["colab"]["pack"] = {"at": now(), "source": source, "words": meta["words"], "parts": meta["parts"], "minutes": meta["minutes"],
                                  **({"wpm": meta["wpm"]} if meta.get("wpm") else {})}
        casedesk.save(DATA, id, state)
    return voice_view(id)


@app.get("/api/projects/{id}/voice/colab/{name}")
def colab_file(id: str, name: str):
    p = project_or_404(id)
    if name not in ("sample.wav", "pack.zip"):
        raise HTTPException(404, "Unknown file.")
    path = DATA / "media" / id / "voice" / name
    if not path.is_file():
        raise HTTPException(404, "Not made yet.")
    stem = re.sub(r"[^A-Za-z0-9]+", "-", p.get("title") or "casefile").strip("-")[:60] or "casefile"
    return FileResponse(path, filename=f"{stem}-voice-pack.zip" if name == "pack.zip" else f"{stem}-voice-sample.wav")


def narration_words(p, id, asset):
    """How many words the narration says: the voice pack's count, else the spoken words of the script."""
    words = ((asset or {}).get("voiced") or {}).get("words")
    if words:
        return int(words)
    sources = narration_sources(p, id)
    return len((sources.get("locked") or sources.get("script") or "").split())


def pace_file(id, tmp, suffix, words, target):
    """v0.4.98 Bring an uploaded narration to `target` words a minute; pauses keep their length.

    A file already paced to this target (its casefile_wpm tag, from the notebook) is left exactly as it is.
    Returns (path, suffix, report)."""
    if not words:
        raise ValueError("Add the script first: the speed is counted from its words.")
    if voicepace.tag_of(tmp) == target:
        m = voicepace.measure(tmp, words)
        return tmp, suffix, {"target": target, "before": m["wpm"], "after": m["wpm"], "speaking_after": m["speaking_wpm"],
                             "changed": False, "by": "colab", "words": words, "seconds": m["seconds"], "at": now()}
    out_suffix = suffix if suffix in (".mp3", ".m4a") else ".mp3"
    out = tmp.with_name(tmp.stem + "-paced" + out_suffix)
    try:
        report = voicepace.retime(tmp, out, words, target)
    except (ValueError, subprocess.SubprocessError, OSError) as e:
        out.unlink(missing_ok=True)
        raise ValueError(f"The speed could not be set: {e}")
    tmp.unlink(missing_ok=True)
    return out, out_suffix, {**report, "by": "casefile", "at": now()}


def remember_pace(id, report):
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["colab"]["last_pace"] = report
        casedesk.save(DATA, id, state)


PACE_CACHE = {}  # (path, size, mtime, words) -> measure()


@app.get("/api/projects/{id}/voice/pace")
def voice_pace(id: str):
    """v0.4.98 How fast the narration in this project is: words a minute (whole file, and while speaking)."""
    p = project_or_404(id)
    a = next((a for a in p["assets"] if a["id"] == p.get("narration_id")), None)
    if not a:
        raise HTTPException(404, "This project has no narration audio yet.")
    path = renderer.asset_path(a)
    if not path.is_file():
        raise HTTPException(404, "The narration file is not on this computer.")
    words = narration_words(p, id, a)
    if not words:
        raise HTTPException(422, "Add the script first: the speed is counted from its words.")
    st = path.stat()
    key = (str(path), st.st_size, st.st_mtime, words)
    if key not in PACE_CACHE:
        PACE_CACHE.clear() if len(PACE_CACHE) > 50 else None
        PACE_CACHE[key] = voicepace.measure(path, words)
    return {**PACE_CACHE[key], "tag": voicepace.tag_of(path), "asset_id": a["id"]}


@app.post("/api/projects/{id}/voice/pace")
async def voice_pace_set(id: str, request: Request):
    """v0.4.98 Set the narration already in the project to the set speed: a new narration file, then the timing."""
    body = await episode_json(request)
    p = project_or_404(id)
    if p.get("is_demo"):
        raise HTTPException(422, "Start your own project rather than changing the fictional sample.")
    desk = casedesk.load(DATA, id)
    target = voicepace.clean_wpm(body.get("wpm") or desk["colab"].get("wpm"))
    if not target:
        raise HTTPException(422, f"Tick “Set the speed” and choose {voicepace.WPM_MIN} to {voicepace.WPM_MAX} words a minute.")
    a = next((a for a in p["assets"] if a["id"] == p.get("narration_id")), None)
    if not a or not renderer.asset_path(a).is_file():
        raise HTTPException(404, "This project has no narration audio yet.")
    words = narration_words(p, id, a)
    src = renderer.asset_path(a)
    suffix = src.suffix.lower() if src.suffix.lower() in (".mp3", ".m4a") else ".mp3"
    work_dir = DATA / "fetch-work" / f"voice-{id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp = work_dir / ("pace-src" + src.suffix.lower())
    shutil.copyfile(src, tmp)
    try:
        if not words:
            raise ValueError("Add the script first: the speed is counted from its words.")
        out = work_dir / ("pace-out" + suffix)
        report = voicepace.retime(tmp, out, words, target)
        report = {**report, "by": "casefile", "at": now()}
        stem = re.sub(r"-\d+wpm$", "", Path(a["name"]).stem)
        extra = {"voiced": {**(a.get("voiced") or {}), "wpm": report}} if a.get("voiced") else {"paced": report}
        asset = import_audio(id, out, f"{stem}-{target}wpm{suffix}", extra)
    except (ValueError, subprocess.SubprocessError, OSError) as e:
        raise HTTPException(422, f"The speed could not be set: {e}")
    finally:
        tmp.unlink(missing_ok=True)
    remember_pace(id, report)
    p = project_or_404(id)
    sources = narration_sources(p, id)
    script = sources.get("script") or sources.get("locked") or ""
    model = body.get("model") if body.get("model") in autotiming.MODELS else "base.en"
    if script.strip() and autotiming.available():
        started = start_timing(id, asset, script, model, True)
        return {**voice_view(id), "pace": report, "job_id": started["job_id"], "timing_started": True}
    return {**voice_view(id), "pace": report, "timing_started": False,
            "timing_note": "Add the script first, then use Make the timing." if not script.strip() else "Whisper is not installed in this container; upload the CapCut SRT/JSON instead."}


@app.post("/api/projects/{id}/voice/colab/result")
async def colab_result(id: str, files: list[UploadFile] = File(...), model: str = Form(default="base.en")):
    """The MP3 from Colab becomes the narration; then the timing is made."""
    project_or_404(id)
    file = files[0]
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in (".mp3", ".wav", ".m4a"):
        raise HTTPException(422, "Choose the MP3 that Colab downloaded.")
    work_dir = DATA / "fetch-work" / f"voice-{id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp = work_dir / ("colab" + suffix)
    with tmp.open("wb") as out:
        while chunk := await file.read(1 << 20):
            out.write(chunk)
    desk = casedesk.load(DATA, id)
    words = (desk["colab"].get("pack") or {}).get("words")
    target = voicepace.clean_wpm(desk["colab"].get("wpm"))
    paced = None
    try:
        if target:  # v0.4.98 the set speed, checked again here (Colab paces first; an older pack or notebook did not)
            tmp, suffix, paced = pace_file(id, tmp, suffix, words or narration_words(project_or_404(id), id, None), target)
        voiced = {"voice": "your clip on Colab (Chatterbox)", "model": "chatterbox", "at": now(), "words": words, "source": "colab"}
        if paced:
            voiced["wpm"] = paced
        asset = import_audio(id, tmp, "narration-cloned-voice" + suffix, {"voiced": voiced})
    except ValueError as e:
        tmp.unlink(missing_ok=True)
        raise HTTPException(422, str(e))
    if paced:
        remember_pace(id, paced)
    p = project_or_404(id)
    sources = narration_sources(p, id)
    script = sources.get("script") or sources.get("locked") or ""
    if script.strip() and autotiming.available():
        started = start_timing(id, asset, script, model if model in autotiming.MODELS else "base.en", True)
        return {**voice_view(id), "job_id": started["job_id"], "timing_started": True, **({"pace": paced} if paced else {})}
    return {**voice_view(id), "timing_started": False, **({"pace": paced} if paced else {}),
            "timing_note": "Add the script first, then use Make the timing." if not script.strip() else "Whisper is not installed in this container; upload the CapCut SRT/JSON instead."}


# ---------------------------------------------------------------------------
# Re-cut (v0.4.22): replace narrated quotes in a finished video with the
# original clips and their own sound. The narrated stretch is skipped.
# ---------------------------------------------------------------------------


def recut_sources(p):
    """Guide source IDs mapped to their linked video files."""
    e = p.get("episode") or {}
    assets = {a["id"]: a for a in p.get("assets", [])}
    out = {}
    for sid, b in (e.get("bindings") or {}).items():
        a = assets.get(b.get("asset_id"))
        if a and a.get("kind") == "video":
            out[sid] = a
    for a in p.get("assets", []):
        m = re.match(r"^([A-Z]{1,3}\d{1,3})(?![A-Za-z0-9])", a.get("name", ""))
        if m and a.get("kind") == "video" and m.group(1) not in out:
            out[m.group(1)] = a
    return out


def recut_view(id):
    p = project_or_404(id)
    desk = casedesk.load(DATA, id)
    sources = recut_sources(p)
    bound = {b.get("asset_id") for b in ((p.get("episode") or {}).get("bindings") or {}).values()}
    videos = [{"kind": "export", "id": x["id"], "label": f"Rendered {x['created_at'][:16].replace('T', ' ')}" + (" (draft)" if x.get("draft") else ""), "duration": x.get("duration")}
              for x in p.get("exports", []) if (DATA / "exports" / x["id"] / "documentary.mp4").exists()]
    videos += [{"kind": "recut", "id": r["id"], "label": f"Re-cut {r['at'][:16].replace('T', ' ')}", "duration": r.get("duration")} for r in desk["recuts"]
               if (DATA / "media" / id / "recut" / f"{r['id']}.mp4").exists()]
    videos += [{"kind": "asset", "id": a["id"], "label": ("Finished video: " if a.get("library") else "Uploaded: ") + a["name"], "duration": a.get("duration")}
               for a in p.get("assets", []) if a.get("kind") == "video" and a.get("has_audio") and a["id"] not in bound and not a["name"].upper().startswith("BASE-")
               and not re.match(r"^[A-Z]{1,3}\d{1,3}(?![A-Za-z0-9])", a["name"])]
    return {
        "videos": videos,
        "sources": [{"id": sid, "name": a["name"], "duration": a.get("duration"), "has_audio": bool(a.get("has_audio")), "url": a.get("url"),
                     "thumbnail": a.get("thumbnail")} for sid, a in sorted(sources.items())],
        "list": desk["recut_list"],
        "inserts": recut_inserts(desk["recut_list"], sources),
        "fetch": recut_fetch_items(p, desk["recut_list"], sources),
        "fetch_notice": FETCH_NOTICE,
        "fetch_acknowledged": bool((p.get("episode") or {}).get("fetch_ack") or desk.get("fetch_ack")),
        "recuts": [{**r, "url": f"/api/projects/{id}/recut/file/{r['id']}"} for r in desk["recuts"]],
        "edit_soundbites": recut_overlap(p),  # v0.4.91 soundbites the Edit page already plays
    }


def recut_inserts(text, sources):
    out = []
    for ins in recut.parse(text) if text.strip() else []:
        a = sources.get(ins["source_id"])
        out.append({**ins, "file": a["name"] if a else None, "file_has_audio": bool(a and a.get("has_audio")),
                    "file_duration": a.get("duration") if a else None})
    return out


def recut_cutaways(p, raw_inserts, auto=True):
    """v0.4.38 The picture cutaways each insert will get: planned rows from the
    re-cut list first, else automatic ones on clips of 12 s or more. Pictures
    rotate across the whole re-cut. raw_inserts: dicts with start, end, who,
    words, cutaways (planned), card (bool), off (indexes), pick {index: asset id}."""
    setup = ((p.get("episode") or {}).get("guide") or {}).get("setup") or {}
    avoid = set(setup.get("avoid_tags") or [])
    pool = [i for i in basefill.pool(p) if not avoid.intersection(i["tags"])]
    sources = recut_sources(p)
    assets = {x["id"]: x for x in p.get("assets", [])}
    victim, suspect = " ".join(setup.get("victims") or []), " ".join(setup.get("suspects") or [])
    used, out = {}, []
    for raw in raw_inserts:
        try:
            length = float(raw["end"]) - float(raw["start"])
        except (KeyError, TypeError, ValueError):
            out.append({"cutaways": [], "warnings": [], "auto": False})
            continue
        planned = [c for c in raw.get("cutaways") or [] if isinstance(c, dict) and isinstance(c.get("show"), dict)]
        is_auto = not planned and bool(auto)
        plan = planned if planned else cutaways.auto_plan(length, raw.get("who", ""), raw.get("words", ""), victim, suspect, bool(raw.get("card"))) if auto else []
        plan, warnings = cutaways.clean([{"from": float(c["from"]), "to": float(c["to"]), "show": c["show"], "label": c.get("label") or cutaways.show_label(c["show"]),
                                          **({k: c[k] for k in ("auto", "alts", "why") if c.get(k)})} for c in plan], length, raw.get("who", ""))
        picks = raw.get("pick") or {}
        off = {int(x) for x in raw.get("off") or [] if str(x).lstrip("-").isdigit()}
        for n, c in enumerate(plan):
            c["n"] = n
            chosen = picks.get(str(n)) or picks.get(n)
            if chosen and chosen in assets:
                c["show"] = {"kind": "asset", "asset_id": chosen, "name": assets[chosen]["name"]}
        plan = [c for c in plan if c["n"] not in off]
        done, more = cutaways.resolve(plan, pool, sources, used, lambda a: renderer.asset_path(assets[a["id"]]))
        out.append({"cutaways": done, "warnings": warnings + more, "auto": is_auto, "speaker": cutaways.speaker(raw.get("who", ""), suspect),
                    "why": next((c["why"] for c in plan if c.get("why")), ""),
                    "off": sorted(off), "length": round(length, 3)})
    return out


@app.post("/api/projects/{id}/recut/cutaways")
async def recut_cutaways_preview(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    plans = recut_cutaways(p, body.get("inserts") or [], body.get("auto", True) is not False)
    pool = [{"id": i["id"], "name": i["name"], "bucket": i["bucket"], "kind": i["kind"]} for i in basefill.pool(p)]
    for i in pool:
        x = next((x for x in p.get("assets", []) if x["id"] == i["id"]), {})
        i["thumb"] = x.get("thumbnail") or (x.get("url") if x.get("kind") == "image" else None)
    for plan in plans:
        for c in plan["cutaways"]:
            c.pop("path", None)
            x = next((x for x in p.get("assets", []) if x["id"] == c.get("asset_id")), None) or {}
            c["thumb"] = x.get("thumbnail") or (x.get("url") if x.get("kind") == "image" else None)
    return {"plans": plans, "pictures": pool}


@app.get("/api/projects/{id}/recut")
def recut_get(id: str):
    return recut_view(id)


def recut_fetch_items(p, text, sources):
    guide = (p.get("episode") or {}).get("guide") or {}
    links = {s["id"]: fetcher.youtube_id(s.get("url")) for s in guide.get("sources", []) if fetcher.youtube_id(s.get("url"))}
    return recut.fetch_items(recut.parse(text) if text.strip() else [], set(sources), links)


@app.get("/api/projects/{id}/name-cards")
def name_card_suggestions(id: str):
    """People for automatic name cards (v0.4.30): the re-cut list's Who column,
    one per clip ID, and which clips the edit uses. Nothing is applied here."""
    p = project_or_404(id)
    desk = casedesk.load(DATA, id)
    found = {}
    for ins in recut.parse(desk["recut_list"]) if desk["recut_list"].strip() else []:
        if ins.get("source_id") and ins.get("who") and ins["source_id"] not in found:
            found[ins["source_id"]] = {**effects.split_who(ins["who"]), "from": "re-cut list"}
    used = sorted({effects.scene_source(s) for s in p.get("scenes", []) if effects.scene_source(s)})
    guide = {s["id"]: s.get("title", "") for s in ((p.get("episode") or {}).get("guide") or {}).get("sources", [])}
    return {
        "suggested": found,
        "used": [{"id": sid, "title": guide.get(sid, "")} for sid in used],
        "current": effects.normalise_name_cards(p.get("name_cards")),
    }


@app.post("/api/projects/{id}/recut/fetch")
async def recut_fetch(id: str, request: Request):
    """Download the clips the re-cut list needs, named S01.mp4 and so on."""
    body = await episode_json(request)
    p = project_or_404(id)
    downloaders = fetch_downloaders(request, body)
    desk = casedesk.load(DATA, id)
    if not body.get("confirm_responsibility") and not ((p.get("episode") or {}).get("fetch_ack") or desk.get("fetch_ack")):
        raise HTTPException(422, "Read and accept the download notice first. " + FETCH_NOTICE)
    name = body.get("backend") or "yt-dlp"
    if name not in ("yt-dlp", "apify"):
        raise HTTPException(422, "Choose yt-dlp or apify.")
    downloader = downloaders[name]
    ready = downloader.status()
    if not ready["ready"]:
        raise HTTPException(422, ready["detail"])
    plan = recut_fetch_items(p, desk["recut_list"], recut_sources(p))
    only = {str(x) for x in (body.get("only") or [])}
    items = [i for i in plan if i["status"] == "todo" and (not only or i["id"] in only)]
    if not items:
        manual = [i["id"] for i in plan if i["status"] == "manual"]
        raise HTTPException(422, "Nothing to fetch: " + (
            f"{', '.join(manual)} {'has' if len(manual) == 1 else 'have'} no YouTube link; upload {'it' if len(manual) == 1 else 'them'} by hand." if manual
            else "every clip in the list is already in the project." if plan else "load the re-cut list first."))
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["fetch_ack"] = state.get("fetch_ack") or {"at": now(), "notice": FETCH_NOTICE}
        casedesk.save(DATA, id, state)

    def work(progress, cancelled):
        work_dir = DATA / "fetch-work" / f"recut-{id}"
        files = FileProgress(progress, items)
        try:
            results = fetcher.run(
                items, downloader, work_dir,
                lambda path, item, record: import_fetched(id, path, item, record),
                lambda pct, msg: files.overall(min(95, pct), msg), cancelled,
                on_status=files,
            )
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
            progress(96, "Finishing", files=files.finish())
        ok = [r for r in results if r["ok"]]
        if ok and (project_or_404(id).get("episode") or {}).get("guide"):
            with LOCK:
                latest = project_or_404(id)
                try:
                    link_filenames(latest)
                    save_project(latest)
                except (ValueError, TypeError, KeyError):
                    pass
        failed = [r for r in results if not r["ok"]]
        return {"results": results, "fetched": len(ok), "failed": len(failed),
                "summary": f"Fetched {len(ok)} of {len(results)} clips" + (f"; {len(failed)} failed (see the list)." if failed else ".")}

    return spawn(id, "clip-fetch", work)


@app.post("/api/projects/{id}/recut/list")
async def recut_list(id: str, request: Request):
    body = await episode_json(request)
    project_or_404(id)
    with DESK_LOCK:
        state = casedesk.load(DATA, id)
        state["recut_list"] = str(body.get("text") or "")[:100000]
        casedesk.save(DATA, id, state)
    view = recut_view(id)
    if state["recut_list"].strip() and not view["inserts"]:
        raise HTTPException(422, "No inserts could be read from that list. It needs a table of cut points and a table of clips with their windows, or add the inserts by hand.")
    return view


def recut_base(p, id, video):
    kind, vid = str((video or {}).get("kind")), str((video or {}).get("id"))
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", vid):
        raise HTTPException(422, "Choose the video to re-cut.")
    if kind == "export" and any(x["id"] == vid for x in p.get("exports", [])):
        path = DATA / "exports" / vid / "documentary.mp4"
    elif kind == "recut":
        path = DATA / "media" / id / "recut" / f"{vid}.mp4"
    elif kind == "asset" and any(a["id"] == vid for a in p["assets"]):
        path = renderer.asset_path(next(a for a in p["assets"] if a["id"] == vid))
    else:
        raise HTTPException(422, "Choose the video to re-cut.")
    if not Path(path).is_file():
        raise HTTPException(422, "That video file is no longer on disk. Render it again or upload it.")
    return Path(path)


@app.post("/api/projects/{id}/recut/render")
async def recut_render(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    base = recut_base(p, id, body.get("video"))
    sources = recut_sources(p)
    inserts, raws = [], []
    for n, raw in enumerate(body.get("inserts") or [], 1):
        try:
            at, start, end = float(raw["at"]), float(raw["start"]), float(raw["end"])
            until = float(raw["until"]) if raw.get("until") is not None else at
        except (KeyError, TypeError, ValueError):
            raise HTTPException(422, f"Insert {n}: the times are not numbers.")
        a = sources.get(str(raw.get("source_id") or ""))
        if not a:
            raise HTTPException(422, f"Insert {n}: there is no file for {raw.get('source_id') or 'this clip'} in the project. Fetch or upload it first.")
        if raw.get("audio_ok") is not True:
            raise HTTPException(422, f"Insert {n}: tick that you may play this clip's original audio, or leave the insert out.")
        card = effects.normalise_lower_third(raw.get("lower_third"))
        inserts.append({"at": at, "until": until, "start": start, "end": end, "path": renderer.asset_path(a), "source_id": raw["source_id"], "file": a["name"],
                        **({"lower_third": card} if card else {})})
        raws.append({**raw, "card": bool(card)})
    if not inserts:
        raise HTTPException(422, "Tick at least one insert to include.")
    for ins, plan in zip(inserts, recut_cutaways(p, raws, body.get("auto_cutaways", True) is not False)):
        ins["cutaways"] = plan["cutaways"]
    problems, base_info = recut.check(base, inserts)
    if problems:
        raise HTTPException(422, " ".join(problems[:3]))
    length_note = recut.mismatch_note(base_info)

    def work(progress, cancelled):
        progress = with_machine_note(progress)
        folder = DATA / "media" / id / "recut"
        folder.mkdir(parents=True, exist_ok=True)
        rid = uid()
        out = folder / f"{rid}.mp4"
        try:
            with RENDER_LOCK:
                wm = watermark.active(p)
                logo = None
                if wm:
                    logo_asset = next(x for x in p["assets"] if x["id"] == wm["asset_id"])
                    logo = lambda w, h, path: watermark.layer(p, renderer.asset_path(logo_asset), w, h, path)
                proofs = folder / f"{rid}-check"
                proofs.mkdir(exist_ok=True)
                checks = []
                duration = recut.render(base, inserts, out, progress, cancelled, logo=logo, proof_dir=proofs, checks=checks)
        except recut.RecutError as e:
            out.unlink(missing_ok=True)
            shutil.rmtree(folder / f"{rid}-check", ignore_errors=True)
            raise RuntimeError(str(e))
        record = {"id": rid, "at": now(), "duration": duration, "size": out.stat().st_size,
                  "inserts": [{**{k: i[k] for k in ("at", "until", "start", "end", "source_id", "file")}, "cutaways": len(i.get("cutaways") or [])} for i in inserts],
                  # v0.4.39 picture check: where each clip sits in the finished video, and a frame from it
                  "checks": [{"n": c["n"], "ok": c["ok"], "at": c["at"], "proof": c.get("proof")} for c in checks],
                  "audio_confirmed": now()}
        with DESK_LOCK:
            state = casedesk.load(DATA, id)
            state["recuts"].insert(0, record)
            casedesk.save(DATA, id, state)
        secs = round(duration)
        summary = f"Re-cut ready: {secs // 60}:{secs % 60:02d} with {len(inserts)} original clip{'s' if len(inserts) != 1 else ''} in place of the narrated lines."
        return {**record, "summary": summary + (" " + length_note if length_note else "")}

    return spawn(id, "recut", work)


@app.get("/api/projects/{id}/recut/check/{rid}/{name}")
def recut_check_image(id: str, rid: str, name: str):
    project_or_404(id)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", rid) or not re.fullmatch(r"insert\d{2}\.jpg", name):
        raise HTTPException(404, "Not found.")
    path = DATA / "media" / id / "recut" / f"{rid}-check" / name
    if not path.is_file():
        raise HTTPException(404, "Not found.")
    return FileResponse(path, media_type="image/jpeg")


@app.get("/api/projects/{id}/recut/file/{rid}")
def recut_file(id: str, rid: str):
    p = project_or_404(id)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", rid):
        raise HTTPException(404, "Unknown re-cut.")
    path = DATA / "media" / id / "recut" / f"{rid}.mp4"
    if not path.is_file():
        raise HTTPException(404, "That re-cut is no longer on disk.")
    name = re.sub(r"[^A-Za-z0-9 _-]+", "", p.get("title") or "video").strip() or "video"
    return FileResponse(path, filename=f"{name} - recut.mp4", media_type="video/mp4")


# ---------------------------------------------------------------------------
# Sports on the Edit page (v0.4.79; sportsedit.py, sportsgfx.py, cinegfx/sports). Football, boxing & MMA and
# wrestling projects only. The guide, the fetched clips, the crops and the auto-fit build the video; the sports
# engine adds graphics (motion graphics), fills only scenes without a clip, and proposes the style.
# ---------------------------------------------------------------------------


def sportsedit_project(id):
    p = project_or_404(id)
    if not sportsedit.eligible(p):
        raise HTTPException(422, "Sports tools are for football, boxing & MMA and wrestling projects. Choose the niche in Setup.")
    return p


def rebuild_guide(p):
    """A guide project's timeline is rebuilt from the guide after a scene change (the producer's choices are kept
    as overrides), in the mode it was built in."""
    if (p.get("episode") or {}).get("guide") and p.get("scenes"):
        mode = ((p["episode"].get("plan") or {}).get("mode")) or "inspection"
        try:
            episode.build(p, allow_placeholders=True, inspection=mode == "inspection")
        except (ValueError, TypeError, KeyError):
            pass


# v0.4.91 Soundbites on the Edit page (soundbites.py): clips that play with their own sound inside
# the edit, built into the guide timeline like audio breaks, with the narrator's version skipped.
def soundbite_cutaways(p):
    try:
        plan = soundbites.cutaway_plan(p, renderer.asset_path)
    except (ValueError, OSError, KeyError, TypeError):
        return {}
    return {k: {**v, "cutaways": [{x: c[x] for x in ("n", "from", "to", "label", "name", "kind", "asset_id") if x in c} for c in v["cutaways"]]}
            for k, v in plan.items()}


def soundbite_result(p):
    out = episode_result(p)
    out["cutaways"] = soundbite_cutaways(p)
    return out


def soundbites_rebuild(p):
    """Rebuild the guide timeline in the mode it was built in, so the change plays straight away."""
    e = p.get("episode") or {}
    if not (e.get("guide") and e.get("script")):
        raise HTTPException(422, "Soundbites on the Edit page need the narration script and editing guide imported first (Episode setup).")
    if not p.get("scenes"):
        return
    mode = (e.get("plan") or {}).get("mode") or "inspection"
    try:
        episode.build(p, allow_placeholders=True, inspection=mode == "inspection")
    except (ValueError, TypeError, KeyError) as err:
        raise HTTPException(422, str(err))


@app.get("/api/projects/{id}/soundbites")
def soundbites_view(id: str):
    p = project_or_404(id)
    plan = (p.get("episode") or {}).get("plan") or {}
    return {"soundbites": soundbites.stored(p), "planned": plan.get("soundbites") or [],
            "skipped": plan.get("soundbites_skipped") or [], "cutaways": soundbite_cutaways(p),
            "sources": [{"id": sid, "asset_id": a["id"], "name": a["name"]} for sid, a in sorted(soundbites.sources_map(p).items())],
            "recut_soundbites": recut_overlap(p)}


@app.put("/api/projects/{id}/soundbites")
async def soundbites_save(id: str, request: Request):
    body = await episode_json(request)
    items = body.get("soundbites") if isinstance(body, dict) else None
    if not isinstance(items, list):
        raise HTTPException(422, "Send the list of soundbites.")
    with LOCK:
        p = project_or_404(id)
        if not (p.get("episode") or {}).get("guide"):
            raise HTTPException(422, "Soundbites on the Edit page need the narration script and editing guide imported first (Episode setup).")
        checkpoint(p, "Soundbites")
        p["episode"]["soundbites"] = soundbites.normalise_all(items, {a["id"] for a in p.get("assets", [])})
        soundbites_rebuild(p)
        return soundbite_result(p)


@app.post("/api/projects/{id}/soundbites/list")
async def soundbites_list(id: str, request: Request):
    """Read a re-cut list (the same Markdown the Re-cut page reads) into Edit soundbites. Only the
    clips the list marks as required come in switched on; optional ones come in switched off. The
    original-audio tick is never set here. Reloading keeps your ticks and times on clips already in."""
    body = await episode_json(request)
    text = str((body or {}).get("text") or "")[:500000]  # a whole editing guide may be loaded too
    try:
        inserts = recut.parse(text) if text.strip() else []
    except (ValueError, TypeError, KeyError):
        inserts = []
    if not inserts:
        raise HTTPException(422, "No soundbites could be read from that list. It needs a table of cut points and a table of clips with their windows.")
    with LOCK:
        p = project_or_404(id)
        if not (p.get("episode") or {}).get("guide"):
            raise HTTPException(422, "Soundbites on the Edit page need the narration script and editing guide imported first (Episode setup).")
        checkpoint(p, "Load soundbites")
        sources = soundbites.sources_map(p)
        p["episode"]["soundbites"] = soundbites.merge(soundbites.stored(p), inserts, "list", sources, {a["id"] for a in p.get("assets", [])})
        soundbites_rebuild(p)
        result = soundbite_result(p)
        result["read"] = len(inserts)
        result["missing"] = sorted({i["source_id"] for i in inserts if i["source_id"] not in sources})
        return result


def recut_overlap(p):
    """How many soundbites the Edit page already plays (the Re-cut page warns before adding them twice)."""
    plan = (p.get("episode") or {}).get("plan") or {}
    return len(plan.get("soundbites") or [])


@app.get("/api/projects/{id}/sportsedit")
def sportsedit_view(id: str):
    import sportsgfx
    p = project_or_404(id)
    ok = sportsedit.eligible(p)
    out = {"eligible": ok, "settings": sportsedit.settings(p),
           "styles": [{"key": k, "label": v["label"], "about": v["about"]} for k, v in sportsedit.P.STYLES.items()],
           "segmentation": sportsedit.segmentation()}
    if not ok:
        return out
    lib = sportsedit.library(p, DATA, renderer.asset_path)
    ws, els = sportsgfx.elements(p)
    items = [x for x in motiongfx.normalise(p.get("motion"))["items"] if x["template"] == "sports"]
    key, label = sportsedit.resolved_style(p)
    out |= {
        "resolved": {"key": key, "label": label},
        "narration": {"words": len(ws), "exact": bool(((p.get("episode") or {}).get("timings") or {}).get("words")),
                      "found": len(els), "scenes": len(p.get("scenes") or [])},
        "library": [{"id": x["id"], "name": x["name"], "kind": x["kind"], "analysed": x["analysed"],
                     "shots": len(x["shots"]), "missing": bool(x.get("missing"))} for x in lib],
        "graphics": {"total": len(items), **{st: sum(x["status"] == st for x in items) for st in ("suggested", "draft", "approved")},
                     "export": motiongfx.normalise(p.get("motion"))["enabled"]},
        "fill": sportsedit.fill_proposals(p, DATA, renderer.asset_path, lib),
        "filled": sum(1 for s in p.get("scenes") or [] if sportsedit.is_fill(s)),
        "style": sportsedit.style_changes(p),
    }
    return out


@app.patch("/api/projects/{id}/sportsedit")
async def sportsedit_settings(id: str, request: Request):
    body = await episode_json(request)
    if set(body) - {"style"}:
        raise HTTPException(422, "Unsupported sports setting.")
    with LOCK:
        p = sportsedit_project(id)
        try:
            new = sportsedit.normalise({**sportsedit.settings(p), **body})
        except ValueError as e:
            raise HTTPException(422, str(e))
        if new != sportsedit.settings(p):
            checkpoint(p, "Storytelling style")
            p["sports_edit"] = new
            save_project(p)
    return sportsedit_view(id)


@app.post("/api/projects/{id}/sportsedit/analyse")
def sportsedit_analyse(id: str):
    p = sportsedit_project(id)
    if not sportsedit.media_assets(p):
        raise HTTPException(422, "Add your own clips or photos to the project first (or let the guide fetch them).")

    def work(progress, cancelled):
        def step(n, total, pct, name):
            progress(min(99, int(100 * (n + pct / 100) / max(1, total))), f"Finding the shots in {name} ({n + 1}/{total})")
        lib = sportsedit.library(p, DATA, renderer.asset_path, analyse_missing=True, progress=step, cancelled=cancelled)
        if cancelled():
            return {"summary": "Stopped. The files analysed so far are kept."}
        shots = sum(len(x["shots"]) for x in lib if x["kind"] == "video")
        return {"summary": f"Footage analysed: {shots} shots in {sum(x['kind'] == 'video' for x in lib)} clips, "
                           f"{sum(x['kind'] == 'image' for x in lib)} photos."}

    return spawn(id, "sportsedit", work)


@app.post("/api/projects/{id}/sportsedit/fill")
async def sportsedit_fill(id: str, request: Request):
    """Put the proposed shots in the scenes the guide left without a clip ({"scene_ids": [...]} or all).
    Can be undone; afterwards each is an ordinary scene you can change."""
    body = await episode_json(request)
    ids = body.get("scene_ids")
    if ids is not None and (not isinstance(ids, list) or not all(isinstance(x, str) for x in ids)):
        raise HTTPException(422, "scene_ids must be a list of scene ids.")
    with LOCK:
        p = sportsedit_project(id)
        props = sportsedit.fill_proposals(p, DATA, renderer.asset_path)
        if not props["proposals"]:
            raise HTTPException(422, " ".join(props["problems"]) or "No scene is waiting for a clip.")
        checkpoint(p, "Fill empty scenes")
        n = sportsedit.apply_fill(p, props["proposals"], set(ids) if ids is not None else None)
        if not n:
            raise HTTPException(422, "Those scenes have a clip already.")
        rebuild_guide(p)
        p["review"]["picture"] = False
        p = save_project(p)
    return {"project": p, "filled": n}


@app.post("/api/projects/{id}/sportsedit/style")
async def sportsedit_style(id: str, request: Request):
    """Apply the storytelling style's look and/or chapter transitions ({"parts": ["look", "transitions"]})."""
    body = await episode_json(request)
    parts = body.get("parts")
    if not isinstance(parts, list) or not parts or set(parts) - {"look", "transitions"}:
        raise HTTPException(422, "Choose the look, the transitions or both.")
    with LOCK:
        p = sportsedit_project(id)
        checkpoint(p, "Storytelling style")
        done = sportsedit.apply_style(p, set(parts))
        if done["transitions"]:
            rebuild_guide(p)
            p["review"]["picture"] = False
        p = save_project(p)
    return {"project": p, **done}


# ====================================================================== v0.4.80 music library
class MusicLibBody(BaseModel):
    source: str | None = None
    ids: list[str] | None = None
    niche: str | None = None
    mood: str | None = None
    track_id: str | None = None


def _musiclib_sources(tracks):
    out = []
    for k, s in musicbank.SOURCES.items():
        c = musicbank.cached_catalog(DATA, k)
        out.append({"key": k, "label": s["label"], "about": s["about"], "home": s["home"], "license": "CC0 1.0",
                    "loaded": bool(c), "count": len(c["tracks"]) if c else 0, "fetched_at": (c or {}).get("fetched_at"),
                    "downloaded": sum(1 for t in tracks if t.get("source") == k and t.get("downloaded"))})
    return out


@app.get("/api/musiclib")
def musiclib_list(niche: str = Query("general", max_length=40)):
    """Every track of the library: the studio scores and the CC0 tracks of the loaded catalogues."""
    tracks = musicbank.all_tracks(DATA)
    return {"moods": musicbank.MOODS, "sources": _musiclib_sources(tracks), "tracks": tracks,
            "picks": musicbank.picks(tracks, niche, 16)}


@app.get("/api/musiclib/audio/{track_id:path}")
def musiclib_audio(track_id: str):
    """A track's audio for listening: a downloaded CC0 file, or a studio score's 45-second preview."""
    try:
        path = musicbank.file_for(DATA, track_id)
    except KeyError:
        raise HTTPException(404, "That track is not in the library (download it first).")
    kind = {"wav": "audio/wav", "mp3": "audio/mpeg", "ogg": "audio/ogg", "m4a": "audio/mp4"}.get(path.suffix[1:], "audio/*")
    return FileResponse(path, media_type=kind, headers={"Cache-Control": "public, max-age=3600"})


@app.delete("/api/musiclib/track/{track_id:path}")
def musiclib_remove(track_id: str):
    if not musicbank.remove(DATA, track_id):
        raise HTTPException(404, "That track is not downloaded.")
    return {"ok": True}


@app.post("/api/projects/{id}/musiclib/refresh")
def musiclib_refresh(id: str, body: MusicLibBody):
    """Load (or reload) the catalogues of the CC0 sources: titles, licences and checksums, no audio yet."""
    project_or_404(id)
    keys = list(musicbank.SOURCES) if body.source in (None, "", "all") else [body.source]
    if any(k not in musicbank.SOURCES for k in keys):
        raise HTTPException(422, "Unknown music source.")

    def work(progress, cancelled):
        got, bad = [], []
        for i, k in enumerate(keys):
            if cancelled():
                break
            progress(5 + int(90 * i / len(keys)), f"Loading {musicbank.SOURCES[k]['label']}")
            try:
                got.append((k, len(musicbank.refresh(DATA, k, cancelled)["tracks"])))
            except musicbank.FetchError as e:
                bad.append(f"{musicbank.SOURCES[k]['label']}: {e}")
        n = sum(c for _, c in got)
        summary = f"Catalogue loaded: {n} free (CC0) tracks from {len(got)} source{'s' if len(got) != 1 else ''}."
        if bad:
            if not got:
                raise RuntimeError(" ".join(bad))
            summary += " Not reached: " + " ".join(bad)
        return {"summary": summary}

    return spawn(id, "musiclib", work)


@app.post("/api/projects/{id}/musiclib/download")
def musiclib_download(id: str, body: MusicLibBody):
    """Download CC0 tracks into the library (checked against each library's checksum): chosen ids, or every
    track of a source / for a niche / with a mood."""
    project_or_404(id)
    tracks = musicbank.all_tracks(DATA)
    if body.ids:
        known = {t["id"] for t in tracks if t.get("kind") == "cc0"}
        ids = [i for i in body.ids[:2000] if i in known]
    else:
        ids = musicbank.select(tracks, body.source, body.niche, body.mood)
    if not ids:
        raise HTTPException(422, "Nothing to download: load a catalogue first, or everything chosen is already here.")

    def work(progress, cancelled):
        r = musicbank.download(DATA, ids, progress=lambda f, m: progress(2 + int(95 * f), f"Downloading {m}"),
                               cancelled=cancelled)
        summary = f"Downloaded {len(r['added'])} free track{'s' if len(r['added']) != 1 else ''} (CC0, checksums verified)."
        if r["failed"]:
            summary += f" {len(r['failed'])} not kept: " + "; ".join(f"{w}" for _, w in r["failed"][:3])
        if r["failed"] and not r["added"] and not r["skipped"]:
            raise RuntimeError(summary)
        return {"summary": summary, "added": r["added"], "failed": [list(f) for f in r["failed"]]}

    return spawn(id, "musiclib", work)


@app.post("/api/projects/{id}/musiclib/use")
def musiclib_use(id: str, body: MusicLibBody):
    """Make a library track the project's music: a studio score is written to the timeline's length; a CC0 track
    is copied into the project's media (downloaded first if needed). The file a role uses is never replaced."""
    p = project_or_404(id)
    tid = (body.track_id or "").strip()
    if not tid:
        raise HTTPException(422, "Choose a track.")

    def attach(asset, label):
        try:
            asset["waveform"] = renderer.waveform(renderer.asset_path(asset))
        except (OSError, ValueError, subprocess.CalledProcessError):
            pass
        with LOCK:
            q = project_or_404(id)
            checkpoint(q, label)
            q["assets"].append(asset)
            q["music_id"] = asset["id"]
            return save_project(q)

    def reuse(match):
        """The project already has this track (same file, or the score at this length): just make it the music."""
        for a in p.get("assets") or []:
            lt = a.get("library_track") or {}
            if lt.get("id") == tid and match(a) and a["id"] != p.get("narration_id"):
                with LOCK:
                    q = project_or_404(id)
                    if not any(x["id"] == a["id"] for x in q["assets"]):
                        return None
                    checkpoint(q, "Music from the library")
                    q["music_id"] = a["id"]
                    return {"project": save_project(q), "summary": f"Music set: {a['name']} (already in your media)."}
        return None

    if tid.startswith("studio:"):
        key = tid.split(":", 1)[1]
        if key not in musicgen_keys():
            raise HTTPException(404, "No such studio score.")
        length = (freeedit.picture_duration(p.get("timeline")) if freeedit.is_free(p) else musicbank.project_length(p))
        length = (length + 1.0) if length >= 4 else 180.0
        done = reuse(lambda a: abs(float(a.get("duration") or 0) - length) < 0.5)
        if done:
            return done

        def work(progress, cancelled):
            progress(2, "Writing the score")
            try:
                asset = musicbank.studio_to_project(DATA, p, key, length, cancelled=cancelled,
                                                    progress=lambda f: progress(3 + int(92 * f), "Writing the score"))
            except RuntimeError:
                return {"summary": "Stopped. No music was added."}
            attach(asset, "Music from the library")
            secs = round(length)
            return {"summary": f"Music set: {asset['name']} ({secs // 60}:{secs % 60:02d}, made for this timeline)."}

        return spawn(id, "musiclib", work)
    done = reuse(lambda a: True)
    if done:
        return done
    lib = musicbank.library(DATA)
    if tid in lib:
        try:
            asset = musicbank.to_project(DATA, p, tid)
        except KeyError:
            raise HTTPException(404, "That track's file is missing; download it again.")
        q = attach(asset, "Music from the library")
        return {"project": q, "summary": f"Music set: {asset['name']} (CC0)."}
    if tid not in {t["id"] for t in musicbank.all_tracks(DATA) if t.get("kind") == "cc0"}:
        raise HTTPException(404, "That track is not in a loaded catalogue.")

    def work(progress, cancelled):
        r = musicbank.download(DATA, [tid], progress=lambda f, m: progress(5 + int(85 * f), f"Downloading {m}"),
                               cancelled=cancelled)
        if tid not in musicbank.library(DATA):
            raise RuntimeError(r["failed"][0][1] if r["failed"] else "The track could not be downloaded.")
        asset = musicbank.to_project(DATA, project_or_404(id), tid)
        attach(asset, "Music from the library")
        return {"summary": f"Music set: {asset['name']} (CC0, downloaded and verified)."}

    return spawn(id, "musiclib", work)


def musicgen_keys():
    import musicgen
    return set(musicgen.BY_KEY)


@app.post("/api/projects/{id}/sportsedit/music")
def sportsedit_music(id: str):
    """An original music bed that follows the story's arc, made for the whole timeline and set as the music."""
    p = sportsedit_project(id)
    if not p.get("scenes"):
        raise HTTPException(422, "Build the edit first: the music follows the timeline.")

    def work(progress, cancelled):
        progress(2, "Reading the story's arc")
        try:
            asset = sportsedit.make_music(p, DATA, progress=lambda f: progress(3 + int(90 * f), "Writing the music"),
                                          cancelled=cancelled)
        except RuntimeError:
            return {"summary": "Stopped. No music was added."}
        except ValueError as e:
            raise RuntimeError(str(e))
        try:
            asset["waveform"] = renderer.waveform(renderer.asset_path(asset))
        except (OSError, ValueError, subprocess.CalledProcessError):
            pass
        with LOCK:
            q = project_or_404(id)
            checkpoint(q, "Sports score")
            q["assets"].append(asset)
            q["music_id"] = asset["id"]
            save_project(q)
        secs = round(asset["duration"])
        return {"summary": f"Music made: {asset['name']} ({secs // 60}:{secs % 60:02d}), set as the project's music."}

    return spawn(id, "sportsedit", work)


@app.get("/api/projects/{id}/sportsedit/frame/{asset_id}")
def sportsedit_frame(id: str, asset_id: str, t: float = Query(0.0, ge=0, le=36000)):
    """A small still of a shot, for the review list (cached)."""
    p = project_or_404(id)
    a = next((x for x in sportsedit.media_assets(p) if x["id"] == asset_id), None)
    if not a:
        raise HTTPException(404, "Not a clip or photo in this project.")
    try:
        src = renderer.asset_path(a)
    except ValueError as e:
        raise HTTPException(404, str(e))
    d = sportsedit.folder(DATA, id) / "frames"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{re.sub(r'[^A-Za-z0-9_-]', '', asset_id)}-{0 if a['kind'] == 'image' else int(round(t * 10))}.jpg"
    if not f.is_file():
        if a["kind"] == "image":
            with Image.open(src) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((320, 180))
                im.save(f, quality=80)
        else:
            from cinegfx.timing import ffbin
            r = subprocess.run([ffbin(), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                                "-vf", "scale=320:-2", "-q:v", "5", str(f)], capture_output=True)
            if r.returncode or not f.is_file():
                raise HTTPException(404, "No picture at that time.")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})


# ---------------------------------------------------------------------------
# Delete a project and everything it stored on disk (v0.4.22).
# ---------------------------------------------------------------------------


def project_files(id, p):
    """Every folder and file that belongs only to this project."""
    paths = [DATA / "projects" / f"{id}.json", DATA / "casedesk" / f"{id}.json", DATA / "history" / f"{id}.json",
             DATA / "fetch-work" / id, DATA / "fetch-work" / f"voice-{id}",
             DATA / "fetch-work" / f"recut-{id}"]
    paths += [DATA / "exports" / x["id"] for x in p.get("exports", []) if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(x.get("id", "")))]
    return paths


def folder_size(path):
    path = Path(path)
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.is_dir() else 0


@app.get("/api/home")
def home_view():
    """The start page (v0.4.33): every project with a picture, length, size and
    what has been made from it. Read-only."""
    out = []
    for summary in projects():
        p = get_project(summary["id"]) or {}
        assets = {a["id"]: a for a in p.get("assets", [])}
        thumb = None
        for s in p.get("scenes", []):
            a = assets.get(s.get("asset_id"))
            if a and (a.get("thumbnail") or a.get("kind") == "image"):
                thumb = a.get("thumbnail") or a.get("url")
                break
        if not thumb:
            a = next((x for x in p.get("assets", []) if x.get("thumbnail")), None)
            thumb = a and a["thumbnail"]
        recuts = (casedesk.load(DATA, summary["id"]).get("recuts") or []) if (DATA / "casedesk" / f"{summary['id']}.json").exists() else []
        if freeedit.is_free(p):  # v0.6.0 a free edit: its timeline's length, clips and first picture
            free = freeedit.summary(p)
            out.append({
                **summary,
                "free": True,
                "thumbnail": free["thumbnail"] or thumb,
                "duration": free["duration"],
                "scenes": free["clips"],
                "aspect": effects.aspect_of(p),
                "size": folder_size(DATA / "media" / summary["id"]) + sum(folder_size(DATA / "exports" / x["id"]) for x in p.get("exports", []) if x.get("id")),
                "exports": len(p.get("exports", [])),
                "recuts": 0,
            })
            continue
        out.append({
            **summary,
            "thumbnail": thumb,
            "duration": round(sum(float(s.get("duration") or 0) for s in p.get("scenes", [])), 2),
            "scenes": len(p.get("scenes", [])),
            "aspect": effects.aspect_of(p),
            "size": folder_size(DATA / "media" / summary["id"]) + sum(folder_size(DATA / "exports" / x["id"]) for x in p.get("exports", []) if x.get("id")),
            "exports": len(p.get("exports", [])),
            "recuts": len(recuts),
        })
    return {"projects": out}


@app.get("/api/projects/{id}/storage")
def project_storage(id: str):
    p = project_or_404(id)
    media = folder_size(DATA / "media" / id)
    exports = sum(folder_size(DATA / "exports" / x["id"]) for x in p.get("exports", []))
    return {"media": media, "exports": exports, "total": media + exports + sum(folder_size(x) for x in project_files(id, p)[:2])}


@app.delete("/api/projects/{id}")
async def delete_project(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    if any(j["project_id"] == id and j["status"] in ("running", "queued") for j in JOBS.values()):
        raise HTTPException(409, "Wait for the current operation to finish before deleting this project.")
    if str(body.get("confirm_title") or "").strip() != str(p.get("title") or "").strip():
        raise HTTPException(422, "Type the project's exact title to delete it.")
    with LOCK:
        # Files another project still points at (a restored backup or a copy) are kept.
        prefix = f"media/{id}/"
        keep = set()
        for other in projects():
            if other["id"] == id:
                continue
            full = get_project(other["id"]) or {}
            for a in full.get("assets", []):
                ref = str(a.get("path", "")).replace("\\", "/")
                if prefix in ref:
                    keep.add(Path(ref).name)
                    keep.add(Path(ref).stem + "-thumb.jpg")
        freed = 0
        media = DATA / "media" / id
        if media.is_dir():
            if keep:
                for f in media.rglob("*"):
                    if f.is_file() and f.name not in keep:
                        freed += f.stat().st_size
                        f.unlink()
            else:
                freed += folder_size(media)
                shutil.rmtree(media, ignore_errors=True)
        for path in project_files(id, p):
            freed += folder_size(path)
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
        for jid in [k for k, j in JOBS.items() if j["project_id"] == id]:
            JOBS.pop(jid, None)
        # v0.4.33: nothing of it is left behind: saved job records and recovery backups too.
        for f in (DATA / "jobs").glob("*.json"):
            try:
                if json.loads(f.read_text(encoding="utf-8")).get("project_id") == id:
                    freed += f.stat().st_size
                    f.unlink()
            except (OSError, ValueError):
                pass
        for f in (DATA / "recovery-backups").glob(f"{id}-*.json"):
            freed += f.stat().st_size
            f.unlink(missing_ok=True)
        for f in (DATA / "browser-sessions").glob("*.json"):
            try:
                if (json.loads(f.read_text(encoding="utf-8")).get("snapshot") or {}).get("id") == id:
                    freed += f.stat().st_size
                    f.unlink()
            except (OSError, ValueError):
                pass
        library.prune(DATA)  # v0.6.4 its finished videos left the library with its exports and re-cuts
    return {"deleted": id, "freed": freed, "kept_shared_files": len(keep) // 2, "projects": projects()}


# ---------------------------------------------------------------------------
# Free up space (v0.4.94): cache, leftovers, old records, unused files, and the finished videos you tick.
# ---------------------------------------------------------------------------


# ====================================================================== v0.6.4 Finished videos library


def library_key(value) -> str:
    key = str(value or "")
    if not re.fullmatch(r"(export|recut|autocut|upload):[A-Za-z0-9 ._:-]{1,140}", key) or ".." in key:
        raise HTTPException(422, "Choose a video from the library.")
    return key


def library_video(key):
    found = library.find(DATA, library_key(key))
    if not found:
        raise HTTPException(404, "That video is no longer in the library.")
    return found


@app.get("/api/library")
def library_list(removed: bool = False):
    return library.listing(DATA, include_hidden=removed)


@app.get("/api/library/thumb")
async def library_thumb(key: str):
    path, _ = library_video(key)
    try:
        thumb = await asyncio.to_thread(library.thumbnail, DATA, key, path)
    except (subprocess.SubprocessError, OSError):
        raise HTTPException(404, "No picture for this video.")
    return FileResponse(thumb, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@app.get("/api/library/file")
def library_file(key: str, download: bool = False):
    path, rec = library_video(key)
    name = re.sub(r"[^A-Za-z0-9 ._()-]+", "", str(rec.get("title") or "video")).strip()[:120] or "video"
    return FileResponse(path, media_type="video/mp4", filename=f"{name}{path.suffix}" if download else None)


@app.post("/api/library/upload")
async def library_upload(files: list[UploadFile] = File(...)):
    """Your own finished videos (made anywhere) into the library."""
    if len(files) > 10:
        raise HTTPException(422, "Upload up to 10 videos at a time.")
    added = []
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in library.VIDEO_SUFFIXES:
            raise HTTPException(422, f"{file.filename}: only videos (MP4, MOV, WEBM, MKV, M4V) go in the finished videos library.")
        vid, path = library.add_upload(DATA, file.filename, suffix)
        size = 0
        try:
            with path.open("wb") as out:
                while chunk := await file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_MB * 1024 * 1024:
                        raise ValueError(f"Each file must be smaller than {upload_limit_text()}.")
                    out.write(chunk)
            info = await asyncio.to_thread(renderer.probe, path)
            if not info.get("has_video"):
                raise ValueError(f"{file.filename} has no picture. The library is for finished videos.")
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            path.unlink(missing_ok=True)
            raise HTTPException(422, str(e)[:400])
        finally:
            await file.close()
        title = Path(file.filename or "Uploaded video").stem[:180] or "Uploaded video"
        library.record_upload(DATA, vid, path, title)
        added.append(f"upload:{vid}")
    return {**library.listing(DATA), "added": added}


@app.post("/api/library/remove")
async def library_remove(request: Request):
    """Remove from the library only: projects that use the video keep their copy."""
    body = await episode_json(request)
    key = library_key(body.get("key"))
    library_video(key)
    library.set_hidden(DATA, key, True)
    return library.listing(DATA)


@app.post("/api/library/restore")
async def library_restore(request: Request):
    body = await episode_json(request)
    key = library_key(body.get("key"))
    library.set_hidden(DATA, key, False)
    return library.listing(DATA, include_hidden=True)


@app.post("/api/library/delete")
async def library_delete(request: Request):
    """Delete permanently: the video itself and every project's copy of it. The space is freed."""
    body = await episode_json(request)
    key = library_key(body.get("key"))
    if body.get("confirm") is not True:
        raise HTTPException(422, "Confirm the permanent delete first.")
    path, rec = library_video(key)
    uses = library.uses_by_key(DATA).get(key, [])
    touched = {u["project_id"] for u in uses} | ({rec["project_id"]} if rec.get("project_id") else set())
    if any(j.get("project_id") in touched and j.get("status") in ("running", "queued") for j in JOBS.values()):
        raise HTTPException(409, "Wait for the running job in that project to finish, then delete the video.")
    if key.startswith("autocut:") and any(j.get("kind") == "autocut-build" and j.get("status") in ("running", "queued") for j in JOBS.values()):
        raise HTTPException(409, "Wait for the AutoCut build to finish, then delete the video.")
    kind = key.split(":", 1)[0]
    freed = 0
    with LOCK:
        if kind == "export":
            eid = key.split(":", 1)[1]
            freed += cleanup.remove(DATA, [DATA / "exports" / eid])
            p = get_project(rec["project_id"])
            if p:
                p["exports"] = [x for x in p.get("exports", []) if str(x.get("id")) != eid]
                save_project(p)
        elif kind == "recut":
            _, pid, rid = key.split(":", 2)
            freed += cleanup.remove(DATA, cleanup.video_paths(DATA, "recut", pid, rid))
            with DESK_LOCK:
                state = casedesk.load(DATA, pid)
                state["recuts"] = [r for r in state.get("recuts", []) if str(r.get("id")) != rid]
                casedesk.save(DATA, pid, state)
        elif kind == "autocut":
            freed += cleanup.remove(DATA, [path.parent])
        else:
            freed += folder_size(path)
            path.unlink(missing_ok=True)
            library.forget_upload(DATA, key.split(":", 1)[1])
        # every project's copy goes too (the file, its picture and every place it was used)
        for pid in sorted({u["project_id"] for u in uses}):
            p = get_project(pid)
            if not p:
                continue
            for a in [a for a in p.get("assets", []) if a.get("library") == key]:
                drop_asset_uses(p, a["id"])
                try:
                    file = renderer.asset_path(a)
                except ValueError:
                    file = None
                still_used = any(o.get("path") == a.get("path") for o in p.get("assets", []))
                if file and not still_used and Path(file).is_file() and (DATA / "media" / pid) in Path(file).parents:
                    freed += Path(file).stat().st_size
                    Path(file).unlink(missing_ok=True)
                    Path(file).with_name(Path(file).stem + "-thumb.jpg").unlink(missing_ok=True)
            save_project(p)
        library.set_hidden(DATA, key, False)
    return {**library.listing(DATA), "deleted": key, "freed": freed, "projects_changed": sorted(touched)}


@app.post("/api/projects/{id}/library-import")
async def library_import(id: str, request: Request):
    """Give a project its own copy of a library video (a hard link when possible: no extra space)."""
    body = await episode_json(request)
    key = library_key(body.get("key"))
    role = body.get("role")
    if role not in (None, "sources"):
        raise HTTPException(422, "Unknown use for this video.")
    p = project_or_404(id)
    if p.get("is_demo"):
        raise HTTPException(409, "The sample project cannot take new media. Open or create your own project.")
    if role == "sources" and freeedit.is_free(p):
        role = None
    path, rec = library_video(key)
    existing = next((a for a in p.get("assets", []) if a.get("library") == key), None)
    if existing:
        return {"project": p, "asset_id": existing["id"], "already": True}
    folder = DATA / "media" / id
    name = uid() + path.suffix.lower()
    target = folder / name
    how = await asyncio.to_thread(library.link_or_copy, path, target)
    try:
        info = await asyncio.to_thread(renderer.probe, target)
        asset = {
            "id": uid(), "name": f"{rec.get('title') or 'Finished video'}{path.suffix.lower()}"[:180],
            "path": asset_reference(target), "url": f"/media/{id}/{name}", "size": target.stat().st_size,
            "generated": False, "license": "", "thumbnail": None,
            "library": key, "library_link": how,
        }
        asset.update(info, kind="video" if info["has_video"] else "audio")
        if asset["kind"] == "video":
            thumb = folder / (target.stem + "-thumb.jpg")
            await asyncio.to_thread(renderer.thumbnail, target, thumb)
            asset["thumbnail"] = f"/media/{id}/{thumb.name}"
        if info.get("has_audio"):
            asset["waveform"] = await asyncio.to_thread(renderer.waveform, target)
    except Exception as e:
        target.unlink(missing_ok=True)
        raise HTTPException(422, f"That video could not be added: {str(e)[:300]}")
    with LOCK:
        latest = project_or_404(id)
        latest["assets"].append(asset)
        if role == "sources":
            # the same as uploading it into Source files: the episode's draft picks it up
            if not latest.get("episode"):
                latest["episode"] = copy.deepcopy(episode.state(latest))
            if latest["episode"].get("guide"):
                try:
                    episode.build(latest, allow_placeholders=True, inspection=True)
                except (ValueError, TypeError, KeyError):
                    pass
        saved = save_project(latest)
    return {"project": saved, "asset_id": asset["id"], "already": False}


@app.post("/api/library/autocut-audio")
async def library_autocut_audio(request: Request):
    """A finished video's sound as an MP3 for NyRA AutoCut (its audio card takes MP3)."""
    body = await episode_json(request)
    key = library_key(body.get("key"))
    path, rec = library_video(key)
    if not library.details(DATA, key, path).get("has_audio"):
        raise HTTPException(422, "This video has no sound.")
    name = autocut.safe_name(re.sub(r"[^A-Za-z0-9 ._()-]+", "", str(rec.get("title") or "")).strip()[:80] + ".mp3", "finished-video.mp3")
    folder = autocut.data_root() / "uploads" / autocut._stamp()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    proc = await asyncio.to_thread(
        subprocess.run,
        ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", "-b:a", "192k", str(target)],
        capture_output=True, text=True, timeout=900,
    )
    if proc.returncode or not target.is_file():
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(422, "The sound could not be taken from this video.")
    return {"path": str(target), "name": target.name}


def _busy_jobs():
    return [j for j in JOBS.values() if j.get("status") in ("running", "queued")]


@app.get("/api/cleanup")
def cleanup_scan():
    """What can go, and how much space each part takes. Read-only."""
    busy = _busy_jobs()
    out = cleanup.scan(DATA, {j["id"] for j in busy})
    out["busy"] = [f"{j.get('kind', 'job')}" for j in busy]
    return out


@app.post("/api/cleanup")
async def cleanup_run(request: Request):
    body = await episode_json(request)
    if _busy_jobs():
        raise HTTPException(409, "Wait for the running job (a render, download or re-cut) to finish, then free up space.")
    wanted = [c for c in (body.get("categories") or []) if c in cleanup.ORDER]
    picked = {(str(v.get("kind")), str(v.get("project_id")), str(v.get("id"))) for v in (body.get("videos") or []) if isinstance(v, dict)}
    if not wanted and not picked:
        raise HTTPException(422, "Tick at least one thing to delete.")
    freed, removed = {}, {}
    with LOCK:
        # 1. the finished videos you ticked (only ones the list offers: never the sample's, never a path from outside)
        offered = {(v["kind"], v["project_id"], v["id"]): v for v in cleanup.videos(DATA)}
        chosen = [offered[k] for k in picked if k in offered]
        gone = []
        for v in chosen:
            freed["videos"] = freed.get("videos", 0) + cleanup.remove(DATA, cleanup.video_paths(DATA, v["kind"], v["project_id"], v["id"]))
            gone.append(v)
        for pid in {v["project_id"] for v in gone if v["kind"] == "render"}:
            p = get_project(pid)
            ids = {v["id"] for v in gone if v["kind"] == "render" and v["project_id"] == pid}
            p["exports"] = [x for x in p.get("exports", []) if str(x.get("id")) not in ids]
            save_project(p)
        with DESK_LOCK:
            for pid in {v["project_id"] for v in gone if v["kind"] == "recut"}:
                state = casedesk.load(DATA, pid)
                ids = {v["id"] for v in gone if v["kind"] == "recut" and v["project_id"] == pid}
                state["recuts"] = [r for r in state.get("recuts", []) if str(r.get("id")) not in ids]
                casedesk.save(DATA, pid, state)
        removed["videos"] = len(gone)
        # 2. the categories, "unused" last so it sees what the others removed
        paths = cleanup.category_paths(DATA)
        dropped = []
        for key in [c for c in cleanup.ORDER if c in wanted and c != "unused"]:
            freed[key] = cleanup.remove(DATA, paths[key])
            removed[key] = len(paths[key])
            dropped += paths[key]
        if "jobs" in wanted:
            names = {Path(f).stem for f in paths["jobs"]}
            for jid in [k for k, j in JOBS.items() if k in names and j.get("status") not in ("running", "queued")]:
                JOBS.pop(jid, None)
        if "unused" in wanted:
            unused = cleanup.category_paths(DATA, skip=dropped)["unused"]
            freed["unused"] = cleanup.remove(DATA, unused)
            removed["unused"] = len(unused)
        library.prune(DATA)  # v0.6.4 deleted videos leave the finished videos library
    total = sum(freed.values())
    return {
        "freed": total,
        "freed_by": freed,
        "removed": removed,
        "projects_changed": sorted({v["project_id"] for v in gone}),
        "summary": f"Freed {total / 1048576:,.1f} MB.",
        "scan": cleanup.scan(DATA),
    }


@app.post("/api/projects/{id}/fetch")
async def fetch_start(id: str, request: Request):
    body = await episode_json(request)
    p = project_or_404(id)
    downloaders = fetch_downloaders(request, body)  # keeps a pasted token for this session
    if not (p.get("episode") or {}).get("guide"):
        raise HTTPException(422, "Import the editing guide first; the guide lists what to fetch.")
    if not body.get("confirm_responsibility") and not (p.get("episode") or {}).get("fetch_ack"):
        raise HTTPException(422, "Read and accept the download notice first. " + FETCH_NOTICE)
    name = body.get("backend") or "yt-dlp"
    if name not in ("yt-dlp", "apify"):
        raise HTTPException(422, "Choose yt-dlp or apify.")
    downloader = downloaders[name]
    ready = downloader.status()
    if not ready["ready"]:
        raise HTTPException(422, ready["detail"])
    plan = fetcher.plan(p, include_unused=bool(body.get("include_unused")))
    only = {str(x) for x in (body.get("only") or [])}
    items = [i for i in plan["items"] if i["status"] == "todo" and (not only or i["id"] in only)]
    if not items:
        raise HTTPException(422, "Nothing to fetch: every file the guide names is already here, or needs getting by hand.")
    with LOCK:
        p = project_or_404(id)
        e = p.setdefault("episode", copy.deepcopy(episode.state(p)))
        e.setdefault("fetch_ack", {"at": now(), "notice": FETCH_NOTICE})
        save_project(p)

    def work(progress, cancelled):
        work_dir = DATA / "fetch-work" / id
        files = FileProgress(progress, items)
        try:
            results = fetcher.run(
                items, downloader, work_dir,
                lambda path, item, record: import_fetched(id, path, item, record),
                lambda pct, msg: files.overall(min(95, pct), msg), cancelled,
                on_status=files,
            )
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
            progress(96, "Finishing", files=files.finish())
        ok = [r for r in results if r["ok"]]
        if ok:
            progress(97, "Linking files to the guide's sources")
            with LOCK:
                p = project_or_404(id)
                link_filenames(p)
                try:
                    episode.build(p, allow_placeholders=True, inspection=True)
                except (ValueError, TypeError, KeyError):
                    pass
                save_project(p)
        failed = [r for r in results if not r["ok"]]
        return {
            "results": results,
            "fetched": len(ok),
            "failed": len(failed),
            "summary": f"Fetched {len(ok)} of {len(results)} files"
            + (f"; {len(failed)} failed (see the list)." if failed else "."),
        }

    return spawn(id, "fetch", work)



@app.post("/api/projects/{id}/fetch/local")
async def fetch_local(id: str, request: Request):
    """v0.4.93 Make the guide's base clips and frames from source videos already in the project
    (fetched or uploaded by hand): each clip is cut to its window, each frame captured at its time,
    saved under the guide's name. No download, so it works when YouTube refuses one."""
    body = await episode_json(request)
    p = project_or_404(id)
    if not (p.get("episode") or {}).get("guide"):
        raise HTTPException(422, "Import the editing guide first; the guide lists the base files.")
    only = {str(x) for x in (body.get("only") or [])}
    items = [i for i in fetcher.plan(p)["items"] if i["status"] == "local" and (not only or i["id"] in only)]
    if not items:
        raise HTTPException(422, "Nothing to cut: no base file in the guide comes from a video that is already here.")
    paths = {}
    for i in items:
        a = next((a for a in p["assets"] if a["id"] == i["local_asset_id"]), None)
        try:
            paths[i["id"]] = (resolve_asset(a.get("path")) if a else None, a)
        except (ValueError, OSError):
            paths[i["id"]] = (None, a)

    def work(progress, cancelled):
        work_dir = DATA / "fetch-work" / (id + "-local")
        work_dir.mkdir(parents=True, exist_ok=True)
        files = FileProgress(progress, items)
        results = []
        try:
            for n, item in enumerate(items):
                if cancelled():
                    break
                path, src = paths[item["id"]]
                files.overall(int(90 * n / len(items)), f"Cutting {item['save_as']} from {item['local_name']}")
                files(item["id"], status="saving")
                try:
                    if not path or not path.is_file():
                        raise fetcher.FetchError(f"{item['local_name']} is not on the server any more. Upload it again.")
                    out = fetcher.materialize(item, path, work_dir, cancelled)
                    record = {
                        "from_file": item["local_name"],
                        "url": (src or {}).get("fetched", {}).get("url"),
                        "made_at": now(),
                        "window": item.get("window"),
                        "at": item.get("at"),
                    }
                    import_fetched(id, out, item, {k: v for k, v in record.items() if v is not None})
                    results.append({"id": item["id"], "save_as": item["save_as"], "ok": True})
                    files(item["id"], status="done")
                except Exception as e:  # one bad item must not stop the rest
                    results.append({"id": item["id"], "save_as": item["save_as"], "ok": False, "error": str(e)[:400]})
                    files(item["id"], status="failed", error=str(e)[:400])
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
            progress(96, "Finishing", files=files.finish())
        ok = [r for r in results if r["ok"]]
        if ok:
            with LOCK:
                p = project_or_404(id)
                try:
                    episode.build(p, allow_placeholders=True, inspection=True)
                except (ValueError, TypeError, KeyError):
                    pass
                save_project(p)
        failed = len(results) - len(ok)
        return {
            "results": results,
            "fetched": len(ok),
            "failed": failed,
            "summary": f"Cut {len(ok)} of {len(results)} base files from your footage"
            + (f"; {failed} failed (see the list)." if failed else "."),
        }

    return spawn(id, "fetch", work)


@app.post("/api/projects/{id}/episode/first-draft")
def first_draft(id: str):
    """One explicit inspection action: available files -> match -> build -> preview.

    Never records rights/context approval, invents missing footage, or requires
    final-publication sign-offs merely to see the selected source.
    """
    with LOCK:
        p = project_or_404(id)
        if p.get("is_demo"):
            raise HTTPException(
                422,
                "Start your own project rather than replacing the fictional sample.",
            )
        e = episode.state(p)
        if not e.get("script") or not e.get("guide"):
            raise HTTPException(
                422,
                "Add your narration script and editing guide first. They are separate inputs.",
            )
        available = set()
        for asset in p.get("assets", []):
            try:
                exists = resolve_asset(asset.get("path")).is_file()
            except (ValueError, OSError):
                exists = False
            asset["available_on_server"] = exists
            if exists:
                available.add(asset["id"])
        options_project = {
            **p,
            "assets": [a for a in p["assets"] if a["id"] in available],
        }
        for sid, aid in episode.suggestions(options_project).items():
            bound = episode.state(p).get("bindings", {}).get(sid, {}).get("asset_id")
            if bound not in available:
                episode.bind_source(p, sid, {"asset_id": aid})
        corrections = episode.resolve_automatic_source_links(p)
        report = episode.analyze(p)
        if report["errors"]:
            raise HTTPException(422, " ".join(report["errors"]))
        if not report["inspection_cues"]:
            visuals = [a for a in p["assets"] if a["kind"] in ("image", "video")]
            if visuals and not any(a["id"] in available for a in visuals):
                raise HTTPException(
                    422,
                    "The source names are saved, but their uploaded copies are not available on this server. Your computer originals were not deleted. Add one original source photo/video to verify the preview; checking approvals cannot restore missing bytes.",
                )
            if not visuals:
                raise HTTPException(
                    422,
                    "Add at least one source photo or video first. We will not call an all-placeholder timeline a visual draft.",
                )
            raise HTTPException(
                422,
                "Files are present, but no guide placement can use them yet. Match a filename to its source ID or check the source-choice/range explanation in More settings. No approval checkboxes are needed for inspection.",
            )
        plan = e.get("plan") or {}
        used_missing = any(
            s.get("asset_id") and s["asset_id"] not in available
            for s in p.get("scenes", [])
        )
        reused = (
            report["plan_current"]
            and plan.get("mode") == "inspection"
            and not used_missing
            and any(s.get("asset_id") for s in p.get("scenes", []))
        )
        if not reused:
            checkpoint(p, "First draft")
            try:
                episode.build(p, allow_placeholders=True, inspection=True)
            except (ValueError, TypeError, KeyError) as error:
                raise HTTPException(422, str(error))
        start = 0.0
        first = None
        for scene in p["scenes"]:
            if scene.get("asset_id"):
                first = {
                    "scene_id": scene["id"],
                    "time": start + min(1 / renderer.FPS, scene["duration"] / 2),
                }
                break
            start += scene["duration"]
        if first is None:
            raise HTTPException(
                422,
                "No real visual was produced. Check a linked file and its permitted range; the empty plan was not saved as a successful draft.",
            )
        result = episode_result(p)
        result["preview"] = first
        result["reused_current_plan"] = bool(reused)
        result["automatic_source_corrections"] = corrections
        return result


@app.post("/api/projects/{id}/episode/build")
async def episode_build(id: str, request: Request):
    body = await episode_json(request)
    with LOCK:
        p = project_or_404(id)
        checkpoint(p, "Build episode")
        try:
            episode.build(
                p,
                allow_placeholders=body.get("allow_placeholders") is True,
                inspection=body.get("inspection") is True,
            )
        except (ValueError, TypeError, KeyError) as e:
            raise HTTPException(422, str(e))
        return episode_result(p)


@app.get("/api/projects/{id}/episode/base-report")
def episode_base_report(id: str):
    """Pool readiness and every base-image fill in the current plan."""
    p = project_or_404(id)
    e = episode.state(p)
    items = episode.basefill.pool(p)
    counts, tags = episode.basefill.pool_counts(items)
    summary = (e.get("plan") or {}).get("base_fill")
    guide = e.get("guide") or {}
    return {
        "enabled": episode.basefill.enabled(p, items),
        "pool": counts,
        "pool_tags": tags,
        "files": [
            {
                "name": i["name"],
                "bucket": i["bucket"],
                "tags": i["tags"],
                "kind": i["kind"],
                "window": i.get("window"),
            }
            for i in items
        ],
        "setup": guide.get("setup"),
        "guide_base_files": guide.get("base_files", []),
        "seed": int(e.get("base_seed") or 1),
        "plan": summary,
        "findings": episode.basefill.pool_warnings(items)
        + episode.basefill.readiness(
            summary or {"fills": 0},
            guide.get("setup"),
            guide.get("base_files"),
            [a.get("name", "") for a in p.get("assets", [])],
        ),
        "signoff": base_signoff_view(p),
    }


def base_signoff_view(p):
    """v0.4.98 What the Base images sign-off covers: the findings that block the final export, and whether
    the producer's sign-off still matches them (a rebuild that changes them asks again)."""
    st = episode.base_signoff(p)
    signed = st["signed"] or {}
    return {
        "digest": st["digest"],
        "count": len(st["findings"]),
        "findings": [f["detail"] for f in st["findings"]],
        "valid": st["valid"],
        "signed_at": signed.get("at"),
        "signed_findings": signed.get("findings") or [],
        "changed": bool(signed) and not st["valid"],
    }


@app.post("/api/projects/{id}/episode/base-signoff")
async def episode_base_signoff(id: str, request: Request):
    """v0.4.98 Sign off the base images ({"sign": true, "digest": <the findings you saw>}) or take it back
    ({"sign": false}). Signed findings stop blocking the final export and stay listed as warnings. It
    changes nothing in the plan: every base-fill rule, the suspect-image safety rule included, still applies;
    an inspection plan still needs a reviewed plan for the final export."""
    body = await episode_json(request)
    with LOCK:
        p = project_or_404(id)
        if p.get("is_demo"):
            raise HTTPException(422, "Start your own project rather than signing off the fictional sample.")
        st = episode.base_signoff(p)
        if body.get("sign") is True:
            if not st["findings"]:
                raise HTTPException(422, "There are no base-image findings to sign off.")
            if body.get("digest") != st["digest"]:
                raise HTTPException(409, "The base-image findings changed since this page showed them. Read them again, then sign off.")
            checkpoint(p, "Sign off base images")
            e = copy.deepcopy(episode.state(p))
            e["base_signoff"] = {"at": now(), "digest": st["digest"], "findings": [f["detail"] for f in st["findings"]]}
            p["episode"] = e
        elif body.get("sign") is False:
            checkpoint(p, "Take back the base-image sign-off")
            e = copy.deepcopy(episode.state(p))
            e.pop("base_signoff", None)
            p["episode"] = e
        else:
            raise HTTPException(422, 'Send {"sign": true, "digest": …} to sign off, or {"sign": false} to take it back.')
        saved = save_project(p)
    return {"project": saved, "signoff": base_signoff_view(saved)}


@app.get("/api/projects/{id}/episode/plan.md")
def episode_report(id: str):
    return PlainTextResponse(
        episode.markdown(project_or_404(id)),
        headers={"Content-Disposition": 'attachment; filename="episode-plan.md"'},
    )


# v0.6.3 NyRA AutoCut as a sub-app: its desktop IPC handlers as /api/autocut routes (before the catch-all page route)
autocut.install(app, JOBS, job_update, LOCK, MAX_UPLOAD_MB)

app.mount("/assets", StaticFiles(directory=ROOT / "web/assets"), name="assets")
app.mount("/media", StaticFiles(directory=DATA / "media"), name="media")
app.mount("/exports", StaticFiles(directory=DATA / "exports"), name="exports")


@app.get("/{path:path}")
def index(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "API endpoint not found.")
    # v0.4.90 the app file's address carries a stamp of the build, so a browser never keeps an old copy after an
    # update that keeps the same version number (the page itself is never cached)
    html = (ROOT / "web/index.html").read_text(encoding="utf-8")
    stamps = {}
    for name in ("app.js", "app.css"):
        f = ROOT / "web/assets" / name
        stamps[name] = int(f.stat().st_mtime) if f.exists() else 0
    html = re.sub(r'/assets/(app\.(?:js|css))\?v=([^"]+)"', lambda m: f'/assets/{m.group(1)}?v={m.group(2)}.{stamps[m.group(1)]}"', html)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})
