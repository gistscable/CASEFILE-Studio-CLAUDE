"""v0.6.2 Your own photos on any cinematic graphic.

A cinematic graphic's design may have photo slots of its own (a person, a place: cinematic.slots). Any graphic,
with slots or without, can also carry photos you add yourself and direct: where each one sits, how big it is, its
shape and border, when it comes in and goes, how it moves, whether it is in front of the words or behind them, and
a credit line. They are drawn by the same code for the editor's preview frames and the export (cinematic.frame),
so the preview is the export.

item["extra_photos"] = [{id, asset_id, x, y, w, aspect, fit, shape, border, rotation, opacity, layer, enter, exit,
                          motion, at, out, credit}]
  x, y      the photo's centre, as fractions of the frame (0..1)
  w         its width, as a fraction of the frame's width (0.05..1)
  aspect    auto (the photo's own) | 1:1 | 4:3 | 3:4 | 16:9 | 9:16
  at, out   seconds from the graphic's start when it comes in and goes (out None: to the end)
Only photos from the project (never searched for or made up); a photo whose file is missing is not drawn.
"""
from __future__ import annotations

import math
import re

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

MAX = 8
EXTRA = "__extra__"   # key prefix of these photos' files in cinematic.photo_files
ENTER_S = 0.45        # seconds of an entrance at speed 1
EXIT_S = 0.35
MARGIN = 1.12         # room in the picture for a slow push or pan

ASPECTS = [("auto", "The photo's own shape"), ("1:1", "Square"), ("4:3", "4:3 landscape"), ("3:4", "3:4 portrait"),
           ("16:9", "16:9 wide"), ("9:16", "9:16 tall")]
FITS = [("cover", "Fill the box (crop the edges)"), ("contain", "Whole photo (no crop)")]
SHAPES = [("rect", "Square corners"), ("rounded", "Rounded corners"), ("circle", "Circle / oval")]
BORDERS = [("none", "No border"), ("thin", "Thin white line"), ("accent", "The graphic's accent colour"),
           ("print", "Print (white border)"), ("shadow", "Soft shadow only")]
ENTERS = [("fade", "Fade in"), ("pop", "Pop in"), ("rise", "Slide up"), ("left", "Slide in from the left"),
          ("right", "Slide in from the right"), ("zoom", "Zoom in"), ("none", "Cut in")]
EXITS = [("fade", "Fade out"), ("sink", "Slide down"), ("zoom", "Shrink away"), ("none", "Cut out")]
MOTIONS = [("none", "Still"), ("push", "Slow push in"), ("pull", "Slow pull out"), ("pan-left", "Pan to the left"),
           ("pan-right", "Pan to the right")]
LAYERS = [("front", "In front of the words"), ("back", "Behind the words (over the background)")]
SPOTS = {  # quick positions (centre x, y)
    "left": (0.25, 0.5), "right": (0.75, 0.5), "centre": (0.5, 0.5), "top-left": (0.2, 0.25), "top-right": (0.8, 0.25),
    "bottom-left": (0.2, 0.75), "bottom-right": (0.8, 0.75),
}
DEFAULT = {"x": 0.75, "y": 0.5, "w": 0.3, "aspect": "auto", "fit": "cover", "shape": "rect", "border": "thin", "rotation": 0.0,
           "opacity": 1.0, "layer": "front", "enter": "fade", "exit": "fade", "motion": "none", "at": 0.0, "out": None,
           "credit": ""}


def catalog():
    """What the editor offers (MotionPanel: Your photos)."""
    return {"max": MAX, "aspects": ASPECTS, "fits": FITS, "shapes": SHAPES, "borders": BORDERS, "enters": ENTERS,
            "exits": EXITS, "motions": MOTIONS, "layers": LAYERS, "spots": SPOTS, "default": DEFAULT}


