"""v0.4.73 Text templates (CapCut's Text → Templates): a notification card, subscribe + bell, a lower
third, a breaking-news bar, a quote, a place & date stamp and a chapter card; v0.4.84 a chapter card in the
style of each documentary niche (niches.py `chapter`: case file, matchday, round, arena, marquee, archive,
ledger, mind and light); v0.4.85 a second one for every niche (niches.py `chapters`: redacted, pitch,
corners, ropes, premiere, stamp, chart, ripple, dawn and focus).

They are stickers (stickers.py): placed on the Overlays track, sized, moved, keyframed and followed
like any other. What makes them text templates is `lines` — up to four paragraphs you type
(catalog `lines` are the defaults, `fields` their names) — and an intro that plays once
(catalog `once: true`, `cycle` = the intro's length) and then holds; the sticker's own end fade is
the outro.

Drawn with Pillow, here, for the export and (through /api/stickers/<kind>/<frame>.png?l=…) for the
preview, so both look the same. Everything is laid out in a 1000-unit-wide box (height
1000 / aspect) drawn SS times larger, then reduced: smooth edges at any size.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SS = 3
FONT_DIR = Path(__file__).resolve().parent / "web" / "assets" / "fonts"
FONTS = {
    "inter": "Inter-Bold.otf",
    "black": "Inter-Black.otf",
    "poppins": "Poppins-Bold.ttf",
    "oswald": "Oswald-Bold.ttf",
    "oswald-m": "Oswald-Medium.ttf",
    "oswald-r": "Oswald-Regular.ttf",
    "serif": "Caladea-Bold.ttf",
    "mono": "LiberationMono-Bold.ttf",
    "body": "DejaVuSans.ttf",
    "anton": "Anton-Regular.ttf",          # v0.4.84 for the niche chapter cards
    "bebas": "BebasNeue-Regular.ttf",
    "barlow": "BarlowCondensed-Bold.ttf",
}

WHITE = (255, 255, 255)
INK = (20, 22, 26)
RED = (230, 33, 23)
GREEN = (52, 199, 89)
YELLOW = (250, 190, 30)
GREY = (120, 124, 132)


@lru_cache(maxsize=256)
def _font(name, px):
    try:
        return ImageFont.truetype(str(FONT_DIR / FONTS[name]), max(6, int(px)))
    except OSError:
        return ImageFont.load_default()


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _p(t, a, b):
    """Progress 0..1 of an animation from a to b seconds, eased."""
    return _ease((t - a) / (b - a)) if b > a else float(t >= a)


class Canvas:
    """A 1000-unit-wide drawing box at `width_px` × SS pixels; layers composite with alpha and offset."""

    def __init__(self, width_px, aspect):
        self.k = width_px * SS / 1000.0
        self.H = 1000.0 / aspect
        self.size = (max(1, round(width_px * SS)), max(1, round(width_px * SS / aspect)))
        self.im = Image.new("RGBA", self.size, (0, 0, 0, 0))
        self.width_px = width_px

    def layer(self):
        im = Image.new("RGBA", self.size, (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    def q(self, *v):
        return [x * self.k for x in v]

    def fit(self, text, name, size, max_w):
        """The font `name` at `size` units, smaller until `text` fits in `max_w` units."""
        f = _font(name, size * self.k)
        while text and f.getlength(text) > max_w * self.k and f.size > 8:
            f = _font(name, f.size * 0.92)
        return f

    def text(self, d, x, y, text, name, size, colour, max_w=1e9, anchor="lm", alpha=255):
        if not text:
            return 0.0
        f = self.fit(text, name, size, max_w)
        d.text((x * self.k, y * self.k), text, font=f, fill=(*colour, alpha), anchor=anchor)
        return f.getlength(text) / self.k

    def put(self, layer, alpha=1.0, dx=0.0, dy=0.0, scale=1.0, origin=(500, 0)):
        if alpha <= 0.003:
            return
        im = layer
        if abs(scale - 1) > 1e-3:
            # scaled about `origin` (units): the layer grows or shrinks around that point
            w, h = im.size
            nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
            ox, oy = origin[0] * self.k, origin[1] * self.k
            small = im.resize((nw, nh), Image.BICUBIC)
            im = Image.new("RGBA", self.size, (0, 0, 0, 0))
            _over(im, small, round(ox - ox * scale), round(oy - oy * scale))
        if alpha < 0.997:
            a = im.getchannel("A").point(lambda v: round(v * alpha))
            im = im.copy()
            im.putalpha(a)
        _over(self.im, im, round(dx * self.k), round(dy * self.k))

    def done(self):
        return self.im.resize((max(1, round(self.width_px)), max(1, round(self.width_px * self.H / 1000))), Image.LANCZOS)


def _over(base, img, x, y):
    """alpha_composite `img` at (x, y) px, the parts outside `base` dropped."""
    W, H = base.size
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + img.width), min(H, y + img.height)
    if x1 > x0 and y1 > y0:
        base.alpha_composite(img.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def _reveal(c, text_layer, upto):
    """Only the part of `text_layer` left of `upto` units shows (a wipe)."""
    m = Image.new("L", c.size, 0)
    ImageDraw.Draw(m).rectangle((0, 0, upto * c.k, c.size[1]), fill=255)
    text_layer.putalpha(Image.fromarray(np.minimum(np.asarray(text_layer.getchannel("A")), np.asarray(m))))
    return text_layer


def _bell(d, k, cx, cy, s, colour, angle=0.0):
    """A bell `s` units tall centred at (cx, cy), swung by `angle` degrees about its top."""
    pts = []
    for x, y in [(-0.42, 0.25), (-0.36, -0.05), (-0.3, -0.3), (-0.15, -0.44), (0, -0.48), (0.15, -0.44),
                 (0.3, -0.3), (0.36, -0.05), (0.42, 0.25), (0.5, 0.33), (-0.5, 0.33)]:
        pts.append((x, y))
    a = math.radians(angle)
    top = (0, -0.5)

    def rot(x, y):
        x0, y0 = x - top[0], y - top[1]
        return ((top[0] + x0 * math.cos(a) - y0 * math.sin(a)) * s + cx, (top[1] + x0 * math.sin(a) + y0 * math.cos(a)) * s + cy)

    d.polygon([tuple(v * k for v in rot(x, y)) for x, y in pts], fill=colour)
    bx, by = rot(0, 0.42)
    r = 0.11 * s
    d.ellipse(((bx - r) * k, (by - r) * k, (bx + r) * k, (by + r) * k), fill=colour)
    tx, ty = rot(0, -0.53)
    r = 0.07 * s
    d.ellipse(((tx - r) * k, (ty - r) * k, (tx + r) * k, (ty + r) * k), fill=colour)


def _spaced(c, d, x, y, text, name, size, colour, spacing, max_w=1e9, anchor="mm"):
    """`text` with `spacing` units between the letters (centred on x, or starting at x with anchor "lm")."""
    if not text:
        return 0.0
    f = c.fit(text, name, size, max_w)
    while f.size > 8 and (f.getlength(text) / c.k + spacing * (len(text) - 1)) > max_w:
        f = _font(name, f.size * 0.92)
    total = f.getlength(text) / c.k + spacing * (len(text) - 1)
    cx = x - total / 2 if anchor == "mm" else x
    for ch in text:
        d.text((cx * c.k, y * c.k), ch, font=f, fill=(*colour, 255), anchor="lm")
        cx += f.getlength(ch) / c.k + spacing
    return total


def draw(kind, t, width_px, lines, aspect):
    """The template `t` seconds into its intro (it holds after), `width_px` wide, with your `lines`."""
    c = Canvas(width_px, aspect)
    k, H = c.k, c.H
    L = list(lines) + [""] * 4
    if kind in CHAPTERS_MORE:  # v0.4.85 the niches' second chapter cards
        CHAPTERS_MORE[kind](c, t, L)
        return c.done()
    if kind == "tt-message":
        # an iPhone-style notification: it drops in from above
        p = _p(t, 0, 0.45)
        lay, d = c.layer()
        d.rounded_rectangle(c.q(6, 6, 994, H - 6), radius=62 * k, fill=(246, 246, 248, 240))
        d.rounded_rectangle(c.q(44, 40, 124, 120), radius=20 * k, fill=(*GREEN, 255))
        # the speech bubble on the app icon
        d.ellipse(c.q(60, 58, 108, 96), fill=(255, 255, 255, 255))
        d.polygon([tuple(v * k for v in xy) for xy in [(70, 90), (64, 106), (84, 94)]], fill=(255, 255, 255, 255))
        c.text(d, 148, 80, L[0].upper(), "inter", 40, GREY, max_w=640)
        c.text(d, 952, 80, "now", "inter", 36, GREY, anchor="rm")
        c.text(d, 50, 168, L[1], "inter", 56, INK, max_w=900)
        c.text(d, 50, 238, L[2], "body", 50, (60, 62, 68), max_w=900)
        c.put(lay, alpha=min(1.0, p * 1.6), dy=-(1 - p) * H * 0.25, scale=0.96 + 0.04 * p, origin=(500, 0))
    elif kind == "tt-subscribe":
        # the button pops in, the bell joins it and rings once, your channel slides in underneath
        top, bot = 16, 196
        mid = (top + bot) / 2
        p = _p(t, 0, 0.35)
        lay, d = c.layer()
        d.rounded_rectangle(c.q(10, top, 650, bot), radius=(bot - top) / 2 * k, fill=(*RED, 255))
        c.text(d, 330, mid + 3, L[0].upper(), "inter", 84, WHITE, max_w=560, anchor="mm")
        c.put(lay, alpha=min(1.0, p * 2), scale=0.7 + 0.3 * p, origin=(330, mid))
        q = _p(t, 0.25, 0.6)
        lay, d = c.layer()
        bx = 680 + (bot - top) / 2
        d.ellipse(c.q(680, top, 680 + bot - top, bot), fill=(255, 255, 255, 255))
        swing = 26 * math.sin((t - 0.5) * 2 * math.pi * 3.2) * max(0.0, 1 - (t - 0.5) / 0.45) if t > 0.5 else 0.0
        _bell(d, k, bx, mid + 4, (bot - top) * 0.58, (*INK, 255), swing)
        c.put(lay, alpha=q, scale=0.6 + 0.4 * q, origin=(bx, mid))
        if L[1]:
            r = _p(t, 0.35, 0.7)
            lay, d = c.layer()
            sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
            c.text(ImageDraw.Draw(sh), 24, (bot + H) / 2 + 4, L[1], "inter", 60, (0, 0, 0), max_w=960, alpha=150)
            c.text(d, 20, (bot + H) / 2, L[1], "inter", 60, WHITE, max_w=960)
            sh.alpha_composite(lay)
            c.put(sh, alpha=r, dx=-(1 - r) * 40)
    elif kind == "tt-lower":
        # a lower third: the accent bar grows, the name and the role wipe in
        p = _p(t, 0, 0.3)
        bar_h = (H - 20) * p
        if bar_h > 0:
            lay, d = c.layer()
            d.rectangle(c.q(0, H / 2 - bar_h / 2, 18, H / 2 + bar_h / 2), fill=(*YELLOW, 255))
            c.put(lay)
        q = _p(t, 0.15, 0.6)
        if q > 0:
            lay, d = c.layer()
            d.rectangle(c.q(18, 10, 18 + 960 * q, H * 0.6), fill=(14, 15, 18, 235))
            d.rectangle(c.q(18, H * 0.6, 18 + 760 * q, H - 10), fill=(255, 255, 255, 235))
            text = Image.new("RGBA", c.size, (0, 0, 0, 0))
            dt = ImageDraw.Draw(text)
            c.text(dt, 56, H * 0.33 + 4, L[0].upper(), "oswald", 98, WHITE, max_w=900)
            c.text(dt, 56, H * 0.8, L[1], "inter", 50, INK, max_w=700)
            lay.alpha_composite(_reveal(c, text, 18 + 960 * q))  # only what the panel has reached shows
            c.put(lay)
    elif kind == "tt-breaking":
        p = _p(t, 0, 0.3)
        lay, d = c.layer()
        tag_w = 270
        d.rectangle(c.q(0, 0, tag_w, H), fill=(*RED, 255))
        c.text(d, tag_w / 2, H / 2 + 2, L[0].upper(), "oswald", H * 0.5, WHITE, max_w=tag_w - 30, anchor="mm")
        c.put(lay, alpha=p, dx=-(1 - p) * 60)
        q = _p(t, 0.18, 0.55)
        if q > 0:
            lay, d = c.layer()
            d.rectangle(c.q(tag_w, 0, tag_w + (1000 - tag_w) * q, H), fill=(255, 255, 255, 245))
            text = Image.new("RGBA", c.size, (0, 0, 0, 0))
            c.text(ImageDraw.Draw(text), tag_w + 30, H / 2 + 2, L[1], "inter", H * 0.44, INK, max_w=1000 - tag_w - 50)
            lay.alpha_composite(_reveal(c, text, tag_w + (1000 - tag_w) * q))
            c.put(lay)
    elif kind == "tt-quote":
        p = _p(t, 0, 0.45)
        lay, d = c.layer()
        d.rounded_rectangle(c.q(0, 0, 1000, H), radius=28 * k, fill=(12, 13, 16, 215))
        d.rectangle(c.q(56, 150, 66, H - 60), fill=(*YELLOW, 255))
        c.text(d, 70, 92, "\u201c", "serif", 190, YELLOW, anchor="lm")
        words = L[0]
        # up to three lines, wrapped to the card
        f = _font("serif", 64 * k)
        rows, cur = [], ""
        for w in words.split():
            nxt = (cur + " " + w).strip()
            if f.getlength(nxt) > 820 * k and cur:
                rows.append(cur)
                cur = w
            else:
                cur = nxt
        if cur:
            rows.append(cur)
        rows = rows[:3]
        y0 = H / 2 - (len(rows) - 1) * 40 - 30
        for i, row in enumerate(rows):
            c.text(d, 110, y0 + i * 80, row, "serif", 64, WHITE, max_w=840)
        c.text(d, 110, H - 70, L[1], "inter", 40, (200, 202, 208), max_w=840)
        c.put(lay, alpha=p, dy=(1 - p) * 30)
    elif kind == "tt-place":
        # a typewriter stamp: the place types out, then the date
        a, b = L[0].upper(), L[1].upper()
        cps = 26.0
        na = min(len(a), int(max(0.0, t) * cps))
        nb = min(len(b), int(max(0.0, t - len(a) / cps - 0.08) * cps))
        lay, d = c.layer()
        c.text(d, 10, H * 0.32, a[:na], "mono", H * 0.36, WHITE, max_w=980)
        c.text(d, 10, H * 0.76, b[:nb], "mono", H * 0.26, YELLOW, max_w=980)
        typing = na < len(a) or (b and nb < len(b))
        if typing:
            fa = c.fit(a, "mono", H * 0.36, 980)
            fb = c.fit(b, "mono", H * 0.26, 980)
            if na < len(a):
                x = 10 * k + fa.getlength(a[:na])
                d.rectangle((x + 4, H * 0.18 * k, x + 4 + H * 0.05 * k, H * 0.46 * k), fill=(*WHITE, 255))
            else:
                x = 10 * k + fb.getlength(b[:nb])
                d.rectangle((x + 4, H * 0.66 * k, x + 4 + H * 0.04 * k, H * 0.86 * k), fill=(*YELLOW, 255))
        # a soft shadow so it reads on any picture
        sh = lay.copy()
        sh.putalpha(lay.getchannel("A").point(lambda v: v * 0.55))
        black = Image.new("RGBA", c.size, (0, 0, 0, 0))
        black.paste((0, 0, 0, 255), mask=sh.getchannel("A"))
        c.put(black, dx=4, dy=5, alpha=0.7)
        c.put(lay)
    elif kind == "tt-chapter":
        p = _p(t, 0, 0.5)
        q = _p(t, 0.25, 0.75)
        lay, d = c.layer()
        c.text(d, 500, H * 0.27, L[0].upper(), "oswald-m", 64, YELLOW, max_w=900, anchor="mm")
        c.put(lay, alpha=p, dy=(1 - p) * 24)
        w = 260 * p
        lay, d = c.layer()
        d.rectangle(c.q(500 - w, H * 0.43, 500 + w, H * 0.43 + 5), fill=(255, 255, 255, 200))
        c.put(lay)
        lay, d = c.layer()
        c.text(d, 500, H * 0.7, L[1], "poppins", 118, WHITE, max_w=960, anchor="mm")
        c.put(lay, alpha=q, dy=(1 - q) * 30)
    # ------------------------------------------------------------ v0.4.84 the niches' chapter title cards
    # (niches.py `chapter`): the same two lines as the Chapter card, your kicker and your title, each niche's style
    elif kind == "tt-chapter-file":
        # true crime: a dark case-file card with a red edge; the kicker types out, the title rises in
        p = _p(t, 0, 0.35)
        lay, d = c.layer()
        d.rectangle(c.q(40, H * 0.1, 960, H * 0.9), fill=(12, 12, 14, 215))
        d.rectangle(c.q(40, H * 0.1, 52, H * 0.9), fill=(*RED, 255))
        d.rectangle(c.q(90, H * 0.47, 920, H * 0.47 + 3), fill=(255, 255, 255, 70))
        c.put(lay, alpha=p, dx=-(1 - p) * 60)
        lay, d = c.layer()
        w = c.text(d, 92, H * 0.31, L[0].upper(), "mono", 54, YELLOW, max_w=820)
        c.put(_reveal(c, lay, 92 + w * _p(t, 0.2, 0.75) + 1e-3), alpha=float(t >= 0.2))
        q = _p(t, 0.45, 0.95)
        lay, d = c.layer()
        c.text(d, 90, H * 0.69, L[1], "oswald", 104, WHITE, max_w=840)
        c.put(lay, alpha=q, dy=(1 - q) * 26)
    elif kind == "tt-chapter-match":
        # football: a matchday bar, the green kicker tab first, the title panel slides out of it
        p = _p(t, 0, 0.35)
        q = _p(t, 0.2, 0.7)
        lay, d = c.layer()
        tab_w = min(420, 60 + c.fit(L[0].upper(), "barlow", 60, 360).getlength(L[0].upper()) / c.k)
        d.polygon([tuple(v * c.k for v in xy) for xy in [(40, H * 0.2), (40 + tab_w + 30, H * 0.2), (40 + tab_w, H * 0.44), (40, H * 0.44)]],
                  fill=(124, 255, 79, 255))
        c.text(d, 64, H * 0.32, L[0].upper(), "barlow", 60, INK, max_w=360)
        c.put(lay, alpha=p, dx=-(1 - p) * 80)
        lay, d = c.layer()
        d.polygon([tuple(v * c.k for v in xy) for xy in [(40, H * 0.46), (960, H * 0.46), (930, H * 0.86), (40, H * 0.86)]], fill=(10, 14, 12, 225))
        d.rectangle(c.q(40, H * 0.46, 960, H * 0.46 + 6), fill=(124, 255, 79, 255))
        c.text(d, 72, H * 0.67, L[1].upper(), "bebas", 128, WHITE, max_w=840)
        c.put(_reveal(c, lay, 40 + 940 * q + 1e-3), alpha=float(q > 0))
    elif kind == "tt-chapter-round":
        # boxing & MMA: the kicker punches in big and red, bars shoot out to the sides, the title lands under it
        p = _p(t, 0, 0.3)
        lay, d = c.layer()
        c.text(d, 500, H * 0.33, L[0].upper(), "anton", 140, (255, 59, 48), max_w=760, anchor="mm")
        c.put(lay, alpha=min(1.0, p * 2), scale=1.35 - 0.35 * p, origin=(500, H * 0.33))
        w = 330 * _p(t, 0.15, 0.5)
        lay, d = c.layer()
        tw = min(760, c.fit(L[0].upper(), "anton", 140, 760).getlength(L[0].upper()) / c.k)
        d.rectangle(c.q(500 - tw / 2 - 30 - w, H * 0.33 - 4, 500 - tw / 2 - 30, H * 0.33 + 4), fill=(255, 59, 48, 255))
        d.rectangle(c.q(500 + tw / 2 + 30, H * 0.33 - 4, 500 + tw / 2 + 30 + w, H * 0.33 + 4), fill=(255, 59, 48, 255))
        c.put(lay)
        q = _p(t, 0.35, 0.8)
        lay, d = c.layer()
        c.text(d, 500, H * 0.76, L[1].upper(), "bebas", 112, WHITE, max_w=940, anchor="mm")
        c.put(lay, alpha=q, dy=(1 - q) * 28)
    elif kind == "tt-chapter-arena":
        # wrestling: a gold title with a dark outline flashes in, the kicker between two gold rules
        p = _p(t, 0, 0.45)
        lay, d = c.layer()
        f = c.fit(L[1].upper(), "anton", 150, 920)
        d.text((500 * c.k, H * 0.66 * c.k), L[1].upper(), font=f, anchor="mm", fill=(255, 255, 255, 255),
               stroke_width=max(1, round(6 * c.k)), stroke_fill=(27, 10, 46, 255))
        a = np.asarray(lay).copy()
        ys = np.linspace(0, 1, a.shape[0])[:, None]
        gold = np.stack([255 - 30 * ys, 214 - 90 * ys, 90 - 60 * ys], -1)
        inner = (a[..., 0] > 200)[..., None]
        a[..., :3] = np.where(inner, gold, a[..., :3]).astype(np.uint8)
        c.put(Image.fromarray(a), alpha=p, scale=0.86 + 0.14 * p, origin=(500, H * 0.66))
        flash = max(0.0, 1 - abs(t - 0.4) / 0.18)
        if flash > 0:
            lay, d = c.layer()
            d.text((500 * c.k, H * 0.66 * c.k), L[1].upper(), font=f, anchor="mm", fill=(255, 255, 255, 255))
            c.put(lay, alpha=0.7 * flash)
        q = _p(t, 0.3, 0.8)
        lay, d = c.layer()
        tw = c.text(d, 500, H * 0.24, L[0].upper(), "oswald-m", 56, WHITE, max_w=700, anchor="mm")
        for side in (-1, 1):
            x0 = 500 + side * (tw / 2 + 24)
            x1 = x0 + side * 150 * q
            d.rectangle(c.q(min(x0, x1), H * 0.24 - 2.5, max(x0, x1), H * 0.24 + 2.5), fill=(255, 201, 60, 255))
        c.put(lay, alpha=q)
    elif kind == "tt-chapter-marquee":
        # entertainment: a marquee frame whose bulbs light up one after another around the title
        p = _p(t, 0, 0.4)
        lay, d = c.layer()
        d.rounded_rectangle(c.q(60, H * 0.1, 940, H * 0.9), radius=34 * c.k, fill=(18, 8, 20, 200),
                            outline=(255, 95, 162, 255), width=max(1, round(5 * c.k)))
        c.put(lay, alpha=p, scale=0.94 + 0.06 * p, origin=(500, H / 2))
        lay, d = c.layer()
        bulbs = [(x, H * 0.1) for x in np.linspace(110, 890, 14)] + [(x, H * 0.9) for x in np.linspace(890, 110, 14)]
        lit = int(len(bulbs) * _p(t, 0.15, 0.85) + 0.5)
        for i, (x, y) in enumerate(bulbs):
            on = i < lit
            r = 9 if on else 7
            d.ellipse(c.q(x - r, y - r, x + r, y + r), fill=(255, 236, 170, 255) if on else (120, 70, 90, 255))
        c.put(lay, alpha=p)
        q = _p(t, 0.3, 0.8)
        lay, d = c.layer()
        c.text(d, 500, H * 0.33, L[0].upper(), "poppins", 50, (255, 95, 162), max_w=760, anchor="mm")
        c.text(d, 500, H * 0.62, L[1], "poppins", 104, WHITE, max_w=800, anchor="mm")
        c.put(lay, alpha=q, dy=(1 - q) * 18)
    elif kind == "tt-chapter-archive":
        # history: a quiet serif card, the kicker letter-spaced over a double rule with a diamond in the middle
        p = _p(t, 0, 0.55)
        cream = (243, 230, 200)
        lay, d = c.layer()
        _spaced(c, d, 500, H * 0.24, L[0].upper(), "serif", 46, cream, 9, max_w=860)
        c.put(lay, alpha=p)
        w = 380 * _p(t, 0.15, 0.65)
        lay, d = c.layer()
        for y in (H * 0.42, H * 0.42 + 9):
            d.rectangle(c.q(500 - w, y, 500 + w, y + 2), fill=(*cream, 200))
        s = 13 * _p(t, 0.4, 0.65)
        d.polygon([tuple(v * c.k for v in xy) for xy in [(500, H * 0.42 + 5.5 - s), (500 + s, H * 0.42 + 5.5), (500, H * 0.42 + 5.5 + s), (500 - s, H * 0.42 + 5.5)]],
                  fill=(*cream, 255))
        c.put(lay)
        q = _p(t, 0.35, 0.9)
        lay, d = c.layer()
        c.text(d, 500, H * 0.7, L[1], "serif", 118, cream, max_w=940, anchor="mm")
        c.put(lay, alpha=q, dy=(1 - q) * 14)
    elif kind == "tt-chapter-ledger":
        # business: left-aligned, an accent bar grows, the kicker in green, the title wipes in, a rule draws under it
        p = _p(t, 0, 0.35)
        teal = (79, 209, 139)
        lay, d = c.layer()
        d.rectangle(c.q(50, H * 0.5 - H * 0.36 * p, 60, H * 0.5 + H * 0.36 * p), fill=(*teal, 255))
        c.put(lay)
        q = _p(t, 0.15, 0.55)
        lay, d = c.layer()
        c.text(d, 92, H * 0.28, L[0].upper(), "inter", 46, teal, max_w=860)
        c.put(lay, alpha=q, dx=-(1 - q) * 30)
        r = _p(t, 0.3, 0.8)
        lay, d = c.layer()
        tw = c.text(d, 90, H * 0.56, L[1], "inter", 100, WHITE, max_w=880)
        c.put(_reveal(c, lay, 90 + tw * r + 1e-3), alpha=float(r > 0))
        lay, d = c.layer()
        d.rectangle(c.q(92, H * 0.8, 92 + min(880, tw) * _p(t, 0.5, 0.95), H * 0.8 + 3), fill=(255, 255, 255, 150))
        c.put(lay)
    elif kind == "tt-chapter-mind":
        # psychology: a thin circle draws itself, the kicker and the title fade in beside it, unhurried
        p = _p(t, 0, 0.8)
        blue = (140, 190, 255)
        lay, d = c.layer()
        cx, cy, r = 130, H * 0.5, min(110, H * 0.38)
        d.arc(c.q(cx - r, cy - r, cx + r, cy + r), start=-90, end=-90 + 360 * p, fill=(*blue, 255), width=max(1, round(4 * c.k)))
        rr = r * 0.18 * _p(t, 0.5, 0.9)
        d.ellipse(c.q(cx - rr, cy - rr, cx + rr, cy + rr), fill=(*blue, 255))
        c.put(lay)
        q = _p(t, 0.25, 0.75)
        lay, d = c.layer()
        _spaced(c, d, 290, H * 0.33, L[0].upper(), "oswald-r", 44, blue, 6, max_w=680, anchor="lm")
        c.put(lay, alpha=q)
        q2 = _p(t, 0.4, 0.95)
        lay, d = c.layer()
        c.text(d, 288, H * 0.62, L[1], "inter", 92, (236, 242, 250), max_w=690)
        c.put(lay, alpha=q2, dx=(1 - q2) * 16)
    elif kind == "tt-chapter-light":
        # faith: a soft glow opens (layered translucent ellipses, no blur), the kicker in warm gold, the title in serif
        p = _p(t, 0, 0.7)
        gold = (238, 200, 120)
        lay, d = c.layer()
        for i in range(14):
            f = 1 - i / 14
            rx, ry = 470 * f * (0.6 + 0.4 * p), H * 0.48 * f * (0.6 + 0.4 * p)
            d.ellipse(c.q(500 - rx, H / 2 - ry, 500 + rx, H / 2 + ry), fill=(255, 226, 170, int(10 + 6 * i * p)))
        c.put(lay, alpha=0.55 * p)
        q = _p(t, 0.2, 0.7)
        lay, d = c.layer()
        _spaced(c, d, 500, H * 0.28, L[0].upper(), "serif", 44, gold, 7, max_w=820)
        w = 150 * q
        d.rectangle(c.q(500 - w, H * 0.42, 500 + w, H * 0.42 + 2.5), fill=(*gold, 220))
        c.put(lay, alpha=q)
        q2 = _p(t, 0.4, 0.95)
        lay, d = c.layer()
        c.text(d, 500, H * 0.67, L[1], "serif", 116, (255, 248, 235), max_w=940, anchor="mm")
        c.put(lay, alpha=q2, dy=(1 - q2) * 16)
    return c.done()


# ====================================================================== v0.4.85 the niches' second chapter cards
# Same two lines (your kicker, your title), the intro plays once and holds. Pillow only, no blur.

def _ch_redacted(c, t, L):
    # true crime: black redaction bars cover the title, then slide away one after another
    H = c.H
    p = _p(t, 0, 0.3)
    lay, d = c.layer()
    tw = c.text(d, 60, H * 0.27, L[0].upper(), "mono", 50, (235, 235, 235), max_w=880)
    d.rectangle(c.q(60, H * 0.37, 60 + min(880, tw), H * 0.37 + 4), fill=(*RED, 255))
    c.put(lay, alpha=p)
    lay, d = c.layer()
    w = min(900, c.text(d, 60, H * 0.66, L[1].upper(), "oswald", 112, WHITE, max_w=900))
    c.put(lay, alpha=float(t >= 0.27))  # only once the bars cover it
    lay, d = c.layer()
    for i in range(3):  # three bars wipe in over the title, then each shrinks away to the right
        g = _p(t, 0.04 * i, 0.18 + 0.04 * i)
        q = _p(t, 0.3 + 0.12 * i, 0.6 + 0.12 * i)
        x0 = 50 + (w + 20) * i / 3
        x1 = x0 + (w + 20) / 3 * g
        x0 = x0 + (x1 - x0) * q
        if x1 - x0 > 0.5:
            d.rectangle(c.q(x0, H * 0.5, x1, H * 0.84), fill=(8, 8, 8, 255))
    c.put(lay)


def _ch_pitch(c, t, L):
    # football: the halfway line and the centre circle draw themselves, the title lands on the line
    H = c.H
    p = _p(t, 0, 0.6)
    lay, d = c.layer()
    r = H * 0.36
    d.arc(c.q(500 - r, H / 2 - r, 500 + r, H / 2 + r), start=-90, end=-90 + 360 * p, fill=(255, 255, 255, 150), width=max(1, round(4 * c.k)))
    w = 480 * _p(t, 0.1, 0.5)
    d.rectangle(c.q(500 - w, H / 2 - 2, 500 + w, H / 2 + 2), fill=(124, 255, 79, 220))
    c.put(lay)
    q = _p(t, 0.3, 0.7)
    lay, d = c.layer()
    c.text(d, 500, H * 0.27, L[0].upper(), "barlow", 54, (124, 255, 79), max_w=700, anchor="mm")
    c.put(lay, alpha=q, dy=-(1 - q) * 20)
    q2 = _p(t, 0.4, 0.85)
    lay, d = c.layer()
    c.text(d, 500, H * 0.72, L[1].upper(), "bebas", 124, WHITE, max_w=920, anchor="mm")
    c.put(lay, alpha=q2, dy=(1 - q2) * 24)


def _ch_corners(c, t, L):
    # boxing: a red and a blue corner panel slam in from the sides, the title between them
    H = c.H
    p = _p(t, 0, 0.3)
    lay, d = c.layer()
    d.polygon([tuple(v * c.k for v in xy) for xy in [(0, H * 0.12), (140, H * 0.12), (100, H * 0.88), (0, H * 0.88)]], fill=(214, 24, 24, 255))
    c.put(lay, dx=-(1 - p) * 160)
    lay, d = c.layer()
    d.polygon([tuple(v * c.k for v in xy) for xy in [(900, H * 0.12), (1000, H * 0.12), (1000, H * 0.88), (860, H * 0.88)]], fill=(30, 90, 220, 255))
    c.put(lay, dx=(1 - p) * 160)
    q = _p(t, 0.2, 0.55)
    lay, d = c.layer()
    c.text(d, 500, H * 0.3, L[0].upper(), "anton", 64, WHITE, max_w=660, anchor="mm")
    c.put(lay, alpha=q)
    q2 = _p(t, 0.35, 0.75)
    lay, d = c.layer()
    c.text(d, 500, H * 0.66, L[1].upper(), "anton", 120, WHITE, max_w=700, anchor="mm")
    c.put(lay, alpha=min(1.0, q2 * 2), scale=1.25 - 0.25 * q2, origin=(500, H * 0.66))


def _ch_ropes(c, t, L):
    # wrestling: three ropes stretch across, the title springs in over them
    H = c.H
    for i, col in enumerate([(230, 33, 23), (255, 255, 255), (40, 90, 220)]):
        q = _p(t, 0.05 * i, 0.4 + 0.05 * i)
        lay, d = c.layer()
        y = H * (0.38 + 0.14 * i)
        d.rectangle(c.q(500 - 480 * q, y - 4, 500 + 480 * q, y + 4), fill=(*col, 255))
        c.put(lay)
    q = _p(t, 0.3, 0.6)
    lay, d = c.layer()
    f = c.fit(L[1].upper(), "anton", 132, 900)
    d.text((500 * c.k, H * 0.52 * c.k), L[1].upper(), font=f, anchor="mm", fill=(255, 214, 90, 255),
           stroke_width=max(1, round(6 * c.k)), stroke_fill=(27, 10, 46, 255))
    bounce = 1 + 0.12 * math.sin(min(1.0, q) * math.pi) if q < 1 else 1.0
    c.put(lay, alpha=min(1.0, q * 2), scale=bounce * (0.7 + 0.3 * q), origin=(500, H * 0.52))
    q2 = _p(t, 0.15, 0.5)
    lay, d = c.layer()
    c.text(d, 500, H * 0.15, L[0].upper(), "oswald-m", 50, WHITE, max_w=760, anchor="mm")
    c.put(lay, alpha=q2)


def _ch_premiere(c, t, L):
    # entertainment: two spotlight beams sweep up from the bottom corners, the title in the light
    H = c.H
    p = _p(t, 0, 0.5)
    lay, d = c.layer()
    for side in (-1, 1):
        bx = 500 + side * 520
        tx = 500 + side * (420 - 300 * p)
        d.polygon([tuple(v * c.k for v in xy) for xy in [(bx, H), (bx + side * -60, H), (tx - 110, 0), (tx + 110, 0)]], fill=(255, 236, 190, 40))
    c.put(lay, alpha=p)
    q = _p(t, 0.25, 0.65)
    lay, d = c.layer()
    _spaced(c, d, 500, H * 0.28, L[0].upper(), "poppins", 42, (226, 190, 110), 8, max_w=760)
    c.put(lay, alpha=q)
    q2 = _p(t, 0.4, 0.9)
    lay, d = c.layer()
    c.text(d, 500, H * 0.64, L[1], "poppins", 108, WHITE, max_w=860, anchor="mm")
    c.put(lay, alpha=q2, scale=0.92 + 0.08 * q2, origin=(500, H * 0.64))


def _ch_stamp(c, t, L):
    # history: the kicker is stamped in a double-ruled box (it thumps down), the serif title fades in
    H = c.H
    p = _p(t, 0, 0.25)
    ink = (196, 60, 40)
    lay, d = c.layer()
    f = c.fit(L[0].upper(), "oswald", 56, 600)
    tw = f.getlength(L[0].upper()) / c.k
    x0, x1 = 500 - tw / 2 - 30, 500 + tw / 2 + 30
    d.rectangle(c.q(x0, H * 0.12, x1, H * 0.42), outline=(*ink, 255), width=max(1, round(4 * c.k)))
    d.rectangle(c.q(x0 + 9, H * 0.12 + 9, x1 - 9, H * 0.42 - 9), outline=(*ink, 255), width=max(1, round(2 * c.k)))
    d.text((500 * c.k, H * 0.27 * c.k), L[0].upper(), font=f, anchor="mm", fill=(*ink, 255))
    c.put(lay, alpha=min(1.0, p * 3), scale=1.5 - 0.5 * p, origin=(500, H * 0.27))
    q = _p(t, 0.3, 0.85)
    lay, d = c.layer()
    c.text(d, 500, H * 0.7, L[1], "serif", 112, (243, 230, 200), max_w=940, anchor="mm")
    c.put(lay, alpha=q, dy=(1 - q) * 12)


def _ch_chart(c, t, L):
    # business: a rising line draws itself on the left (an emblem, no values), kicker and title beside it
    H = c.H
    teal = (79, 209, 139)
    pts = [(50, H * 0.8), (110, H * 0.62), (160, H * 0.68), (220, H * 0.4), (270, H * 0.46), (330, H * 0.2)]
    p = _p(t, 0, 0.6)
    lay, d = c.layer()
    d.rectangle(c.q(50, H * 0.84, 340, H * 0.84 + 3), fill=(255, 255, 255, 120))
    n = (len(pts) - 1) * p
    shown = pts[:int(n) + 1]
    if int(n) < len(pts) - 1:
        a, b = pts[int(n)], pts[int(n) + 1]
        f = n - int(n)
        shown = shown + [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)]
    if len(shown) > 1:
        d.line([(x * c.k, y * c.k) for x, y in shown], fill=(*teal, 255), width=max(1, round(6 * c.k)), joint="curve")
    x, y = shown[-1]
    d.ellipse(c.q(x - 9, y - 9, x + 9, y + 9), fill=(*teal, 255))
    c.put(lay)
    q = _p(t, 0.2, 0.6)
    lay, d = c.layer()
    c.text(d, 400, H * 0.3, L[0].upper(), "inter", 44, teal, max_w=580)
    c.put(lay, alpha=q, dx=-(1 - q) * 24)
    q2 = _p(t, 0.35, 0.8)
    lay, d = c.layer()
    c.text(d, 398, H * 0.62, L[1], "inter", 92, WHITE, max_w=580)
    c.put(lay, alpha=q2, dx=-(1 - q2) * 24)


def _ch_ripple(c, t, L):
    # psychology: rings spread out from the centre and fade, the title settles in the middle
    H = c.H
    blue = (140, 190, 255)
    lay, d = c.layer()
    for i in range(3):
        q = _p(t, 0.1 * i, 0.8 + 0.1 * i)
        r = H * (0.12 + 0.5 * q)
        a = int(200 * (1 - q) + 30)
        d.ellipse(c.q(500 - r * 1.6, H / 2 - r, 500 + r * 1.6, H / 2 + r), outline=(*blue, a), width=max(1, round(3 * c.k)))
    c.put(lay)
    q = _p(t, 0.3, 0.8)
    lay, d = c.layer()
    _spaced(c, d, 500, H * 0.3, L[0].upper(), "oswald-r", 40, blue, 6, max_w=700)
    c.put(lay, alpha=q)
    q2 = _p(t, 0.45, 1.0)
    lay, d = c.layer()
    c.text(d, 500, H * 0.62, L[1], "inter", 96, (236, 242, 250), max_w=880, anchor="mm")
    c.put(lay, alpha=q2)


def _ch_dawn(c, t, L):
    # faith: a half-sun rises over a horizon line, rays open, the serif title below
    H = c.H
    gold = (238, 200, 120)
    p = _p(t, 0, 0.7)
    lay, d = c.layer()
    w = 300 * _p(t, 0, 0.4)
    hy = H * 0.4
    d.rectangle(c.q(500 - w, hy - 1.5, 500 + w, hy + 1.5), fill=(*gold, 255))
    r = 62
    cy = hy + r * (1 - p)  # the sun rises out of the line
    lay2, d2 = c.layer()
    d2.ellipse(c.q(500 - r, cy - r, 500 + r, cy + r), outline=(*gold, 255), width=max(1, round(4 * c.k)))
    for kk in range(7):
        ang = math.radians(180 + 30 * kk)
        rr = r + 14 + 26 * _p(t, 0.4, 0.8)
        d2.line([((500 + math.cos(ang) * (r + 12)) * c.k, (cy + math.sin(ang) * (r + 12)) * c.k),
                 ((500 + math.cos(ang) * rr) * c.k, (cy + math.sin(ang) * rr) * c.k)], fill=(*gold, 255), width=max(1, round(3 * c.k)))
    m = Image.new("L", c.size, 0)  # only what is above the horizon shows
    ImageDraw.Draw(m).rectangle((0, 0, c.size[0], round(hy * c.k)), fill=255)
    lay2.putalpha(Image.fromarray(np.minimum(np.asarray(lay2.getchannel("A")), np.asarray(m))))
    c.put(lay2)
    c.put(lay)
    q = _p(t, 0.3, 0.75)
    lay, d = c.layer()
    _spaced(c, d, 500, H * 0.53, L[0].upper(), "serif", 38, gold, 7, max_w=820)
    c.put(lay, alpha=q)
    q2 = _p(t, 0.45, 0.95)
    lay, d = c.layer()
    c.text(d, 500, H * 0.77, L[1], "serif", 104, (255, 248, 235), max_w=940, anchor="mm")
    c.put(lay, alpha=q2, dy=(1 - q2) * 14)


def _ch_focus(c, t, L):
    # general: viewfinder corner brackets close in on the title
    H = c.H
    p = _p(t, 0, 0.45)
    gap = 60 * (1 - p)
    lay, d = c.layer()
    x0, y0, x1, y1 = 70 - gap, H * 0.12 - gap * 0.4, 930 + gap, H * 0.88 + gap * 0.4
    lw, arm = 5, 60
    for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.rectangle(c.q(min(x, x + sx * arm), min(y, y + sy * lw), max(x, x + sx * arm), max(y, y + sy * lw)), fill=(255, 255, 255, 230))
        d.rectangle(c.q(min(x, x + sx * lw), min(y, y + sy * arm), max(x, x + sx * lw), max(y, y + sy * arm)), fill=(255, 255, 255, 230))
    c.put(lay, alpha=p)
    q = _p(t, 0.25, 0.65)
    lay, d = c.layer()
    c.text(d, 500, H * 0.3, L[0].upper(), "oswald-m", 50, YELLOW, max_w=760, anchor="mm")
    c.put(lay, alpha=q)
    q2 = _p(t, 0.35, 0.8)
    lay, d = c.layer()
    c.text(d, 500, H * 0.64, L[1], "poppins", 104, WHITE, max_w=820, anchor="mm")
    c.put(lay, alpha=q2, dy=(1 - q2) * 20)


CHAPTERS_MORE = {"tt-chapter-redacted": _ch_redacted, "tt-chapter-pitch": _ch_pitch, "tt-chapter-corners": _ch_corners,
                 "tt-chapter-ropes": _ch_ropes, "tt-chapter-premiere": _ch_premiere, "tt-chapter-stamp": _ch_stamp,
                 "tt-chapter-chart": _ch_chart, "tt-chapter-ripple": _ch_ripple, "tt-chapter-dawn": _ch_dawn,
                 "tt-chapter-focus": _ch_focus}
