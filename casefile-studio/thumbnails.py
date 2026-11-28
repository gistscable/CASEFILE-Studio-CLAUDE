"""v0.4.84 Thumbnail templates: one per documentary niche (niches.py `thumbnail`), 1280 x 720 PNG.

What goes in is only ever yours: one photo (or a still of one of your clips) from this project's own media
and the words you type (the headline defaults to the project title). Nothing is generated, fetched or
invented: no stock faces, no made-up numbers, no fake "breaking" claims. Without a photo the template
draws its own plain colour background.

Each template is a layout: how the photo is placed and toned (cover, desaturated, sepia, duotone ...),
a panel or gradient so the words read, and the headline + kicker in that niche's type. Drawn with Pillow
and NumPy (no blur, no new packages), the same for the editor's preview and the download.

`project["thumbnail_design"] = {template, asset_id, t, lines: [headline, kicker]}` keeps your choices
(only what you set; normalise() makes it safe).
"""
from __future__ import annotations

import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import texttemplates as TT

W, H = 1280, 720
LINE_MAX = 80  # characters per line you type

TEMPLATES = [
    {"id": "case", "label": "Case file", "niche": "truecrime", "about": "Your photo in muted tones, a yellow tag and a bold condensed headline."},
    {"id": "matchday", "label": "Matchday", "niche": "football", "about": "Your photo beside a dark diagonal panel with a green stripe."},
    {"id": "fightnight", "label": "Fight night", "niche": "boxing", "about": "Your photo with a red-black fade and a huge headline."},
    {"id": "arena", "label": "Arena", "niche": "wrestling", "about": "Your photo in purple shadows, a gold outlined headline."},
    {"id": "spotlight", "label": "Spotlight", "niche": "entertainment", "about": "Your photo with a magenta glow and a pink kicker."},
    {"id": "archive", "label": "Archive", "niche": "history", "about": "Your photo in sepia on a paper frame, a serif headline."},
    {"id": "ticker", "label": "Ticker", "niche": "business", "about": "A clean navy panel beside your photo, a green accent."},
    {"id": "mind", "label": "Mind", "niche": "psychology", "about": "Your photo in a cold duotone with a thin circle."},
    {"id": "light", "label": "Light", "niche": "faith", "about": "Your photo in warm light, a serif headline."},
    {"id": "clean", "label": "Clean", "niche": "general", "about": "Your photo full frame, a dark fade and a bold headline."},
]
BY_ID = {t["id"]: t for t in TEMPLATES}
DEFAULT = "clean"


def catalog():
    return {"size": [W, H], "default": DEFAULT, "templates": [dict(t) for t in TEMPLATES]}


def clean_line(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:LINE_MAX]


def normalise(value, asset_ids=None):
    """The saved design, safe: a known template, one of the project's pictures (or none), two lines."""
    v = value if isinstance(value, dict) else {}
    out = {"template": v.get("template") if v.get("template") in BY_ID else None}
    aid = str(v.get("asset_id") or "")[:64]
    out["asset_id"] = aid if aid and (asset_ids is None or aid in asset_ids) else None
    try:
        t = float(v.get("t") or 0)
        out["t"] = round(max(0.0, min(36000.0, t)), 2) if math.isfinite(t) else 0.0
    except (TypeError, ValueError):
        out["t"] = 0.0
    lines = v.get("lines") if isinstance(v.get("lines"), list) else []
    out["lines"] = [clean_line(x) for x in lines[:2]]
    return out


# ====================================================================== the photo

