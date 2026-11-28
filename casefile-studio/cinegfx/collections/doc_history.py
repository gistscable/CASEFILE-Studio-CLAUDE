"""v0.4.82 History graphics, added to the documentary collection (history, business, psychology, faith and general
documentaries all draw from it).

  era        Date stamp           a chapter that opens on a full date, a season of a year, a decade or a century
                                  ("On 14 March 1848, the city of Brennholt ..."): the date stamped large, with the place
                                  when the sentence names it
  route      Route                a journey through three or more places in order ("from Brennholt to Kassow, then to
                                  Telin, and on to Marrow"): the stops on a drawn path (a diagram, not a map), with the
                                  journey's length when said
  document   Archival document    a document the narration quotes ("The telegram from the capital read: '...'"): a paper
                                  card with the kind of document, who it was from and the date when said, the words typed
                                  as they are read
  family     Family tree          a marriage and the children named ("Elias Varga married Anna Roth in 1852. Their children
                                  were Karl, Mina and Josef."): the couple joined, the children below

Everything on screen is the narration's (dates, places, names, the document's words) or a fixed label.
"""
from __future__ import annotations

import datetime as _dt
import re

from .. import anim as A
from .. import draw as D
from ..core import Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import documentary as _DOC  # the collection is registered before these are added

YR = r"(?:1[0-9]{3}|20[0-4][0-9])"
MONTHS = r"January|February|March|April|May|June|July|August|September|October|November|December"
PLACE = r"[A-Z][\w'’-]+(?:\s+(?:of\s+|de\s+|the\s+)?[A-Z][\w'’-]+){0,2}"
NAME = r"[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+){0,2}"
ORD = r"\d{1,2}(?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth"


# ============================================================ 1. DATE STAMP (era)

ERA_RES = [
    ("day", re.compile(rf"^(?:On\s+|By\s+|Early on\s+|Late on\s+)?(?P<d>\d{{1,2}})\s+(?P<m>{MONTHS}),?\s+(?P<y>{YR})\b")),
    ("day", re.compile(rf"^(?:On\s+|By\s+)?(?P<m>{MONTHS})\s+(?P<d>\d{{1,2}}),?\s+(?P<y>{YR})\b")),
    ("season", re.compile(rf"^(?:In|By|During)\s+the\s+(?P<s>(?:early\s+|late\s+)?(?:spring|summer|autumn|fall|winter))\s+of\s+(?P<y>{YR})\b")),
    ("month", re.compile(rf"^(?:In|By|During)\s+(?:the\s+(?:early|late)\s+)?(?P<m>{MONTHS})\s+(?:of\s+)?(?P<y>{YR})\b")),
    ("decade", re.compile(r"^(?:In|By|During)\s+the\s+(?P<q>(?:early\s+|late\s+|mid-)?)(?P<y>1[0-9]{2}0|20[0-4]0)s\b")),
    ("century", re.compile(rf"^(?:In|By|During)\s+the\s+(?P<q>(?:early\s+|late\s+|mid-)?)(?P<c>{ORD})\s+century(?P<bc>\s+(?:BC|BCE|AD|CE))?\b", re.I)),
]
ERA_PLACE = re.compile(rf"\b(?:the\s+(?:city|town|village|port|island|capital|fortress|streets|beaches|plains|walls)\s+of|in|at|outside|near)\s+({PLACE})")
_NOT_PLACE = set(MONTHS.split("|")) | {"The", "A", "An", "His", "Her", "Their", "Its", "This", "That", "Then"}


ERA_YEARS = 20  # an era is at least this many years before the script's recording date (or this year)


def _now(story):
    ref = getattr(story, "reference", None)
    return max(ref.year if ref else 0, _dt.date.today().year)


