"""v0.4.81 Nine more combat-sports graphics, added to the combat collection (combat.Combat calls `add_to`).

Boxing and MMA
  scorecard  Judges' scorecards   two or more judges' cards the narration reads out ("Judge X scored it 115-113 for
                                  Cole"; "29-28 on all three cards"), card by card, then the decision it names
  record     Fight record         one fighter's record (wins, losses, draws, knockouts) when no other fighter's
                                  record is beside it (that is the tale of the tape), counted up as a tally
  weighin    Weigh-in             two fighters' weights at a weigh-in, each on its own scale ("missed weight" when said)
  result     Fight result         who beat whom, how (knocked out, stopped, submitted ...), in which round and at what
                                  time of it
  punches    Punch stats          two fighters' "landed X of Y punches", as two rings
Wrestling
  reign      Title reigns         two or more reigns with the length the narration gives (412 days ...), as bars
  matchcard  Match card           two or more pairings of an event's card ("A against B"), the main event first
  feud       Feud                 three or more dated meetings of the same two people, each leaning to its winner
  counter    Championship count   "a 9-time world champion": the count, a belt for each, the other counts beside it

Same rules as the first three: every word on screen is the narration's or a fixed label; a figure it does not give
is never shown (no percentages, no differences, no totals); photos only from the project. None of them reads the
approved combat script (its tale of the tape, journey and legacy are unchanged)."""
from __future__ import annotations

import math
import re

from .. import anim as A
from .. import draw as D
from ..core import REGISTRY, Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import combat as C

N = K.NUMW_I
PERSON = r"(?:The\s+)?[A-Z][\w'’.-]+(?:\s+[A-Z][\w'’.-]+){0,2}"
EVENT = r"[A-Z][\w'’.-]+(?:\s+(?:[A-Z][\w'’.-]*|\d{1,3}))*"
ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
       "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15}
ORD_W = "|".join(ORD)
_SKIP = {"Judge", "Referee", "Round", "At", "In", "On", "After", "Before", "By", "During", "Over", "Then", "But", "And", "His", "Her",
         "Their", "The", "A", "An", "It", "He", "She", "They", "This", "That", "Nobody", "Few", "Security"}


def _clean(name):
    """A person or team as the narration wrote it, without a sentence word stuck to its front."""
    toks = name.strip().rstrip(".,;:").split()
    while toks and toks[0] in _SKIP and not (toks[0] == "The" and len(toks) > 1 and toks[1] not in _SKIP):
        toks.pop(0)
    while toks and toks[-1] in ("In", "On", "At", "And", "After"):
        toks.pop()
    if not toks or toks[0] in K._NOT_NAME and toks[0] != "The":
        return ""
    return " ".join(toks)


def _full(story, name):
    """The fullest form of a name the story knows ("Cole" -> "Andre Cole"), else the name as written."""
    if not name:
        return name
    known = list(story.people) + [story.subject or "", K.title_subject(story)]
    full = [k for k in known if k and not K.is_club(k) and k != name and k.endswith(" " + name)]
    return max(full, key=len) if full else name


def _same(a, b):
    return bool(a and b) and (a == b or K.short_name(a) == K.short_name(b))


def _e_out(g, t):
    return 1 - A.out_cubic(A.prog(t, g.out, A.EXIT))


def _times(g, phrases, start=0.6, step=0.8, gap=0.0, floor=0.4):
    out, last = [], 0
    for i, ph in enumerate(phrases):
        hit = g.tl.phrase(ph, last) if ph else None
        if hit:
            last = hit[2]
        out.append(max(floor, (hit[0] if hit else start + step * i) - 0.05))
    for i in range(1, len(out)):
        out[i] = max(out[i], out[i - 1] + gap)
    return out


def _person(name, label):
    return {"key": "person:" + name, "kind": "person", "value": name, "label": label}


def _last_name_before(text, end, avoid=()):
    """The last person named before `end` in the text (\"At the weigh-in, Cole came in\" -> Cole)."""
    name = ""
    for m in re.finditer(PERSON, text[:end]):
        n = _clean(m.group(0))
        if n and not re.fullmatch(r"(?:January|February|March|April|May|June|July|August|September|October|November|December)", n) \
                and not any(_same(n, x) for x in avoid):
            name = n
    return name


def _neighbours(story, a, b):
    first = story.sentences[a]
    return [story.sentences[i] for i in (a - 1, b) if 0 <= i < len(story.sentences) and story.sentences[i].chapter == first.chapter]


def _header(c, th, kicker, title, t, e_out, maxw=1680, x=120):
    ek = A.ease(t, 0.1, A.FAST)
    D.text(c, kicker, th.label, 24, th.accent, x, 104, ek * e_out, tracking=0.22)
    if title:
        ts = K.fit(title, th.display, maxw, 84, 40)
        D.text(c, title, th.display, ts, th.ink, x, 140 + (84 - ts) * 0.6, e_out, clip=(x, 130, x + (maxw + 20) * A.ease(t, 0.15, 0.45), 260))


# ============================================================ 4. JUDGES' SCORECARDS (scorecard)

CARD_RE = re.compile(r"\b(\d{2,3})\s*[-–]\s*(\d{2,3})\b")
CARD_CTX = re.compile(r"\b(?:judges?|scorecards?|cards?|scored it|scored the fight|had it|ringside)\b", re.I)
ALL_CARDS = re.compile(r"\b(\d{2,3})\s*[-–]\s*(\d{2,3})\s+on all three (?:score)?cards\b", re.I)
JUDGE_RE = re.compile(r"\b[Jj]udge\s+([A-Z][\w'’.-]+(?:\s+[A-Z][\w'’.-]+){0,2})")
FOR_RE = re.compile(rf"^\s*(?:in favou?r of|for)\s+({PERSON})")
DEC_RE = re.compile(r"\b((?:unanimous|split|majority|technical|split-decision|majority-decision)\s+(?:decision|draw)|(?:unanimous|split|majority)\s+draw)\b", re.I)


def _plausible(x, y):
    hi, lo = max(x, y), min(x, y)
    return 9 <= hi <= 120 and hi - lo <= 12 and lo >= hi * 0.85


def _cards(text):
    if not CARD_CTX.search(text):
        return []
    m = ALL_CARDS.search(text)
    if m and _plausible(int(m.group(1)), int(m.group(2))):
        fm = FOR_RE.match(text[m.end():])
        who = _clean(fm.group(1)) if fm else ""
        return [{"judge": "", "a": int(m.group(1)), "b": int(m.group(2)), "for": who, "phrase": m.group(0)[:20]} for _ in range(3)]
    out = []
    for m in CARD_RE.finditer(text):
        x, y = int(m.group(1)), int(m.group(2))
        if not _plausible(x, y):
            continue
        before = text[max(0, m.start() - 70): m.start()]
        cut = max(before.rfind(", and "), before.rfind("; "), before.rfind(", "))
        clause = before[cut + 1:] if cut >= 0 else before
        jm = list(JUDGE_RE.finditer(clause))
        judge = jm[-1].group(1) if jm else ""
        if not judge:
            nm = re.search(rf"({PERSON})\s+(?:scored it|had it|scored the fight|saw it)\s*$", clause)
            judge = _clean(nm.group(1)) if nm else ""
        fm = FOR_RE.match(text[m.end():])
        out.append({"judge": judge, "a": x, "b": y, "for": _clean(fm.group(1)) if fm else "", "phrase": m.group(0)})
    return out


