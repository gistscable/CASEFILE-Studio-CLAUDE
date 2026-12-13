"""v0.4.82 Business graphics, added to the documentary collection.

  revenue    Revenue line      three or more amounts of one measure with their years ("Revenue grew from $40 million in
                               2016 to $310 million in 2019 and $1.2 billion in 2022"): a line from zero through each year
  stock      Stock move        a share price move the narration gives ("shares fell 38 per cent in a single day, from $64
                               to $39.70"): the move large, with the prices from and to when said
  funding    Funding rounds    two or more funding rounds with their amounts ("$2 million in a seed round in 2012, $15
                               million in a Series A ..."): a column for each, from zero
  deal       Deal              one company buying another for a price ("was acquired by Halvorsen Group for $2.3 billion"):
                               the buyer, the bought and the price

Every name, amount, per cent and year is the narration's; nothing is worked out (no growth rates, no multiples).
"""
from __future__ import annotations

import re

from PIL import Image, ImageDraw

from .. import anim as A
from .. import draw as D
from ..core import Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import documentary as _DOC  # the collection is registered before these are added

YR = r"(?:19[0-9]{2}|20[0-4][0-9])"
MONEY = r"(?P<cur>[£$€₦¥])\s?(?P<raw>\d[\d,]*(?:\.\d+)?)\s*(?P<sc>trillion|billion|million|thousand|bn|m|k)?\b"
CO = r"[A-Z][\w'’&.-]*(?:\s+(?:[A-Z][\w'’&.-]*|of|and|&)){0,4}"
_NOT_CO = {"In", "On", "By", "The", "A", "An", "Its", "Their", "His", "Her", "Then", "But", "And", "After", "Before", "When"}


def _money(m, cur="cur", raw="raw", sc="sc"):
    sn = K.stat_number(m.group(raw), m.group(sc), m.group(cur))
    if not sn:
        return None
    return dict(sn, amount=sn["num"] * K.SCALE.get((m.group(sc) or "").lower(), 1), cur=m.group(cur))


def _co(name):
    toks = name.split()
    while toks and toks[0] in _NOT_CO:
        toks = toks[1:]
    while toks and toks[-1] in ("of", "and", "&"):
        toks = toks[:-1]
    return " ".join(toks)


def _poly(c, pts, color, alpha):
    """A filled shape (an arrow head), drawn supersampled."""
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    w, h = int(max(p[0] for p in pts) - x0) + 2, int(max(p[1] for p in pts) - y0) + 2
    S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    ImageDraw.Draw(im).polygon([((x - x0) * S, (y - y0) * S) for x, y in pts], fill=D.col(color))
    D.blit(c, im.resize((w, h), Image.LANCZOS), x0, y0, alpha)


MONTHS = r"January|February|March|April|May|June|July|August|September|October|November|December"
LEAD_DATE = re.compile(rf"^\s*(?:On\s+|By\s+)?(\d{{1,2}}\s+(?:{MONTHS})\s+{YR}|(?:{MONTHS})\s+\d{{1,2}},\s+{YR})\b")


def _date(s, before):
    """The date the sentence gives before `before` (as written)."""
    d = next((d.text for d in s.dates if d.start < before), "")
    if d:
        return d
    m = LEAD_DATE.match(s.text)
    return m.group(1) if m and m.start(1) < before else ""


def _whose(story, text, a, b):
    """The company a passage is about: the name the sentence opens with, else the story's subject."""
    who = _co(K.lead_name(text) or "")
    if who and not MEASURE.search(who) and who.lower() not in ("shares", "stock", "investors"):
        return who
    return story.subject or K.title_subject(story) or K.subject_of(story, a, b) or ""


def _money_text(st, f=1.0):
    """How an amount is shown: the narration's digits (counted up to them), with M / B for millions / billions."""
    if f >= 1 or st.get("num") is None:  # v0.5.1 a price typed without a number (or none yet) is shown as typed
        return f"{st['prefix']}{st['digits']}{st['suffix']}"
    return f"{st['prefix']}{K.fmt_value(st['num'] * f, st['decimals'])}{st['suffix']}"


# ============================================================ 1. REVENUE LINE (revenue)