@K.safe
def detect_era(story, a, b):
    s = story.sentences[a]
    if a > 0 and story.sentences[a - 1].chapter == s.chapter:
        return None  # a chapter's opening line only: the stamp sets the scene
    for kind, rx in ERA_RES:
        m = rx.search(s.text)
        if not m:
            continue
        g = m.groupdict()
        if g.get("y") and int(g["y"][:4]) > _now(story) - ERA_YEARS:
            return None  # a recent date is the case timeline's, not an era to set the scene in
        if kind == "day":
            big, small = g["y"], f"{int(g['d'])} {g['m']}".upper()
        elif kind == "season":
            big, small = g["y"], g["s"].upper()
        elif kind == "month":
            big, small = g["y"], g["m"].upper()
        elif kind == "decade":
            big, small = g["y"] + "s", (g["q"] or "").strip().upper().rstrip("-")
        else:
            big, small = g["c"].upper(), ((g["q"] or "").strip() + " century" + (g["bc"] or "")).strip().upper()
        place = ""
        for pm in ERA_PLACE.finditer(s.text[m.end():]):
            cand = pm.group(1)
            if cand.split()[0] not in _NOT_PLACE and cand not in story.people:
                place = cand
                break
        return 0.74 + (0.04 if kind == "day" else 0) + (0.03 if place else 0), {
            "big": big, "small": small, "place": place, "kind": kind, "phrase": m.group(0)}, [f"chapter opens on {m.group(0)}"]
    return None


class EraGraphic(Graphic):
    def build(self):
        self.t0 = max(0.3, self.at(self.p["phrase"], default=0.4) - 0.05)
        self.cue(0.05, "projector-1", -16, "archive")
        self.cue(self.t0 + 0.1, "type-strike-2", -9, "the stamp")
        self.cue(self.t0 + 0.5, "swell-1", -16, "the date")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        e = A.ease(t, self.t0, 0.5, A.out_quint)
        if e <= 0:
            return
        # the stamp lands slightly large and settles
        big = p["big"]
        size = K.fit(big, th.display, 1500, 300, 120)
        sc = 1 + 0.12 * (1 - e)
        s_ = int(size * sc)
        bw, (asc, desc) = D.measure(big, th.display, s_)
        _, (asc0, desc0) = D.measure(big, th.display, size)
        y = 540 - (asc0 + desc0) / 2 - (asc - asc0) / 2
        D.text(c, big, th.display, s_, th.ink, 960, y, e * e_out, anchor="c")
        er = A.ease(t, self.t0 + 0.25, 0.5, A.out_cubic)
        ul = 540 + (asc0 + desc0) / 2 + 30
        D.rect(c, 960 - bw / 2 * er, ul, 960 + bw / 2 * er, ul + 6, th.c("accent"), e_out)
        if p.get("small"):
            D.text(c, p["small"], th.heading, 64, th.accent, 960, 540 - (asc0 + desc0) / 2 - 120, A.ease(t, self.t0 + 0.15, A.FAST) * e_out, anchor="c", tracking=0.18)
        if p.get("place"):
            ep = A.ease(t, self.t0 + 0.55, A.FAST)
            pl = p["place"].upper()
            ps = K.fit(pl, th.label, 1400, 40, 22, tracking=0.3)
            D.text(c, pl, th.label, ps, th.muted, 960, ul + 46, ep * e_out, anchor="c", tracking=0.3)


# ============================================================ 2. ROUTE (route)

MOVE = r"led|marched|sailed|travelled|traveled|walked|rode|fled|moved|journeyed|drove|flew|crossed|retreated|advanced|pushed|carried|took"
ROUTE_RE = re.compile(rf"\b(?:{MOVE})\b[^.;]{{0,60}}?\bfrom\s+(?:the\s+(?:city|town|port|village)\s+of\s+)?(?P<a>{PLACE})\s+to\s+(?:the\s+(?:city|town|port|village)\s+of\s+)?(?P<b>{PLACE})"
                      rf"(?P<more>(?:\s*,?\s*(?:and\s+)?(?:then\s+|and then\s+|before\s+|on\s+|and on\s+)?(?:on\s+)?(?:to|into|towards|toward)\s+(?:the\s+(?:city|town|port|village|coast|island)\s+of\s+)?{PLACE})*)")
