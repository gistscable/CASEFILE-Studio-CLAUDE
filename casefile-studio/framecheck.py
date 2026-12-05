"""v0.4.96 Visual protection: what a cinematic graphic would cover on the screen, before it is placed.

A graphic over the footage (see-through or made smaller beside it) must not sit on what matters in the picture.
This reads, for the graphic's time on the timeline:

  * faces in the footage under it (frames sampled from your own clips, the same frame the export shows, found by
    the small face model in models/face-rfb320.onnx with onnxruntime; optional: without it faces are not checked
    and the result says so),
  * your logo (watermark spots), name cards and captions (drawn on top of the graphics in the export: they would
    run into its text),
  * stickers and text you placed (drawn under the graphics: a graphic would hide them).

and where the graphic's own drawing is (the inked area of its layout at its settled moments, at its size and
place). `hits` says what the two share. presentation.propose_one uses it to move the graphic to the free side, to
full screen, or to the next pause after a name card. Nothing is changed here, and nothing is guessed: a frame that
cannot be read is skipped (and said so).
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import threading
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageOps

import motion

HERE = Path(__file__).resolve().parent
MODEL = Path(os.environ.get("CASEFILE_FACE_MODEL") or HERE / "models" / "face-rfb320.onnx")
GRID = (48, 27)          # the screen in cells (40 px at 1920x1080)
FACE_SCORE = 0.72        # a face the model is this sure of
FACE_SHARE = 0.01        # a face counts as covered when the graphic inks any of its box (faces are never covered)
ZONE_SHARE = 0.10        # ... a logo, name card, caption band or sticker: this share of its box
SAMPLES = 3              # frames read under one graphic (start, middle, end of its time)
CAPTION_BAND = (0.06, 0.80, 0.94, 0.95)   # x0, y0, x1, y1 of the captions (bottom centre), as a share of the frame
CARD_BOX = (0.03, 0.10, 0.48, 0.02)       # name card: x0, height above its baseline, x1, below it

_LOCK = threading.Lock()
_SESSION = {"s": None, "why": None}
_FACES: "OrderedDict[str, list]" = OrderedDict()


# ====================================================================== faces

def _session():
    with _LOCK:
        if _SESSION["s"] is not None or _SESSION["why"] is not None:
            return _SESSION["s"]
        try:
            import onnxruntime as ort
        except ImportError:
            _SESSION["why"] = "the face finder (onnxruntime) is not installed"
            return None
        if not MODEL.exists():
            _SESSION["why"] = f"the face model is missing ({MODEL.name})"
            return None
        try:
            so = ort.SessionOptions()
            so.log_severity_level = 3  # the model lists its weights as inputs: hundreds of harmless warnings
            so.intra_op_num_threads = 1
            _SESSION["s"] = ort.InferenceSession(str(MODEL), sess_options=so, providers=["CPUExecutionProvider"])
        except Exception as e:  # noqa: BLE001 - any failure to load means: faces are not checked
            _SESSION["why"] = f"the face model could not be loaded ({type(e).__name__})"
        return _SESSION["s"]


def available():
    return _session() is not None


def unavailable_reason():
    _session()
    return _SESSION["why"] or ""


def _nms(boxes, iou=0.3):
    out = []
    for b in sorted(boxes, key=lambda b: -b[4]):
        if all(_iou(b, k) < iou for k in out):
            out.append(b)
    return out


def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u > 0 else 0.0


def faces(im: Image.Image, score=FACE_SCORE):
    """Faces in a picture: [(x0, y0, x1, y1, score)] as shares of its width and height; [] when none (or no model)."""
    s = _session()
    if s is None:
        return []
    import numpy as np
    x = np.asarray(im.convert("RGB").resize((320, 240), Image.BILINEAR), dtype=np.float32)
    x = ((x - 127.0) / 128.0).transpose(2, 0, 1)[None]
    sc, bx = s.run(None, {s.get_inputs()[0].name: x})
    keep = sc[0, :, 1] >= score
    found = [(float(max(0, b[0])), float(max(0, b[1])), float(min(1, b[2])), float(min(1, b[3])), float(p))
             for b, p in zip(bx[0][keep], sc[0, :, 1][keep]) if b[2] > b[0] and b[3] > b[1]]
    return _nms(found)


def _frame_of(path, sec):
    """The picture of a video at `sec` (or the photo itself), small: what the face finder reads."""
    if sec is None:
        with Image.open(path) as src:
            return ImageOps.exif_transpose(src).convert("RGB")
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0.0, sec):.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=640:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=30)
    if r.returncode != 0 or not r.stdout:
        raise OSError("the frame could not be read")
    import io
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def faces_on_screen(project, t, asset_path, W=1920, H=1080):
    """Faces in the footage the timeline shows at `t`, as shares of the export frame (the picture fills the frame
    the way the export fits it). None: there is no footage there, or it could not be read."""
    src = motion.footage_at(project, t)
    if not src:
        return None
    a, sec = src
    try:
        path = Path(asset_path(a))
        st = path.stat()
    except (OSError, ValueError, KeyError, TypeError):
        return None
    key = hashlib.sha1(f"{path}|{st.st_size}|{st.st_mtime_ns}|{sec}|{W}x{H}|{MODEL.name}".encode()).hexdigest()
    with _LOCK:
        if key in _FACES:
            _FACES.move_to_end(key)
            return list(_FACES[key])
    try:
        im = _frame_of(path, sec)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    # the export fills the frame (cropping the overflow, centred): the same crop here, so the boxes are on screen
    iw, ih = im.size
    s = max(W / iw, H / ih)
    cw, ch = W / s, H / s
    x0, y0 = (iw - cw) / 2, (ih - ch) / 2
    view = im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch)))
    found = faces(view)
    with _LOCK:
        _FACES[key] = found
        while len(_FACES) > 512:
            _FACES.popitem(last=False)
    return list(found)


# ====================================================================== the graphic's own drawing

def ink(item, files=None, place=None, background=None):
    """The cells of the screen (GRID) the graphic draws on once settled: a set of (cx, cy). `place`: a look's
    place {scale, x, y} (None: as the item has it); `background`: what is under it (only its own screen is opaque)."""
    import cinematic
    from cinegfx import draw as D, look as L
    if background == "own":
        return {(x, y) for x in range(GRID[0]) for y in range(GRID[1])}
    g = cinematic.build(item, files)
    pl = place if place is not None else ((item.get("style") or {}).get("type") or {}).get("place")
    sc, dx, dy = L.placement(pl, D.W, D.H) if pl else (1.0, 0, 0)
    total = cinematic.full_frames(item) / cinematic.FPS
    out_t = getattr(g, "out", total - 0.4)
    times = sorted({max(0.0, out_t * 0.6), max(0.0, out_t - 0.1)})
    cells = set()
    saved = D.RECORD
    D.RECORD = None
    try:
        for t in times:
            layer = Image.new("RGBA", (D.W, D.H), (0, 0, 0, 0))
            g.draw(layer, t)
            a = layer.getchannel("A").resize(GRID, Image.BOX)
            px = a.load()
            for cx in range(GRID[0]):
                for cy in range(GRID[1]):
                    if px[cx, cy] > 24:  # some ink in the cell (thin type still counts)
                        X = (cx + 0.5) / GRID[0] * D.W * sc + dx
                        Y = (cy + 0.5) / GRID[1] * D.H * sc + dy
                        cells.add((int(X / D.W * GRID[0]), int(Y / D.H * GRID[1])))
    finally:
        D.RECORD = saved
    return {c for c in cells if 0 <= c[0] < GRID[0] and 0 <= c[1] < GRID[1]}


def _covered(cells, box):
    """The share of `box` (x0, y0, x1, y1 as shares of the frame) the cells cover."""
    x0, y0, x1, y1 = box[:4]
    cx0, cy0 = int(x0 * GRID[0]), int(y0 * GRID[1])
    cx1, cy1 = max(cx0 + 1, int(-(-x1 * GRID[0] // 1))), max(cy0 + 1, int(-(-y1 * GRID[1] // 1)))
    inside = [(x, y) for x in range(cx0, min(GRID[0], cx1)) for y in range(cy0, min(GRID[1], cy1))]
    return sum(1 for c in inside if c in cells) / max(1, len(inside))


# ====================================================================== what else is on the screen

def zones(project, start, end, item=None, W=1920, H=1080, asset_path=None):
    """[{kind, label, box, t0, t1, over}] on screen between start and end: the logo, name cards, captions (when this
    graphic keeps them), your stickers. `over`: drawn over the graphic (True) or under it (False)."""
    out = []
    try:
        import watermark
        wm = watermark.active(project)
    except (ImportError, KeyError, ValueError, TypeError):
        wm = None
    if wm:
        iw = ih = 1
        if asset_path:
            a = next((x for x in project.get("assets") or [] if x.get("id") == wm.get("asset_id")), None)
            try:
                with Image.open(asset_path(a)) as im:
                    iw, ih = im.size
            except (OSError, ValueError, KeyError, TypeError):
                pass
        for pos, size, _op in watermark.spots(wm):
            x, y, w, h = watermark.box(W, H, iw, ih, pos, size)
            out.append({"kind": "logo", "label": "your logo", "box": (x / W, y / H, (x + w) / W, (y + h) / H),
                        "t0": start, "t1": end, "over": True})
    import effects
    cards = effects.effective_lower_thirds(project)
    scenes = project.get("scenes") or []
    offsets, _ = motion.scene_offsets(scenes)
    for i, card in cards.items():
        if i >= len(scenes):
            continue
        dur = float(scenes[i].get("duration") or 0)
        c1 = offsets[i] + min(dur, effects.LT["seconds"])
        c0 = offsets[i] + min(0.3, min(dur, effects.LT["seconds"]) / 4)
        if c0 < end and c1 > start:
            base = 1 - effects.lower_third_bottom(W, H)
            out.append({"kind": "name", "label": f"the name card of {card.get('name') or 'a speaker'}",
                        "box": (CARD_BOX[0], base - CARD_BOX[1], CARD_BOX[2], min(1.0, base + CARD_BOX[3])),
                        "t0": c0, "t1": c1, "over": True})
    if item is not None and not item.get("hide_captions", True):
        out.append({"kind": "captions", "label": "the captions", "box": CAPTION_BAND, "t0": start, "t1": end, "over": True})
    try:
        import stickers
        sts = stickers.normalise(project.get("stickers"))
    except (ImportError, KeyError, ValueError, TypeError):
        sts = []
    for s in sts:
        s0, s1 = s["start"], s["start"] + s["length"]
        if s0 < end and s1 > start:
            hw = s["size"] / 2
            hh = hw * W / H * 0.5
            out.append({"kind": "sticker", "label": "a sticker or text you placed",
                        "box": (max(0, s["x"] - hw), max(0, s["y"] - hh), min(1, s["x"] + hw), min(1, s["y"] + hh)),
                        "t0": s0, "t1": s1, "over": False})
    return out


def check(project, item, look=None, files=None, asset_path=None, faces_too=True):
    """What the graphic would cover with `look` (its own look by default):
    {hits: [{kind, label, at, over}], faces_checked: bool, note}. `at`: the timeline second it happens."""
    start, end = float(item["start"]), float(item["end"])
    lk = look if look is not None else (item.get("look") or {})
    bg = lk.get("background") or (item.get("style") or {}).get("background") or "own"
    cells = ink(item, files, place=lk.get("place") if "place" in lk else None, background="own" if bg == "own" else None)
    hits = []
    for z in zones(project, start, end, item, asset_path=asset_path):
        if not z["over"] and bg == "own":
            continue  # under a full-screen graphic: hidden by design (it was placed there to be covered)
        if _covered(cells, z["box"]) >= ZONE_SHARE:
            hits.append({"kind": z["kind"], "label": z["label"], "at": round(max(start, z["t0"]), 3), "until": round(z["t1"], 3),
                         "over": z["over"]})
    checked, note = False, ""
    if faces_too and bg != "own" and asset_path is not None:
        if available():
            checked = True
            n = max(1, SAMPLES)
            span = max(0.0, end - start - 0.4)
            for k in range(n):
                t = start + 0.2 + span * (k / max(1, n - 1))
                fs = faces_on_screen(project, t, asset_path)
                if not fs:
                    continue
                if any(_covered(cells, f) >= FACE_SHARE for f in fs):
                    hits.append({"kind": "face", "label": "a face in the footage", "at": round(t, 3), "until": round(t, 3), "over": False})
                    break
        else:
            note = f"Faces were not checked: {unavailable_reason()}."
    return {"hits": hits, "faces_checked": checked, "note": note}
