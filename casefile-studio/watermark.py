"""Logo watermark (v0.4.36): your logo in a corner, the middle of an edge, or
the centre, burned into the export.

The default is YouTube's own: bottom right, 150 px wide at 1080p (the size of
YouTube's 150x150 branding watermark). `size` is the logo's width as a share
of the frame's short side, so it looks the same in 16:9 and 9:16; a tall logo
is capped at that height. Same numbers as web/src/watermark.js.

v0.4.90: the logo can sit in several of the nine spots at once (`positions`;
`position` is the first of them, as older projects have it). The centre spot has
its own size (`center_size`, up to 0.9 of the short side, much bigger than the
corners and edges) and its own opacity (`center_opacity`), so a big logo in the
middle can stay see-through. Every picked spot also has its own opacity
(`opacities`, by spot); a spot without one uses `opacity` (`center_opacity` for
the centre)."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image

import effects

SPEC = effects.SPEC["watermark"]
D = SPEC["defaults"]
POSITIONS = SPEC["positions"]


def normalise(value, images=None):
    v = value if isinstance(value, dict) else {}
    out = dict(D)
    out["enabled"] = v.get("enabled") is True
    if v.get("asset_id") and (images is None or v["asset_id"] in images):
        out["asset_id"] = str(v["asset_id"])
    out["position"] = v.get("position") if v.get("position") in POSITIONS else D["position"]
    picked = v.get("positions") if isinstance(v.get("positions"), list) else []
    picked = [p for p in POSITIONS if p in picked]  # the nine spots' own order, each once
    out["positions"] = picked or [out["position"]]
    out["position"] = out["positions"][0]
    for k in ("size", "opacity", "center_size", "center_opacity"):
        try:
            lo, hi = SPEC["limits"][k]
            n = float(v.get(k, out[k]))
            if math.isfinite(n):
                out[k] = round(min(hi, max(lo, n)), 3)
        except (TypeError, ValueError):
            pass
    # v0.4.90 each picked spot's own opacity (the centre may go fainter than the corners)
    given = v.get("opacities") if isinstance(v.get("opacities"), dict) else {}
    out["opacities"] = {}
    for p in out["positions"]:
        key = "center_opacity" if p == "center" else "opacity"
        lo, hi = SPEC["limits"][key]
        try:
            n = float(given.get(p, out[key]))
        except (TypeError, ValueError):
            n = out[key]
        out["opacities"][p] = round(min(hi, max(lo, n if math.isfinite(n) else out[key])), 3)
    return out


def box(frame_w, frame_h, img_w, img_h, position, size):
    """(x, y, w, h) of the logo in the frame."""
    short = min(frame_w, frame_h)
    w = short * size
    h = w * img_h / max(1, img_w)
    if h > short * size:
        h = short * size
        w = h * img_w / max(1, img_h)
    m = short * SPEC["margin"]
    row, _, col = position.partition("-") if "-" in position else ("middle", "", "center")
    if position == "center":
        row, col = "middle", "center"
    x = {"left": m, "center": (frame_w - w) / 2, "right": frame_w - m - w}[col]
    y = {"top": m, "middle": (frame_h - h) / 2, "bottom": frame_h - m - h}[row]
    return round(x), round(y), max(1, round(w)), max(1, round(h))


def spots(w):
    """[(position, size, opacity)] for every spot the logo is in (the centre with its own size; each spot its own opacity)."""
    op = w.get("opacities") or {}
    return [(p, w["center_size"] if p == "center" else w["size"], op.get(p, w["center_opacity"] if p == "center" else w["opacity"]))
            for p in w["positions"]]


def active(project):
    w = normalise(project.get("watermark"))
    if not w["enabled"] or not w["asset_id"]:
        return None
    return next((a for a in project.get("assets", []) if a.get("id") == w["asset_id"] and a.get("kind") == "image"), None) and w


def layer(project, logo_path, width, height, out_path):
    """A full-frame transparent PNG with the logo placed; overlaid by ffmpeg."""
    w = normalise(project.get("watermark"))
    with Image.open(logo_path) as im:
        logo = im.convert("RGBA")
    frame = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for position, size, opacity in spots(w):  # v0.4.90 every spot you picked
        x, y, lw, lh = box(width, height, logo.width, logo.height, position, size)
        one = logo.resize((lw, lh), Image.LANCZOS)
        one.putalpha(one.getchannel("A").point(lambda v, o=opacity: round(v * o)))
        frame.alpha_composite(one, (x, y))
    out_path = Path(out_path)
    frame.save(out_path)
    return out_path