MEASURE = re.compile(r"\b(revenue|revenues|sales|turnover|valuation|profit|profits|income|earnings|market value|market cap(?:italisation|italization)?|"
                     r"worth|assets under management|bookings|losses)\b", re.I)
PAIR_RE = re.compile(rf"{MONEY}(?:\s+(?:a year|annually|in revenue|in sales))?\s+(?:in|by|for)\s+(?:fiscal\s+)?(?P<y>{YR})\b")


@K.safe
def detect_revenue(story, a, b):
    text = story.window_text(a, b)
    mm = MEASURE.search(story.sentences[a].text)
    if not mm:
        return None
    pts = []
    for m in PAIR_RE.finditer(text):
        st = _money(m)
        if st:
            pts.append(dict(st, year=int(m.group("y")), phrase=m.group(0)[:40], at=m.start()))
    if len(pts) < 3 or len({p["cur"] for p in pts}) > 1:
        return None
    if any(pts[i]["year"] >= pts[i + 1]["year"] for i in range(len(pts) - 1)):
        return None
    if pts[0]["at"] >= len(story.sentences[a].text) or pts[-1]["at"] < len(text) - len(story.sentences[b - 1].text):
        return None
    measure = mm.group(1)
    who = _whose(story, story.sentences[a].text, a, b)
    pts = [{k: v for k, v in p.items() if k != "at"} for p in pts[:7]]
    return min(0.94, 0.84 + 0.03 * (len(pts) - 3)), {"measure": measure, "who": who, "points": pts}, [f"{len(pts)} years of {measure.lower()}"]


class RevenueGraphic(Graphic):
    def build(self):
        p = self.p
        ts = K.said(self, [q["phrase"] for q in p["points"]], start=0.7, step=0.9, gap=0.45)
        self.pts = [dict(q, t=t) for q, t in zip(p["points"], ts)]
        self.top = max(q["amount"] for q in self.pts)
        self.cue(0.05, "whoosh-mid-2", -10, "chart")
        for q in self.pts:
            self.cue(q["t"], "ticker-1", -13, str(q["year"]))
        self.cue(self.pts[-1]["t"] + 0.6, "click-mech-1", -11, "last point")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        K.header(c, th, p["measure"].upper(), (p.get("who") or "").upper(), t, e_out)
        x0, x1, y0, y1 = 240, 1680, 900, 360  # y0 is zero
        ea = A.ease(t, 0.15, 0.5)
        D.rect(c, x0 - 40, y0, x1 + 60, y0 + 3, th.c("muted"), ea * e_out)
        n = len(self.pts)
        xy = [(x0 + (x1 - x0) * i / (n - 1), y0 - (y0 - y1) * q["amount"] / self.top) for i, q in enumerate(self.pts)]
        shown = [i for i, q in enumerate(self.pts) if t >= q["t"]]
        if shown and shown[-1] >= 1:
            k = shown[-1]
            f = A.ease(t, self.pts[k]["t"], 0.45, A.out_cubic)
            (xa, ya), (xb, yb) = xy[k - 1], xy[k]
            line = xy[:k] + [(xa + (xb - xa) * f, ya + (yb - ya) * f)]
            D.polyline(c, line, th.c("accent"), 8, e_out)
        for i, (q, (x, y)) in enumerate(zip(self.pts, xy)):
            e = A.ease(t, q["t"] + (0.4 if i else 0), 0.35, A.out_back)
            if e <= 0:
                continue
            ef = min(1, e)
            D.rect(c, x - 1, y, x + 1, y0, th.c("muted"), ef * e_out * 0.5)
            d = int(30 * max(0.05, e))
            D.blit(c, D.disc(d, th.c("accent2" if i == n - 1 else "accent")), x - d / 2, y - d / 2, e_out)
            fc = A.prog(t, q["t"] + (0.4 if i else 0), 0.6)
            D.text(c, _money_text(q, A.out_cubic(fc)), th.display, 64, th.ink, x, y - 100, ef * e_out, anchor="c")
            D.text(c, str(q["year"]), th.heading, 40, th.muted, x, y0 + 24, ef * e_out, anchor="c")


# ============================================================ 2. STOCK MOVE (stock)

