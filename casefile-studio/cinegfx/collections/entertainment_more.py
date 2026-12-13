"""v0.4.81 Five more entertainment graphics, added to the entertainment collection (after career and impact).

  releases   Release timeline       three or more works with their years ("Paper Moons" in 2009, "Velvet Hour" (2012) ...):
                                    a sleeve for each along a line, in order
  chart      Chart run              two or more chart positions of one song or album ("debuted at number 40, climbed to
                                    number 7 and peaked at number one"): the run drawn on a chart ladder, number one at the top
  awards     Awards and nominations "14 Grammy nominations and won 6 of them" / "won 6 Oscars from 14 nominations": a trophy
                                    for every nomination, the wins lit gold
  post       Social post            a post the narration quotes ("she posted on social media: '...'"): a plain post card
                                    (no platform logo, no handle, no likes) with the poster's name, the date when said, and
                                    the words appearing as they are read
  boxoffice  Box office             two or more takings of one film with what each is (budget, first weekend, domestic,
                                    worldwide): bars from zero, counting up

Everything on screen is the narration's (names, titles, numbers, dates, the post's words) or a fixed label; nothing is
estimated, worked out or looked up. Photos only from the project.
"""
from __future__ import annotations

import re

from .. import anim as A
from .. import draw as D
from ..core import REGISTRY, Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import entertainment as _E  # registers the collection first when this module is imported on its own

N = K.NUMW_I
Y = K.YEAR
NAME = r"[A-Z][\w'’.-]+(?:\s+[A-Z][\w'’.-]+){0,2}"
QT = r"[“\"]([^”\"]{1,60}?)[,.]?[”\"]"  # a title in quotes (an American comma inside the quotes dropped)
_PRON = re.compile(r"^(?:he|she|they|it|his|her|their)$", re.I)
_NOT = {"In", "On", "At", "By", "After", "Before", "Then", "But", "And", "Her", "His", "Their", "The", "It", "She", "He", "They"}


def _name_before(story, text, end, a, b):
    """Whose action this is: the name just before `end` (the narration's), else the passage's subject."""
    m = re.search(rf"({NAME})\s+(?:\w+\s+){{0,2}}$", text[:end])
    if m:
        toks = [t for t in m.group(1).split() if t not in _NOT]
        name = " ".join(toks)
        if name and not _PRON.match(name):
            full = next((p for p in story.people if p == name or p.endswith(" " + name)), "")
            return full or name
    # "she posted": the last person the narration named (this sentence back to the chapter's start), else the subject
    ch = story.sentences[a].chapter
    for s in reversed(story.sentences[max(0, a - 6):a + 1]):
        if s.chapter != ch:
            break
        if s.people:
            return s.people[-1]
    subj = story.subject if story.subject and not K.is_club(story.subject) else ""
    return subj or K.title_subject(story)


def _title(s):
    return s.strip().strip(",.").strip()


# ============================================================ 1. RELEASE TIMELINE (releases)

REL_A = re.compile(rf"{QT}\s+(?:\(({Y})\)|in\s+({Y}))")
REL_B = re.compile(rf"\b[Ii]n\s+({Y}),\s+[^.;]{{0,60}}?\b(?:released|put out|dropped|starred in|directed|wrote)\s+{QT}")
REL_C = re.compile(rf"\b(?:released|put out|dropped)\s+((?:[A-Z][\w'’.-]*\s+){{0,3}}[A-Z][\w'’.-]*)\s+in\s+({Y})\b")
REL_CTX = re.compile(r"\b(album|albums|record|records|single|singles|film|films|movie|movies|EP|EPs|series|novel|novels|book|books|"
                     r"released|starred|directed|mixtape)\b", re.I)
KIND = (("album", "ALBUMS"), ("record", "RECORDS"), ("single", "SINGLES"), ("film", "FILMS"), ("movie", "MOVIES"), ("series", "SERIES"),
        ("novel", "NOVELS"), ("book", "BOOKS"))


def _releases(text):
    out, taken = [], []
    for m in REL_B.finditer(text):
        out.append((m.start(2), {"title": _title(m.group(2)), "year": int(m.group(1)), "phrase": m.group(2)[:30]}))
        taken.append(m.start(2))
    for m in REL_A.finditer(text):
        if any(abs(m.start(1) - s) < 3 for s in taken):
            continue
        out.append((m.start(1), {"title": _title(m.group(1)), "year": int(m.group(2) or m.group(3)), "phrase": m.group(1)[:30]}))
        taken.append(m.start(1))
    for m in REL_C.finditer(text):
        if any(s <= m.start(1) <= s + 3 for s in taken):
            continue
        out.append((m.start(1), {"title": _title(m.group(1)), "year": int(m.group(2)), "phrase": m.group(1)[:30]}))
    out.sort(key=lambda x: x[0])
    return [r for _, r in out]