@K.safe
def detect_scorecard(story, a, b):
    per = K.cache(story, "cb-cards")
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = _cards(s.text)
        found.append(per[s.i])
    if not found[0]:
        return None
    cards = [c for lst in found for c in lst][:3]
    if len(cards) < 2:
        return None
    text = story.window_text(a, b)
    dm = DEC_RE.search(text)
    if b - a > 1 and not found[-1] and not (dm and dm.start() >= len(story.window_text(a, b - 1))):
        return None  # the window ends on a card or on the decision
    decision = dm.group(1) if dm else ""
    winner = ""
    if dm:
        sent = next(s for s in story.sentences[a:b] if dm.group(1) in s.text)
        wm = re.search(rf"({PERSON})\s+(?:won|took|claimed|retained|kept)\b[^.]*?{re.escape(dm.group(1))}", sent.text)
        winner = _clean(wm.group(1)) if wm else ""
    score = min(0.96, 0.86 + 0.03 * len(cards) + (0.03 if decision else 0))
    return score, {"cards": cards, "decision": decision, "winner": winner}, [f"{len(cards)} judges' cards" + (f", {decision}" if decision else "")]


class ScorecardGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [c["phrase"] for c in p["cards"]], start=0.6, step=0.9, gap=0.45)
        self.cards = [dict(c, t=t) for c, t in zip(p["cards"], ts)]
        self.t_dec = None
        if p.get("decision"):
            self.t_dec = max(self.cards[-1]["t"] + 0.5, self.at(p["decision"], default=self.cards[-1]["t"] + 1.0) - 0.05)
        n = len(self.cards)
        self.cw = min(480, (1680 - 50 * (n - 1)) / n)
        self.xs = [960 - (n * self.cw + (n - 1) * 50) / 2 + i * (self.cw + 50) for i in range(n)]
        self.cue(0.05, "whoosh-mid-1", -9, "cards")
        for c in self.cards:
            self.cue(c["t"], "click-mech-2", -8, "card read")
        if self.t_dec:
            self.cue(self.t_dec, "impact-tr-2", -8, "decision")
            self.cue(self.t_dec + 0.05, "crowd-swell-1", -16, "arena")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        _header(c, th, "SCORECARDS", "", t, e_out)
        for card, x in zip(self.cards, self.xs):
            e = A.ease(t, card["t"], 0.4, A.out_quint)
            if e <= 0:
                continue
            w, h, y = self.cw, 420, 250 + 30 * (1 - e)
            D.blit(c, D.rounded(int(w), h, 16, th.c("bg2"), th.c("muted", 120), 2), x, y, e * e_out)
            D.rect(c, x, y, x + w, y + 8, th.accent, e * e_out)
            if card["judge"]:
                D.text(c, "JUDGE", th.label, 22, th.muted, x + 30, y + 40, e * e_out, tracking=0.18)
                jn = card["judge"].upper()
                js = K.fit(jn, th.heading, w - 60, 38, 20)
                if D.measure(jn, th.heading, js)[0] <= w - 60:
                    D.text(c, jn, th.heading, js, th.ink, x + 30, y + 76, e * e_out)
                else:  # v0.5.1 a longer name (your own words): two lines above the score
                    js = K.fit(jn, th.heading, w - 60, 22, 13, lines=2)
                    for j, ln in enumerate(D.wrap(jn, th.heading, js, int(w - 60))[:2]):
                        D.text(c, ln, th.heading, js, th.ink, x + 30, y + 74 + j * D.lead(th.heading, js * 1.2), e * e_out)
            sc = f"{card['a']}–{card['b']}"
            ss = K.fit(sc, th.display, w - 60, 130, 60)
            D.text(c, sc, th.display, ss, th.ink, x + w / 2, y + 150 + (130 - ss) * 0.5, e * e_out, anchor="c")
            if card["for"]:
                fw = ("FOR " + card["for"]).upper()
                fs = K.fit(fw, th.label, w - 60, 26, 16, tracking=0.12)
                if D.measure(fw, th.label, fs, 0.12)[0] <= w - 60:
                    D.text(c, fw, th.label, fs, th.accent, x + w / 2, y + h - 66, e * e_out, anchor="c", tracking=0.12)
                else:  # v0.5.1 longer words: two lines at the foot of the card
                    fs = K.fit(fw, th.label, w - 60, 18, 11, tracking=0.12, lines=2)
                    fl = D.wrap(fw, th.label, fs, int(w - 60), 0.12)[:2]
                    for j, ln in enumerate(fl):
                        D.text(c, ln, th.label, fs, th.accent, x + w / 2, y + h - 78 + j * D.lead(th.label, fs * 1.35), e * e_out, anchor="c", tracking=0.12)
        if self.t_dec:
            e = A.prog(t, self.t_dec, 0.4)
            if e > 0:
                k = A.out_back(e, 1.5)
                words = p["decision"].upper()
                fs = K.fit(words, th.display, 1500, 100, 44)
                y = 760
                D.rect(c, 960 - 760 * min(1, k), y - 10, 960 + 760 * min(1, k), y - 4, th.accent, min(1, e * 2) * e_out)
                D.text(c, words, th.display, fs, th.ink, 960, y + 14, min(1, e * 2) * e_out, anchor="c")
                if p.get("winner"):
                    D.text(c, p["winner"].upper(), th.heading, 36, th.accent, 960, y + 30 + fs * 1.2, min(1, e * 2) * e_out, anchor="c", tracking=0.1)


# ============================================================ 5. FIGHT RECORD (record)

UNBEATEN = re.compile(r"\b(undefeated|unbeaten|perfect record)\b", re.I)


@K.safe
def detect_record(story, a, b):
    s = story.sentences[a]
    m = C.REC_RE.search(s.text)
    if not m:
        return None
    for x in _neighbours(story, a, b):
        if C.REC_RE.search(x.text) or C.REC_DASH.search(x.text):
            return None  # another fighter's record beside it: the tale of the tape
    if len(C.REC_RE.findall(s.text)) > 1:
        return None
    w, l_ = C._n(m.group(1)), C._n(m.group(2))
    d = C._n(m.group(3)) if m.group(3) else None
    ko = C._n(m.group(4)) if m.group(4) else None
    if ko is None:
        km = C.KO_RE.search(s.text[m.end():])
        ko = C._n(km.group(1)) if km else None
    if w is None or l_ is None:
        return None
    name = K.lead_name(s.text) or _last_name_before(s.text, m.start())
    if not name or K.is_club(name):
        return None
    um = UNBEATEN.search(s.text)
    rows = [("WINS", w), ("LOSSES", l_)] + ([("DRAWS", d)] if d is not None else []) + ([("KNOCKOUTS", ko)] if ko is not None else [])
    phrase = m.group(0)
    return 0.9, {"name": name, "rows": [{"label": lb, "value": v} for lb, v in rows], "w": w, "l": l_, "d": d or 0,
                 "tag": um.group(1) if um else "", "phrase": phrase}, [f"{name}'s record {w}-{l_}" + (f"-{d}" if d is not None else "")]