STOCK_RE = re.compile(r"\b(?:(?P<co>[A-Z][\w'’&.-]*(?:\s+[A-Z][\w'’&.-]*){0,3})(?:'s|’s)?\s+)?(?P<what>shares|stock|share price|stock price)\s+(?:have\s+|had\s+)?"
                      r"(?P<v>fell|dropped|plunged|plummeted|sank|tumbled|slumped|crashed|lost|rose|jumped|soared|surged|climbed|gained|rallied)\s+"
                      r"(?:by\s+)?(?:almost\s+|nearly\s+|more than\s+|over\s+)?(?P<pct>\d{1,3}(?:\.\d+)?)\s*(?:%|per cent|percent)")
WHEN_RE = re.compile(r"^\s*(?P<w>in a single day|in one day|in a day|that day|overnight|in a week|in a single week|in one week|in a month|"
                     r"in (?:a|one) session|in (?:a|one) trading session|that morning|in minutes|in hours|within hours|in after-hours trading)")
FROMTO_RE = re.compile(r"^[^.;]{0,30}?\bfrom\s+(?P<c1>[£$€₦¥])\s?(?P<a>\d[\d,]*(?:\.\d+)?)\s+to\s+(?P<c2>[£$€₦¥])\s?(?P<b>\d[\d,]*(?:\.\d+)?)")
DOWN = {"fell", "dropped", "plunged", "plummeted", "sank", "tumbled", "slumped", "crashed", "lost"}


@K.safe
def detect_stock(story, a, b):
    s = story.sentences[a]
    m = STOCK_RE.search(s.text)
    if not m:
        return None
    pct = K.number(m.group("pct"))
    if pct is None or pct <= 0 or (m.group("v") in DOWN and pct > 100):  # a fall cannot pass 100%; a rise can
        return None
    rest = s.text[m.end():]
    wm = WHEN_RE.match(rest)
    fm = FROMTO_RE.match(rest)
    frm = to = ""
    if fm:
        if fm.group("c1") != fm.group("c2"):
            return None
        fa, fb = K.number(fm.group("a")), K.number(fm.group("b"))
        down = m.group("v") in DOWN
        if fa is None or fb is None or (fb < fa) != down:
            return None  # "fell ... from $64 to $90" does not add up: leave it to the narration
        frm, to = fm.group("c1") + fm.group("a"), fm.group("c2") + fm.group("b")
    co = _co(m.group("co") or "")
    if not co or co.lower() in ("its", "the"):
        co = K.subject_of(story, a, b) or ""
    date = _date(s, m.start())
    return 0.9 + (0.03 if fm else 0), {"co": co, "what": m.group("what"), "verb": m.group("v"), "down": m.group("v") in DOWN,
                                        "pct": m.group("pct"), "when": wm.group("w") if wm else "", "from": frm, "to": to,
                                        "date": date, "phrase": m.group(0)[-30:]}, [f"{m.group('what')} {m.group('v')} {m.group('pct')}%"]


