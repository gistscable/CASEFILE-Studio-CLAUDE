"""v0.6.0 Free edit: a CapCut-style project with no guide, script or episode, just import and edit.

A free-edit project (``project["mode"] == "free"``) keeps its whole edit in ``project["timeline"]``::

    {"tracks": [{"id", "kind": "video" | "audio", "name", "muted", "hidden", "locked"}, ...],
     "clips":  [{"id", "track", "type": "media" | "text", "asset_id", "start", "dur", "in", "speed",
                 "volume", "muted", "fade_in", "fade_out", "pic_in", "pic_out",
                 "transform": {"x", "y", "scale", "rotation", "opacity", "fit", "flip_h", "flip_v"},
                 "grade": {...}, "text": "...", "style": {...}}, ...],
     "background": "#000000"}

* Tracks are listed top to bottom, as the timeline shows them. A video track higher in the list is a
  layer above the ones below it (the bottom video track is the main picture). Video tracks hold
  photos, videos and text; audio tracks hold sound (an audio file, or the sound of a video).
* Clips may overlap on different tracks, leave gaps (the background colour shows) and sit anywhere.
* ``start``/``dur`` are timeline seconds; ``in`` is where the clip starts in its file; ``speed``
  plays the file faster or slower (``dur`` is the length on the timeline, after the speed).
* ``transform``: ``x``/``y`` move the clip's centre by fractions of the frame's width/height,
  ``scale`` 1 = fitted to the frame (``fit`` "contain": all of it shows; "cover": it fills the frame).
* ``grade``: the v0.5.5 colour grade of one clip (grading.py), on top of the project's ``grade``.

Nothing here runs or checks the guided Edit page's rules: there is no sign-off, no narration and no
preflight. The export (render) is its own: the picture in parts of about CHUNK seconds rendered
several at a time (each part composites only the clips it overlaps) and joined without
re-encoding, the sound of every clip mixed in one pass. The guided page's renderer is not used, so
its exports are exactly as before.
"""
from __future__ import annotations

import math
import re
import tempfile
import threading
import time
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

import captionstyle
import effects
import grading
import renderer
from storage import resolve_asset, uid

MODE = "free"
KINDS = ("video", "audio")
FITS = ("contain", "cover")
ALIGNS = ("left", "center", "right")
MAX_TRACKS = 24
MAX_CLIPS = 2000
MAX_SECONDS = 6 * 3600
MIN_DUR = 1 / 24
CHUNK = 8.0  # seconds of picture per part of the export
MIX_BATCH = 32  # sounds mixed in one FFmpeg command (more are mixed in batches first)
_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
FONT_KEYS = tuple(captionstyle.FONTS)
TEXT_DEFAULTS = {"font": "inter", "size": 0.08, "color": "#ffffff", "bg": "", "bg_opacity": 0.6,
                 "stroke": "", "align": "center"}
TRANSFORM_DEFAULTS = {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0, "opacity": 1.0, "fit": "contain",
                      "flip_h": False, "flip_v": False}


def is_free(project) -> bool:
    return (project or {}).get("mode") == MODE


def new_timeline() -> dict:
    return {
        "tracks": [
            {"id": uid()[:12], "kind": "video", "name": "Video 1"},
            {"id": uid()[:12], "kind": "audio", "name": "Audio 1"},
        ],
        "clips": [],
        "background": "#000000",
    }


# ------------------------------------------------------------------ checking what the page saves

def _num(value, lo, hi, default=0.0):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return default
    if n != n or n in (float("inf"), float("-inf")):
        return default
    return min(hi, max(lo, n))


def _hex(value, default):
    return value if isinstance(value, str) and _HEX.match(value) else default


def _id(value, what):
    if not isinstance(value, str) or not _ID.match(value):
        raise ValueError(f"A {what} has an invalid id.")
    return value


def picture_ok(asset) -> bool:
    return bool(asset) and asset.get("kind") in ("image", "video")


def sound_ok(asset) -> bool:
    return bool(asset) and (asset.get("kind") == "audio" or (asset.get("kind") == "video" and asset.get("has_audio")))


def media_length(asset) -> float:
    """Seconds of a video or audio file (0: a photo, or unknown)."""
    if not asset or asset.get("kind") == "image":
        return 0.0
    try:
        return max(0.0, float(asset.get("duration") or 0))
    except (TypeError, ValueError):
        return 0.0