MORE_STOP = re.compile(rf"(?:to|into|towards|toward)\s+(?:the\s+(?:city|town|port|village|coast|island)\s+of\s+)?({PLACE})")
DIST_RE = re.compile(rf"\b(?P<n>\d[\d,]*|{K.NUMW_I})(?:-|\s+)(?P<u>miles?|kilometres?|kilometers?|km|leagues?)\b", re.I)
DAYS_RE = re.compile(r"\b(?P<n>\d[\d,]*|(?:[a-z]+-)?[a-z]+)\s+(?P<u>days|weeks|months|years)\b", re.I)


def _number_words(s):
    v = K.number(s)
    if v is None and "-" in s:  # "forty-one"
        a, _, b = s.partition("-")
        x, y = K.number(a), K.number(b)
        v = (x + y) if x is not None and y is not None and x >= 20 and y < 10 else None
    return v


@K.safe
def detect_route(story, a, b):
    s = story.sentences[a]
    m = ROUTE_RE.search(s.text)
    if not m:
        return None
    stops = [m.group("a"), m.group("b")] + [x.group(1) for x in MORE_STOP.finditer(m.group("more") or "")]
    stops = [x for x in stops if x.split()[0] not in _NOT_PLACE]
    if len(stops) < 3 or len({x.lower() for x in stops}) < len(stops):
        return None
    text = story.window_text(a, b)
    length = ""
    for rx in (DIST_RE, DAYS_RE):
        for dm in rx.finditer(text):
            v = _number_words(dm.group("n").replace(",", "")) if not dm.group("n")[0].isdigit() else K.number(dm.group("n"))
            if v:
                length = f"{dm.group('n').upper()} {dm.group('u').upper()}"
                break
        if length:
            break
    if b - a > 1 and not (length and length.split()[0].lower() in story.sentences[b - 1].text.lower()):
        return None  # the next sentence only joins for the journey's length
    who = K.lead_name(s.text) or K.subject_of(story, a, b)
    return 0.86 + 0.02 * min(3, len(stops) - 3) + (0.02 if length else 0), {"who": who, "stops": stops[:7], "length": length}, [f"a route through {len(stops)} places"]


class RouteGraphic(Graphic):
    def build(self):
        p = self.p
        ts = K.said(self, p["stops"], start=0.6, step=0.8, gap=0.4)
        self.stops = [{"name": n, "t": t} for n, t in zip(p["stops"], ts)]
        self.t_len = self.at(p["length"].split()[0].lower(), default=self.stops[-1]["t"] + 0.8) if p.get("length") else None
        self.cue(0.05, "whoosh-mid-1", -10, "route")
        for i, s in enumerate(self.stops):
            self.cue(s["t"], "paper-1" if i % 2 else "paper-2", -12, s["name"])
        if self.t_len:
            self.cue(self.t_len, "click-mech-1", -11, "the length")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def _pts(self):
        n = len(self.stops)
        return [(220 + 1480 * i / (n - 1), 560 + (110 if i % 2 else -110) * (1 if n > 2 else 0)) for i in range(n)]

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        K.header(c, th, "THE ROUTE", (p.get("who") or "").upper(), t, e_out)
        pts = self._pts()
        # the dashed path grows from stop to stop as each is named
        for i in range(1, len(pts)):
            f = A.ease(t, self.stops[i]["t"] - 0.25, 0.5, A.out_cubic)
            if f <= 0:
                break
            (x0, y0), (x1, y1) = pts[i - 1], pts[i]
            L = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            n = int(L / 28)
            for k in range(n):
                a0, a1 = k / n, (k + 0.55) / n
                if a0 > f:
                    break
                a1 = min(a1, f)
                D.polyline(c, [(x0 + (x1 - x0) * a0, y0 + (y1 - y0) * a0), (x0 + (x1 - x0) * a1, y0 + (y1 - y0) * a1)], th.c("accent"), 6, e_out)
        for i, (s, (x, y)) in enumerate(zip(self.stops, pts)):
            e = A.ease(t, s["t"], 0.35, A.out_back)
            if e <= 0:
                continue
            end = i in (0, len(pts) - 1)
            d = int((52 if end else 38) * max(0.05, min(1.2, e)))
            D.blit(c, D.disc(d, th.c("accent2" if end else "bg2"), th.c("accent"), 5), x - d / 2, y - d / 2, e_out)
            name = s["name"].upper()
            ns = K.fit(name, th.heading, 380, 48, 24)
            above = (i % 2 == 0)
            D.text(c, name, th.heading, ns, th.ink, x, y - 100 if above else y + 44, min(1, e) * e_out, anchor="c")
        if self.t_len and p.get("length"):
            el = A.ease(t, self.t_len, A.FAST)
            D.text(c, p["length"], th.display, 72, th.accent, 960, 860, el * e_out, anchor="c")