class StockGraphic(Graphic):
    def build(self):
        p = self.p
        self.t0 = max(0.4, self.at(p["phrase"], default=0.7) - 0.05)
        self.t_ft = max(self.t0 + 0.6, self.at(p["from"], default=self.t0 + 1.0) - 0.05) if p.get("from") else None
        self.cue(0.05, "whoosh-mid-1", -10, "panel")
        self.cue(self.t0, "sweep-down-1" if p["down"] else "sweep-up-2", -9, "the move")
        self.cue(self.t0 + 0.7, "impact-tr-1" if p["down"] else "sparkle-1", -10, "lands")
        if self.t_ft:
            self.cue(self.t_ft, "ticker-2", -13, "prices")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        kick = (p["date"].upper() + " · " if p.get("date") else "") + p["what"].upper()
        K.header(c, th, kick, (p.get("co") or "").upper(), t, e_out)
        col = th.accent2 if p["down"] else th.accent
        e = A.ease(t, self.t0, 0.5, A.out_quint)
        if e > 0:
            # the arrow
            ax, ay, s = 120, 400, 220
            dy = (1 - e) * (-40 if p["down"] else 40)
            pts = ([(ax, ay), (ax + s, ay), (ax + s / 2, ay + s * 0.9)] if p["down"] else [(ax, ay + s * 0.9), (ax + s, ay + s * 0.9), (ax + s / 2, ay)])
            _poly(c, [(x, y + dy) for x, y in pts], col, e * e_out)
            f = A.out_cubic(A.prog(t, self.t0, 0.7))
            pct = p["pct"]
            dec = len(pct.split(".")[1]) if "." in pct else 0
            shown = pct if f >= 1 else K.fmt_value(float(pct) * f, dec)
            sign = "−" if p["down"] else "+"
            D.text(c, f"{sign}{shown}%", th.display, 260, col, 400, 330, e * e_out)
            lab = (p["verb"] + (" " + p["when"] if p.get("when") else "")).upper()
            D.text(c, lab, th.heading, 52, th.ink, 404, 650, A.ease(t, self.t0 + 0.3, A.FAST) * e_out, tracking=0.04)
        if self.t_ft:
            ef = A.ease(t, self.t_ft, A.FAST)
            if ef > 0:
                D.text(c, p["from"], th.display, 84, th.muted, 404, 760, ef * e_out)
                fw = D.measure(p["from"], th.display, 84)[0] * 1.08
                el = A.ease(t, self.t_ft + 0.2, 0.4, A.out_cubic)
                D.rect(c, 404 + fw + 30, 812, 404 + fw + 30 + 140 * el, 818, th.c("muted"), e_out)
                D.text(c, p["to"], th.display, 84, col, 404 + fw + 200, 760, A.ease(t, self.t_ft + 0.45, A.FAST) * e_out)


# ============================================================ 3. FUNDING ROUNDS (funding)

ROUND_W = r"pre-seed|seed|angel|Series [A-H]|IPO|initial public offering|bridge round|growth round|Series [A-H] extension"
ROUND_RE = re.compile(rf"{MONEY}\s+(?:in|from|through|during)\s+(?:a|an|its|the|their)\s+(?P<r>{ROUND_W})(?:\s+(?:round|funding round|raise))?(?:\s+in\s+(?P<y>{YR}))?", re.I)
ROUND2_RE = re.compile(rf"\b(?:an?|its|the|their)\s+(?P<r>{ROUND_W})(?:\s+(?:round|funding round))?\s+(?:of|worth|that raised|raising)\s+{MONEY}(?:\s+in\s+(?P<y>{YR}))?", re.I)
RAISE_CTX = re.compile(r"\b(?:raised|raise|raising|funding|investors?|backed|valued|round|rounds)\b", re.I)


@K.safe
def detect_funding(story, a, b):
    text = story.window_text(a, b)
    if not RAISE_CTX.search(text):
        return None
    rounds, seen = [], set()
    for rx in (ROUND_RE, ROUND2_RE):
        for m in rx.finditer(text):
            st = _money(m)
            r = m.group("r")
            key = r.lower()
            if not st or key in seen:
                continue
            seen.add(key)
            name = r if r[0].isupper() else r.capitalize()
            rounds.append(dict(st, round=name.upper() if r.upper() == "IPO" else name, year=m.group("y") or "", phrase=m.group(0)[:40], at=m.start()))
    rounds.sort(key=lambda r: r["at"])
    if len(rounds) < 2 or len({r["cur"] for r in rounds}) > 1:
        return None
    if rounds[0]["at"] >= len(story.sentences[a].text) or rounds[-1]["at"] < len(text) - len(story.sentences[b - 1].text):
        return None
    ys = [int(r["year"]) for r in rounds if r["year"]]
    if any(ys[i] > ys[i + 1] for i in range(len(ys) - 1)):
        return None
    who = _whose(story, story.sentences[a].text, a, b)
    rounds = [{k: v for k, v in r.items() if k != "at"} for r in rounds[:6]]
    return min(0.94, 0.85 + 0.03 * (len(rounds) - 2)), {"who": who, "rounds": rounds}, [f"{len(rounds)} funding rounds"]