def _num(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(x):
        return default
    return min(hi, max(lo, x))


def _pick(v, options, default):
    keys = [k for k, _ in options]
    return v if v in keys else default


def normalise(value, image_assets=None):
    """The photos as stored: a list (at most MAX) of checked entries; [] when none."""
    if not isinstance(value, list):
        return []
    out, seen = [], set()
    for i, p in enumerate(value[:MAX]):
        if not isinstance(p, dict):
            continue
        aid = str(p.get("asset_id") or "")[:40]
        if not aid or (image_assets is not None and aid not in image_assets):
            continue
        pid = re.sub(r"[^\w-]", "", str(p.get("id") or ""))[:24] or f"ph{i + 1}"
        while pid in seen:
            pid += "x"
        seen.add(pid)
        at = round(_num(p.get("at"), 0.0, 600.0, 0.0), 3)
        end = p.get("out")
        end = None if end is None or end == "" else round(_num(end, at + 0.3, 600.0, at + 0.3), 3)
        out.append({
            "id": pid, "asset_id": aid,
            "x": round(_num(p.get("x"), 0.0, 1.0, DEFAULT["x"]), 4),
            "y": round(_num(p.get("y"), 0.0, 1.0, DEFAULT["y"]), 4),
            "w": round(_num(p.get("w"), 0.05, 1.0, DEFAULT["w"]), 4),
            "aspect": _pick(p.get("aspect"), ASPECTS, "auto"),
            "fit": _pick(p.get("fit"), FITS, "cover"),
            "shape": _pick(p.get("shape"), SHAPES, "rect"),
            "border": _pick(p.get("border"), BORDERS, "thin"),
            "rotation": round(_num(p.get("rotation"), -30.0, 30.0, 0.0), 1),
            "opacity": round(_num(p.get("opacity"), 0.1, 1.0, 1.0), 2),
            "layer": _pick(p.get("layer"), LAYERS, "front"),
            "enter": _pick(p.get("enter"), ENTERS, "fade"),
            "exit": _pick(p.get("exit"), EXITS, "fade"),
            "motion": _pick(p.get("motion"), MOTIONS, "none"),
            "at": at, "out": end,
            "credit": re.sub(r"\s+", " ", str(p.get("credit") or "")).strip()[:100],
        })
    return out


# ---------------------------------------------------------------- drawing (at the 1920x1080 composition)

def _ratio(aspect, im):
    if aspect == "auto":
        return im.height / max(1, im.width)
    a, b = aspect.split(":")
    return float(b) / float(a)


def _mask(size, shape):
    w, h = size
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    if shape == "circle":
        d.ellipse((0, 0, w - 1, h - 1), fill=255)
    elif shape == "rounded":
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=max(2, round(min(w, h) * 0.07)), fill=255)
    else:
        m.paste(255, (0, 0, w, h))
    return m


def prepare(entries, files, theme, W, H):
    """The photos ready to draw: each picture loaded once, fitted to its box (with room to move)."""
    out = []
    for p in entries or []:
        f = (files or {}).get(EXTRA + p["id"])
        if not f:
            continue
        try:
            with Image.open(f["file"]) as src:
                im = ImageOps.exif_transpose(src).convert("RGB")
        except OSError:
            continue
        bw = max(8, round(p["w"] * W))
        bh = max(8, min(round(H * 1.2), round(bw * _ratio(p["aspect"], im))))
        if p["fit"] == "contain" and p["aspect"] != "auto":  # the whole photo inside the box: the box takes its shape
            r = im.height / max(1, im.width)
            if r > bh / bw:
                bw = max(8, round(bh / r))
            else:
                bh = max(8, round(bw * r))
        m = MARGIN if p["motion"] != "none" else 1.0
        pic = ImageOps.fit(im, (round(bw * m), round(bh * m)), Image.LANCZOS)
        accent = theme.c("accent") if theme is not None else (224, 180, 80, 255)
        font = getattr(theme, "body", None) or "body"
        out.append({**p, "pic": pic, "box": (bw, bh), "mask": _mask((bw, bh), p["shape"]), "accent": accent,
                    "font": font, "static": None})
    return out