class RecordGraphic(Graphic):
    def build(self):
        p = self.p
        t0 = max(0.4, self.at(p["phrase"], default=0.6) - 0.05)
        ts, last = [], 0
        for i, r in enumerate(p["rows"]):
            hit = self.tl.phrase(str(r["value"]), last)
            if hit:
                last = hit[2]
            ts.append(max(t0, (hit[0] if hit else t0 + 0.5 * i) - 0.05))
        for i in range(1, len(ts)):
            ts[i] = max(ts[i], ts[i - 1] + 0.25)
        self.rows = [dict(r, t=t) for r, t in zip(p["rows"], ts)]
        self.photo_key = self.assets.find(person=p["name"])[0]
        self.strip = p["w"] + p["l"] + p["d"] <= 80
        self.cue(0.05, "whoosh-mid-1", -9, "record")
        for r in self.rows:
            self.cue(r["t"], "ticker-1", -15, "count up")
            self.cue(r["t"] + 0.6, "click-mech-1", -10, "number lands")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        right = 1800
        if self.photo_key:
            e = A.ease(t, 0.2, 0.45)
            img = K.circle_photo(D.photo(self.assets.path(self.photo_key), 170, 170, focus=(0.5, 0.3), sat=0.9))
            D.blit(c, D.disc(182, th.c("accent")), 1800 - 182, 86, e * e_out)
            D.blit(c, img, 1800 - 176, 92, e * e_out)
            right = 1580
        _header(c, th, "RECORD", p["name"].upper(), t, e_out, maxw=right - 140)
        if p.get("tag"):
            et = A.prog(t, self.rows[0]["t"] + 0.3, A.SNAP)
            if et > 0:
                tag = p["tag"].upper()
                tw = D.measure(tag, th.label, 24, 0.14)[0] + 40
                D.blit(c, D.rounded(int(tw), 50, 8, (0, 0, 0, 0), D.col(th.accent), 2), 120, 262, min(1, et * 2) * e_out)
                D.text(c, tag, th.label, 24, th.accent, 140, 274, min(1, et * 2) * e_out, tracking=0.14)
        n = len(self.rows)
        gap = 40
        cw = (1680 - gap * (n - 1)) / n
        cols = {"WINS": th.accent, "LOSSES": th.accent2, "DRAWS": th.muted, "KNOCKOUTS": th.ink}
        for i, r in enumerate(self.rows):
            x = 120 + i * (cw + gap)
            e = A.ease(t, r["t"], A.FAST)
            if e <= 0:
                continue
            D.rect(c, x, 380, x + cw * e, 388, cols[r["label"]], e_out)
            pc = A.prog(t, r["t"], 0.7)
            val = str(int(round(r["value"] * A.out_cubic(pc)))) if pc < 1 else str(r["value"])
            vs = K.fit(str(r["value"]), th.display, cw - 10, 210, 80)
            D.text(c, val, th.display, vs, th.ink, x, 410 + (210 - vs) * 0.4, e * e_out)
            D.text(c, r["label"], th.label, 26, th.muted, x, 410 + 210 * 1.25, e * e_out, tracking=0.16)
        if self.strip:
            kinds = ["W"] * p["w"] + ["L"] * p["l"] + ["D"] * p["d"]
            k = len(kinds)
            bw = min(30, (1680 - 4 * (k - 1)) / max(1, k))
            t0 = self.rows[-1]["t"] + 0.4
            for j, kd in enumerate(kinds):
                ej = A.prog(t, t0 + 0.012 * j, 0.2)
                if ej <= 0:
                    break
                colr = th.accent if kd == "W" else th.accent2 if kd == "L" else th.muted
                D.rect(c, 120 + j * (bw + 4), 900 - 60 * ej, 120 + j * (bw + 4) + bw, 900, colr, e_out)


# ============================================================ 6. WEIGH-IN (weighin)

WEIGH_CTX = re.compile(r"\b(?:weigh-?in|weighed in|weighs in|tipped the scales|on the scales|made weight|missed weight|came in at)\b", re.I)
WEIGHT_ONLY = re.compile(rf"\b(?:came in at|weighed(?: in at)?|weighs(?: in at)?|tipped the scales at|at)?\s*({N}(?:\.\d)?)\s*(pounds|lbs?\.?|kilograms|kilos|kg)\b", re.I)


@K.safe
def detect_weighin(story, a, b):
    text = story.window_text(a, b)
    if not WEIGH_CTX.search(story.sentences[a].text):
        return None
    fighters = []
    for s in story.sentences[a:b]:
        for part in re.split(r";\s*|,\s+(?:and|while|but)\s+|\s+while\s+", s.text):
            m = WEIGHT_ONLY.search(part)
            if not m:
                continue
            name = _full(story, _last_name_before(part, m.start()))
            v = K.number(m.group(1))
            if not name or v is None or any(_same(name, f["name"]) for f in fighters):
                continue
            kg = bool(re.match(r"k", m.group(2), re.I))
            if not (40 <= v <= 200 if kg else 90 <= v <= 450):
                continue
            missed = bool(re.search(r"\bmissed weight\b", part, re.I))
            fighters.append({"name": name, "value": m.group(1), "num": v, "unit": "KG" if kg else "LBS", "phrase": m.group(0).strip(),
                             "missed": missed})
    if len(fighters) != 2 or fighters[0]["unit"] != fighters[1]["unit"]:
        return None
    return 0.9, {"fighters": fighters, "kicker": "WEIGH-IN" if re.search(r"weigh-?in", text, re.I) else "WEIGHED IN"}, \
        [f"{fighters[0]['name']} and {fighters[1]['name']} on the scales"]


class WeighinGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [f["phrase"] for f in p["fighters"]], start=0.6, step=1.2, gap=0.5)
        self.f = [dict(f, t=t) for f, t in zip(p["fighters"], ts)]
        self.keys = [self.assets.find(person=f["name"])[0] for f in self.f]
        hi = max(f["num"] for f in self.f)
        self.lo, self.hi = 0.0, hi * 1.04  # from zero: the bars compare the weights as they are
        self.cue(0.05, "whoosh-mid-1", -9, "scales")
        for f in self.f:
            self.cue(f["t"], "ticker-1", -15, "scale settles")
            self.cue(f["t"] + 0.8, "thump-deep-2", -12, "weight")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        D.text(c, p["kicker"], th.label, 26, th.accent, 960, 96, A.ease(t, 0.1, A.FAST) * e_out, tracking=0.24, anchor="c")
        for side, f in enumerate(self.f):
            cx = 520 if side == 0 else 1400
            e = A.ease(t, f["t"] - 0.4 if side else 0.15, 0.45)
            if e <= 0:
                continue
            colr = th.accent if side == 0 else th.accent2
            key = self.keys[side]
            if key:
                img = K.circle_photo(D.photo(self.assets.path(key), 200, 200, focus=(0.5, 0.3), sat=0.9))
                D.blit(c, D.disc(212, th.c("accent" if side == 0 else "accent2")), cx - 106, 150, e * e_out)
                D.blit(c, img, cx - 100, 156, e * e_out)
            name = f["name"].upper()
            ns = K.fit(name, th.display, 760, 84, 36)
            ny = 390 if key else 200
            D.text(c, name, th.display, ns, th.ink, cx, ny + (84 - ns) * 0.6, e * e_out, anchor="c")
            # the scale: a gauge that rises to the narration's weight and settles
            pc = A.prog(t, f["t"], 0.8)
            frac = (f["num"] - self.lo) / (self.hi - self.lo) * A.out_back(pc, 1.2) if pc > 0 else 0
            gy0, gy1 = 940, 520 if key else 360
            D.rect(c, cx - 160, gy1, cx + 160, gy0, th.bg2, e * e_out)
            D.rect(c, cx - 160, gy0 - (gy0 - gy1) * min(1.02, max(0, frac)), cx + 160, gy0, colr, 0.85 * e * e_out)
            if pc > 0:
                num = K.fmt_value(f["num"] * A.out_cubic(pc)) if pc < 1 and f["num"] is not None else f["value"]
                txt = f"{num} {f['unit']}"
                vs = K.fit(f"{f['value']} {f['unit']}", th.display, 300, 72, 36)
                D.text(c, txt, th.display, vs, th.ink, cx, gy0 + 20, min(1, pc * 3) * e_out, anchor="c")
            if f["missed"]:
                em = A.prog(t, f["t"] + 0.9, A.SNAP)
                if em > 0:
                    D.text(c, "MISSED WEIGHT", th.label, 26, th.accent2, cx, gy1 - 50, min(1, em * 2) * e_out, anchor="c", tracking=0.14)