@K.safe
def detect_releases(story, a, b):
    per = K.cache(story, "releases")
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = _releases(s.text)
        found.append(per[s.i])
    if not found[0] or not found[-1]:
        return None
    text = story.window_text(a, b)
    if not REL_CTX.search(text):
        return None
    works, seen = [], set()
    for lst in found:
        for r in lst:
            if r["title"].lower() not in seen:
                seen.add(r["title"].lower())
                works.append(r)
    if len(works) < 3 or any(works[i]["year"] > works[i + 1]["year"] for i in range(len(works) - 1)):
        return None
    works = works[:6]
    low = text.lower()
    kind = next((lab for w, lab in KIND if re.search(rf"\b{w}s?\b", low)), "")
    subj = _name_before(story, story.sentences[a].text, story.sentences[a].text.find(works[0]["phrase"]), a, b)
    return min(0.94, 0.8 + 0.03 * (len(works) - 3)), {"subject": subj, "kind": kind, "works": works}, [f"{len(works)} releases with years"]


class ReleasesGraphic(Graphic):
    def build(self):
        p = self.p
        ts = K.said(self, [w["phrase"] for w in p["works"]], start=0.6, step=0.9, gap=0.35)
        self.works = [dict(w, t=t) for w, t in zip(p["works"], ts)]
        self.photo_key = self.assets.find(person=p["subject"])[0] if p.get("subject") else None
        self.film = p.get("kind") in ("FILMS", "MOVIES", "SERIES")
        self.cue(0.05, "whoosh-mid-1", -9, "line")
        for w in self.works:
            self.cue(w["t"], "whoosh-short-1", -11, "a sleeve slides in")
            self.cue(w["t"] + 0.25, "click-muted-1", -12, "the year")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        right = 1800
        if self.photo_key:
            K.portrait(c, th, self.assets, self.photo_key, t, e_out)
            right = 1580
        K.header(c, th, p.get("kind") or "RELEASES", (p.get("subject") or "").upper(), t, e_out, maxw=right - 140)
        n = len(self.works)
        sz = int(min(340, 1680 / (n + 0.42 * (n - 1))))
        gap = int(max(48, sz * 0.42))  # room for each disc to slide out without covering the next sleeve
        x0 = 120 + (1680 - (sz * n + gap * (n - 1))) / 2
        top = 330 + (340 - sz) * 0.6
        ly = top + sz + 110
        el = A.ease(t, 0.15, 0.7, A.out_cubic)
        D.rect(c, 120, ly, 120 + 1680 * el, ly + 3, th.c("muted"), e_out)
        for i, w in enumerate(self.works):
            e = A.ease(t, w["t"], 0.45, A.out_quint)
            if e <= 0:
                continue
            x = x0 + i * (sz + gap)
            y = top + (1 - e) * 60
            # the disc (or reel) slides out of its sleeve
            if not self.film:
                ed = A.ease(t, w["t"] + 0.2, 0.5, A.out_cubic)
                D.blit(c, D.disc(int(sz * 0.92), th.c("bg"), th.c("muted"), 3), x + sz * 0.04 + sz * 0.34 * ed, y + sz * 0.04, e * e_out * min(1, ed * 3))
                D.blit(c, D.disc(int(sz * 0.3), th.c("accent")), x + sz * 0.35 + sz * 0.34 * ed, y + sz * 0.35, e * e_out * min(1, ed * 3))
            D.blit(c, D.rounded(sz, sz, 10, th.c("bg2"), th.c("accent" if i % 2 == 0 else "accent2"), 3), x, y, e * e_out)
            if self.film:
                D.blit(c, K.icon("play", int(sz * 0.22), th.accent), x + sz * 0.39, y + sz * 0.16, e * e_out)
            title = w["title"].upper()
            fs, lines = K.fit_block(title, th.heading, sz - 40, 44, 18, 3, 3, floor=12)
            lh = D.lead(th.heading, fs)
            ty = y + sz * (0.62 if self.film else 0.5) - lh * len(lines) / 2
            for j, line in enumerate(lines):
                D.text(c, line, th.heading, fs, th.ink, x + sz / 2, ty + j * lh, e * e_out, anchor="c")
            ey = A.ease(t, w["t"] + 0.25, A.FAST)
            cx = x + sz / 2
            D.rect(c, cx - 1, y + sz, cx + 1, ly, th.c("muted"), ey * e_out * 0.7)
            D.blit(c, D.disc(22, th.c("accent")), cx - 11, ly - 10, ey * e_out)
            D.text(c, str(w["year"]), th.display, 54, th.ink, cx, ly + 30, ey * e_out, anchor="c")


# ============================================================ 2. CHART RUN (chart)

POS_V = (r"debuted|entered|re-entered|opened|started|climbed|rose|jumped|moved up|shot up|peaked|reached|hit|topped out|"
         r"fell|dropped|slid|slipped|returned|went")