class FundingGraphic(Graphic):
    def build(self):
        p = self.p
        ts = K.said(self, [r["phrase"] for r in p["rounds"]], start=0.6, step=0.9, gap=0.45)
        self.rounds = [dict(r, t=t) for r, t in zip(p["rounds"], ts)]
        self.top = max(r["amount"] for r in self.rounds)
        self.cue(0.05, "whoosh-mid-2", -10, "panel")
        for r in self.rounds:
            self.cue(r["t"], "sweep-up-1", -14, r["round"])
            self.cue(r["t"] + 0.6, "click-mech-2", -12, "amount")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        K.header(c, th, "FUNDING", (p.get("who") or "").upper(), t, e_out)
        n = len(self.rounds)
        gap = 60
        w = min(300, (1680 - gap * (n - 1)) / n)
        x0 = 120 + (1680 - (w * n + gap * (n - 1))) / 2
        base, hmax = 860, 430
        D.rect(c, 100, base, 1820, base + 3, th.c("muted"), A.ease(t, 0.15, 0.5) * e_out)
        for i, r in enumerate(self.rounds):
            e = A.ease(t, r["t"], A.FAST)
            if e <= 0:
                continue
            x = x0 + i * (w + gap)
            f = A.ease(t, r["t"], 0.7, A.out_cubic)
            h = max(6, hmax * r["amount"] / self.top * f)
            col = th.c("accent2") if i == n - 1 else th.c("accent")
            D.blit(c, D.rounded(int(w), int(h) + 8, 8, col), x, base - h, e * e_out)
            D.rect(c, x, base - 1, x + w, base + 3, th.c("bg"), e * e_out)
            D.text(c, _money_text(r, f), th.display, int(min(76, w * 0.36)), th.ink, x + w / 2, base - h - 96, e * e_out, anchor="c")
            rs, rl = K.fit_block(r["round"].upper(), th.heading, int(w), 40, 20, 1, 2, floor=14)  # v0.5.1 two lines when longer
            for j, ln in enumerate(rl):
                D.text(c, ln, th.heading, rs, th.ink, x + w / 2, base + 22 + j * int(rs * 1.2), e * e_out, anchor="c")
            if r.get("year"):
                yy = base + 80 + (len(rl) - 1) * int(rs * 1.2)
                if D.measure(r["year"], th.label, 26, 0.14)[0] <= w + gap - 12:
                    D.text(c, r["year"], th.label, 26, th.muted, x + w / 2, yy, e * e_out, anchor="c", tracking=0.14)
                else:  # v0.5.1 longer words (your own): wrapped under its own bar, never into the next one
                    ys = K.fit(r["year"], th.label, w, 20, 12, 0.14, lines=2)
                    for j, ln in enumerate(D.wrap(r["year"], th.label, ys, int(w), 0.14)[:3]):
                        D.text(c, ln, th.label, ys, th.muted, x + w / 2, yy + j * D.lead(th.label, ys * 1.35), e * e_out, anchor="c", tracking=0.14)


# ============================================================ 4. DEAL (deal)

BUY_V = r"acquired|bought|purchased|took over|snapped up"
DEAL_A = re.compile(rf"(?P<buyer>{CO})\s+(?P<v>{BUY_V})\s+(?P<target>{CO})\s+for\s+(?:about\s+|around\s+|roughly\s+|nearly\s+|more than\s+|over\s+|a reported\s+)?{MONEY}")
DEAL_P = re.compile(rf"(?P<target>{CO})\s+was\s+(?P<v>acquired|bought|purchased|taken over|snapped up)\s+by\s+(?P<buyer>{CO})\s+for\s+(?:about\s+|around\s+|roughly\s+|nearly\s+|more than\s+|over\s+|a reported\s+)?{MONEY}")
DEAL_S = re.compile(rf"(?P<target>{CO})\s+(?P<v>sold)\s+(?:its|their|the)?\s*(?P<what>(?:[a-z]+\s+){{0,3}}?(?:business|division|unit|arm|stake|brand|company))?\s*to\s+(?P<buyer>{CO})\s+for\s+(?:about\s+|around\s+|roughly\s+|nearly\s+|more than\s+|over\s+|a reported\s+)?{MONEY}")
DEAL_YEAR = re.compile(rf"^\s*(?:In|By)\s+(?:(?:early|late|mid-)\s*)?({YR}),")