# ============================================================ 7. FIGHT RESULT (result)

FINISH = (r"knocked out|knocked down|stopped|submitted|choked out|tapped out|outpointed|beat|defeated|finished|dropped|forced")
RESULT_RE = re.compile(rf"(?P<w>{PERSON})\s+(?P<v>{FINISH})\s+(?P<l>{PERSON})")
ROUND_RE = re.compile(rf"\b(?:(?:at|after)\s+(?P<time>\d:\d{{2}})\s+of|in|early in|late in|midway through)\s+the\s+(?P<ord>{ORD_W}|\d{{1,2}}(?:st|nd|rd|th))\s+round\b"
                      rf"|\bin round\s+(?P<num>\d{{1,2}}|{ORD_W})\b", re.I)
METHOD_RE = re.compile(r"\bby\s+((?:technical\s+)?knockout|TKO|KO|submission|(?:a\s+)?(?:rear-naked|guillotine|arm-triangle|triangle)\s+choke|"
                       r"armbar|kimura|heel hook|disqualification|DQ|referee stoppage|doctor stoppage|corner stoppage)\b", re.I)
SECONDS_RE = re.compile(rf"\b({N})\s+seconds\s+into\b", re.I)


@K.safe
def detect_result(story, a, b):
    s = story.sentences[a]
    m = RESULT_RE.search(s.text)
    if not m:
        return None
    w, l_ = _full(story, _clean(m.group("w"))), _full(story, _clean(m.group("l")))
    if not w or not l_ or _same(w, l_) or K.is_club(w) or K.is_club(l_):
        return None
    rm = ROUND_RE.search(s.text, m.end())
    if not rm:
        return None
    raw = rm.group("ord") or rm.group("num")
    rnd = ORD.get(raw.lower()) if raw.lower() in ORD else int(re.match(r"\d+", raw).group(0))
    if not 1 <= rnd <= 15:
        return None
    tm = rm.group("time") or ""
    if not tm:
        sm = SECONDS_RE.search(s.text)
        tm = f"{sm.group(1)} SECONDS" if sm else ""
    mm = METHOD_RE.search(s.text)
    payload = {"winner": w, "loser": l_, "verb": m.group("v"), "round": rnd, "round_phrase": rm.group(0), "time": tm,
               "method": mm.group(1) if mm else "", "phrase": m.group(0)}
    return 0.9 + (0.03 if tm else 0), payload, [f"{w} {m.group('v')} {l_} in round {rnd}"]


class ResultGraphic(Graphic):
    def build(self):
        p = self.p
        self.t_w = max(0.35, self.at(p["winner"], default=0.5) - 0.05)
        self.t_v = max(self.t_w + 0.3, self.at(p["verb"], default=self.t_w + 0.5) - 0.05)
        self.t_l = max(self.t_v + 0.25, self.at(p["loser"], default=self.t_v + 0.5) - 0.05)
        self.t_r = max(self.t_l + 0.3, self.at(p["round_phrase"], default=self.t_l + 0.8) - 0.05)
        self.keys = [self.assets.find(person=p["winner"])[0], self.assets.find(person=p["loser"])[0]]
        self.cue(0.05, "whoosh-mid-1", -9, "result")
        self.cue(self.t_v, "impact-tr-2", -6, "the finish")
        self.cue(self.t_v + 0.05, "crowd-cheer-1", -14, "arena")
        self.cue(self.t_r, "click-mech-2", -8, "round")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        x0 = 120
        if self.keys[0]:
            ep = A.ease(t, 0.0, 0.5, A.out_quint)
            img = K.slanted(D.photo(self.assets.path(self.keys[0]), 700, 1080, focus=(0.5, 0.3)), 140, right=False)
            D.blit(c, img, 1220 + 700 * (1 - ep), 0, e_out * ep)
            K.credit(c, self.assets, self.keys[0], 1896, 1040, "#FFFFFF", 0.85 * e_out * ep, anchor="r")
        maxw = 1080 if self.keys[0] else 1680
        ew = A.ease(t, self.t_w, 0.4, A.out_quint)
        wn = p["winner"].upper()
        ws = K.fit(wn, th.display, maxw, 170, 60)
        D.text(c, wn, th.display, ws, th.ink, x0, 170 + (170 - ws) * 0.6, e_out, clip=(x0, 150, x0 + (maxw + 40) * ew, 400))
        ev = A.ease(t, self.t_v, A.FAST)
        verb = p["verb"].upper() + ((" BY " + p["method"].upper()) if p.get("method") else "")
        vs = K.fit(verb, th.heading, maxw, 54, 26)
        D.text(c, verb, th.heading, vs, th.accent, x0, 420, ev * e_out, tracking=0.06)
        el = A.ease(t, self.t_l, A.FAST)
        ln = p["loser"].upper()
        ls = K.fit(ln, th.display, maxw, 110, 44)
        D.text(c, ln, th.display, ls, th.muted, x0, 510 + (110 - ls) * 0.6, el * e_out)
        er = A.prog(t, self.t_r, 0.4)
        if er > 0:
            k = A.out_back(er, 1.6)
            sz = max(4, int(190 * k))
            D.blit(c, D.disc(sz, th.c("accent"), th.c("ink"), 4), x0 + 95 - sz / 2, 820 - sz / 2, e_out)
            D.text(c, "ROUND", th.label, 22, th.bg, x0 + 95, 772, min(1, er * 2) * e_out, anchor="c", tracking=0.14)
            D.text(c, str(p["round"]), th.display, 84, th.bg, x0 + 95, 796, min(1, er * 2) * e_out, anchor="c")
            if p.get("time"):
                D.text(c, p["time"], th.display, 84, th.ink, x0 + 230, 774, min(1, er * 2) * e_out)


# ============================================================ 8. PUNCH STATS (punches)

PUNCH_RE = re.compile(rf"(?P<n>{PERSON})\s+(?:landed|connected with|connected on)\s+(?P<a>\d{{1,4}})\s+(?:of|out of)\s+(?:his\s+|her\s+)?(?P<b>\d{{1,4}})\s+"
                      r"(?P<what>(?:total\s+|power\s+|significant\s+)?(?:punches|strikes|jabs|shots))")


@K.safe
def detect_punches(story, a, b):
    found = []
    for s in story.sentences[a:b]:
        ms = list(PUNCH_RE.finditer(s.text))
        if not ms and not found:
            return None
        for m in ms:
            n = _full(story, _clean(m.group("n")))
            x, y = int(m.group("a")), int(m.group("b"))
            if not n or x > y or y == 0 or any(_same(n, f["name"]) for f in found):
                continue
            found.append({"name": n, "landed": x, "thrown": y, "what": m.group("what").lower(), "phrase": m.group(0)})
    if len(found) != 2 or found[0]["what"] != found[1]["what"] or not PUNCH_RE.search(story.sentences[b - 1].text):
        return None
    return 0.92, {"fighters": found, "what": found[0]["what"]}, [f"{found[0]['name']} and {found[1]['name']}: {found[0]['what']} landed"]