_CHART_T = r"(?:UK\s+|US\s+|Billboard\s+)?(?:[A-Z][\w'’.-]*|\d{2,3})(?:\s+(?:[A-Z][\w'’.-]*|\d{2,3})){0,3}"
POS_RE = re.compile(rf"\b(?P<v>{POS_V})\s+(?:the\s+{_CHART_T}\s+(?:chart\s+)?)?(?:all the way\s+)?(?:at\s+|to\s+|back to\s+|as high as\s+)?(?:number|No\.|#)\s*(?P<n>\d{{1,3}}|one|two|three|four|five|six|seven|eight|nine|ten)\b")
CHART_NAME = re.compile(rf"\b(?:on|entered|re-entered|topped)\s+the\s+({_CHART_T})")
CHART_CTX = re.compile(r"\b(?:chart|charts|Hot 100|Billboard|single|song|album|track|record)\b", re.I)
NOT_CHART = re.compile(r"\b(?:ranking|rankings|ranked|seed|seeded|table|standings|draft|pick|league)\b", re.I)
VERB_SHOW = {"debuted": "DEBUTED", "entered": "ENTERED", "re-entered": "RE-ENTERED", "opened": "OPENED", "started": "STARTED", "climbed": "CLIMBED",
             "rose": "ROSE", "jumped": "JUMPED", "moved up": "MOVED UP", "shot up": "SHOT UP", "peaked": "PEAKED", "reached": "REACHED",
             "hit": "HIT", "topped out": "TOPPED OUT", "fell": "FELL", "dropped": "DROPPED", "slid": "SLID", "slipped": "SLIPPED",
             "returned": "RETURNED", "went": "WENT"}


@K.safe
def detect_chart(story, a, b):
    sents = story.sentences[a:b]
    per = [list(POS_RE.finditer(s.text)) for s in sents]
    if not per[0] or not per[-1]:
        return None
    text = story.window_text(a, b)
    if not CHART_CTX.search(text) or NOT_CHART.search(text):
        return None
    pts = []
    for s, ms in zip(sents, per):
        for m in ms:
            v = K.number(m.group("n"))
            if not v or not 1 <= v <= 200:
                return None
            pts.append({"pos": int(v), "verb": VERB_SHOW.get(m.group("v").lower(), m.group("v").upper()), "phrase": m.group(0)})
    if len(pts) < 2 or len({q["pos"] for q in pts}) < 2:
        return None
    qm = re.search(QT, text)
    work = _title(qm.group(1)) if qm else ""
    cm = CHART_NAME.search(text)
    chart = cm.group(1) if cm else ""
    score = min(0.94, 0.82 + 0.03 * (len(pts) - 2) + (0.03 if work else 0))
    return score, {"work": work, "chart": chart, "points": pts[:6]}, [f"{len(pts)} chart positions" + (f" of {work}" if work else "")]