def normalise(timeline, assets, lut_ids=()) -> dict:
    """A complete, safe timeline from what the page sent. Numbers are clamped; a structural problem
    (a clip on a track that does not exist, media that is not in the project, a photo on an audio
    track) raises ValueError (the API answers 422)."""
    if not isinstance(timeline, dict):
        raise ValueError("The timeline must be an object.")
    by_id = {a["id"]: a for a in assets or [] if isinstance(a, dict) and a.get("id")}
    raw_tracks = timeline.get("tracks")
    raw_clips = timeline.get("clips") or []
    if not isinstance(raw_tracks, list) or not raw_tracks:
        raise ValueError("The timeline needs at least one track.")
    if len(raw_tracks) > MAX_TRACKS:
        raise ValueError(f"A free edit can have up to {MAX_TRACKS} tracks.")
    if not isinstance(raw_clips, list) or len(raw_clips) > MAX_CLIPS:
        raise ValueError(f"A free edit can have up to {MAX_CLIPS} clips.")
    tracks, kinds = [], {}
    for t in raw_tracks:
        if not isinstance(t, dict):
            raise ValueError("A track must be an object.")
        tid = _id(t.get("id"), "track")
        if tid in kinds:
            raise ValueError("Two tracks have the same id.")
        kind = t.get("kind") if t.get("kind") in KINDS else "video"
        kinds[tid] = kind
        track = {"id": tid, "kind": kind, "name": str(t.get("name") or ("Audio" if kind == "audio" else "Video"))[:40]}
        for flag in ("muted", "hidden", "locked"):
            if t.get(flag):
                track[flag] = True
        tracks.append(track)
    clips, seen = [], set()
    for c in raw_clips:
        if not isinstance(c, dict):
            raise ValueError("A clip must be an object.")
        cid = _id(c.get("id"), "clip")
        if cid in seen:
            raise ValueError("Two clips have the same id.")
        seen.add(cid)
        tid = c.get("track")
        if tid not in kinds:
            raise ValueError("A clip is on a track that does not exist.")
        kind = kinds[tid]
        ctype = "text" if c.get("type") == "text" else "media"
        clip = {"id": cid, "track": tid, "type": ctype,
                "start": round(_num(c.get("start"), 0, MAX_SECONDS), 4),
                "dur": round(_num(c.get("dur"), MIN_DUR, MAX_SECONDS, 3.0), 4)}
        if ctype == "text":
            if kind != "video":
                raise ValueError("Text goes on a video track.")
            clip["text"] = str(c.get("text") or "")[:500]
            s = c.get("style") if isinstance(c.get("style"), dict) else {}
            clip["style"] = {
                "font": s.get("font") if s.get("font") in FONT_KEYS else TEXT_DEFAULTS["font"],
                "size": round(_num(s.get("size"), 0.01, 0.4, TEXT_DEFAULTS["size"]), 4),
                "color": _hex(s.get("color"), TEXT_DEFAULTS["color"]),
                "bg": _hex(s.get("bg"), ""),
                "bg_opacity": round(_num(s.get("bg_opacity"), 0, 1, TEXT_DEFAULTS["bg_opacity"]), 3),
                "stroke": _hex(s.get("stroke"), ""),
                "align": s.get("align") if s.get("align") in ALIGNS else "center",
            }
        else:
            asset = by_id.get(c.get("asset_id"))
            if not asset:
                raise ValueError("A clip uses media that is not in this project.")
            if kind == "video" and not picture_ok(asset):
                raise ValueError(f"{asset.get('name', 'This file')}: only photos and videos go on a video track.")
            if kind == "audio" and not sound_ok(asset):
                raise ValueError(f"{asset.get('name', 'This file')}: only sound goes on an audio track.")
            clip["asset_id"] = asset["id"]
            clip["speed"] = round(_num(c.get("speed"), 0.25, 4, 1.0), 4)
            length = media_length(asset)
            clip["in"] = round(_num(c.get("in"), 0, max(0.0, length - MIN_DUR) if length else 0), 4)
            if length:  # a video or sound cannot play past the end of its file
                room = (length - clip["in"]) / clip["speed"]
                clip["dur"] = round(max(MIN_DUR, min(clip["dur"], room)), 4)
            if sound_ok(asset):
                clip["volume"] = round(_num(c.get("volume"), 0, 2, 1.0), 3)
                clip["fade_in"] = round(_num(c.get("fade_in"), 0, 10), 3)
                clip["fade_out"] = round(_num(c.get("fade_out"), 0, 10), 3)
                if c.get("muted"):
                    clip["muted"] = True
        if kind == "video":
            t = c.get("transform") if isinstance(c.get("transform"), dict) else {}
            clip["transform"] = {
                "x": round(_num(t.get("x"), -2, 2), 4),
                "y": round(_num(t.get("y"), -2, 2), 4),
                "scale": round(_num(t.get("scale"), 0.05, 5, 1.0), 4),
                "rotation": round(_num(t.get("rotation"), -360, 360), 2),
                "opacity": round(_num(t.get("opacity"), 0, 1, 1.0), 3),
                "fit": t.get("fit") if t.get("fit") in FITS else "contain",
                "flip_h": bool(t.get("flip_h")),
                "flip_v": bool(t.get("flip_v")),
            }
            clip["pic_in"] = round(_num(c.get("pic_in"), 0, 10), 3)
            clip["pic_out"] = round(_num(c.get("pic_out"), 0, 10), 3)
            if ctype == "media":
                g = grading.normalise(c.get("grade"), set(lut_ids))
                if g:
                    clip["grade"] = g
        clips.append(clip)
    clips.sort(key=lambda x: (x["start"], x["id"]))
    return {"tracks": tracks, "clips": clips, "background": _hex(timeline.get("background"), "#000000")}