def _ring(c, cx, cy, r, frac, color, width, alpha):
    if frac <= 0:
        return
    n = max(2, int(120 * frac))
    pts = [(cx + r * math.cos(-math.pi / 2 + 2 * math.pi * frac * i / n), cy + r * math.sin(-math.pi / 2 + 2 * math.pi * frac * i / n)) for i in range(n + 1)]
    D.polyline(c, pts, color, width, alpha)


class PunchesGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [f["phrase"] for f in p["fighters"]], start=0.6, step=1.4, gap=0.6)
        self.f = [dict(f, t=t) for f, t in zip(p["fighters"], ts)]
        self.cue(0.05, "whoosh-mid-1", -9, "rings")
        for f in self.f:
            self.cue(f["t"], "ticker-1", -15, "count up")
            self.cue(f["t"] + 0.9, "click-mech-1", -10, "ring closes")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        D.text(c, (p["what"] + " landed").upper(), th.label, 26, th.accent, 960, 110, A.ease(t, 0.1, A.FAST) * e_out, tracking=0.22, anchor="c")
        for side, f in enumerate(self.f):
            cx, cy, r = (560 if side == 0 else 1360), 540, 250
            e = A.ease(t, f["t"] - 0.3, 0.4)
            if e <= 0:
                continue
            colr = th.accent if side == 0 else th.accent2
            _ring(c, cx, cy, r, 1.0, th.bg2, 34, e * e_out)
            pc = A.prog(t, f["t"], 1.0)
            _ring(c, cx, cy, r, f["landed"] / f["thrown"] * A.out_cubic(pc), colr, 34, e_out)
            val = str(int(round(f["landed"] * A.out_cubic(pc)))) if pc < 1 else str(f["landed"])
            D.text(c, val, th.display, 150, th.ink, cx, cy - 120, e * e_out, anchor="c")
            D.text(c, f"OF {f['thrown']}", th.heading, 40, th.muted, cx, cy + 70, e * e_out, anchor="c", tracking=0.08)
            name = f["name"].upper()
            ns = K.fit(name, th.display, 700, 72, 32)
            D.text(c, name, th.display, ns, th.ink, cx, cy + r + 50, e * e_out, anchor="c")


# ============================================================ 9. TITLE REIGNS (reign)

UNIT = r"days|weeks|months|years"
REIGN_RE = re.compile(rf"\b(?:(?P<ord>{ORD_W})\s+reign\s+(?:lasted|of)\s+|reign\s+(?:lasted|of)\s+|(?:held|kept|carried|defended)\b[^.;]{{0,70}}?\bfor\s+)"
                      rf"(?P<n>\d[\d,]*|{N})\s+(?P<u>{UNIT})\b", re.I)
REIGN_DASH = re.compile(rf"\b(?P<n>\d[\d,]*)-(?P<u>day|week|month|year)\s+(?:(?P<ord>{ORD_W})\s+)?reign\b", re.I)
NAMED_TITLE = re.compile(r"\bthe\s+((?:[A-Z][\w'’.-]+\s+){1,3}(?:Championship|Title|Belt))\b")
SPAN_RE = re.compile(rf"\bfrom\s+({K.YEAR})\s+(?:to|until)\s+({K.YEAR})\b")


def _reigns(text):
    out = []
    for rx in (REIGN_RE, REIGN_DASH):
        for m in rx.finditer(text):
            v = K.number(m.group("n"))
            if not v or v <= 0:
                continue
            unit = m.group("u").lower().rstrip("s") + "s"
            seg = text[m.end(): m.end() + 40]
            sp = SPAN_RE.match(seg.lstrip(", ")) if seg.lstrip(", ").startswith("from") else None
            out.append({"num": v, "value": K.fmt_value(v), "unit": unit.upper(), "ord": (m.group("ord") or "").lower(),
                        "span": f"{sp.group(1)}–{sp.group(2)}" if sp else "", "phrase": m.group(0), "start": m.start()})
    out.sort(key=lambda r: r["start"])
    return out


@K.safe
def detect_reign(story, a, b):
    per = K.cache(story, "cb-reigns")
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = _reigns(s.text)
        found.append(per[s.i])
    if not found[0] or not found[-1]:
        return None
    reigns = [r for lst in found for r in lst][:6]
    if len(reigns) < 2 or len({r["unit"] for r in reigns}) != 1:
        return None
    text = story.window_text(a, b)
    tm = NAMED_TITLE.search(text)
    title = tm.group(1) if tm else ""
    if not title and not C.TITLE_RE.search(text) and not re.search(r"\breign", text):
        return None
    subject = K.subject_of(story, a, b)
    score = min(0.95, 0.88 + 0.02 * len(reigns))
    return score, {"subject": subject, "title": title, "reigns": reigns}, [f"{len(reigns)} reigns with their lengths"]


class ReignGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [r["phrase"] for r in p["reigns"]], start=0.6, step=0.9, gap=0.4)
        self.reigns = [dict(r, t=t) for r, t in zip(p["reigns"], ts)]
        self.big = max(r["num"] for r in self.reigns)
        self.photo_key = self.assets.find(person=p["subject"])[0] if p.get("subject") else None
        self.cue(0.05, "whoosh-mid-1", -9, "reigns")
        for r in self.reigns:
            self.cue(r["t"], "sweep-up-2", -15, "reign grows")
            self.cue(r["t"] + 0.8, "click-mech-1", -10, "reign length")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        right = 1800
        if self.photo_key:
            e = A.ease(t, 0.2, 0.45)
            img = K.circle_photo(D.photo(self.assets.path(self.photo_key), 170, 170, focus=(0.5, 0.3), sat=0.9))
            D.blit(c, D.disc(182, th.c("accent")), 1800 - 182, 86, e * e_out)
            D.blit(c, img, 1800 - 176, 92, e * e_out)
            right = 1580
        _header(c, th, (p.get("title") or "TITLE REIGNS").upper(), (p.get("subject") or "").upper(), t, e_out, maxw=right - 140)
        n = len(self.reigns)
        rh = min(160, 640 / n)
        y0 = 320 + (640 - rh * n) / 2
        for i, r in enumerate(self.reigns):
            y = y0 + i * rh
            e = A.ease(t, r["t"], A.FAST)
            if e <= 0:
                continue
            lab = (r["ord"] + " reign").upper() if r["ord"] else f"REIGN {i + 1}"
            D.text(c, lab, th.label, 22, th.muted, 120, y + 6, e * e_out, tracking=0.14)
            if r["span"]:
                D.text(c, r["span"], th.label, 22, th.muted, 420, y + 6, e * e_out, tracking=0.1, anchor="r")
            pc = A.prog(t, r["t"], 0.9)
            bw = (1260 - 440) * r["num"] / self.big * A.out_cubic(pc)
            D.rect(c, 440, y, 440 + max(4, bw), y + rh * 0.55, th.accent if r["num"] == self.big else th.accent2, e * e_out)
            val = (K.fmt_value(r["num"] * A.out_cubic(pc)) if pc < 1 and r["num"] is not None else r["value"]) + " " + r["unit"]
            vs = int(min(56, rh * 0.42))
            D.text(c, val, th.display, vs, th.ink, 440 + max(4, bw) + 24, y + (rh * 0.55 - vs * 1.2) / 2, e * e_out)


# ============================================================ 10. MATCH CARD (matchcard)

VS_RE = re.compile(rf"(?P<a>{PERSON})\s+(?:vs\.?|versus|against|v\.?|taking on|facing)\s+(?P<b>{PERSON})")
CARD_EVENT_CTX = re.compile(r"\b(?:the card|card featured|undercard|main event|co-main event|pay-per-view|fight card|on the card|headlined)\b", re.I)
EVENT_RE = re.compile(rf"^\s*(?:At|On)\s+({EVENT})\s*,")
MAIN_RE = re.compile(r"\b(?:in the main event|main-evented|headlined|headlining|top of the card)\b", re.I)