def _framed(p, crop):
    """The photo in its shape with its border (RGBA, its border and shadow included)."""
    bw, bh = p["box"]
    body = crop.convert("RGBA")
    body.putalpha(p["mask"])
    border = p["border"]
    if border == "print":
        pad = max(6, round(bw * 0.045))
        bottom = pad * (3 if p["credit"] else 1)
        card = Image.new("RGBA", (bw + 2 * pad, bh + pad + bottom), (0, 0, 0, 0))
        cm = _mask(card.size, "rounded" if p["shape"] != "rect" else "rect")
        white = Image.new("RGBA", card.size, (246, 244, 238, 255))
        card.paste(white, (0, 0), cm)
        card.alpha_composite(body, (pad, pad))
        out = card
        inner = (pad, pad)
    else:
        line = {"thin": max(2, round(bw * 0.006)), "accent": max(3, round(bw * 0.012))}.get(border, 0)
        below = _credit_h(p) if p["credit"] else 0
        out = Image.new("RGBA", (bw + 2 * line, bh + 2 * line + below), (0, 0, 0, 0))
        if line:
            colour = (240, 240, 236, 255) if border == "thin" else tuple(p["accent"][:3]) + (255,)
            ring = _mask((bw + 2 * line, bh + 2 * line), p["shape"])
            out.paste(Image.new("RGBA", ring.size, colour), (0, 0), ring)
        out.alpha_composite(body, (line, line))
        inner = (line, line)
    if p["credit"]:
        _credit(out, p, inner)
    if border in ("print", "shadow", "thin", "accent"):
        out = _shadow(out, strong=border == "shadow")
    if p["rotation"]:
        out = out.rotate(-p["rotation"], resample=Image.BICUBIC, expand=True)
    if p["opacity"] < 0.999:
        a = out.getchannel("A").point(lambda v: int(round(v * p["opacity"])))
        out.putalpha(a)
    return out


def _credit_size(p):
    return max(14, round(p["box"][0] * 0.05))


def _credit_h(p):
    return _credit_size(p) + 18