# ============================================================ 3. ARCHIVAL DOCUMENT (document)

DOCS = (r"telegram|letter|diary|journal|memo|memorandum|order|orders|decree|treaty|note|cable|dispatch|despatch|report|will|"
        r"proclamation|edict|manifesto|ledger|logbook|log|notice|petition|charter|confession|statement|warrant")
DOC_RE = re.compile(rf"\b(?i:the|a|an|his|her|their|its|one)\s+(?P<doc>(?:[a-z]+\s+){{0,2}}?(?:{DOCS}))\b(?P<mid>[^“\".;]{{0,60}}?)\b"
                    rf"(?P<v>read|reads|said|says|stated|states|began|begins|ended|ends|ran|runs|declared|declares|contained|warned)\b[:,]?\s*[“\"](?P<q>[^”\"]{{6,320}})[”\"]")
WROTE_RE = re.compile(rf"\bwrote\s+(?:in\s+(?:a|his|her|their|the)\s+(?P<doc>(?:[a-z]+\s+)?(?:{DOCS})))[^“\".;]{{0,40}}?[:,]?\s*[“\"](?P<q>[^”\"]{{6,320}})[”\"]")
FROM_RE = re.compile(r"^\s*(?:from|by|to)\s+(?:the\s+)?([A-Za-z][\w'’-]*(?:\s+[A-Za-z][\w'’-]*){0,3})")


@K.safe
def detect_document(story, a, b):
    s = story.sentences[a]
    text = story.window_text(a, b)
    for rx in (DOC_RE, WROTE_RE):
        m = rx.search(text)
        if not m or m.start() >= len(s.text) or m.end() <= len(text) - len(story.sentences[b - 1].text):
            continue
        doc = m.group("doc").strip()
        frm = ""
        mid = m.groupdict().get("mid") or ""
        fm = FROM_RE.match(mid)
        if fm:
            frm = mid.strip().rstrip(",")
        elif rx is WROTE_RE:
            frm = K.lead_name(s.text) or ""
        date = next((d.text for d in s.dates if d.start < m.start()), "")
        q = m.group("q").strip()
        return 0.9, {"doc": doc, "from": frm, "date": date, "quote": q, "kind": doc.split()[-1].lower()}, [f"a {doc} quoted ({len(q.split())} words)"]
    return None