def duration(timeline) -> float:
    return max((float(c["start"]) + float(c["dur"]) for c in (timeline or {}).get("clips", [])), default=0.0)


def drop_asset(timeline, asset_id) -> int:
    """Remove the clips of a deleted file; returns how many went."""
    if not isinstance(timeline, dict):
        return 0
    before = len(timeline.get("clips") or [])
    timeline["clips"] = [c for c in timeline.get("clips") or [] if c.get("asset_id") != asset_id]
    return before - len(timeline["clips"])


def drop_lut(timeline, keep) -> None:
    """A removed LUT leaves every clip grade (its sliders stay); `keep`: the LUT ids still there."""
    for c in (timeline or {}).get("clips") or []:
        if c.get("grade"):
            g = grading.normalise(c["grade"], set(keep))
            if g:
                c["grade"] = g
            else:
                c.pop("grade", None)


def summary(project) -> dict:
    """What the start page shows: length, clips and a picture."""
    tl = project.get("timeline") or {}
    assets = {a["id"]: a for a in project.get("assets", [])}
    thumb = None
    for c in sorted(tl.get("clips") or [], key=lambda c: c.get("start", 0)):
        a = assets.get(c.get("asset_id"))
        if a and (a.get("thumbnail") or a.get("kind") == "image"):
            thumb = a.get("thumbnail") or a.get("url")
            break
    return {"duration": round(duration(tl), 2), "clips": len(tl.get("clips") or []), "thumbnail": thumb}


# ------------------------------------------------------------------ text as a picture

def _font(key, px):
    meta = captionstyle.FONTS.get(key) or captionstyle.FONTS[TEXT_DEFAULTS["font"]]
    try:
        return ImageFont.truetype(str(captionstyle.FONT_DIR / meta["file"]), max(6, int(round(px))))
    except OSError:
        return ImageFont.truetype(renderer.BOLD, max(6, int(round(px))))