@K.safe
def detect_deal(story, a, b):
    s = story.sentences[a]
    for rx in (DEAL_P, DEAL_S, DEAL_A):
        m = rx.search(s.text)
        if not m:
            continue
        buyer, target = _co(m.group("buyer")), _co(m.group("target"))
        if not buyer or not target or buyer == target:
            continue
        st = _money(m)
        if not st:
            continue
        ym = DEAL_YEAR.match(s.text)
        date = _date(s, m.start()) or (ym.group(1) if ym else "")
        what = (m.groupdict().get("what") or "").strip()
        verb = {"acquired": "ACQUIRED", "bought": "BOUGHT", "purchased": "PURCHASED", "took over": "TOOK OVER", "taken over": "TOOK OVER",
                "snapped up": "SNAPPED UP", "sold": "BOUGHT"}[m.group("v")]
        if m.group("v") == "sold":
            verb = "BOUGHT"
        return 0.92, {"buyer": buyer, "target": target, "what": what, "verb": verb, "sold": m.group("v") == "sold", "price": st,
                      "date": date, "phrase": m.group(0)[:40], "price_phrase": m.group("cur") + m.group("raw")}, [f"{buyer} buys {target}"]
    return None


class DealGraphic(Graphic):
    def build(self):
        p = self.p
        self.t0 = max(0.4, self.at(p["phrase"], default=0.6) - 0.05)
        self.t_p = max(self.t0 + 0.8, self.at(p["price_phrase"], default=self.t0 + 1.4) - 0.05)
        self.cue(0.05, "whoosh-mid-1", -10, "panel")
        self.cue(self.t0, "whoosh-dir-r", -11, "the two companies")
        self.cue(self.t0 + 0.5, "impact-tr-2", -10, "the deal")
        self.cue(self.t_p, "ticker-1", -12, "the price")
        self.cue(self.t_p + 0.8, "click-mech-1", -11, "price lands")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        K.header(c, th, ("THE DEAL · " + p["date"].upper()) if p.get("date") else "THE DEAL", "", t, e_out)
        e = A.ease(t, self.t0, 0.5, A.out_quint)
        # the buyer left, the bought right, the arrow from the bought to the buyer
        for side, name, sub in ((-1, p["buyer"], "BUYER"), (1, p["target"], (p["what"] or "").upper())):
            x = 960 + side * 470
            w, h = 700, 210
            D.blit(c, D.rounded(w, h, 18, th.c("bg2"), th.c("accent" if side < 0 else "muted"), 3), x - w / 2 + side * (1 - e) * 120, 300, e * e_out)
            ns = K.fit(name.upper(), th.display, w - 60, 84, 30)
            D.text(c, name.upper(), th.display, ns, th.ink, x + side * (1 - e) * 120, 300 + h / 2 - ns * 0.62, e * e_out, anchor="c")
            if sub and side > 0:
                D.text(c, sub, th.label, 22, th.muted, x, 300 + h + 20, e * e_out, anchor="c", tracking=0.18)
        ea = A.ease(t, self.t0 + 0.4, 0.4, A.out_cubic)
        if ea > 0:
            D.rect(c, 960 + 100 - 200 * ea, 402, 960 + 100, 408, th.c("accent"), e_out)
            verb = p["verb"] or ""
            if D.measure(verb, th.label, 22, 0.2)[0] <= 220:
                D.text(c, verb, th.label, 22, th.accent, 960, 360, ea * e_out, anchor="c", tracking=0.2)
            else:  # v0.5.1 longer words stay in the gap between the two boxes, above the arrow
                vs = K.fit(verb, th.label, 220, 22, 13, 0.2, lines=3)
                vl = D.wrap(verb, th.label, vs, 220, 0.2)[:3]
                lh = D.lead(th.label, round(vs * 1.3))
                for j, ln in enumerate(vl):
                    D.text(c, ln, th.label, vs, th.accent, 960, 380 - vs - (len(vl) - 1 - j) * lh, ea * e_out, anchor="c", tracking=0.2)
            hx = 960 + 100 - 200 * ea
            _poly(c, [(hx - 26, 405), (hx + 2, 389), (hx + 2, 421)], th.accent, ea * e_out)
        ep = A.ease(t, self.t_p, A.FAST)
        if ep > 0:
            f = A.out_cubic(A.prog(t, self.t_p, 0.8))
            D.text(c, _money_text(p["price"], f), th.display, 200, th.accent, 960, 610, ep * e_out, anchor="c")