class DocumentGraphic(Graphic):
    TYPED = {"telegram", "cable", "memo", "memorandum", "order", "orders", "dispatch", "despatch", "report", "notice", "log", "logbook", "warrant", "statement"}

    def build(self):
        p, th = self.p, self.th
        self.typed = p["kind"] in self.TYPED
        self.font = "mono" if self.typed else th.body
        self.t0, self.t1 = K.read_window(self, p["quote"])
        q = p["quote"].upper() if self.typed else "“" + p["quote"] + "”"
        self.fs = K.fit(q, self.font, 1180, 60, 26, lines=6)
        self.lines = D.wrap(q, self.font, self.fs, 1180)[:7]
        self.cue(0.05, "paper-2", -10, "the document")
        n = len(p["quote"].split())
        step = max(0.12, (self.t1 - self.t0) / max(1, n))
        for j in range(0, n, 2):
            self.cue(self.t0 + step * j, ("type-strike-1", "type-strike-3", "type-strike-5")[j % 3] if self.typed else "key-soft-2", -17, "typed")
        self.cue(self.out, "paper-3", -12, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        e = A.ease(t, 0.1, 0.55, A.out_quint)
        lh = int(D.lead(self.font, self.fs) * 1.25)
        cw, ch = 1380, int(240 + lh * len(self.lines) + 70)
        x, y = 960 - cw / 2, 560 - ch / 2 + (1 - e) * 70
        # the paper: the theme's ink as the page, its background as the type (the same readable pair)
        D.blit(c, D.rounded(cw, ch, 6, th.c("ink"), th.c("muted"), 2), x, y, e * e_out)
        D.rect(c, x + 60, y + 150, x + cw - 60, y + 153, th.c("muted"), e * e_out * 0.8)
        D.text(c, p["doc"].upper(), th.label, 30, th.bg, x + 60, y + 56, e * e_out, tracking=0.3)
        meta = " · ".join(v for v in (p.get("from", "").upper(), p.get("date", "").upper()) if v)
        if meta:
            ms = K.fit(meta, th.label, cw - 520, 26, 16, tracking=0.16)
            D.text(c, meta, th.label, ms, th.bg, x + cw - 60, y + 60, e * e_out, anchor="r", tracking=0.16)
        K.reveal(c, self.lines, self.font, self.fs, th.bg, x + 60, y + 190, lh, t, self.t0, self.t1, e_out)


# ============================================================ 4. FAMILY TREE (family)

MARRY_RE = re.compile(rf"\b(?P<a>{NAME})\s+(?:married|wed)\s+(?P<b>{NAME})(?:\s+in\s+(?P<y>{YR}))?")
MARRY2_RE = re.compile(rf"\b(?P<a>{NAME})\s+and\s+(?P<b>{NAME})\s+(?:married|were married|wed)(?:\s+in\s+(?P<y>{YR}))?")
KIDS_RE = re.compile(rf"\b(?:[Tt]heir|[Hh]is|[Hh]er)\s+(?P<w>children|sons|daughters|sons and daughters)\s+(?:were|included|was)\s+(?P<list>{NAME}(?:\s*,\s*{NAME})*(?:,?\s+and\s+{NAME}))")
KIDS2_RE = re.compile(rf"\b(?:[Tt]hey|[Hh]e|[Ss]he)\s+had\s+(?P<n>{K.NUMW_I})\s+(?P<w>children|sons|daughters)\s*[:,—–-]+\s*(?P<list>{NAME}(?:\s*,\s*{NAME})*(?:,?\s+and\s+{NAME}))")


def _names(lst):
    return [x.strip() for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", lst) if x.strip()]


@K.safe
def detect_family(story, a, b):
    s = story.sentences[a]
    m = MARRY_RE.search(s.text) or MARRY2_RE.search(s.text)
    if not m:
        return None
    pa, pb = m.group("a"), m.group("b")
    if pa.split()[0] in _NOT_PLACE or pb.split()[0] in _NOT_PLACE:
        return None
    text = story.window_text(a, b)
    km = KIDS_RE.search(text, m.end()) or KIDS2_RE.search(text, m.end())
    if not km:
        return None
    kids = _names(km.group("list"))
    if len(kids) < 2 or len(kids) > 8 or (km.re is KIDS2_RE and K.number(km.group("n")) != len(kids)):
        return None
    if b - a > 1 and km.start() < len(s.text):
        return None  # a second sentence joins only when the children are named there
    full = lambda n: next((p for p in story.people if p == n or p.endswith(" " + n)), n)
    return 0.88, {"a": full(pa), "b": full(pb), "year": m.group("y") or "", "kids": kids, "kids_word": km.group("w"),
                  "phrase_m": m.group(0)[:40], "phrase_k": km.group("list")[:30]}, [f"a marriage and {len(kids)} children"]


class FamilyGraphic(Graphic):
    def build(self):
        p = self.p
        self.t_m = max(0.4, self.at(p["phrase_m"], default=0.6) - 0.05)
        ts = K.said(self, p["kids"], start=self.t_m + 1.2, step=0.5, gap=0.25)
        self.kids = [{"name": n, "t": max(t, self.t_m + 0.8)} for n, t in zip(p["kids"], ts)]
        self.keys = [self.assets.find(person=p[k])[0] for k in ("a", "b")]
        self.cue(0.05, "paper-1", -12, "tree")
        self.cue(self.t_m, "warm-swell-1", -15, "the marriage")
        for k in self.kids:
            self.cue(k["t"], "pop-soft-1", -14, k["name"])
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def _card(self, c, th, name, x, y, w, alpha, key=None, big=True):
        h = 120 if big else 96
        D.blit(c, D.rounded(int(w), h, 14, th.c("bg2"), th.c("accent"), 3), x - w / 2, y, alpha)
        tx = x
        if key:
            d = h - 24
            img = K.circle_photo(D.photo(self.assets.path(key), d, d, focus=(0.5, 0.3), sat=0.9))
            D.blit(c, img, x - w / 2 + 12, y + 12, alpha)
            tx = x + d / 2 + 6
        sz = K.fit(name.upper(), th.heading, w - (h if key else 0) - 40, 44 if big else 36, 18)
        D.text(c, name.upper(), th.heading, sz, th.ink, tx, y + h / 2 - sz * 0.62, alpha, anchor="c")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        K.header(c, th, "FAMILY", "", t, e_out)
        em = A.ease(t, self.t_m, 0.5, A.out_quint)
        top = 290
        if em > 0:
            self._card(c, th, p["a"], 960 - 360, top, 560, em * e_out, self.keys[0])
            self._card(c, th, p["b"], 960 + 360, top, 560, em * e_out, self.keys[1])
            el = A.ease(t, self.t_m + 0.3, 0.4, A.out_cubic)
            D.rect(c, 960 - 80 * el, top + 58, 960 + 80 * el, top + 64, th.c("accent"), e_out)
            if p.get("year"):
                D.text(c, "MARRIED " + p["year"], th.label, 24, th.accent, 984, top + 150, el * e_out, tracking=0.2)
        n = len(self.kids)
        w = min(400, (1680 - 30 * (n - 1)) / n)
        xs = [960 + (i - (n - 1) / 2) * (w + 30) for i in range(n)]
        yk = 720
        ed = A.ease(t, self.kids[0]["t"] - 0.2, 0.4, A.out_cubic)
        if ed > 0:
            D.rect(c, 957, top + 64, 963, top + 64 + (yk - 80 - top - 64) * ed, th.c("muted"), e_out)
            if n > 1:
                D.rect(c, 960 - (960 - xs[0]) * ed, yk - 83, 960 + (xs[-1] - 960) * ed, yk - 77, th.c("muted"), e_out)
        for k, x in zip(self.kids, xs):
            e = A.ease(t, k["t"], 0.35, A.out_back)
            if e <= 0:
                continue
            D.rect(c, x - 3, yk - 80, x + 3, yk, th.c("muted"), min(1, e) * e_out)
            self._card(c, th, k["name"], x, yk + (1 - min(1, e)) * 30, w, min(1, e) * e_out, None, big=False)


# ============================================================ registration

THEMES = {
    "era": Theme("doc-era", bg="#100D09", bg2="#1E1912", ink="#F7F0E2", muted="#A99E89", accent="#D9A54A", accent2="#C4553D",
                 display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
    "route": Theme("doc-route", bg="#0E100C", bg2="#1B1E17", ink="#F3F1E6", muted="#A2A28F", accent="#D9A54A", accent2="#C4553D",
                   display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
    "document": Theme("doc-document", bg="#14110C", bg2="#221D15", ink="#F2E9D6", muted="#9E9380", accent="#D9A54A", accent2="#C4553D",
                      display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
    "family": Theme("doc-family", bg="#0F0D0B", bg2="#1D1915", ink="#F6F0E6", muted="#A59B8C", accent="#D9A54A", accent2="#9FB4C7",
                    display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
}
_F = ("bg", "bg2", "ink", "muted", "accent", "accent2")


def _set(*colors):
    return dict(zip(_F, colors))


def _looks(name, b, c, why, lock=False):
    return {"palettes": [("A", name, None), b, c], "size": (0.85, 1.15), "fonts": ("condensed", "serif", "sans"), "place": True,
            "present": {"prefer": "own", "why": why, **({"lock": True} if lock else {})}}


LOOKS = {
    "era": _looks("Archive gold", ("B", "Ink & red", _set("#0C0C0D", "#18181A", "#F4F2EC", "#9B9890", "#E0E0DA", "#D0473A")),
                  ("C", "Sepia", _set("#1A130B", "#2A2014", "#F6E9D2", "#B09C7E", "#E3B062", "#D27A4A")),
                  "a date stamped large over the chapter's opening"),
    "route": _looks("Old map gold", ("B", "Navy chart", _set("#0A1020", "#141C33", "#F2F4FA", "#97A1BC", "#E8C26A", "#E5674E")),
                    ("C", "Field green", _set("#0C130E", "#17221A", "#EEF4EC", "#97A897", "#D9C25A", "#E5674E")),
                    "the stops on a drawn path"),
    "document": _looks("Aged paper", ("B", "White paper", _set("#0D0E10", "#1A1C20", "#F4F4F0", "#9499A3", "#E0B44E", "#D0604A")),
                       ("C", "Blue paper", _set("#0B1018", "#151C28", "#E9EEF6", "#8F9AAE", "#E0B44E", "#D0604A")),
                       "a paper document, typed as it is read", lock=True),
    "family": _looks("Heirloom gold", ("B", "Slate & silver", _set("#0D0F12", "#191C21", "#F1F3F6", "#959BA6", "#C9D1DC", "#E0B44E")),
                     ("C", "Burgundy", _set("#140A0C", "#241417", "#F7EEEF", "#AC979A", "#E0B44E", "#E58A8A")),
                     "the couple joined, the children below"),
}


def slots_none(p):
    return []


def slots_family(p):
    return [K.person_slot(p[k], f"Portrait of {p[k]} (family tree)") for k in ("a", "b") if p.get(k)]


def add_to(coll):
    for key, label, det, gfx, mw, slots, about in (
        ("era", "Date stamp", detect_era, EraGraphic, 1, slots_none,
         "A chapter that opens on a full date, a season, a decade or a century: the date stamped large, with the place."),
        ("route", "Route", detect_route, RouteGraphic, 2, slots_none,
         "A journey through three or more places in order, drawn as a path (a diagram, not a map), with its length when said."),
        ("document", "Archival document", detect_document, DocumentGraphic, 3, slots_none,
         "A letter, telegram, diary or order the narration quotes, on paper, typed as it is read."),
        ("family", "Family tree", detect_family, FamilyGraphic, 2, slots_family,
         "A marriage and the children the narration names: the couple joined, the children below."),
    ):
        coll.add(Category(key, label, THEMES[key], det, gfx, max_window=mw, min_window=1, slots=slots, about=about, looks=LOOKS[key]))


K.add_once(_DOC.Documentary.key, "era", add_to, order=_DOC.ORDER)