@K.safe
def detect_matchcard(story, a, b):
    s = story.sentences[a]
    if not CARD_EVENT_CTX.search(story.window_text(a, b)):
        return None
    bouts = []
    for st in story.sentences[a:b]:
        ms = list(VS_RE.finditer(st.text))
        for i, m in enumerate(ms):
            x, y = _clean(m.group("a")), _clean(m.group("b"))
            if not x or not y or _same(x, y):
                continue
            end = ms[i + 1].start() if i + 1 < len(ms) else len(st.text)
            main = bool(MAIN_RE.search(st.text[m.end(): end]))
            bouts.append({"a": x, "b": y, "main": main, "phrase": m.group(0)})
    if len(bouts) < 2 or not VS_RE.search(story.sentences[b - 1].text):
        return None
    bouts = bouts[:5]
    em = EVENT_RE.match(s.text)
    event = em.group(1) if em else ""
    order = sorted(range(len(bouts)), key=lambda i: (not bouts[i]["main"], i))
    payload = {"event": event, "bouts": [bouts[i] for i in order]}
    return min(0.95, 0.86 + 0.03 * len(bouts)), payload, [f"{len(bouts)} bouts" + (f" at {event}" if event else "")]


class MatchcardGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [x["phrase"] for x in p["bouts"]], start=0.6, step=0.9, gap=0.3)
        # shown main event first, but each lands when the narration names it
        self.bouts = [dict(x, t=t) for x, t in zip(p["bouts"], ts)]
        self.cue(0.05, "whoosh-mid-1", -9, "card")
        self.cue(0.1, "crowd-swell-1", -18, "arena")
        for x in self.bouts:
            self.cue(x["t"], "impact-tr-2" if x["main"] else "click-mech-2", -9 if x["main"] else -10, "bout")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ek = A.ease(t, 0.1, A.FAST)
        ev = (p.get("event") or "").upper()
        if ev:
            es = K.fit(ev, th.display, 1500, 96, 44)
            D.text(c, ev, th.display, es, th.ink, 960, 96 + (96 - es) * 0.6, ek * e_out, anchor="c")
        D.rect(c, 960 - 300 * ek, 222, 960 + 300 * ek, 226, th.accent, e_out)
        y = 270
        total = sum(230 if x["main"] else 150 for x in self.bouts)
        k = min(1.0, (1030 - y) / max(1, total))  # v0.5.1 more bouts than the card holds (your own): every row smaller
        for x in self.bouts:
            e = A.ease(t, x["t"], 0.35, A.out_quint)
            big = x["main"]
            h = (230 if big else 150) * k
            if e > 0:
                if big:
                    D.text(c, "MAIN EVENT", th.label, 24, th.accent, 960, y, e * e_out, anchor="c", tracking=0.24)
                ny = y + (44 if big else 10) * k
                fs0 = int((84 if big else 56) * k) if k < 1 else (84 if big else 56)
                for side, nm in ((0, x["a"]), (1, x["b"])):
                    name = nm.upper()
                    fs = K.fit(name, th.display, 700, fs0, min(28, fs0))
                    off = (-60 if side == 0 else 60) * (1 - e)
                    D.text(c, name, th.display, fs, th.ink, (880 if side == 0 else 1040) + off, ny + (fs0 - fs) * 0.6, e * e_out,
                           anchor="r" if side == 0 else "l")
                if x["a"] and x["b"]:  # v0.5.1 a bout with one name typed so far: no "VS" to nobody
                    D.text(c, "VS", th.heading, int((34 if big else 26) * min(1.0, k + 0.1)) if k < 1 else (34 if big else 26), th.accent2, 960, ny + fs0 * 0.42, e * e_out, anchor="c")
            y += h


# ============================================================ 11. FEUD (feud)

FEUD_V = r"beat|defeated|pinned|submitted|knocked out|stopped|outpointed|lost to|drew with|fought|faced|wrestled|went to a draw with"
FEUD_RE = re.compile(rf"(?P<x>{PERSON})\s+(?:again\s+)?(?P<v>{FEUD_V})\s+(?:again\s+)?(?P<y>{PERSON})")


def _meetings(text):
    out = []
    for m in FEUD_RE.finditer(text):
        x, y = _clean(m.group("x")), _clean(m.group("y"))
        if not x or not y or _same(x, y):
            continue
        yy = K.years_in(text)
        if not yy:
            continue
        v = m.group("v").lower()
        win = None if v in ("drew with", "fought", "faced", "wrestled", "went to a draw with") else (y if v == "lost to" else x)
        rest = text[m.end():].strip(" ,")
        detail = K.headline(rest, 40) if rest and not rest.startswith(".") else ""
        out.append({"x": x, "y": y, "winner": win, "verb": v, "year": yy[0][0], "detail": detail, "phrase": m.group(0)})
    return out


@K.safe
def detect_feud(story, a, b):
    per = K.cache(story, "cb-feud")
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = []
            for part in re.split(r"(?<=\.)\s+|;\s*", s.text):
                per[s.i] += _meetings(part)
        found.append(per[s.i])
    if not found[0] or not found[-1]:
        return None
    ms = [m for lst in found for m in lst]
    if len(ms) < 3:
        return None
    pa, pb = ms[0]["x"], ms[0]["y"]
    for m in ms:
        if not ({K.short_name(m["x"]), K.short_name(m["y"])} == {K.short_name(pa), K.short_name(pb)}):
            return None  # every meeting between the same two
    if any(ms[i]["year"] > ms[i + 1]["year"] for i in range(len(ms) - 1)):
        return None
    full = {}
    for m in ms:  # the fullest name the window gives each
        for n in (m["x"], m["y"]):
            k = K.short_name(n)
            if len(n) > len(full.get(k, "")):
                full[k] = n
    left, right = _full(story, full[K.short_name(pa)]), _full(story, full[K.short_name(pb)])
    for m in ms:
        m["side"] = None if m["winner"] is None else (0 if _same(m["winner"], left) else 1)
    ms = ms[:5]
    return min(0.95, 0.88 + 0.02 * len(ms)), {"left": left, "right": right, "meetings": ms}, [f"{len(ms)} meetings of {left} and {right}"]


class FeudGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [m["phrase"] for m in p["meetings"]], start=0.6, step=1.1, gap=0.5)
        self.ms = [dict(m, t=t) for m, t in zip(p["meetings"], ts)]
        self.keys = [self.assets.find(person=p["left"])[0], self.assets.find(person=p["right"])[0]]
        self.cue(0.05, "whoosh-mid-1", -9, "feud")
        for m in self.ms:
            self.cue(m["t"], "thump-deep-2", -10, "meeting")
            self.cue(m["t"] + 0.3, "whoosh-short-1", -12, "winner")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ek = A.ease(t, 0.1, 0.45)
        for side, nm in ((0, p["left"]), (1, p["right"])):
            key = self.keys[side]
            x = 120 if side == 0 else 1800
            if key:
                img = K.circle_photo(D.photo(self.assets.path(key), 150, 150, focus=(0.5, 0.3), sat=0.9))
                px = x if side == 0 else x - 162
                D.blit(c, D.disc(162, th.c("accent" if side == 0 else "accent2")), px, 70, ek * e_out)
                D.blit(c, img, px + 6, 76, ek * e_out)
                x = x + 190 if side == 0 else x - 190
            name = K.short_name(nm).upper()
            ns = K.fit(name, th.display, 560, 92, 40)
            D.text(c, name, th.display, ns, th.accent if side == 0 else th.accent2, x, 100 + (92 - ns) * 0.6, ek * e_out, anchor="l" if side == 0 else "r")
        n = len(self.ms)
        y0, rh = 290, min(210, 720 / n)
        D.rect(c, 958, y0 - 20, 962, y0 - 20 + (rh * n + 10) * A.ease(t, 0.2, max(0.5, self.ms[-1]["t"])), th.muted, 0.6 * e_out)
        for i, m in enumerate(self.ms):
            y = y0 + i * rh
            e = A.ease(t, m["t"], A.FAST)
            if e <= 0:
                continue
            D.blit(c, D.disc(110, th.c("bg2"), th.c("ink"), 3), 905, y, e * e_out)
            D.text(c, str(m["year"]), th.label, 28, th.ink, 960, y + 38, e * e_out, anchor="c")
            ew = A.ease(t, m["t"] + 0.3, 0.4, A.out_quint)
            if m["side"] is not None and ew > 0:
                colr = th.accent if m["side"] == 0 else th.accent2
                if m["side"] == 0:
                    D.rect(c, 895 - 520 * ew, y + 51, 895, y + 59, colr, e_out)
                    xa, anc = 875, "r"
                else:
                    D.rect(c, 1025, y + 51, 1025 + 520 * ew, y + 59, colr, e_out)
                    xa, anc = 1045, "l"
                D.text(c, m["verb"].upper(), th.heading, 44, th.ink, xa, y - 10, ew * e_out, anchor=anc, tracking=0.06)
                if m["detail"]:
                    dt = m["detail"].upper()
                    ds = K.fit(dt, th.label, 760, 26, 16, tracking=0.08)
                    D.text(c, dt, th.label, ds, th.muted, xa, y + 78, ew * e_out, anchor=anc, tracking=0.08)
            elif ew > 0:
                D.text(c, m["verb"].upper(), th.heading, 44, th.ink, 1045, y - 10, ew * e_out, tracking=0.06)


# ============================================================ 12. CHAMPIONSHIP COUNT (counter)

TIME_RE = re.compile(rf"\b(?:a\s+(?:record\s+)?)?({N}|\d{{1,2}})-time\s+((?:[A-Za-z][\w'’.-]*\s+){{0,3}}?)(champion|world champion|champ)\b", re.I)
TIMES_RE = re.compile(rf"\bwon\s+the\s+((?:[A-Z][\w'’.-]+\s+){{0,3}}(?:title|championship|belt|Championship|Title))\s+({N}|\d{{1,2}})\s+times\b", re.I)


@K.safe
def detect_counter(story, a, b):
    s = story.sentences[a]
    rows = []
    for m in TIME_RE.finditer(s.text):
        v = K.number(m.group(1))
        if v and 2 <= v <= 30:
            rows.append({"num": int(v), "label": ((m.group(2) or "") + m.group(3)).strip().upper(), "phrase": m.group(0), "time": True})
    for m in TIMES_RE.finditer(s.text):
        v = K.number(m.group(2))
        if v and 2 <= v <= 30:
            rows.append({"num": int(v), "label": m.group(1).upper(), "phrase": m.group(0), "time": False})
    if not rows:
        return None
    name = K.lead_name(s.text) or _last_name_before(s.text, s.text.find(rows[0]["phrase"]))
    name = _full(story, name) or K.subject_of(story, a, b)
    return 0.9 + 0.02 * min(2, len(rows) - 1), {"subject": name, "rows": rows[:3]}, [f"{rows[0]['num']}-time {rows[0]['label'].lower()}"]


class CounterGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [r["phrase"] for r in p["rows"]], start=0.6, step=1.0, gap=0.5)
        self.rows = [dict(r, t=t) for r, t in zip(p["rows"], ts)]
        self.photo_key = self.assets.find(person=p["subject"])[0] if p.get("subject") else None
        self.cue(0.05, "whoosh-mid-2", -9, "belts")
        r0 = self.rows[0]
        for j in range(0, min(20, r0["num"]), 2):
            self.cue(r0["t"] + 0.06 * j, "pop-soft-1" if j % 4 == 0 else "pop-soft-2", -14, "belt")
        self.cue(r0["t"] + 0.06 * min(20, r0["num"]) + 0.1, "impact-tr-2", -9, "count lands")
        for r in self.rows[1:]:
            self.cue(r["t"], "click-mech-2", -10, "another count")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        right = 1800
        if self.photo_key:
            e = A.ease(t, 0.2, 0.45)
            img = K.circle_photo(D.photo(self.assets.path(self.photo_key), 170, 170, focus=(0.5, 0.3), sat=0.9))
            D.blit(c, D.disc(182, th.c("accent")), 1800 - 182, 86, e * e_out)
            D.blit(c, img, 1800 - 176, 92, e * e_out)
            right = 1580
        _header(c, th, "CHAMPION", (p.get("subject") or "").upper(), t, e_out, maxw=right - 140)
        r0 = self.rows[0]
        e = A.ease(t, r0["t"], A.FAST)
        if e > 0:
            k = min(20, r0["num"])
            shown = min(k, int(A.prog(t, r0["t"], 0.06 * k + 0.01) * k + 0.999))
            num = f"{shown if shown < r0['num'] else r0['num']}" + ("-TIME" if r0["time"] else " TIMES")
            D.text(c, num, th.display, 190, th.accent, 120, 290, e * e_out)
            lab = r0["label"]
            ls = K.fit(lab, th.heading, 1680, 64, 28)
            D.text(c, lab, th.heading, ls, th.ink, 120, 540, e * e_out)
            per = 10
            sz = 100
            for j in range(k):
                ej = A.prog(t, r0["t"] + 0.06 * j, 0.25)
                if ej <= 0:
                    break
                s_ = max(2, int(sz * A.out_back(ej, 1.6)))
                col, row = j % per, j // per
                D.blit(c, K.icon("belt", s_, th.accent), 120 + col * (sz + 40) + (sz - s_) / 2, 650 + row * (sz * 0.7) + (sz - s_) / 2, e_out)
        rows_k = (min(20, r0["num"]) + 9) // 10
        y = 650 + rows_k * 70 + 60
        x = 120
        for r in self.rows[1:]:
            er = A.ease(t, r["t"], A.FAST)
            if er <= 0:
                continue
            num = f"{r['num']}" + ("-TIME" if r["time"] else " TIMES")
            D.text(c, num, th.display, 72, th.ink, x, y, er * e_out)
            nw = D.measure(num, th.display, 72)[0] * 1.15 + 30
            ls = K.fit(r["label"], th.heading, 820 - nw, 40, 20)
            D.text(c, r["label"], th.heading, ls, th.muted, x + nw, y + 30, er * e_out)
            x += 840


# ============================================================ registration