def text_image(clip, height) -> Image.Image | None:
    """A text clip drawn at the export's size (before its rotation and opacity), tightly cropped.
    The page draws the same: font size = style.size x the frame's height x transform.scale, a box
    padded by 0.25 of the font size, lines 1.2 font sizes apart."""
    text = (clip.get("text") or "").rstrip()
    if not text.strip():
        return None
    st = {**TEXT_DEFAULTS, **(clip.get("style") or {})}
    k = float((clip.get("transform") or {}).get("scale", 1) or 1)
    px = max(6.0, float(st["size"]) * height * k)
    font = _font(st["font"], px)
    stroke = max(1, round(px * 0.06)) if st.get("stroke") else 0
    lines = text.split("\n")
    probe = ImageDraw.Draw(Image.new("L", (4, 4)))
    widths = []
    for line in lines:
        box = probe.textbbox((0, 0), line or " ", font=font, stroke_width=stroke)
        widths.append(box[2] - box[0])
    ascent, descent = font.getmetrics()
    line_h = px * 1.2
    pad = px * 0.25
    w = int(math.ceil(max(widths) + 2 * pad + 2 * stroke))
    h = int(math.ceil(line_h * len(lines) + 2 * pad))
    im = Image.new("RGBA", (max(2, w), max(2, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if st.get("bg"):
        r, g, b = (int(st["bg"][i:i + 2], 16) for i in (1, 3, 5))
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=px * 0.18, fill=(r, g, b, round(255 * float(st["bg_opacity"]))))
    fill = tuple(int(st["color"][i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    stroke_fill = tuple(int(st["stroke"][i:i + 2], 16) for i in (1, 3, 5)) + (255,) if stroke else None
    for i, line in enumerate(lines):
        lw = widths[i]
        if st["align"] == "left":
            x = pad + stroke
        elif st["align"] == "right":
            x = w - pad - stroke - lw
        else:
            x = (w - lw) / 2
        # centre the font's ascent+descent in the line box (as CSS does with line-height)
        y = pad + i * line_h + (line_h - (ascent + descent)) / 2
        box = probe.textbbox((0, 0), line or " ", font=font, stroke_width=stroke)
        d.text((x - box[0], y), line, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return im


# ------------------------------------------------------------------ the export

def _alpha_needed(tr, asset=None, fades=False):
    return bool(fades or tr.get("rotation") or float(tr.get("opacity", 1)) < 1 or (asset or {}).get("alpha"))


def _still(clip, asset, src, width, height, work, project, lut_paths, look):
    """A photo or text clip as one finished picture: scaled, graded, flipped, rotated, faded to its
    opacity and cut to the part inside the frame. Returns (png path, x, y, has alpha) or None when
    nothing of it is in the frame. Done once, so a photo costs only the overlay on each frame."""
    tr = {**TRANSFORM_DEFAULTS, **(clip.get("transform") or {})}
    if clip["type"] == "text":
        im = text_image(clip, height)
        if im is None:
            return None
    else:
        with Image.open(src) as raw:
            raw = ImageOps.exif_transpose(raw)
            raw.load()
            im = raw.convert("RGBA")
        iw, ih = im.size
        s0 = (max if tr["fit"] == "cover" else min)(width / iw, height / ih) * float(tr["scale"])
        tw, th = max(2, int(iw * s0 / 2) * 2), max(2, int(ih * s0 / 2) * 2)
        im = im.resize((tw, th), Image.LANCZOS)
        colour, sharp = grading.filters(project, clip, work, lut_paths, False)
        chain = colour + sharp + look
        if chain:  # the grade (and the look), once, by FFmpeg as for the guided page's photos
            a = im.getchannel("A")
            plain = work / f"still-{clip['id']}-in.png"
            graded = work / f"still-{clip['id']}-graded.png"
            im.convert("RGB").save(plain)
            renderer.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-i", str(plain), "-vf", ",".join(chain) + ",format=rgb24",
                          "-frames:v", "1", str(graded)], lambda: False)
            with Image.open(graded) as g:
                im = g.convert("RGBA")
            im.putalpha(a)
    if tr["flip_h"]:
        im = ImageOps.mirror(im)
    if tr["flip_v"]:
        im = ImageOps.flip(im)
    if tr["rotation"]:
        im = im.rotate(-float(tr["rotation"]), resample=Image.BICUBIC, expand=True)
    if float(tr["opacity"]) < 1:
        im.putalpha(im.getchannel("A").point(lambda v: round(v * float(tr["opacity"]))))
    w, h = im.size
    x0 = round(width / 2 + float(tr["x"]) * width - w / 2)
    y0 = round(height / 2 + float(tr["y"]) * height - h / 2)
    left, top = max(0, -x0), max(0, -y0)
    right, bottom = min(w, width - x0), min(h, height - y0)
    if right <= left or bottom <= top:
        return None
    im = im.crop((left, top, right, bottom))
    alpha = im.getchannel("A").getextrema()[0] < 255
    out = work / f"still-{clip['id']}.png"
    (im if alpha else im.convert("RGB")).save(out, compress_level=1)
    return out, x0 + left, y0 + top, alpha


def _clip_window(clip, a, b, fps):
    """The part of a clip inside [a, b): (local start, local end, where to start decoding)."""
    start, dur = float(clip["start"]), float(clip["dur"])
    la, lb = max(a, start) - start, min(b, start + dur) - start
    seek = la
    pin, pout = float(clip.get("pic_in") or 0), float(clip.get("pic_out") or 0)
    if pin and la < pin:  # a fade-in shown in this part: decode from the clip's start
        seek = 0.0
    if pout and lb > dur - pout:
        seek = min(seek, max(0.0, dur - pout))
    return la, lb, seek


def _fades(clip, seek, la, lb):
    """Alpha fades (in the clip's decoded time, which starts at `seek`)."""
    out = []
    dur = float(clip["dur"])
    pin, pout = min(float(clip.get("pic_in") or 0), dur), min(float(clip.get("pic_out") or 0), dur)
    if pin and la < pin:
        out.append(f"fade=t=in:st=0:d={pin:.3f}:alpha=1")
    if pout and lb > dur - pout:
        out.append(f"fade=t=out:st={max(0.0, dur - pout - seek):.3f}:d={pout:.3f}:alpha=1")
    return out


def _part_command(k, f0, f1, fps, width, height, layers, background, finish, enc, out):
    """FFmpeg for frames [f0, f1) of the picture: the background, then every layer, bottom first."""
    a, b = f0 / fps, f1 / fps
    frames = f1 - f0
    cmd = ["ffmpeg", "-v", "error", "-y", "-nostdin", "-f", "lavfi", "-i",
           f"color=c=0x{background[1:]}:s={width}x{height}:r={fps}:d={frames / fps + 2 / fps:.4f}"]
    graph, last, n = [], "[0:v]", 1
    for j, layer in enumerate(layers):
        clip = layer["clip"]
        start, dur = float(clip["start"]), float(clip["dur"])
        if start >= b - 1e-6 or start + dur <= a + 1e-6:
            continue
        la, lb, seek = _clip_window(clip, a, b, fps)
        offset = max(a, start) - a
        cut = la - seek
        fades = _fades(clip, seek, la, lb)
        tail = []
        if cut > 1e-4:
            tail.append(f"trim=start={cut:.4f}")
        tail.append(f"setpts=PTS-STARTPTS+{offset:.4f}/TB")
        if layer["still"]:
            png, x, y, alpha = layer["still"]
            count = max(1, int(math.ceil((lb - seek) * fps)) + 1)
            cmd += ["-i", str(png)]
            fmt = "yuva420p" if (alpha or fades) else "yuv420p"
            chain = [f"loop=loop={count - 1}:size=1:start=0", f"setpts=N/{fps}/TB", f"format={fmt}"] + fades + tail
            graph.append(f"[{n}:v]{','.join(chain)}[c{j}]")
            pos = f"x={x}:y={y}"
        else:
            tr = layer["transform"]
            speed = float(clip.get("speed") or 1)
            src_seek = float(clip.get("in") or 0) + seek * speed
            src_len = (lb - seek) * speed + 0.25
            cmd += ["-ss", f"{src_seek:.4f}", "-t", f"{src_len:.4f}", "-i", str(layer["src"])]
            fn = "max" if tr["fit"] == "cover" else "min"
            k = float(tr["scale"])
            s = f"{fn}({width}/iw\\,{height}/ih)*{k:.4f}"
            chain = list(layer["hdr"])
            chain.append(f"setpts=(PTS-STARTPTS)/{speed:.4f}" if speed != 1 else "setpts=PTS-STARTPTS")
            chain.append(f"fps={fps}")
            chain.append(f"scale=w='max(2\\,trunc(iw*{s}/2)*2)':h='max(2\\,trunc(ih*{s}/2)*2)':flags=bicubic")
            chain += layer["grade"]
            if tr["flip_h"]:
                chain.append("hflip")
            if tr["flip_v"]:
                chain.append("vflip")
            alpha = _alpha_needed(tr, layer["asset"], bool(fades))
            chain.append("format=yuva420p" if alpha else "format=yuv420p")
            if tr["rotation"]:
                r = math.radians(float(tr["rotation"]))
                chain.append(f"rotate=a={r:.6f}:ow='rotw({r:.6f})':oh='roth({r:.6f})':c=none")
            if float(tr["opacity"]) < 1:
                chain.append(f"lut=a='val*{float(tr['opacity']):.4f}'")
            chain += fades + tail
            graph.append(f"[{n}:v]{','.join(chain)}[c{j}]")
            pos = (f"x='(main_w-overlay_w)/2+{float(tr['x']) * width:.2f}':"
                   f"y='(main_h-overlay_h)/2+{float(tr['y']) * height:.2f}'")
        graph.append(f"{last}[c{j}]overlay={pos}:eof_action=pass:eval=init[b{j}]")
        last = f"[b{j}]"
        n += 1
    graph.append(f"{last}{','.join(finish + ['format=yuv420p'])}[vout]")
    cmd += ["-filter_complex", ";".join(graph), "-map", "[vout]", "-frames:v", str(frames), "-an",
            *enc, "-video_track_timescale", renderer.track_timescale(fps), str(out)]
    return cmd


def _tempo(speed):
    out, s = [], float(speed)
    while s > 2.0 + 1e-9:
        out.append("atempo=2.0")
        s /= 2.0
    while s < 0.5 - 1e-9:
        out.append("atempo=0.5")
        s /= 0.5
    if abs(s - 1.0) > 1e-6:
        out.append(f"atempo={s:.5f}")
    return out


def sounds(project) -> list:
    """Every clip that is heard: (clip, asset)."""
    tl = project.get("timeline") or {}
    tracks = {t["id"]: t for t in tl.get("tracks") or []}
    assets = {a["id"]: a for a in project.get("assets", [])}
    out = []
    for c in tl.get("clips") or []:
        t = tracks.get(c.get("track")) or {}
        a = assets.get(c.get("asset_id"))
        if c.get("type") == "text" or not sound_ok(a) or t.get("muted") or c.get("muted"):
            continue
        if float(c.get("volume", 1)) <= 0:
            continue
        out.append((c, a))
    return out


def _sound_chain(clip, label_in, label_out):
    dur, speed = float(clip["dur"]), float(clip.get("speed") or 1)
    chain = ["aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo", "asetpts=PTS-STARTPTS"]
    chain += _tempo(speed)
    chain.append(f"atrim=end={dur:.4f}")
    if abs(float(clip.get("volume", 1)) - 1) > 1e-4:
        chain.append(f"volume={float(clip['volume']):.3f}")
    fi, fo = min(float(clip.get("fade_in") or 0), dur), min(float(clip.get("fade_out") or 0), dur)
    if fi:
        chain.append(f"afade=t=in:st=0:d={fi:.3f}")
    if fo:
        chain.append(f"afade=t=out:st={max(0.0, dur - fo):.3f}:d={fo:.3f}")
    ms = round(float(clip["start"]) * 1000)
    if ms:
        chain.append(f"adelay={ms}:all=1")
    return f"{label_in}{','.join(chain)}{label_out}"


def _mix_command(items, total, out, final):
    """Mix sounds into `out`: items are (clip, path) for files, or (None, path) for an earlier mix."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-nostdin"]
    graph, labels = [], []
    for i, (clip, path) in enumerate(items):
        if clip is None:
            cmd += ["-i", str(path)]
            labels.append(f"[{i}:a]")
            continue
        speed = float(clip.get("speed") or 1)
        cmd += ["-ss", f"{float(clip.get('in') or 0):.4f}", "-t", f"{float(clip['dur']) * speed + 0.1:.4f}", "-i", str(path)]
        graph.append(_sound_chain(clip, f"[{i}:a]", f"[s{i}]"))
        labels.append(f"[s{i}]")
    tail = f"apad=whole_dur={total:.4f},atrim=end={total:.4f}"
    if final:
        tail += ",alimiter=limit=0.98:level=disabled"
    if len(labels) == 1:
        graph.append(f"{labels[0]}aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,{tail}[aout]")
    else:
        graph.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,{tail}[aout]")
    cmd += ["-filter_complex", ";".join(graph), "-map", "[aout]"]
    cmd += (["-c:a", "aac", "-b:a", "192k", "-ar", "48000"] if final else ["-c:a", "pcm_f32le", "-ar", "48000"])
    cmd.append(str(out))
    return cmd


def sound_steps(project, total, work) -> list:
    """The commands that make the finished sound (work/sound.m4a), in order."""
    heard = [(c, renderer.asset_path(a)) for c, a in sounds(project)]
    out = work / "sound.m4a"
    if not heard:
        return [["ffmpeg", "-v", "error", "-y", "-nostdin", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-t", f"{total:.4f}", "-c:a", "aac", "-b:a", "192k", str(out)]]
    steps, items = [], heard
    level = 0
    while len(items) > MIX_BATCH:
        nxt = []
        for i in range(0, len(items), MIX_BATCH):
            part = work / f"mix{level}-{i // MIX_BATCH}.wav"
            steps.append(_mix_command(items[i:i + MIX_BATCH], total, part, False))
            nxt.append((None, part))
        items, level = nxt, level + 1
    steps.append(_mix_command(items, total, out, True))
    return steps


def layers_of(project) -> list:
    """The visible clips, bottom layer first (and by start time within a track)."""
    tl = project.get("timeline") or {}
    tracks = tl.get("tracks") or []
    order = {t["id"]: i for i, t in enumerate(tracks)}
    shown = {t["id"] for t in tracks if t.get("kind") == "video" and not t.get("hidden")}
    assets = {a["id"]: a for a in project.get("assets", [])}
    out = []
    for c in tl.get("clips") or []:
        if c.get("track") not in shown:
            continue
        if c.get("type") == "text":
            if not (c.get("text") or "").strip():
                continue
        elif not picture_ok(assets.get(c.get("asset_id"))):
            continue
        out.append(c)
    out.sort(key=lambda c: (-order[c["track"]], float(c["start"])))
    return out


def render(project, options, out: Path, progress, cancelled) -> dict:
    began = time.monotonic()
    tl = project.get("timeline") or {}
    fps = renderer.export_fps(options)
    total_frames = round(duration(tl) * fps)
    if total_frames < 1:
        raise ValueError("The timeline is empty. Add a clip first.")
    total = total_frames / fps
    width, height = effects.frame_size(options["resolution"], effects.aspect_of(project))
    assets = {a["id"]: a for a in project.get("assets", [])}
    warnings = []
    encoder, enc_warning = renderer.video_encoder()
    if enc_warning:
        warnings.append(enc_warning)
    stages = effects.picture_stages(project.get("look") or "natural", project.get("effects"), width, height)
    finish = stages["vignette"] + stages["grain"] + stages["letterbox"]
    lut_paths = {}
    for lut in project.get("luts") or []:
        try:
            lut_paths[lut["id"]] = resolve_asset(lut.get("path"))
        except (ValueError, KeyError, TypeError):
            pass
    chunk_frames = max(1, round(CHUNK * fps))
    parts = [(f, min(total_frames, f + chunk_frames)) for f in range(0, total_frames, chunk_frames)]
    workers = renderer.render_workers(len(parts) + 1, width * height)
    threads = renderer.scene_threads(workers)
    enc = renderer.video_codec_args(encoder, width, height, threads, fps, options.get("quality", "standard"))
    hdr_cache = {}
    progress(3, "Preparing the free edit")
    with tempfile.TemporaryDirectory(prefix="casefile-free-") as folder:
        work = Path(folder)
        layers = []
        for clip in layers_of(project):
            if cancelled():
                raise RuntimeError("Cancelled by you. No output was published.")
            asset = assets.get(clip.get("asset_id"))
            src = None
            if clip["type"] == "media":
                src = renderer.asset_path(asset)
                if not Path(src).is_file():
                    raise ValueError(f"The file of “{asset.get('name', 'a clip')}” is missing. Import it again.")
            layer = {"clip": clip, "asset": asset, "src": src, "still": None, "hdr": [], "grade": [],
                     "transform": {**TRANSFORM_DEFAULTS, **(clip.get("transform") or {})}}
            if clip["type"] == "text" or asset["kind"] == "image":
                layer["still"] = _still(clip, asset, src, width, height, work, project, lut_paths, stages["grade"])
                if layer["still"] is None:
                    continue
            else:
                transfer = renderer.hdr_transfer(src, hdr_cache)
                if transfer:
                    if renderer.filter_available("zscale"):  # tone-mapped to SDR as on the guided page
                        layer["hdr"] = [grading.hdr_to_sdr(width, height, transfer)]
                    else:
                        warnings.append(f"“{asset.get('name')}” is HDR; this FFmpeg cannot tone-map it, so its colours may look flat.")
                colour, sharp = grading.filters(project, clip, work, lut_paths, True)
                layer["grade"] = colour + sharp + stages["grade"]
            layers.append(layer)
        steps = []
        files = []
        for k, (f0, f1) in enumerate(parts):
            path = work / f"part{k:04d}.mp4"
            files.append(path)
            steps.append([_part_command(k, f0, f1, fps, width, height, layers, tl.get("background") or "#000000",
                                        finish, enc, path)])
        audio_steps = sound_steps(project, total, work)
        prepared = time.monotonic()
        _run_parallel([audio_steps] + steps, workers, progress, cancelled, len(parts))
        rendered = time.monotonic()
        progress(92, "Joining the parts and the sound")
        listing = work / "parts.txt"
        listing.write_text("\n".join(f"file '{p.as_posix()}'" for p in files))
        tmp = out.with_name(out.stem + ".part.mp4")
        renderer.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-f", "concat", "-safe", "0", "-i", str(listing),
                      "-i", str(work / "sound.m4a"), "-map", "0:v:0", "-map", "1:a:0", "-c", "copy",
                      "-t", f"{total:.4f}", "-movflags", "+faststart", str(tmp)], cancelled)
        tmp.replace(out)
    return {
        "duration": round(total, 3),
        "resolution": options["resolution"],
        "fps": fps,
        "audio": bool(sounds(project)),
        "size": out.stat().st_size,
        "warnings": warnings,
        "free_edit": True,
        "timing": {
            **renderer.machine(),
            "workers": workers,
            "encoder": encoder,
            "total": round(time.monotonic() - began, 1),
            "prepare": round(prepared - began, 1),
            "scenes": round(rendered - prepared, 1),
            "join": round(time.monotonic() - rendered, 1),
            "sound_and_mp4": 0.0,
            "video_seconds": round(total, 2),
            "resolution": options["resolution"],
            "look": project.get("look") or "natural",
            "effects": project.get("effects") or {},
            "warnings": warnings,
            "per_scene": [],
        },
    }


def _run_parallel(jobs, workers, progress, cancelled, parts):
    """Run each job's commands (in order), `workers` jobs at a time. jobs[0] is the sound."""
    lock = threading.Lock()
    stop = threading.Event()
    stopped = lambda: stop.is_set() or cancelled()  # noqa: E731
    done = [0]  # parts of the picture done (the sound is jobs[0] and not counted)
    began = time.monotonic()

    def report():
        left = ""
        if done[0] >= 2:
            secs = (time.monotonic() - began) / done[0] * (parts - done[0])
            if secs >= 1:
                left = f" · about {int(secs // 60)} min {int(secs % 60)} s left" if secs >= 60 else f" · about {int(secs)} s left"
        progress(5 + int(85 * done[0] / max(1, parts)), f"Rendering the picture · {done[0]} of {parts} parts done"
                 + (f" · {workers} at a time" if workers > 1 else "") + left)

    def work(cmds, counted=True):
        for cmd in cmds:
            if stopped():
                raise RuntimeError("Cancelled by you. No output was published.")
            renderer.run(cmd, stopped)
        if counted:
            with lock:
                done[0] += 1
                report()

    report()
    if workers <= 1:
        for i, j in enumerate(jobs):
            work(j, i > 0)
        return
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="free") as pool:
        futures = [pool.submit(work, j, i > 0) for i, j in enumerate(jobs)]
        wait(futures, return_when=FIRST_EXCEPTION)
        first = next((f.exception() for f in futures if f.done() and f.exception()), None)
        if first:
            stop.set()
            for f in futures:
                f.cancel()
            wait(futures)
            raise first


def clip_frame(project, clip_id, t, w, grade=True) -> bytes:
    """The exact export picture (fit, HDR tone mapping, look and grade) of a clip at `t` seconds into
    it, for checking the live preview's grade (GradePanel's "Exact frame")."""
    clip = next((c for c in (project.get("timeline") or {}).get("clips") or [] if c.get("id") == clip_id), None)
    if not clip or clip.get("type") == "text":
        raise ValueError("Select a photo or video clip.")
    scene = {"id": clip["id"], "asset_id": clip.get("asset_id"), "grade": clip.get("grade") if grade else None,
             "trim_start": float(clip.get("in") or 0)}
    proj = project if grade else {**project, "grade": None}
    return renderer.graded_still(proj, scene, max(0.0, float(t)) * float(clip.get("speed") or 1), w)