# ============================================================ registration

THEMES = {
    "revenue": Theme("doc-revenue", bg="#0A0F14", bg2="#131B23", ink="#F2F6FA", muted="#94A1B0", accent="#3DD6A3", accent2="#F4C152",
                     display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "stock": Theme("doc-stock", bg="#0B0D11", bg2="#161A21", ink="#F4F6F9", muted="#96A0AF", accent="#3DD6A3", accent2="#FF5A5F",
                   display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "funding": Theme("doc-funding", bg="#0C0B14", bg2="#181624", ink="#F6F4FF", muted="#A19DB5", accent="#8C7CFF", accent2="#3DD6A3",
                     display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "deal": Theme("doc-deal", bg="#0B0C0E", bg2="#17191D", ink="#F5F5F3", muted="#9C9E9F", accent="#E8B547", accent2="#5AA9FF",
                  display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
}
_F = ("bg", "bg2", "ink", "muted", "accent", "accent2")


def _set(*colors):
    return dict(zip(_F, colors))


def _looks(name, b, c, why):
    return {"palettes": [("A", name, None), b, c], "size": (0.85, 1.15), "fonts": ("condensed", "sans", "geometric"), "place": True,
            "present": {"prefer": "own", "why": why}}


LOOKS = {
    "revenue": _looks("Market green", ("B", "Navy & gold", _set("#0A1020", "#141C33", "#F2F4FA", "#97A1BC", "#F4C152", "#3DD6A3")),
                      ("C", "Black & blue", _set("#0B0B0C", "#17171A", "#F7F5F0", "#9D9A93", "#5AA9FF", "#F4C152")),
                      "a line from zero through each year"),
    "stock": _looks("Terminal red & green", ("B", "Navy", _set("#0A1020", "#141C33", "#F2F4FA", "#97A1BC", "#4CC3F0", "#FF6A55")),
                    ("C", "Black & amber", _set("#0B0B0C", "#17171A", "#F7F5F0", "#9D9A93", "#F2B33D", "#FF5A5F")),
                    "the move large, the prices from and to"),
    "funding": _looks("Venture violet", ("B", "Black & green", _set("#0B0B0C", "#17171A", "#F7F5F0", "#9D9A93", "#3DD6A3", "#F4C152")),
                      ("C", "Navy & coral", _set("#0A1020", "#141C33", "#F2F4FA", "#97A1BC", "#FF7A6B", "#F4C152")),
                      "a column for each round, from zero"),
    "deal": _looks("Boardroom gold", ("B", "Silver & blue", _set("#0D0E10", "#1A1C20", "#F4F5F7", "#9499A3", "#C9D1DC", "#5AA9FF")),
                   ("C", "Green & gold", _set("#08130F", "#11221B", "#EEF6F2", "#93A89F", "#3DD6A3", "#F4C152")),
                   "the buyer, the bought and the price"),
}


def slots_none(p):
    return []


def add_to(coll):
    for key, label, det, gfx, mw, about in (
        ("revenue", "Revenue line", detect_revenue, RevenueGraphic, 2,
         "Three or more amounts of one measure with their years, as a line from zero."),
        ("stock", "Stock move", detect_stock, StockGraphic, 1, "A share price move: the per cent large, the prices from and to when said."),
        ("funding", "Funding rounds", detect_funding, FundingGraphic, 2, "Two or more funding rounds with their amounts, a column each from zero."),
        ("deal", "Deal", detect_deal, DealGraphic, 1, "One company buying another for a price: the buyer, the bought and the price."),
    ):
        coll.add(Category(key, label, THEMES[key], det, gfx, max_window=mw, min_window=1, slots=slots_none, about=about, looks=LOOKS[key]))


K.add_once(_DOC.Documentary.key, "revenue", add_to, order=_DOC.ORDER)