class ChartGraphic(Graphic):
    def build(self):
        p = self.p
        ts = K.said(self, [q["phrase"] for q in p["points"]], start=0.7, step=0.9, gap=0.45)
        self.pts = [dict(q, t=t) for q, t in zip(p["points"], ts)]
        hi = max(q["pos"] for q in self.pts)
        self.maxp = next(x for x in (10, 20, 40, 50, 100, 200, 10 ** 9) if hi <= x)
        self.cue(0.05, "whoosh-mid-2", -9, "the chart")
        for q in self.pts:
            self.cue(q["t"], "sweep-up-2" if q["pos"] == 1 else "tick-2", -11, f"number {q['pos']}")
        if any(q["pos"] == 1 for q in self.pts):
            self.cue(next(q["t"] for q in self.pts if q["pos"] == 1) + 0.3, "sparkle-1", -13, "number one")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def _y(self, pos):
        top, h = 330, 560
        return top + h * ((pos ** 0.5 - 1) / (self.maxp ** 0.5 - 1))

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        work = p.get("work") or ""
        K.header(c, th, (p.get("chart") or "CHART").upper(), ("“" + work.upper() + "”") if work else "", t, e_out)
        ea = A.ease(t, 0.15, 0.5)
        x0, x1 = 300, 1760
        # the ladder: number one at the top, the lowest position said at the bottom
        y1 = self._y(1)
        D.rect(c, x0 - 40, y1, x1, y1 + 2, th.c("accent"), ea * e_out * 0.8)
        D.text(c, "NO. 1", th.label, 26, th.accent, x0 - 60, y1 - 16, ea * e_out, anchor="r", tracking=0.1)
        D.rect(c, x0 - 40, self._y(self.maxp), x1, self._y(self.maxp) + 1, th.c("muted"), ea * e_out * 0.35)
        n = len(self.pts)
        xs = [x0 + 90 + (x1 - x0 - 260) * (i / max(1, n - 1)) for i in range(n)]
        pts = [(x, self._y(q["pos"])) for x, q in zip(xs, self.pts)]
        shown = [i for i, q in enumerate(self.pts) if t >= q["t"]]
        if shown and shown[-1] >= 1:  # the line moves on to each position as it is said
            k = shown[-1]
            ef = A.ease(t, self.pts[k]["t"], 0.4, A.out_cubic)
            (xa, ya), (xb, yb) = pts[k - 1], pts[k]
            D.polyline(c, pts[:k] + [(xa + (xb - xa) * ef, ya + (yb - ya) * ef)], th.c("accent2"), 8, e_out)
        for i, (q, (x, y)) in enumerate(zip(self.pts, pts)):
            e = A.ease(t, q["t"] + (0.3 if i else 0), 0.35, A.out_back)
            if e <= 0:
                continue
            top = q["pos"] == 1
            d = int(64 * max(0.05, e))
            D.blit(c, D.disc(d, th.c("accent" if top else "bg2"), th.c("accent2"), 4), x - d / 2, y - d / 2, e_out)
            if top:
                D.blit(c, K.icon("crown", 70, th.accent), x - 35, y - 118, min(1, e) * e_out)
            num = f"#{q['pos']}"
            ty = y + 44 if y < 760 else y - 150
            verb = q["verb"] or ""
            room = min(560, (x1 - x0 - 260) / max(1, n - 1) - 24)
            vl = None
            if D.measure(verb, th.label, 22, 0.16)[0] > room:  # v0.5.1 longer words (your own): smaller lines, clear of the next point
                vs = K.fit(verb, th.label, room, 20, 12, 0.16, lines=2)
                vl = D.wrap(verb, th.label, vs, int(room), 0.16)[:3]
                if y >= 760:  # above the point: the extra lines lift the label
                    ty -= (len(vl) - 1) * D.lead(th.label, vs * 1.35)
            D.text(c, num, th.display, 64, th.ink, x, ty, min(1, e) * e_out, anchor="c")
            if vl is None:
                D.text(c, verb, th.label, 22, th.muted, x, ty + 80, min(1, e) * e_out, anchor="c", tracking=0.16)
            else:
                for j, line in enumerate(vl):
                    D.text(c, line, th.label, vs, th.muted, x, ty + 80 + j * D.lead(th.label, vs * 1.35), min(1, e) * e_out, anchor="c", tracking=0.16)


# ============================================================ 3. AWARDS AND NOMINATIONS (awards)

AW = (r"Grammys?|Grammy Awards?|Academy Awards?|Oscars?|Emmys?|Emmy Awards?|Golden Globes?|BAFTAs?|Tonys?|Tony Awards?|"
      r"Brit Awards?|Brits|MTV Awards?|VMAs?|Junos?|Billboard Music Awards?|American Music Awards?|Mercury Prizes?|Pulitzers?")
AW_A = re.compile(rf"\b(?P<n>{N})\s+(?:(?P<aw>{AW})\s+)?nominations?\b[^.;]{{0,60}}?\b(?:won|took home|picked up|converted|claimed)\s+(?P<w>{N})\b", re.I)
AW_B = re.compile(rf"\b(?:won|took home|picked up|claimed)\s+(?P<w>{N})\s+(?:(?P<aw>{AW})\s+)?(?:awards?\s+)?(?:from|out of|of (?:his|her|their))\s+(?P<n>{N})\s+nominations?\b", re.I)
AW_C = re.compile(rf"\bnominated\s+(?:for\s+(?:an?\s+)?(?:(?P<aw>{AW})\s+)?)?(?P<n>{N})\s+times\b[^.;]{{0,60}}?\b(?:won|winning|took home)\s+(?P<w>{N})\b", re.I)


@K.safe
def detect_awards(story, a, b):
    s = story.sentences[a]
    for rx in (AW_A, AW_B, AW_C):
        m = rx.search(s.text)
        if not m:
            continue
        n, w = K.number(m.group("n")), K.number(m.group("w"))
        if not n or not w or not (1 <= w <= n <= 60) or n != int(n) or w != int(w):
            continue
        aw = (m.group("aw") or "").strip()
        award = re.sub(r"s$", "", aw) if aw and not aw.endswith("Awards") else re.sub(r"\s+Awards$", "", aw)
        who = _name_before(story, s.text, m.start(), a, b)
        nm = re.search(r"nominations?|nominated", m.group(0), re.I)
        nom = nm.group(0)
        noms_phrase = s.text[m.start("n"):m.start() + nm.end()] if m.start() + nm.end() > m.start("n") else s.text[m.start("n"):m.end("n") + 6]
        verb = s.text[:m.start("w")].rsplit(None, 1)[-1]
        payload = {"subject": who, "award": award, "noms": int(n), "wins": int(w), "nom_word": nom,
                   "noms_phrase": noms_phrase[:40], "wins_phrase": verb + " " + m.group("w")}
        return 0.9, payload, [f"{int(w)} wins from {int(n)} nominations"]
    return None