def photo_of(asset, path, t=0.0, cache=None):
    """Your picture as RGB: the image itself, or the still of your clip at `t` seconds (cached)."""
    if asset.get("kind") == "image":
        with Image.open(path) as im:
            return ImageOps.exif_transpose(im).convert("RGB")
    if asset.get("kind") != "video":
        raise ValueError("Choose one of this project's photos or clips.")
    cache = Path(cache) if cache else Path(path).parent
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / f"{re.sub(r'[^A-Za-z0-9_-]', '', str(asset.get('id')))}-{int(round(t * 10))}.jpg"
    if not f.is_file():
        from cinegfx.timing import ffbin
        r = subprocess.run([ffbin(), "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                            "-vf", "scale='min(1920,iw)':-2", "-q:v", "3", str(f)], capture_output=True)
        if r.returncode or not f.is_file():
            raise ValueError("No picture at that time in this clip.")
    with Image.open(f) as im:
        return im.convert("RGB")


def _cover(im, w, h, focus_x=0.5):
    """`im` scaled to fill w x h and cropped (centred, or towards focus_x horizontally)."""
    s = max(w / im.width, h / im.height)
    nw, nh = max(w, round(im.width * s)), max(h, round(im.height * s))
    im = im.resize((nw, nh), Image.LANCZOS)
    x = round((nw - w) * focus_x)
    y = round((nh - h) * 0.4)
    return im.crop((x, y, x + w, y + h))


def _a(im):
    return np.asarray(im.convert("RGB")).astype(np.float32) / 255


def _img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def _grey(a):
    return (a @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]


def _tone(a, kind):
    g = _grey(a)
    if kind == "muted":
        return a * 0.35 + g * 0.65
    if kind == "contrast":
        return np.clip((a - 0.5) * 1.25 + 0.5, 0, 1)
    if kind == "purple":
        return np.clip(a * 0.85 + (1 - g) * np.array([0.12, 0.0, 0.18]) * 0.6, 0, 1)
    if kind == "warm":
        return np.clip(a * np.array([1.06, 1.0, 0.88]) + 0.02, 0, 1)
    if kind == "sepia":
        return np.clip(g * np.array([1.07, 0.9, 0.68]) * 1.05, 0, 1)
    if kind == "duotone":
        lo, hi = np.array([0.03, 0.06, 0.16]), np.array([0.62, 0.8, 1.0])
        return lo + (hi - lo) * g
    return a


def _hgrad(w, h, stops):
    """Alpha (0..1) across x through (position, alpha) stops."""
    xs, ys = zip(*stops)
    return np.broadcast_to(np.interp(np.linspace(0, 1, w), xs, ys)[None, :, None], (h, w, 1))


def _vgrad(w, h, stops):
    xs, ys = zip(*stops)
    return np.broadcast_to(np.interp(np.linspace(0, 1, h), xs, ys)[:, None, None], (h, w, 1))


def _mix(a, colour, alpha):
    return a * (1 - alpha) + np.array(colour, np.float32) / 255 * alpha


# ====================================================================== the words

def _wrap(text, font, max_w, max_lines):
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if font.getlength(nxt) <= max_w or not cur:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if any(font.getlength(ln) > max_w for ln in lines):
        return None  # a single word wider than the column: try a smaller size
    return lines if len(lines) <= max_lines else None


def _fit(text, name, size, max_w, max_lines, min_size=40, max_h=None, lead=1.0):
    """The largest font (from `size` px down) at which `text` wraps into `max_lines` lines of `max_w` px
    (and, with `max_h`, the lines stay within that height)."""
    s = size
    while s >= min_size:
        f = TT._font(name, s)
        lines = _wrap(text, f, max_w, max_lines)
        if lines and (max_h is None or f.size * lead * len(lines) <= max_h):
            return f, lines
        s = int(s * 0.92)
    f = TT._font(name, min_size)
    lines = _wrap(text, f, max_w, 99) or text.split() or [text]
    return f, lines[:max_lines]


def _block(d, x, y, text, name, size, colour, max_w, max_lines=3, anchor="l", lead=0.98, stroke=0, stroke_fill=None, bottom=False, max_h=None):
    """A wrapped headline from (x, y) (its top; or its bottom with bottom=True); returns (top, bottom) in px."""
    if not text:
        return y, y
    f, lines = _fit(text, name, size, max_w, max_lines, max_h=max_h, lead=lead)
    step = f.size * lead
    top = y - step * len(lines) if bottom else y
    ink = top + step * len(lines)
    for i, ln in enumerate(lines):
        yy = top + step * i
        xx = x if anchor == "l" else x - f.getlength(ln) / 2
        d.text((xx, yy), ln, font=f, fill=colour, stroke_width=stroke, stroke_fill=stroke_fill)
        if i == len(lines) - 1:  # where the ink really ends (descenders), so rules below never touch it
            ink = max(ink, d.textbbox((xx, yy), ln, font=f, stroke_width=stroke)[3])
    return top, ink


def _tag(d, x, y, text, name, size, fg, bg, pad=(18, 10), radius=6):
    """A filled label; returns its width."""
    if not text:
        return 0
    f = TT._font(name, size)
    tw = f.getlength(text)
    bx = d.textbbox((0, 0), text, font=f)
    h = bx[3] - bx[1]
    d.rounded_rectangle((x, y, x + tw + pad[0] * 2, y + h + pad[1] * 2), radius=radius, fill=bg)
    d.text((x + pad[0], y + pad[1] - bx[1]), text, font=f, fill=fg)
    return tw + pad[0] * 2


# ====================================================================== the templates

def render(template, photo=None, lines=(), width=W):
    """The thumbnail (RGB, `width` x 9/16 of it) of template `template` with your photo and lines."""
    tpl = template if template in BY_ID else DEFAULT
    L = [clean_line(x) for x in list(lines)[:2]] + ["", ""]
    head, kick = L[0], L[1]
    im = _draw(tpl, photo, head, kick)
    return im if width == W else im.resize((int(width), round(int(width) * H / W)), Image.LANCZOS)


def _bg(colours):
    """A plain two-colour background for a template without a photo."""
    return _vgrad(W, H, [(0, 1), (1, 0)]) * (np.array(colours[0], np.float32) / 255) + \
        _vgrad(W, H, [(0, 0), (1, 1)]) * (np.array(colours[1], np.float32) / 255)


def _full(photo, tone, fallback, focus=0.5):
    return _tone(_a(_cover(photo, W, H, focus)), tone) if photo is not None else _bg(fallback)


def _draw(tpl, photo, head, kick):
    if tpl == "case":
        a = _full(photo, "muted", [(28, 30, 34), (8, 8, 10)], 0.65)
        a = _mix(a, (6, 6, 8), _hgrad(W, H, [(0, 0.88), (0.55, 0.55), (0.85, 0.0)]))
        im = _img(a)
        d = ImageDraw.Draw(im)
        y = 140
        if kick:
            _tag(d, 70, y, kick.upper(), "mono", 34, (14, 14, 14), (250, 190, 30), radius=2)
            y += 90
        top, bot = _block(d, 100, y, head.upper(), "oswald", 150, (255, 255, 255), 700, 3, lead=1.02, max_h=680 - y)
        if bot - top > 30:
            d.rectangle((70, top + 14, 80, bot - 10), fill=(230, 33, 23))
        return im
    if tpl == "matchday":
        a = _full(photo, "contrast", [(18, 40, 24), (4, 10, 6)], 0.6)
        im = _img(a)
        d = ImageDraw.Draw(im, "RGBA")
        d.polygon([(0, 0), (640, 0), (470, H), (0, H)], fill=(8, 14, 10, 236))
        d.polygon([(640, 0), (668, 0), (498, H), (470, H)], fill=(124, 255, 79, 255))
        y = 120
        if kick:
            _tag(d, 60, y, kick.upper(), "barlow", 40, (10, 14, 10), (124, 255, 79), radius=30, pad=(24, 10))
            y += 95
        _block(d, 60, y, head.upper(), "bebas", 170, (255, 255, 255), 400, 4, lead=0.92, max_h=680 - y)
        return im
    if tpl == "fightnight":
        a = _full(photo, "contrast", [(60, 8, 8), (6, 2, 2)])
        a = _mix(a, (10, 0, 0), _vgrad(W, H, [(0, 0.1), (0.4, 0.15), (1, 0.92)]))
        a = _mix(a, (200, 20, 20), _vgrad(W, H, [(0, 0.0), (0.6, 0.0), (1, 0.22)]))
        im = _img(a)
        d = ImageDraw.Draw(im)
        top, bot = _block(d, W / 2, H - 60, head.upper(), "anton", 190, (255, 255, 255), 1160, 2, anchor="c", lead=1.05,
                          stroke=4, stroke_fill=(20, 0, 0), bottom=True, max_h=480)
        if kick:
            f = TT._font("anton", 46)
            w = f.getlength(kick.upper()) + 40
            _tag(d, W / 2 - w / 2, top - 70, kick.upper(), "anton", 46, (255, 255, 255), (230, 33, 23), radius=0, pad=(20, 8))
        return im
    if tpl == "arena":
        a = _full(photo, "purple", [(40, 12, 60), (8, 2, 14)])
        a = _mix(a, (14, 4, 26), _vgrad(W, H, [(0, 0.15), (0.45, 0.2), (1, 0.9)]))
        im = _img(a)
        txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(txt)
        top, bot = _block(d, W / 2, H - 70, head.upper(), "anton", 180, (255, 255, 255, 255), 1180, 2, anchor="c", lead=1.05,
                          stroke=7, stroke_fill=(27, 10, 46, 255), bottom=True, max_h=450)
        t = np.asarray(txt).astype(np.float32)
        ys = np.clip((np.arange(H)[:, None] - top) / max(1, bot - top), 0, 1)
        gold = np.stack([255 - 25 * ys, 222 - 95 * ys, 110 - 80 * ys], -1)
        inner = (t[..., 0] > 200)[..., None]
        t[..., :3] = np.where(inner, gold, t[..., :3])
        im = im.convert("RGBA")
        im.alpha_composite(Image.fromarray(t.astype(np.uint8), "RGBA"))
        im = im.convert("RGB")
        d = ImageDraw.Draw(im)
        if kick:
            f = TT._font("oswald-m", 44)
            w = f.getlength(kick.upper())
            y = top - 50
            d.text((W / 2 - w / 2, y), kick.upper(), font=f, fill=(255, 255, 255), anchor="lm")
            for side in (-1, 1):
                x0 = W / 2 + side * (w / 2 + 24)
                d.rectangle((min(x0, x0 + side * 160), y - 3, max(x0, x0 + side * 160), y + 3), fill=(255, 201, 60))
        return im
    if tpl == "spotlight":
        a = _full(photo, "warm", [(50, 14, 40), (10, 4, 12)], 0.6)
        a = _mix(a, (8, 2, 10), _vgrad(W, H, [(0, 0.0), (0.45, 0.15), (1, 0.85)]))
        im = _img(a).convert("RGBA")
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        g = ImageDraw.Draw(glow)
        for i in range(18):
            r = 620 * (1 - i / 18)
            g.ellipse((W - r * 0.7, -r * 0.6, W + r * 1.1, r * 0.9), fill=(255, 70, 160, 9))
        im.alpha_composite(glow)
        im = im.convert("RGB")
        d = ImageDraw.Draw(im)
        top, bot = _block(d, 70, H - 70, head, "poppins", 120, (255, 255, 255), 1000, 3, lead=1.08, bottom=True, max_h=460)
        if kick:
            _tag(d, 70, top - 76, kick.upper(), "poppins", 34, (255, 255, 255), (255, 70, 150), radius=26, pad=(22, 10))
        return im
    if tpl == "archive":
        paper = np.ones((H, W, 3), np.float32) * np.array([0.93, 0.88, 0.78])
        rng = np.random.default_rng(84)
        paper *= 1 - 0.04 * rng.random((H, W, 1)).astype(np.float32)  # the grain of the paper
        im = _img(paper)
        pw, ph = 1120, 400
        inner = _img(_tone(_a(_cover(photo, pw, ph)), "sepia")) if photo is not None else _img(_bg([(120, 96, 64), (60, 44, 28)])[:ph, :pw])
        im.paste(inner, (80, 50))
        d = ImageDraw.Draw(im)
        d.rectangle((80, 50, 80 + pw, 50 + ph), outline=(70, 52, 30), width=3)
        d.rectangle((0, 480, W, H), fill=(30, 22, 14))
        if kick:
            f = TT._font("serif", 30)
            x = 80
            for ch in kick.upper():
                d.text((x, 515), ch, font=f, fill=(222, 196, 140), anchor="lm")
                x += f.getlength(ch) + 6
        _block(d, 80, 540 if kick else 505, head, "serif", 80 if kick else 92, (243, 230, 200), 1120, 2, lead=1.02)
        return im
    if tpl == "ticker":
        a = np.ones((H, W, 3), np.float32) * np.array([11, 26, 46], np.float32) / 255
        if photo is not None:
            a[:, 560:] = _tone(_a(_cover(photo, W - 560, H)), "none")
            a[:, 560:] = _mix(a[:, 560:], (11, 26, 46), _hgrad(W - 560, H, [(0, 0.85), (0.3, 0.0)]))
        im = _img(a)
        d = ImageDraw.Draw(im)
        d.rectangle((70, 150, 78, 570), fill=(79, 209, 139))
        y = 160
        if kick:
            d.text((110, y), kick.upper(), font=TT._font("inter", 38), fill=(79, 209, 139))
            y += 76
        top, bot = _block(d, 108, y, head, "inter", 110, (255, 255, 255), 560, 4, lead=1.05, max_h=620 - y)
        if head:
            d.rectangle((110, bot + 18, 330, bot + 22), fill=(255, 255, 255))
        return im
    if tpl == "mind":
        a = _full(photo, "duotone", [(10, 20, 44), (4, 8, 20)], 0.7)
        a = _mix(a, (4, 8, 20), _hgrad(W, H, [(0, 0.85), (0.5, 0.5), (0.8, 0.0)]))
        im = _img(a)
        d = ImageDraw.Draw(im)
        d.ellipse((800, 120, 1280, 600), outline=(140, 190, 255), width=4)
        d.ellipse((1030, 350, 1050, 370), fill=(140, 190, 255))
        y = 170
        if kick:
            f = TT._font("oswald-r", 40)
            x = 80
            for ch in kick.upper():
                d.text((x, y + 20), ch, font=f, fill=(140, 190, 255), anchor="lm")
                x += f.getlength(ch) + 6
            y += 80
        _block(d, 80, y, head, "inter", 104, (236, 242, 250), 700, 4, lead=1.06, max_h=680 - y)
        return im
    if tpl == "light":
        a = _full(photo, "warm", [(90, 66, 34), (20, 14, 8)])
        a = _mix(a, (255, 236, 196), _vgrad(W, H, [(0, 0.45), (0.35, 0.0)]))
        a = _mix(a, (24, 16, 8), _vgrad(W, H, [(0, 0.0), (0.4, 0.2), (1, 0.9)]))
        im = _img(a)
        d = ImageDraw.Draw(im)
        top, bot = _block(d, W / 2, H - 70, head, "serif", 124, (255, 248, 235), 1160, 2, anchor="c", lead=1.05, bottom=True, max_h=420)
        if kick:
            f = TT._font("serif", 36)
            total = sum(f.getlength(ch) + 7 for ch in kick.upper()) - 7
            x = W / 2 - total / 2
            for ch in kick.upper():
                d.text((x, top - 40), ch, font=f, fill=(238, 200, 120), anchor="lm")
                x += f.getlength(ch) + 7
            d.rectangle((W / 2 - 120, top - 6, W / 2 + 120, top - 3), fill=(238, 200, 120))
        return im
    # clean (general documentary)
    a = _full(photo, "none", [(30, 34, 40), (8, 9, 12)])
    a = _mix(a, (0, 0, 0), _vgrad(W, H, [(0, 0.0), (0.4, 0.1), (1, 0.88)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    top, bot = _block(d, 70, H - 70, head, "black", 118, (255, 255, 255), 1100, 3, lead=1.04, bottom=True, max_h=480)
    if kick:
        d.text((72, top - 56), kick.upper(), font=TT._font("inter", 38), fill=(250, 190, 30))
    return im