def _credit(card, p, inner):
    """The credit line: in the print's bottom border, or on a dark label under the photo."""
    from cinegfx import draw as D
    bw, bh = p["box"]
    size = _credit_size(p)
    try:
        font = D.font(p.get("font") or "body", size)
    except Exception:  # noqa: BLE001 - a font that cannot be read: the default one
        try:
            font = D.font("body", size)
        except Exception:  # noqa: BLE001
            return
    d = ImageDraw.Draw(card)
    text = p["credit"]
    room = bw - 16
    while len(text) > 1 and d.textlength(text, font=font) > room:
        text = text[:-2].rstrip() + "…"
    if p["border"] == "print":
        y = inner[1] + bh + max(2, (card.height - inner[1] - bh - size) // 2 - 2)
        d.text((inner[0] + 2, y), text, font=font, fill=(46, 46, 50, 255))
        return
    w = round(d.textlength(text, font=font)) + 16
    y = card.height - size - 14
    x = inner[0] if p["shape"] != "circle" else max(0, (card.width - w) // 2)
    d.rounded_rectangle((x, y, x + w, y + size + 10), radius=4, fill=(10, 10, 12, 190))
    d.text((x + 8, y + 4), text, font=font, fill=(240, 240, 236, 255))


def _shadow(im, strong=False):
    r = max(4, round(min(im.size) * (0.05 if strong else 0.03)))
    out = Image.new("RGBA", (im.width + 4 * r, im.height + 4 * r), (0, 0, 0, 0))
    a = im.getchannel("A").point(lambda v: int(v * (0.65 if strong else 0.45)))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 255))
    sh.putalpha(a)
    out.alpha_composite(sh, (2 * r, 2 * r + r // 2))
    out = out.filter(ImageFilter.GaussianBlur(r))
    out.alpha_composite(im, (2 * r, 2 * r))
    return out


def _ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def _back(x):
    x = min(1.0, max(0.0, x))
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def _crop(p, t, total):
    """The part of the picture shown at t (its slow push, pull or pan)."""
    pic = p["pic"]
    bw, bh = p["box"]
    if p["motion"] == "none":
        return pic if pic.size == (bw, bh) else pic.resize((bw, bh), Image.LANCZOS)
    start, end = p["at"], p["out"] if p["out"] is not None else total
    k = min(1.0, max(0.0, (t - start) / max(0.5, end - start)))
    pw, ph = pic.size
    if p["motion"] in ("push", "pull"):
        z = (1.0 + (MARGIN - 1) * k) if p["motion"] == "push" else (MARGIN - (MARGIN - 1) * k)
        cw, ch = pw / z, ph / z
        box = ((pw - cw) / 2, (ph - ch) / 2, (pw + cw) / 2, (ph + ch) / 2)
    else:
        cw, ch = pw / MARGIN, ph / MARGIN
        x0 = (pw - cw) * (1 - k if p["motion"] == "pan-left" else k)
        box = (x0, (ph - ch) / 2, x0 + cw, (ph + ch) / 2)
    return pic.resize((bw, bh), Image.BILINEAR, box=box)


def draw(canvas, photos, t, total, layer, W, H):
    """Draw the photos of `layer` that are on screen at t (seconds from the graphic's start) onto canvas."""
    for p in photos or []:
        if p["layer"] != layer:
            continue
        start = p["at"]
        end = min(total, p["out"]) if p["out"] is not None else total
        if not (start <= t < end):
            continue
        if p["motion"] == "none":
            if p["static"] is None:
                p["static"] = _framed(p, _crop(p, t, total))
            im = p["static"]
        else:
            im = _framed(p, _crop(p, t, total))
        k_in = (t - start) / ENTER_S if p["enter"] != "none" else 1.0
        k_out = (end - t) / EXIT_S if (p["exit"] != "none" and p["out"] is not None) else 1.0
        alpha, scale, dx, dy = 1.0, 1.0, 0.0, 0.0
        if k_in < 1:
            e = _ease(k_in)
            alpha = e
            if p["enter"] == "pop":
                scale = 0.6 + 0.4 * _back(k_in)
            elif p["enter"] == "zoom":
                scale = 1.18 - 0.18 * e
            elif p["enter"] == "rise":
                dy = 0.06 * H * (1 - e)
            elif p["enter"] in ("left", "right"):
                dx = (-1 if p["enter"] == "left" else 1) * 0.22 * W * (1 - e)
        if k_out < 1:
            e = _ease(k_out)
            alpha = min(alpha, e)
            if p["exit"] == "sink":
                dy += 0.06 * H * (1 - e)
            elif p["exit"] == "zoom":
                scale *= 0.85 + 0.15 * e
        if alpha <= 0.003:
            continue
        if scale != 1.0:
            im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.BILINEAR)
        if alpha < 0.999:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v: int(round(v * alpha))))
        cx, cy = p["x"] * W + dx, p["y"] * H + dy
        x0, y0 = round(cx - im.width / 2), round(cy - im.height / 2)
        _paste(canvas, im, x0, y0)


def _paste(canvas, im, x0, y0):
    """alpha_composite that may go past the frame's edges (a photo half off screen, or sliding in)."""
    W, H = canvas.size
    l, t = max(0, x0), max(0, y0)
    r, b = min(W, x0 + im.width), min(H, y0 + im.height)
    if r <= l or b <= t:
        return
    part = im.crop((l - x0, t - y0, r - x0, b - y0))
    canvas.alpha_composite(part, (l, t))