class AwardsGraphic(Graphic):
    def build(self):
        p = self.p
        t_n = max(0.5, self.at(p["noms_phrase"], default=0.6) - 0.05)
        t_w = max(t_n + 0.6, self.at(p["wins_phrase"], default=t_n + 1.2) - 0.05)
        self.t_n, self.t_w = t_n, t_w
        self.photo_key = self.assets.find(person=p["subject"])[0] if p.get("subject") else None
        self.cue(0.05, "whoosh-mid-1", -9, "panel")
        for j in range(0, p["noms"], 3):
            self.cue(t_n + 0.04 * j, "tick-1", -16, "a nomination")
        for j in range(p["wins"]):
            self.cue(t_w + 0.12 * j, "pop-soft-1" if j % 2 == 0 else "pop-soft-2", -12, "a win")
        self.cue(t_w + 0.12 * p["wins"] + 0.1, "sparkle-2", -12, "the wins")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        right = 1800
        if self.photo_key:
            K.portrait(c, th, self.assets, self.photo_key, t, e_out)
            right = 1580
        kick = (p["award"].upper() + " " if p.get("award") else "") + p["nom_word"].upper().rstrip("S") + "S"
        if p["nom_word"].lower() == "nominated":
            kick = (p["award"].upper() + " " if p.get("award") else "") + "NOMINATED"
        K.header(c, th, kick, (p.get("subject") or "").upper(), t, e_out, maxw=right - 140)
        n, w = p["noms"], p["wins"]
        per = 5 if n <= 15 else 10 if n <= 40 else 12
        rows = (n + per - 1) // per
        sz = int(min(130, (1000 - (per - 1) * 24) / per, (620 - (rows - 1) * 20) / rows))
        for j in range(n):
            e = A.prog(t, self.t_n + 0.04 * j, 0.3)
            if e <= 0:
                break
            col, row = j % per, j // per
            x, y = 120 + col * (sz + 24), 330 + row * (sz + 20)
            won = j < w and t >= self.t_w + 0.12 * j
            if won:
                ew = A.prog(t, self.t_w + 0.12 * j, 0.3)
                s_ = max(2, int(sz * A.out_back(ew, 1.8)))
                D.blit(c, K.icon("trophy", s_, th.accent), x + (sz - s_) / 2, y + (sz - s_) / 2, e_out)
            else:
                D.blit(c, K.icon("trophy", sz, th.muted), x, y, A.out_cubic(e) * e_out * 0.45)
        # the counts, right
        xr = 1240
        en = A.ease(t, self.t_n, A.FAST)
        ew = A.ease(t, self.t_w, A.FAST)
        if ew > 0:
            shown = min(w, int(A.prog(t, self.t_w, 0.12 * w + 0.01) * w + 0.999))
            D.text(c, str(shown), th.display, 200, th.accent, xr, 300, ew * e_out)
            D.text(c, "WINS" if w != 1 else "WIN", th.heading, 44, th.ink, xr + D.measure(str(w), th.display, 200)[0] * 1.1 + 30, 420, ew * e_out)
        if en > 0:
            D.text(c, str(n), th.display, 120, th.ink, xr, 590, en * e_out)
            lab = "NOMINATIONS" if n != 1 else "NOMINATION"
            D.text(c, lab, th.heading, 36, th.muted, xr + D.measure(str(n), th.display, 120)[0] * 1.1 + 24, 660, en * e_out)


# ============================================================ 4. SOCIAL POST (post)

POST_RE = re.compile(r"\b(?P<v>posted|tweeted|wrote|shared|announced|replied|captioned)\b(?P<where>[^“\".;]{0,50}?)[:,]?\s*[“\"](?P<q>[^”\"]{6,280})[”\"]")
WHERE = re.compile(r"\b(?:on|to)\s+(?:(?:his|her|their)\s+)?(social media|Instagram|Twitter|X|Facebook|TikTok|Threads|Snapchat|YouTube|"
                   r"Weibo|Bluesky|Tumblr|(?:his|her|their)\s+account|(?:his|her|their)\s+(?:page|feed|story|stories)|a post|online)\b")


@K.safe
def detect_post(story, a, b):
    s = story.sentences[a]
    text = story.window_text(a, b)  # a quote of several sentences is split by the parser; read it whole
    m = POST_RE.search(text)
    if not m or m.start() >= len(s.text) or m.end() <= len(text) - len(story.sentences[b - 1].text):
        return None  # the post opens in the first sentence and closes in the last
    wm = WHERE.search(m.group("where") or "")
    v = m.group("v").lower()
    if not wm and v not in ("posted", "tweeted"):
        return None  # "she wrote in her diary" is not a post
    who = _name_before(story, text, m.start(), a, b)
    if not who:
        return None
    date = next((d.text for d in s.dates if d.start < m.start()), "")
    head = (m.group("v") + ((" " + wm.group(0)) if wm else "")).upper()
    q = m.group("q").strip()
    return 0.9, {"who": who, "date": date, "head": head, "quote": q, "phrase": q[:40]}, [f"a post by {who} quoted ({len(q.split())} words)"]