THEMES = {
    "scorecard": Theme("cb-scorecard", bg="#0C0C0F", bg2="#17171C", ink="#F6F4EF", muted="#9A979F", accent="#E9B949", accent2="#E5484D",
                       display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "record": Theme("cb-record", bg="#0B0C0E", bg2="#16181B", ink="#F5F5F2", muted="#979BA3", accent="#4FBF7F", accent2="#E5484D",
                    display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "weighin": Theme("cb-weighin", bg="#0A0D12", bg2="#151B24", ink="#F2F5F9", muted="#8E99AA", accent="#E5484D", accent2="#4C9BFF",
                     display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "result": Theme("cb-result", bg="#100A0A", bg2="#1E1414", ink="#FAF4F2", muted="#A8948F", accent="#FF5A4E", accent2="#F2C14E",
                    display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
    "punches": Theme("cb-punches", bg="#0B0B10", bg2="#1C1C26", ink="#F4F3F8", muted="#9693A6", accent="#FF8A3D", accent2="#38C6FF",
                     display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "reign": Theme("cb-reign", bg="#120A1C", bg2="#1F132E", ink="#F7F2FF", muted="#A89BBE", accent="#E9B949", accent2="#B58CFF",
                   display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "matchcard": Theme("cb-matchcard", bg="#0A0612", bg2="#140D22", ink="#F5F2FF", muted="#9E95B8", accent="#FF4FA3", accent2="#38D6FF",
                       display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "feud": Theme("cb-feud", bg="#0E0D0C", bg2="#1C1A18", ink="#F7F4EF", muted="#A09A92", accent="#E5534B", accent2="#4C9BFF",
                  display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "counter": Theme("cb-counter", bg="#0E0B06", bg2="#1C1710", ink="#FBF6EA", muted="#A79C86", accent="#E9B949", accent2="#E5534B",
                     display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
}

_set = C._set
_TYPE = {"size": (0.85, 1.15)}


def _looks(name, b, c, why, lock=False):
    return {"palettes": [("A", name, None), b, c], **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
            "present": {"prefer": "own", "why": why, **({"lock": True} if lock else {})}}


LOOKS = {
    "scorecard": _looks("Ringside gold", ("B", "Silver & red", _set("#0D0E10", "#1A1C20", "#F4F5F7", "#9499A3", "#C9D1DC", "#E5484D")),
                        ("C", "Royal purple & gold", _set("#120A1C", "#1F132E", "#F7F2FF", "#A89BBE", "#E9B949", "#FF6B6B")),
                        "the judges' cards side by side and the decision under them"),
    "record": _looks("Win green & loss red", ("B", "Gold & red", _set("#0D0C0A", "#191714", "#F6F3EC", "#9C978C", "#E9B949", "#E5484D")),
                     ("C", "Navy, cyan & coral", _set("#0A1020", "#121A2E", "#F0F4FA", "#8E9AB3", "#4CC3F0", "#FF6A55")),
                     "a fighter's record as big numbers and a tally"),
    "weighin": _looks("Red corner, blue corner", ("B", "Gold & silver", _set("#0D0C0A", "#191714", "#F6F3EC", "#9C978C", "#E9B949", "#C9D1DC")),
                      ("C", "Neon fight night", _set("#0A0612", "#140D22", "#F5F2FF", "#9E95B8", "#FF4FA3", "#38D6FF")),
                      "two fighters on two scales", lock=True),
    "result": _looks("Blood red & gold", ("B", "Black & white", _set("#0B0B0C", "#18181B", "#F6F6F4", "#9A9A9E", "#F6F6F4", "#E9B949")),
                     ("C", "Navy & cyan", _set("#0A1020", "#121A2E", "#F0F4FA", "#8E9AB3", "#4CC3F0", "#F2B33D")),
                     "the winner, the finish and the round"),
    "punches": _looks("Orange & cyan", ("B", "Red corner, blue corner", _set("#0B0B0D", "#1B1B21", "#F7F5F0", "#9B9890", "#E5484D", "#4C9BFF")),
                      ("C", "Gold & silver", _set("#0D0C0A", "#1F1C17", "#F6F3EC", "#9C978C", "#E9B949", "#C9D1DC")),
                      "two rings of punches landed"),
    "reign": _looks("Royal purple & gold", ("B", "Championship gold", _set("#0E0B06", "#1C1710", "#FBF6EA", "#A79C86", "#E9B949", "#E5534B")),
                    ("C", "Silver & red", _set("#0D0E10", "#1A1C20", "#F4F5F7", "#9499A3", "#C9D1DC", "#E5484D")),
                    "each reign as a bar by its length"),
    "matchcard": _looks("Neon fight night", ("B", "Black & gold", _set("#0B0B0C", "#16161A", "#F5F2EA", "#9C988E", "#E8B53A", "#FF6B6B")),
                        ("C", "Red & white", _set("#120808", "#211010", "#F8F2F0", "#AD9A96", "#FF4D4D", "#F2F2F2")),
                        "an event's card, the main event first"),
    "feud": _looks("Red against blue", ("B", "Gold against silver", _set("#0D0C0A", "#191714", "#F6F3EC", "#9C978C", "#E9B949", "#C9D1DC")),
                   ("C", "Pink against cyan", _set("#0A0612", "#140D22", "#F5F2FF", "#9E95B8", "#FF4FA3", "#38D6FF")),
                   "two people and each meeting, leaning to its winner"),
    "counter": _looks("Championship gold", ("B", "Silver & red", _set("#0D0E10", "#1A1C20", "#F4F5F7", "#9499A3", "#C9D1DC", "#E5484D")),
                      ("C", "Royal purple & gold", _set("#120A1C", "#1F132E", "#F7F2FF", "#A89BBE", "#E9B949", "#FF6B6B")),
                      "a belt for every title"),
}


def slots_none(p):
    return []


def slots_two(a, b, what):
    def f(p):
        return [_person(p[k], f"Photo of {p[k]} ({what})") for k in (a, b) if p.get(k)]
    return f


def slots_one(key, what):
    def f(p):
        return [_person(p[key], f"Small portrait of {p[key]} ({what})")] if p.get(key) else []
    return f


def slots_weighin(p):
    return [_person(f["name"], f"Photo of {f['name']} (weigh-in)") for f in p.get("fighters", [])]


def add_to(coll):
    for key, label, det, gfx, mw, mn, slots, about in (
        ("scorecard", "Judges' scorecards", detect_scorecard, ScorecardGraphic, 2, 1, slots_none,
         "The judges' cards the narration reads out, card by card, then the decision."),
        ("record", "Fight record", detect_record, RecordGraphic, 1, 1, slots_one("name", "record"),
         "One fighter's wins, losses, draws and knockouts, counted up with a tally."),
        ("weighin", "Weigh-in", detect_weighin, WeighinGraphic, 2, 1, slots_weighin, "Two fighters' weights at the weigh-in, each on a scale."),
        ("result", "Fight result", detect_result, ResultGraphic, 1, 1, slots_two("winner", "loser", "result"),
         "Who beat whom, how, in which round and at what time."),
        ("punches", "Punch stats", detect_punches, PunchesGraphic, 2, 1, slots_none, "Two fighters' punches landed of thrown, as two rings."),
        ("reign", "Title reigns", detect_reign, ReignGraphic, 2, 1, slots_one("subject", "reigns"),
         "Two or more title reigns with the length the narration gives, as bars."),
        ("matchcard", "Match card", detect_matchcard, MatchcardGraphic, 2, 1, slots_none, "The pairings of an event's card, the main event first."),
        ("feud", "Feud", detect_feud, FeudGraphic, 3, 1, slots_two("left", "right", "feud"),
         "Three or more dated meetings of the same two people, each leaning to its winner."),
        ("counter", "Championship count", detect_counter, CounterGraphic, 1, 1, slots_one("subject", "champion"),
         "How many times a champion: the count and a belt for each."),
    ):
        coll.add(Category(key, label, THEMES[key], det, gfx, max_window=mw, min_window=mn, slots=slots, about=about, looks=LOOKS[key]))


if "scorecard" not in REGISTRY["combat"].categories:  # once, whichever of the two modules is imported first
    add_to(REGISTRY["combat"])
