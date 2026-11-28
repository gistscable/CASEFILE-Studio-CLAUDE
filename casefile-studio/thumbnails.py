"""v0.4.84 Thumbnail templates: one per documentary niche (niches.py `thumbnail`), 1280 x 720 PNG;
v0.4.85 two more for every niche (niches.py `thumbnails`: the default first).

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
    # v0.4.85 two more for every niche (the first ten stay the niches' defaults)
    {"id": "evidence", "label": "Evidence print", "niche": "truecrime", "about": "Your photo as a tilted print on a dark desk, the headline beside it."},
    {"id": "coldcase", "label": "Cold case", "niche": "truecrime", "about": "Your photo in a cold blue tone inside a thin frame, the headline low."},
    {"id": "stadium", "label": "Stadium", "niche": "football", "about": "Your photo full frame, a huge condensed headline and a green bar."},
    {"id": "pitch", "label": "Pitch lines", "niche": "football", "about": "Your photo under faint pitch markings, the headline on the left."},
    {"id": "poster", "label": "Fight poster", "niche": "boxing", "about": "Your photo over black, a red band and a poster headline."},
    {"id": "redcorner", "label": "Red corner", "niche": "boxing", "about": "Your photo in black and white, a red slash carrying the headline."},
    {"id": "titlematch", "label": "Title match", "niche": "wrestling", "about": "Gold bands above and below your photo, an outlined headline."},
    {"id": "neon", "label": "Neon", "niche": "wrestling", "about": "Your photo in pink and purple, a neon-edged headline."},
    {"id": "premiere", "label": "Premiere", "niche": "entertainment", "about": "A black panel with gold rules beside your photo."},
    {"id": "tabloid", "label": "Tabloid", "niche": "entertainment", "about": "Your photo with the headline on white blocks and a yellow kicker."},
    {"id": "chronicle", "label": "Chronicle", "niche": "history", "about": "Your photo in sepia with a dark vignette and a centred serif headline."},
    {"id": "museum", "label": "Museum frame", "niche": "history", "about": "Your photo in a gold frame on charcoal, a serif headline beside it."},
    {"id": "boardroom", "label": "Boardroom", "niche": "business", "about": "A white panel with a navy headline beside your photo."},
    {"id": "cover", "label": "Cover story", "niche": "business", "about": "Your photo full frame like a magazine cover, a green tag."},
    {"id": "twofold", "label": "Two sides", "niche": "psychology", "about": "Your photo split into a cold and a warm half, the headline across."},
    {"id": "inward", "label": "Inward", "niche": "psychology", "about": "Your photo in a circle on near-black, a quiet headline."},
    {"id": "dawn", "label": "Dawn", "niche": "faith", "about": "Your photo in golden light with a rising half-sun line."},
    {"id": "arch", "label": "Arch window", "niche": "faith", "about": "Your photo inside an arched window on warm dark."},
    {"id": "bold", "label": "Bold blocks", "niche": "general", "about": "Your photo full frame, the headline on black blocks, a yellow kicker."},
    {"id": "split", "label": "Split", "niche": "general", "about": "A charcoal panel beside your photo, a yellow kicker."},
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
    if tpl in MORE:
        return MORE[tpl](photo, head, kick)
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


# ====================================================================== v0.4.85 two more templates per niche
# The same rules: your photo (or a plain background), your two lines, nothing invented. No blur.

def _duo(a, lo, hi):
    """Your photo mapped from a dark colour (shadows) to a light one (highlights)."""
    lo, hi = np.array(lo, np.float32) / 255, np.array(hi, np.float32) / 255
    return lo + (hi - lo) * _grey(a)


def _radial(w, h, inner, outer, cx=0.5, cy=0.5):
    """Alpha 0..1 growing from the centre (0 inside `inner`, 1 beyond `outer`, as fractions of the half-diagonal)."""
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xs - cx * w) / (w / 2), (ys - cy * h) / (h / 2)) / math.sqrt(2)
    return np.clip((r - inner) / max(1e-3, outer - inner), 0, 1)[..., None]


def _photo_or(photo, w, h, fallback, focus=0.5):
    return _a(_cover(photo, w, h, focus)) if photo is not None else _bg(fallback)[:h, :w]


def _spaced_text(d, x, y, text, name, size, colour, spacing, centre=False):
    """Letter-spaced capitals (the kicker style of the quieter niches)."""
    if not text:
        return
    f = TT._font(name, size)
    total = sum(f.getlength(ch) + spacing for ch in text) - spacing
    x = x - total / 2 if centre else x
    for ch in text:
        d.text((x, y), ch, font=f, fill=colour, anchor="lm")
        x += f.getlength(ch) + spacing


def _t_evidence(photo, head, kick):
    a = np.ones((H, W, 3), np.float32) * np.array([0.07, 0.07, 0.08])
    rng = np.random.default_rng(85)
    a *= 1 - 0.05 * rng.random((H, W, 1)).astype(np.float32)  # the desk's grain
    im = _img(a).convert("RGBA")
    pw, ph = 470, 420
    print_ = Image.new("RGBA", (pw + 40, ph + 110), (238, 236, 228, 255))
    print_.paste(_img(_tone(_photo_or(photo, pw, ph, [(70, 74, 80), (30, 32, 36)], 0.5), "muted")), (20, 20))
    print_ = print_.rotate(-6, resample=Image.BICUBIC, expand=True)
    im.alpha_composite(print_, (W - print_.width - 60, (H - print_.height) // 2))
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    y = 150
    if kick:
        _tag(d, 70, y, kick.upper(), "mono", 32, (255, 255, 255), (200, 28, 22), radius=2)
        y += 86
    _block(d, 70, y, head.upper(), "oswald", 128, (255, 255, 255), 600, 4, lead=1.02, max_h=650 - y)
    return im


def _t_coldcase(photo, head, kick):
    a = _duo(_full(photo, "none", [(20, 34, 52), (4, 8, 14)]), (4, 10, 22), (150, 196, 235))
    a = _mix(a, (2, 6, 14), _vgrad(W, H, [(0, 0.1), (0.5, 0.2), (1, 0.9)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    d.rectangle((28, 28, W - 28, H - 28), outline=(150, 196, 235), width=3)
    top, bot = _block(d, W / 2, H - 80, head.upper(), "oswald", 132, (240, 246, 252), 1120, 2, anchor="c", lead=1.04, bottom=True, max_h=420)
    if kick:
        _spaced_text(d, W / 2, top - 40, kick.upper(), "mono", 32, (150, 196, 235), 6, centre=True)
    return im


def _t_stadium(photo, head, kick):
    a = _full(photo, "contrast", [(18, 40, 24), (4, 10, 6)])
    a = _mix(a, (4, 10, 6), _vgrad(W, H, [(0, 0.0), (0.4, 0.1), (1, 0.9)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    d.rectangle((0, H - 22, W, H), fill=(124, 255, 79))
    top, bot = _block(d, W / 2, H - 60, head.upper(), "bebas", 230, (255, 255, 255), 1200, 2, anchor="c", lead=0.9, bottom=True, max_h=470)
    if kick:
        f = TT._font("barlow", 42)
        w = f.getlength(kick.upper()) + 48
        _tag(d, W / 2 - w / 2, top - 74, kick.upper(), "barlow", 42, (10, 14, 10), (124, 255, 79), radius=30, pad=(24, 8))
    return im


def _t_pitch(photo, head, kick):
    a = _full(photo, "contrast", [(20, 70, 34), (8, 30, 14)], 0.65)
    a = _mix(a, (6, 20, 10), _hgrad(W, H, [(0, 0.85), (0.5, 0.55), (0.9, 0.1)]))
    im = _img(a).convert("RGBA")
    lines = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(lines)
    g.line((W * 0.62, 0, W * 0.62, H), fill=(255, 255, 255, 70), width=5)
    g.ellipse((W * 0.62 - 170, H / 2 - 170, W * 0.62 + 170, H / 2 + 170), outline=(255, 255, 255, 70), width=5)
    g.ellipse((W * 0.62 - 9, H / 2 - 9, W * 0.62 + 9, H / 2 + 9), fill=(255, 255, 255, 90))
    g.rectangle((20, 20, W - 20, H - 20), outline=(255, 255, 255, 50), width=4)
    im.alpha_composite(lines)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    y = 130
    if kick:
        d.text((70, y), kick.upper(), font=TT._font("barlow", 46), fill=(124, 255, 79))
        y += 80
    _block(d, 66, y, head.upper(), "bebas", 168, (255, 255, 255), 560, 4, lead=0.92, max_h=660 - y)
    return im


def _t_poster(photo, head, kick):
    a = np.zeros((H, W, 3), np.float32)
    top_h = 430
    a[:top_h] = _tone(_photo_or(photo, W, top_h, [(70, 10, 10), (12, 2, 2)]), "contrast")
    a[:top_h] = _mix(a[:top_h], (0, 0, 0), _vgrad(W, top_h, [(0, 0.0), (0.6, 0.15), (1, 1.0)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    y = top_h - 10
    if kick:
        d.rectangle((0, y, W, y + 64), fill=(214, 24, 24))
        f = TT._font("anton", 44)
        d.text((W / 2 - f.getlength(kick.upper()) / 2, y + 6), kick.upper(), font=f, fill=(255, 255, 255))
        y += 80
    else:
        d.rectangle((0, y, W, y + 10), fill=(214, 24, 24))
        y += 26
    _block(d, W / 2, y, head.upper(), "anton", 150, (255, 226, 150), 1180, 2, anchor="c", lead=1.0, max_h=H - y - 16)
    return im


def _t_redcorner(photo, head, kick):
    a = _full(photo, "none", [(40, 40, 40), (8, 8, 8)], 0.5)
    a = _grey(a) * np.ones(3, np.float32)
    a = np.clip((a - 0.5) * 1.3 + 0.45, 0, 1)
    im = _img(a)
    d = ImageDraw.Draw(im, "RGBA")
    d.polygon([(0, 380), (W, 250), (W, 560), (0, 690)], fill=(200, 18, 18, 235))
    band = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    f, lines = _fit(head.upper(), "anton", 140, 1080, 2, min_size=24, max_h=250, lead=1.0)
    step = f.size * 1.0
    y = 150 - step * len(lines) / 2
    for ln in lines:  # centred on the band's middle line
        bd.text((W / 2 - f.getlength(ln) / 2, y), ln, font=f, fill=(255, 255, 255, 255))
        y += step
    band = band.rotate(math.degrees(math.atan2(130, W)), resample=Image.BICUBIC, expand=True)
    im = im.convert("RGBA")
    im.alpha_composite(band, ((W - band.width) // 2, 470 - band.height // 2 - 14))
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    if kick:
        _tag(d, 60, 60, kick.upper(), "anton", 40, (20, 0, 0), (255, 255, 255), radius=0, pad=(18, 8))
    return im


def _t_titlematch(photo, head, kick):
    a = _full(photo, "purple", [(40, 12, 60), (8, 2, 14)])
    a = _mix(a, (14, 4, 26), _vgrad(W, H, [(0, 0.2), (0.5, 0.1), (1, 0.8)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    for y0 in (0, H - 96):
        for i in range(96):  # a gold band, lighter in the middle (drawn line by line, no blur)
            k = 1 - abs(i - 48) / 48
            d.line((0, y0 + i, W, y0 + i), fill=(int(180 + 70 * k), int(130 + 80 * k), int(30 + 60 * k)))
    if kick:
        f = TT._font("oswald", 50)
        d.text((W / 2 - f.getlength(kick.upper()) / 2, 18), kick.upper(), font=f, fill=(40, 16, 4))
    _block(d, W / 2, H - 120, head.upper(), "anton", 170, (255, 255, 255), 1180, 2, anchor="c", lead=1.04,
           stroke=7, stroke_fill=(27, 10, 46), bottom=True, max_h=440)
    return im


def _t_neon(photo, head, kick):
    a = _duo(_full(photo, "none", [(40, 10, 50), (6, 2, 10)]), (16, 2, 30), (255, 110, 220))
    a = _mix(a, (8, 0, 16), _vgrad(W, H, [(0, 0.2), (0.45, 0.25), (1, 0.9)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    for st, col in ((14, (120, 20, 160)), (9, (255, 60, 200)), (4, (255, 170, 240))):  # stacked strokes: the neon edge
        top, bot = _block(d, W / 2, H - 70, head.upper(), "anton", 170, (255, 255, 255), 1180, 2, anchor="c", lead=1.06,
                          stroke=st, stroke_fill=col, bottom=True, max_h=450)
    if kick:
        _spaced_text(d, W / 2, top - 44, kick.upper(), "oswald-m", 40, (255, 200, 245), 5, centre=True)
    return im


def _t_premiere(photo, head, kick):
    a = np.zeros((H, W, 3), np.float32)
    a[:, 600:] = _tone(_photo_or(photo, W - 600, H, [(60, 20, 50), (10, 4, 12)], 0.5), "warm")
    a[:, 600:] = _mix(a[:, 600:], (0, 0, 0), _hgrad(W - 600, H, [(0, 0.9), (0.25, 0.0)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    gold = (226, 190, 110)
    d.rectangle((60, 90, 560, 92), fill=gold)
    d.rectangle((60, H - 92, 560, H - 90), fill=gold)
    y = 140
    if kick:
        _spaced_text(d, 64, y + 18, kick.upper(), "poppins", 30, gold, 6)
        y += 70
    _block(d, 60, y, head, "poppins", 96, (255, 255, 255), 500, 4, lead=1.1, max_h=H - 120 - y)
    return im


def _t_tabloid(photo, head, kick):
    a = _full(photo, "warm", [(60, 30, 40), (14, 6, 10)], 0.6)
    im = _img(a)
    d = ImageDraw.Draw(im)
    f, lines = _fit(head.upper(), "black", 104, 980, 3, min_size=40, max_h=420, lead=1.18)
    y = H - 60 - len(lines) * f.size * 1.18
    for ln in lines:  # each headline line on its own white block
        bx = d.textbbox((0, 0), ln, font=f)
        d.rectangle((60, y, 60 + bx[2] + 36, y + f.size * 1.08), fill=(255, 255, 255))
        d.text((78, y + f.size * 0.04 - bx[1] + 6), ln, font=f, fill=(14, 14, 14))
        y += f.size * 1.18
    if kick:
        _tag(d, 60, 50, kick.upper(), "black", 40, (14, 14, 14), (255, 225, 50), radius=0, pad=(20, 10))
    return im


def _t_chronicle(photo, head, kick):
    a = _full(photo, "sepia", [(120, 96, 64), (40, 28, 16)])
    a = _mix(a, (16, 10, 4), _radial(W, H, 0.35, 0.95) * 0.95)
    a = _mix(a, (16, 10, 4), _vgrad(W, H, [(0, 0.0), (0.5, 0.15), (1, 0.75)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    cream = (243, 230, 200)
    top, bot = _block(d, W / 2, H - 70, head, "serif", 112, cream, 1100, 2, anchor="c", lead=1.04, bottom=True, max_h=380)
    for y in (top - 26, top - 18):
        d.rectangle((W / 2 - 300, y, W / 2 + 300, y + 2), fill=cream)
    if kick:
        _spaced_text(d, W / 2, top - 62, kick.upper(), "serif", 32, (222, 196, 140), 8, centre=True)
    return im


def _t_museum(photo, head, kick):
    a = np.ones((H, W, 3), np.float32) * np.array([0.13, 0.12, 0.11])
    im = _img(a)
    d = ImageDraw.Draw(im)
    fx, fy, fw, fh = 690, 80, 520, 560
    for i, col in enumerate([(120, 88, 30), (196, 152, 70), (232, 196, 110), (150, 110, 40)]):  # a gilt frame
        d.rectangle((fx + i * 7, fy + i * 7, fx + fw - i * 7, fy + fh - i * 7), fill=col)
    d.rectangle((fx + 34, fy + 34, fx + fw - 34, fy + fh - 34), fill=(236, 228, 210))  # the mat
    pw, ph = fw - 108, fh - 108
    im.paste(_img(_tone(_photo_or(photo, pw, ph, [(110, 90, 60), (50, 38, 24)], 0.5), "sepia")), (fx + 54, fy + 54))
    y = 170
    if kick:
        _spaced_text(d, 70, y, kick.upper(), "serif", 30, (222, 196, 140), 7)
        y += 50
    _block(d, 70, y, head, "serif", 96, (243, 230, 200), 580, 4, lead=1.06, max_h=620 - y)
    return im


def _t_boardroom(photo, head, kick):
    a = np.ones((H, W, 3), np.float32) * np.array([0.97, 0.97, 0.96])
    a[:, 640:] = _photo_or(photo, W - 640, H, [(40, 60, 90), (11, 26, 46)], 0.5)
    im = _img(a)
    d = ImageDraw.Draw(im)
    d.rectangle((632, 0, 640, H), fill=(79, 209, 139))
    y = 150
    if kick:
        d.text((70, y), kick.upper(), font=TT._font("inter", 36), fill=(30, 140, 90))
        y += 70
    top, bot = _block(d, 68, y, head, "black", 104, (11, 26, 46), 530, 4, lead=1.04, max_h=610 - y)
    if head:
        d.rectangle((70, bot + 20, 250, bot + 26), fill=(79, 209, 139))
    return im


def _t_cover(photo, head, kick):
    a = _full(photo, "none", [(30, 50, 70), (8, 14, 22)])
    a = _mix(a, (4, 10, 20), _vgrad(W, H, [(0, 0.0), (0.45, 0.1), (1, 0.88)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    if kick:
        _tag(d, 60, 56, kick.upper(), "inter", 36, (8, 20, 14), (79, 209, 139), radius=4, pad=(18, 10))
    _block(d, 64, H - 64, head, "black", 120, (255, 255, 255), 1120, 3, lead=1.04, bottom=True, max_h=450)
    return im


def _t_twofold(photo, head, kick):
    base = _full(photo, "none", [(30, 40, 60), (40, 26, 20)])
    a = base.copy()
    a[:, :W // 2] = _duo(base[:, :W // 2], (4, 10, 26), (150, 196, 255))
    a[:, W // 2:] = _duo(base[:, W // 2:], (26, 10, 4), (255, 200, 150))
    a = _mix(a, (4, 6, 12), _vgrad(W, H, [(0, 0.0), (0.5, 0.2), (1, 0.85)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    d.rectangle((W // 2 - 2, 0, W // 2 + 2, H), fill=(236, 242, 250))
    top, bot = _block(d, W / 2, H - 70, head, "inter", 110, (255, 255, 255), 1140, 2, anchor="c", lead=1.06, bottom=True, max_h=400)
    if kick:
        _spaced_text(d, W / 2, top - 40, kick.upper(), "oswald-r", 36, (236, 242, 250), 6, centre=True)
    return im


def _t_inward(photo, head, kick):
    a = np.ones((H, W, 3), np.float32) * np.array([0.03, 0.04, 0.07])
    im = _img(a)
    r = 250
    disc = _img(_duo(_photo_or(photo, 2 * r, 2 * r, [(40, 60, 100), (10, 20, 40)], 0.5), (6, 12, 30), (190, 214, 245)))
    mask = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 2 * r - 1, 2 * r - 1), fill=255)
    im.paste(disc, (W - 2 * r - 90, H // 2 - r), mask)
    d = ImageDraw.Draw(im)
    d.ellipse((W - 2 * r - 106, H // 2 - r - 16, W - 74, H // 2 + r + 16), outline=(140, 190, 255), width=3)
    y = 190
    if kick:
        _spaced_text(d, 80, y, kick.upper(), "oswald-r", 36, (140, 190, 255), 6)
        y += 56
    _block(d, 80, y, head, "inter", 96, (236, 242, 250), 560, 4, lead=1.08, max_h=640 - y)
    return im


def _t_dawn(photo, head, kick):
    a = _full(photo, "warm", [(120, 80, 40), (30, 18, 8)])
    a = _mix(a, (255, 196, 110), _vgrad(W, H, [(0, 0.0), (0.45, 0.05), (0.75, 0.35), (1, 0.15)]))
    a = _mix(a, (30, 18, 8), _vgrad(W, H, [(0, 0.35), (0.3, 0.0)]))
    a = _mix(a, (36, 20, 6), _vgrad(W, H, [(0, 0.0), (0.5, 0.0), (1, 0.8)]))  # so the headline reads
    im = _img(a)
    d = ImageDraw.Draw(im)
    gold = (255, 226, 160)
    cx, cy, r = W / 2, 170, 120
    d.arc((cx - r, cy - r, cx + r, cy + r), 180, 360, fill=gold, width=4)
    d.line((cx - 330, cy, cx + 330, cy), fill=gold, width=3)
    for k in range(7):
        ang = math.radians(180 + 30 * k)
        d.line((cx + math.cos(ang) * (r + 20), cy + math.sin(ang) * (r + 20), cx + math.cos(ang) * (r + 60), cy + math.sin(ang) * (r + 60)), fill=gold, width=3)
    top, bot = _block(d, W / 2, H - 70, head, "serif", 118, (255, 248, 235), 1160, 2, anchor="c", lead=1.05, bottom=True, max_h=360)
    if kick:
        _spaced_text(d, W / 2, top - 38, kick.upper(), "serif", 34, (255, 226, 160), 7, centre=True)
    return im


def _t_arch(photo, head, kick):
    a = np.ones((H, W, 3), np.float32) * np.array([0.16, 0.11, 0.06])
    a = _mix(a, (60, 42, 20), (1 - _radial(W, H, 0.0, 0.9, cx=0.75)) * 0.6)  # warm light around the window
    im = _img(a)
    aw, ah = 440, 600
    x0, y0 = W - aw - 110, (H - ah) // 2
    win = _img(_tone(_photo_or(photo, aw, ah, [(150, 110, 60), (60, 40, 20)], 0.5), "warm"))
    mask = Image.new("L", (aw, ah), 0)
    md = ImageDraw.Draw(mask)
    md.rectangle((0, aw // 2, aw - 1, ah - 1), fill=255)
    md.ellipse((0, 0, aw - 1, aw - 1), fill=255)
    im.paste(win, (x0, y0), mask)
    d = ImageDraw.Draw(im)
    gold = (238, 200, 120)
    d.arc((x0 - 12, y0 - 12, x0 + aw + 12, y0 + aw + 12), 180, 360, fill=gold, width=4)
    d.line((x0 - 12, y0 + aw // 2, x0 - 12, y0 + ah + 12), fill=gold, width=4)
    d.line((x0 + aw + 12, y0 + aw // 2, x0 + aw + 12, y0 + ah + 12), fill=gold, width=4)
    d.line((x0 - 12, y0 + ah + 12, x0 + aw + 12, y0 + ah + 12), fill=gold, width=4)
    y = 190
    if kick:
        _spaced_text(d, 80, y, kick.upper(), "serif", 32, gold, 7)
        y += 56
    _block(d, 80, y, head, "serif", 100, (255, 248, 235), 560, 4, lead=1.06, max_h=640 - y)
    return im


def _t_bold(photo, head, kick):
    a = _full(photo, "contrast", [(30, 34, 40), (8, 9, 12)], 0.6)
    a = _mix(a, (0, 0, 0), _hgrad(W, H, [(0, 0.35), (0.6, 0.0)]))
    im = _img(a)
    d = ImageDraw.Draw(im)
    f, lines = _fit(head.upper(), "black", 112, 900, 3, min_size=40, max_h=440, lead=1.16)
    y = H - 56 - len(lines) * f.size * 1.16
    for i, ln in enumerate(lines):  # each line on a black block, the last line in yellow
        bx = d.textbbox((0, 0), ln, font=f)
        d.rectangle((50, y, 50 + bx[2] + 36, y + f.size * 1.08), fill=(0, 0, 0))
        d.text((68, y + f.size * 0.04 - bx[1] + 6), ln, font=f, fill=(255, 216, 77) if i == len(lines) - 1 and len(lines) > 1 else (255, 255, 255))
        y += f.size * 1.16
    if kick:
        _tag(d, 50, 50, kick.upper(), "black", 38, (0, 0, 0), (255, 216, 77), radius=0, pad=(18, 10))
    return im


def _t_split(photo, head, kick):
    a = np.ones((H, W, 3), np.float32) * np.array([0.11, 0.12, 0.14])
    a[:, 600:] = _photo_or(photo, W - 600, H, [(50, 56, 66), (14, 16, 20)], 0.5)
    im = _img(a)
    d = ImageDraw.Draw(im)
    d.rectangle((594, 0, 600, H), fill=(250, 190, 30))
    y = 160
    if kick:
        d.text((70, y), kick.upper(), font=TT._font("inter", 38), fill=(250, 190, 30))
        y += 74
    _block(d, 68, y, head, "black", 104, (255, 255, 255), 490, 4, lead=1.04, max_h=640 - y)
    return im


MORE = {"evidence": _t_evidence, "coldcase": _t_coldcase, "stadium": _t_stadium, "pitch": _t_pitch, "poster": _t_poster,
        "redcorner": _t_redcorner, "titlematch": _t_titlematch, "neon": _t_neon, "premiere": _t_premiere,
        "tabloid": _t_tabloid, "chronicle": _t_chronicle, "museum": _t_museum, "boardroom": _t_boardroom,
        "cover": _t_cover, "twofold": _t_twofold, "inward": _t_inward, "dawn": _t_dawn, "arch": _t_arch,
        "bold": _t_bold, "split": _t_split}