class PostGraphic(Graphic):
    def build(self):
        p = self.p
        words = p["quote"].split()
        t0 = self.at(" ".join(words[:4]), default=0.8)
        t1 = self.at(" ".join(words[-3:]), default=t0 + 0.33 * len(words), end=True)
        self.t0, self.t1 = max(0.5, t0 - 0.05), max(t0 + 0.5, t1)
        self.words = words
        self.photo_key = self.assets.find(person=p["who"])[0] if p.get("who") else None
        th = self.th
        self.fs, self.lines = K.fit_block(p["quote"], th.body, 1260, 66, 30, 5, 6)
        self.cue(0.05, "whoosh-short-2", -10, "card")
        self.cue(0.35, "notify-1", -12, "the post")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        lh = int(D.lead(th.body, self.fs) * 1.22)
        cw = 1400
        ch = 270 + lh * len(self.lines) + 60
        cx, cy = 960 - cw / 2, 540 - ch / 2 + 30
        e = A.ease(t, 0.15, 0.5, A.out_quint)
        cy += (1 - e) * 80
        D.text(c, p["head"], th.label, 26, th.accent, 960, cy - 70, e * e_out, anchor="c", tracking=0.22)
        D.blit(c, D.rounded(cw, int(ch), 28, th.c("bg2"), th.c("muted", 90), 2), cx, cy, e * e_out)
        # avatar: the project's photo, else the poster's initials
        ax, ay, ad = cx + 70, cy + 60, 140
        if self.photo_key:
            img = K.circle_photo(D.photo(self.assets.path(self.photo_key), ad, ad, focus=(0.5, 0.3), sat=0.95))
            D.blit(c, img, ax, ay, e * e_out)
        else:
            D.blit(c, D.disc(ad, th.c("accent")), ax, ay, e * e_out)
            ini = "".join(x[0] for x in p["who"].split()[:2]).upper()
            D.text(c, ini, th.heading, 56, th.bg, ax + ad / 2, ay + 36, e * e_out, anchor="c")
        D.text(c, p["who"], th.heading, 56, th.ink, ax + ad + 34, ay + 14, e * e_out)
        if p.get("date"):
            D.text(c, p["date"].upper(), th.label, 28, th.muted, ax + ad + 34, ay + 90, e * e_out, tracking=0.12)
        # the words appear as they are read
        total = len(self.words)
        k = total if t >= self.t1 else int(total * A.prog(t, self.t0, self.t1 - self.t0) + 0.999) if t >= self.t0 else 0
        done = 0
        ty = cy + 250
        for line in self.lines:
            lw = line.split()
            take = max(0, min(len(lw), k - done))
            if take:
                D.text(c, " ".join(lw[:take]), th.body, self.fs, th.ink, cx + 70, ty, e_out)
            done += len(lw)
            ty += lh


# ============================================================ 5. BOX OFFICE (boxoffice)

MONEY = r"(?P<cur>[£$€])\s?(?P<raw>\d[\d,]*(?:\.\d+)?)\s*(?P<sc>million|billion|m|bn)?\b"
_ABT = r"(?:just\s+|only\s+|about\s+|around\s+|roughly\s+|nearly\s+|almost\s+|more than\s+|over\s+|an estimated\s+)?"
BO_RES = [
    ("BUDGET", re.compile(rf"\b(?:cost|budget of|budgeted at|made for|made on|shot for|produced for)\s+{_ABT}{MONEY}")),
    ("BUDGET", re.compile(rf"{MONEY}\s+budget\b")),
    ("@open", re.compile(rf"\b(?:opened to|opened with|debuted to|debuted with|took in|earned|made|grossed|pulled in)\s+{_ABT}{MONEY}\s+"
                         rf"(?:in|over|during|on)\s+(?:its|their|the)\s+(?P<lab>(?:first|opening|debut)\s+(?:weekend|week|day|night))")),
    ("@open", re.compile(rf"\b(?P<lab>(?:opening|first|debut)\s+(?:weekend|week|day))\s+(?:of|gross of|take of|haul of|takings of)\s+{_ABT}{MONEY}")),
    ("@after", re.compile(rf"{MONEY}\s+(?P<lab>domestically|in North America|in the US|in the U\.S\.|in the UK|at home|at the domestic box office|"
                          rf"worldwide|globally|around the world|internationally|overseas|at the global box office|at the box office)")),
    ("GROSS", re.compile(rf"\b(?:grossed|earned|took in|made|pulled in)\s+{_ABT}{MONEY}")),
]
FILM_CTX = re.compile(r"\b(?:film|films|movie|movies|box office|cinemas?|theaters|theatres|sequel|premiere|opening weekend|first weekend|picture)\b", re.I)
FILM_NAME = re.compile(r"\b(?:film|movie|picture|documentary|sequel|blockbuster),\s+((?:[A-Z][\w'’:-]*|\d+)(?:\s+(?:[A-Z][\w'’:-]*|of|the|and|\d+)){0,5}),")


def _takings(text):
    out = []
    for lab, rx in BO_RES:
        for m in rx.finditer(text):
            st = m.start("cur")
            if any(abs(st - o["at"]) < 2 for o in out):
                continue
            if lab == "BUDGET" and re.search(r"\bmade\s", m.group(0)) and re.match(r"\s+(?:in|over|during|on)\s+(?:its|their|the)\s+(?:first|opening)", text[m.end():]):
                continue
            sn = K.stat_number(m.group("raw"), m.group("sc"), m.group("cur"))
            if not sn:
                continue
            label = lab
            if lab.startswith("@"):
                label = re.sub(r"^(?:in|at)\s+(?:the\s+)?", "", m.group("lab")).upper()
            scale = K.SCALE.get((m.group("sc") or "").lower(), 1)
            out.append({"at": st, "label": label, "cur": m.group("cur"), "stat": sn, "amount": sn["num"] * scale,
                        "phrase": m.group(0)[:40]})
    out.sort(key=lambda o: o["at"])
    return out


@K.safe
def detect_boxoffice(story, a, b):
    per = K.cache(story, "boxoffice")
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = _takings(s.text)
        found.append(per[s.i])
    if not found[0] or not found[-1]:
        return None
    text = story.window_text(a, b)
    if not FILM_CTX.search(text):
        return None
    rows, labs = [], set()
    for lst in found:
        for o in lst:
            if o["label"] in labs:
                return None  # two "worldwide" figures: two films, or a correction; not one film's takings
            labs.add(o["label"])
            rows.append(o)
    if len(rows) < 2 or len({o["cur"] for o in rows}) > 1 or all(o["label"] == "BUDGET" for o in rows):
        return None
    fm = FILM_NAME.search(text)
    qm = re.search(QT, text)
    film = fm.group(1) if fm else (_title(qm.group(1)) if qm else "")
    rows = [{k: v for k, v in o.items() if k != "at"} for o in rows[:5]]
    score = min(0.94, 0.8 + 0.04 * (len(rows) - 2) + (0.03 if film else 0))
    return score, {"film": film, "rows": rows}, [f"{len(rows)} box-office figures" + (f" for {film}" if film else "")]


class BoxofficeGraphic(Graphic):
    def build(self):
        p = self.p
        ts = K.said(self, [r["phrase"] for r in p["rows"]], start=0.6, step=1.0, gap=0.45)
        self.rows = [dict(r, t=t) for r, t in zip(p["rows"], ts)]
        self.top = max(r["amount"] for r in self.rows)
        self.cue(0.05, "whoosh-mid-1", -9, "panel")
        for r in self.rows:
            self.cue(r["t"], "ticker-1", -13, r["label"].lower())
            self.cue(r["t"] + 0.8, "click-mech-1", -11, "lands")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        K.header(c, th, "BOX OFFICE", (p.get("film") or "").upper(), t, e_out)
        n = len(self.rows)
        rh = min(200, 640 / n)
        y0 = 330 + (620 - rh * n) / 2
        bx, bmax = 560, 1460 - 560
        for i, r in enumerate(self.rows):
            e = A.ease(t, r["t"], A.FAST)
            if e <= 0:
                continue
            y = y0 + i * rh
            budget = r["label"] == "BUDGET"
            col = th.muted if budget else (th.accent if i == n - 1 or r["amount"] == self.top else th.accent2)
            ls = K.fit(r["label"], th.label, 400, 28, 16, tracking=0.14)
            D.text(c, r["label"], th.label, ls, th.muted if budget else th.ink, bx - 40, y + rh * 0.5 - 22, e * e_out, anchor="r", tracking=0.14)
            f = A.ease(t, r["t"], 0.8, A.out_cubic)
            w = max(6, bmax * (r["amount"] / self.top) * f)
            bh = int(min(104, rh * 0.6))
            by = y + (rh - bh) / 2 - 10
            D.blit(c, D.rounded(int(w), bh, 8, D.col(col)), bx, by, e * e_out)
            # ticket perforation at the start of each bar
            for k in range(3):
                D.blit(c, D.disc(10, th.c("bg")), bx + 18, by + bh * (0.25 + 0.25 * k) - 5, e * e_out)
            st = r["stat"]
            shown = (st["num"] or 0) * f
            dec = st["decimals"]
            txt = f"{st['prefix']}{K.fmt_value(shown, dec) if f < 1 else st['digits']}{st['suffix']}"
            D.text(c, txt, th.display, int(bh * 0.95), th.ink, bx + w + 24, by - bh * 0.02, e * e_out)


# ============================================================ registration

THEMES = {
    "releases": Theme("en-releases", bg="#0E0B12", bg2="#1C1724", ink="#FAF6FF", muted="#A69DB3", accent="#F4C152", accent2="#FF7AB6",
                      display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "chart": Theme("en-chart", bg="#0A0D14", bg2="#161B26", ink="#F5F8FF", muted="#97A0B5", accent="#F4C152", accent2="#3DD6C6",
                   display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "awards": Theme("en-awards", bg="#0D0B07", bg2="#1B1810", ink="#FBF7EC", muted="#A59D87", accent="#F2C14E", accent2="#E8E2D0",
                    display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "post": Theme("en-post", bg="#0B0D12", bg2="#171B24", ink="#F5F7FA", muted="#98A1B2", accent="#5AA9FF", accent2="#FF7AB6",
                  display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
    "boxoffice": Theme("en-boxoffice", bg="#100A0A", bg2="#1E1414", ink="#FBF5F2", muted="#A89A95", accent="#F4C152", accent2="#F0524F",
                       display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
}
_F = ("bg", "bg2", "ink", "muted", "accent", "accent2")


def _set(*colors):
    return dict(zip(_F, colors))


_TYPE = {"size": (0.85, 1.15)}


def _looks(name, b, c, why, lock=False):
    return {"palettes": [("A", name, None), b, c], **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
            "present": {"prefer": "own", "why": why, **({"lock": True} if lock else {})}}


LOOKS = {
    "releases": _looks("Gold & pink on plum", ("B", "Black & gold", _set("#0B0B0C", "#17171A", "#F7F5F0", "#9D9A93", "#F2B33D", "#E8E2D0")),
                       ("C", "Teal & coral", _set("#071214", "#102024", "#F0FAFA", "#8FA8AA", "#3DD6C6", "#FF7A6B")),
                       "a sleeve for each release along a line"),
    "chart": _looks("Gold & teal", ("B", "Pink & gold", _set("#100B1A", "#1C1530", "#FBF7FF", "#ADA3C2", "#F4C152", "#FF7AB6")),
                    ("C", "Black & red", _set("#0B0B0C", "#18181B", "#F6F6F4", "#9A9A9E", "#F6F6F4", "#F0524F")),
                    "the chart run on a ladder, number one at the top"),
    "awards": _looks("Statuette gold", ("B", "Gold on violet", _set("#100B1A", "#1C1530", "#FBF7FF", "#ADA3C2", "#F4C152", "#FF7AB6")),
                     ("C", "Silver on navy", _set("#0A1020", "#141C33", "#F7F8FF", "#9AA4C2", "#D6DCE6", "#F4C152")),
                     "a trophy for every nomination, the wins lit"),
    "post": _looks("Night mode", ("B", "Warm dark", _set("#120E0B", "#211A15", "#FAF5EF", "#A89D92", "#F4A152", "#FF7AB6")),
                   ("C", "Violet", _set("#100B1A", "#1C1530", "#FBF7FF", "#ADA3C2", "#B48CFF", "#F4C152")),
                   "a plain post card, the words as they are read"),
    "boxoffice": _looks("Marquee gold & red", ("B", "Black & gold", _set("#0B0B0C", "#17171A", "#F7F5F0", "#9D9A93", "#F2B33D", "#E8E2D0")),
                        ("C", "Navy & teal", _set("#0A1020", "#141C33", "#F7F8FF", "#9AA4C2", "#3DD6C6", "#F4C152")),
                        "the takings as bars from zero"),
}


def slots_none(p):
    return []


def slots_one(key, what):
    def f(p):
        return [K.person_slot(p[key], f"Small portrait of {p[key]} ({what})")] if p.get(key) else []
    return f


def add_to(coll):
    for key, label, det, gfx, mw, slots, about in (
        ("releases", "Release timeline", detect_releases, ReleasesGraphic, 2, slots_one("subject", "releases"),
         "Three or more works with their years, a sleeve for each along a line."),
        ("chart", "Chart run", detect_chart, ChartGraphic, 2, slots_none,
         "Two or more chart positions of one song or album, drawn on a ladder with number one at the top."),
        ("awards", "Awards and nominations", detect_awards, AwardsGraphic, 1, slots_one("subject", "awards"),
         "Wins from nominations: a trophy for every nomination, the wins lit gold."),
        ("post", "Social post", detect_post, PostGraphic, 3, slots_one("who", "avatar"),
         "A post the narration quotes, on a plain card (no platform logo), the words appearing as read."),
        ("boxoffice", "Box office", detect_boxoffice, BoxofficeGraphic, 2, slots_none,
         "Two or more takings of one film (budget, first weekend, worldwide) as bars from zero, counting up."),
    ):
        coll.add(Category(key, label, THEMES[key], det, gfx, max_window=mw, min_window=1, slots=slots, about=about, looks=LOOKS[key]))


if isinstance(REGISTRY.get("entertainment"), _E.Entertainment) and "releases" not in REGISTRY["entertainment"].categories:  # once, whichever of the two modules is imported first
    add_to(REGISTRY["entertainment"])
