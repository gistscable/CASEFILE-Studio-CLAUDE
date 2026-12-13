"""v0.4.81 Six more football graphics, added to the football collection (football.Football calls `add_to`).

  score     Match score card       one match the narration reports with its score ("Kingsport United beat Ashford
                                   City 4-1"), the date, ground and competition it names, and the goals it times
                                   ("in the 21st minute") dropped onto a 90-minute line as they are said
  compare   Two players            two sentences, each opening with a different player, with two or more of the
                                   same numbers (goals, games, titles ...): side by side, a bar for each pair
  transfer  Transfers              two or more dated moves of one player, at least one with the fee the narration
                                   gives, on a line in order (the fee counts up; "a club-record fee" as a tag)
  trophies  Honours                two or more kinds of trophy one player or club won, each with its count, on
                                   the shelves of a cabinet (one trophy per title, up to twelve)
  lineup    Line-up                a formation (4-3-3) with every player of the eleven named by line ("Okafor in
                                   goal, ... at the back"), on a pitch seen from behind the goal
  road      Club career            three or more dated club stops (began his career at, joined, moved to,
                                   returned to ...) with no fees, as a road divided by club

Same rules as the first four: every word on screen is the narration's own or a fixed label; a figure the narration
does not give is never shown (no totals, no inferred scorers' teams, no free transfers it did not call free);
photos only from the project. The formation board (lineup) needs the players' names, which the tactical board does
not; the club road needs no fall, which the rise-and-fall curve does; so the approved scripts are unchanged.
Not a collection itself: nothing here registers, so the module can sit in collections/ without being a niche."""
from __future__ import annotations

import math
import re

from .. import anim as A
from .. import draw as D
from ..core import REGISTRY, Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import football as F

TEAM = r"[A-Z][\w'’.-]+(?:\s+(?:de|del|da|di|of)\s+[A-Z][\w'’.-]+)?(?:\s+[A-Z][\w'’.-]+){0,2}"
MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
NAME_RE = re.compile(r"\b([A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+){0,2})\b")
_LEAD_JUNK = {"The", "Then", "But", "And", "So", "Yet", "Finally", "Eventually", "Later", "Soon"}
_TAIL_JUNK = {"In", "On", "At", "And", "After", "Before", "For", "With"}


def _team(s):
    """A club name as the narration wrote it, without a sentence word stuck to it ("Then Kingsport" -> "Kingsport")."""
    toks = s.split()
    while toks and toks[0] in _LEAD_JUNK:
        toks.pop(0)
    while toks and toks[-1] in _TAIL_JUNK:
        toks.pop()
    if not toks or toks[0] in K._NOT_NAME or re.fullmatch(MONTHS, toks[0]):
        return ""
    return " ".join(toks)


def _e_out(g, t):
    return 1 - A.out_cubic(A.prog(t, g.out, A.EXIT))


def _times(g, phrases, start=0.6, step=0.8, gap=0.0, floor=0.4):
    """When each phrase is said (in order, each after the last), a little before; a steady pace for any not found."""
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


def _same(a, b):
    """One person written two ways ("Velez", "Dario Velez")."""
    return bool(a and b) and (a == b or a.split()[-1] == b.split()[-1])


def _lead_ok(story, s, subject):
    """The sentence is about the subject: it opens with them or with a pronoun (not with someone else)."""
    n = K.lead_name(s.text)
    return not n or _same(n, subject) or K.is_club(n)


# ============================================================ 5. MATCH SCORE CARD (score)

WINV = r"beat|defeated|thrashed|edged|stunned|crushed|hammered|routed|overcame|outclassed|dispatched"
RES1 = re.compile(rf"(?P<a>{TEAM})\s+(?P<v>{WINV}|drew with|drew against|lost to|were beaten by|was beaten by|fell to)\s+"
                  rf"(?P<b>{TEAM})\s+(?:by\s+)?(?P<s1>\d{{1,2}})\s*[-–]\s*(?P<s2>\d{{1,2}})(?!\s*[-–]\s*\d)")
RES2 = re.compile(rf"(?P<a>{TEAM})\s+(?P<v>won|lost|drew)\s+(?P<s1>\d{{1,2}})\s*[-–]\s*(?P<s2>\d{{1,2}})(?!\s*[-–]\s*\d)\s+"
                  rf"(?:to|with|against|at)\s+(?P<b>{TEAM})")
TWO_LEGS = re.compile(r"^\s*(?:on aggregate|on penalties|on away goals|after extra time|in the (?:first|second) leg|over two legs)", re.I)
SHOOTOUT = re.compile(r"\b(?:on penalties|penalty shoot-?out|shoot-?out|on aggregate|on away goals)\b", re.I)
MINUTE = re.compile(r"\b(\d{1,3})(?:st|nd|rd|th)[\s-]+minute\b")
GOALV = re.compile(r"\b(?:scored|scores|scoring|netted|headed|struck|added|equali[sz]ed|converted|fired|hat-trick|opened the scoring|"
                   r"goal|brace|volleyed|curled|tapped|completed)\b", re.I)
NOGOAL = re.compile(r"\b(?:sent off|red card|yellow card|booked|substituted|replaced|came off|injur\w*|missed|saved|hit the post)\b", re.I)
VENUE = re.compile(rf"^[^.;]{{0,40}}?\bat\s+(?:the\s+)?({TEAM})")


def _result(text):
    """{a, b, left, right, res, phrase, end} for the one match a sentence reports with its score, or None."""
    found = []
    for rx in (RES1, RES2):
        for m in rx.finditer(text):
            if TWO_LEGS.match(text[m.end():]):
                continue  # a tie over two legs or a shoot-out: the road to the final reads those
            a, b = _team(m.group("a")), _team(m.group("b"))
            if not a or not b or a == b:
                continue
            s1, s2 = int(m.group("s1")), int(m.group("s2"))
            v = m.group("v").lower()
            if v.startswith("drew"):
                if s1 != s2:
                    continue
                res = "D"
            elif v in ("lost", "lost to", "were beaten by", "was beaten by", "fell to"):
                res = "L"
            else:
                res = "W"
            if res != "D" and s1 == s2:
                continue
            hi, lo = max(s1, s2), min(s1, s2)
            left, right = (hi, lo) if res == "W" else (lo, hi) if res == "L" else (s1, s2)
            found.append({"a": a, "b": b, "left": left, "right": right, "res": res, "start": m.start(), "end": m.end(),
                          "phrase": f"{m.group('s1')}-{m.group('s2')}", "team_phrase": m.group("a")})
    found.sort(key=lambda r: r["start"])
    return found


def _goals(text, teams, last=""):
    """[(name, minute, phrase)] each goal the sentence times, by the name before it (a pronoun: the last scorer)."""
    if not GOALV.search(text):
        return [], last
    out = []
    for m in MINUTE.finditer(text):
        minute = int(m.group(1))
        if not 1 <= minute <= 130 or NOGOAL.search(text[max(0, m.start() - 45): m.start()]):
            continue
        name = ""
        for nm in NAME_RE.finditer(text[: m.start()]):
            cand = _team(nm.group(1))
            if not cand or K.is_club(cand) or any(cand in t or t in cand for t in teams) or F.COMP_RE.search(cand) or \
                    re.fullmatch(MONTHS, cand.split()[0]):
                continue
            name = cand
        name = name or last
        if not name:
            continue
        last = name
        out.append((name, minute, m.group(0)))
    return out, last


@K.safe
def detect_score(story, a, b):
    first = story.sentences[a]
    res = _result(first.text)
    if len(res) != 1:
        return None
    r = res[0]
    if SHOOTOUT.search(first.text):
        return None  # decided on penalties or over two legs: the score alone would not be the result
    near = [story.sentences[i] for i in (a - 1, b) if 0 <= i < len(story.sentences)]
    for s in story.sentences[a + 1:b] + [x for x in near if x.chapter == first.chapter]:
        if _result(s.text):
            return None  # two results together: a run of matches, not one night
    after = first.text[r["end"]:]
    vm = VENUE.match(after)
    venue = _team(vm.group(1)) if vm else ""
    if venue and (F.COMP_RE.search(venue) or venue in (r["a"], r["b"])):
        venue = ""
    cm = F.COMP_RE.search(first.text)
    comp = ((cm.group(1) or "") + cm.group(2)).strip() if cm else ""
    date = first.dates[0].text if first.dates else ""
    if not date:
        ym = re.search(rf"\b(?:[Ii]n|[Oo]n)\s+((?:{MONTHS}\s+\d{{1,2}},?\s+)?{K.YEAR})\b", first.text)
        date = ym.group(1) if ym else ""
    goals, last = [], ""
    per = []
    for s in story.sentences[a:b]:
        txt = s.text[r["end"]:] if s is first else s.text
        g, last = _goals(txt, (r["a"], r["b"]), last)
        per.append(g)
        goals += g
    if b - a > 1 and not per[-1]:
        return None  # the window ends on a goal
    if len(goals) > r["left"] + r["right"]:
        goals = []  # more goals than the score: something else is timed here, show none
    if not goals and not (date and venue):
        return None
    seen, uniq = set(), []
    for name, minute, ph in sorted(goals, key=lambda x: x[1]):
        if (name, minute) not in seen:
            seen.add((name, minute))
            uniq.append({"name": name, "minute": minute, "phrase": ph})
    score = min(0.98, 0.86 + 0.02 * min(5, len(uniq)) + (0.02 if date else 0) + (0.02 if venue else 0))
    payload = {"home": r["a"], "away": r["b"], "left": r["left"], "right": r["right"], "result": r["res"], "date": date,
               "venue": venue, "competition": comp, "score_phrase": r["phrase"], "team_phrase": r["team_phrase"], "goals": uniq}
    return score, payload, [f"{r['a']} {r['left']}–{r['right']} {r['b']}" + (f", {len(uniq)} goals timed" if uniq else "")]


class ScoreGraphic(Graphic):
    BX0, BX1, BY = 200, 1720, 850  # the minute line

    def build(self):
        p = self.p
        self.t_team = max(0.35, self.at(p["team_phrase"], default=0.5) - 0.05)
        self.t_score = max(self.t_team + 0.35, self.at(p["score_phrase"], default=self.t_team + 0.8) - 0.05)
        ts = _times(self, [g["phrase"] for g in p["goals"]], start=self.t_score + 0.8, step=0.7, gap=0.3)
        self.goals = [dict(g, t=max(self.t_score + 0.3, t)) for g, t in zip(p["goals"], ts)]
        self.span = 120 if any(g["minute"] > 90 for g in self.goals) else 90
        self._levels()
        self.cue(0.05, "whistle-1", -16, "kick off")
        self.cue(0.1, "whoosh-mid-1", -9, "card")
        self.cue(self.t_score, "impact-tr-2", -8, "the score")
        self.cue(self.t_score + 0.05, "crowd-swell-1", -18, "stadium air")
        for g in self.goals:
            self.cue(g["t"], "click-mech-1", -9, "goal marked")
            self.cue(g["t"] + 0.05, "crowd-cheer-1", -17, "goal")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def mx(self, minute):
        return self.BX0 + (self.BX1 - self.BX0) * min(minute, self.span) / self.span

    def _levels(self):
        """Each goal's label on the lowest row above the line where it does not run into the one before it."""
        rows = []
        self.lab = []
        for g in self.goals:
            txt = f"{K.short_name(g['name']).upper()} {g['minute']}'"
            w = D.measure(txt, self.th.label, 26, 0.06)[0] * 1.2 + 24
            x = self.mx(g["minute"])
            x0 = min(max(x - w / 2, self.BX0 - 120), self.BX1 + 120 - w)
            lvl = 0
            while lvl < len(rows) and rows[lvl] > x0:
                lvl += 1
            if lvl == len(rows):
                rows.append(0)
            rows[lvl] = x0 + w
            self.lab.append((txt, x0 + w / 2, min(lvl, 3)))

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ek = A.ease(t, 0.1, A.FAST)
        kicker = " · ".join(x for x in (p.get("competition", "").upper(), p.get("date", "").upper()) if x) or "RESULT"
        D.text(c, kicker, th.label, 26, th.accent, 960, 110, ek * e_out, tracking=0.2, anchor="c")
        if p.get("venue"):
            D.text(c, p["venue"].upper(), th.heading, 30, th.muted, 960, 156, ek * e_out, tracking=0.08, anchor="c")
        # the two sides, from the edges in
        et = A.ease(t, self.t_team, 0.5, A.out_quint)
        for side, name in ((0, p["home"]), (1, p["away"])):
            won = (p["result"] == "W" and side == 0) or (p["result"] == "L" and side == 1)
            x0 = 120 if side == 0 else 1180
            off = (-80 if side == 0 else 80) * (1 - et)
            D.rect(c, x0 + off, 270, x0 + 620 + off, 276, th.accent if won else th.muted, et * e_out)
            words = name.upper()
            fs, lines = K.fit_block(words, th.display, 620, 92, 40, 2, 2, floor=24)
            lh = D.lead(th.display, fs * 1.08)
            y0 = 300 + (2 - len(lines)) * lh * 0.5
            for j, line in enumerate(lines):
                D.text(c, line, th.display, fs, th.ink if won or p["result"] == "D" else th.muted,
                       (x0 if side == 0 else x0 + 620) + off, y0 + j * lh, et * e_out, anchor="l" if side == 0 else "r")
        # the score
        es = A.prog(t, self.t_score, 0.4)
        if es > 0:
            k = A.out_back(es, 1.4)
            full = 200
            wide = max(D.measure(str(p["left"]), th.display, 200)[0], D.measure(str(p["right"]), th.display, 200)[0])
            if wide > 145:  # v0.5.1 a longer score (two digits, your own words) stays clear of the names
                full = max(40, int(200 * 145 / wide))
            size = max(8, int(full * (0.6 + 0.4 * k)))
            a_ = min(1, es * 2.5) * e_out
            D.text(c, str(p["left"]), th.display, size, th.ink, 905, 330 + (200 - size) * 0.5, a_, anchor="r")
            D.text(c, str(p["right"]), th.display, size, th.ink, 1015, 330 + (200 - size) * 0.5, a_, anchor="l")
            dy = 330 + (200 - size) * 0.5 + size * 0.8  # the middle of the digits (cap top 0.37, baseline 1.22 of the size)
            D.rect(c, 942, dy - 6, 978, dy + 6, th.accent, a_)
        # the minute line
        el = A.ease(t, self.t_score + 0.2, 0.6, A.out_quint)
        if el > 0:
            D.rect(c, self.BX0, self.BY - 2, self.BX0 + (self.BX1 - self.BX0) * el, self.BY + 2, th.muted, 0.8 * e_out)
            for m in (0, 45, 90) + ((120,) if self.span > 90 else ()):
                x = self.mx(m)
                D.rect(c, x - 1, self.BY - 12, x + 1, self.BY + 12, th.muted, el * e_out)
                D.text(c, f"{m}'", th.label, 22, th.muted, x, self.BY + 24, el * e_out, anchor="c")
        for g, (txt, lx, lvl) in zip(self.goals, self.lab):
            e = A.prog(t, g["t"], 0.35)
            if e <= 0:
                continue
            x = self.mx(g["minute"])
            sz = max(2, int(40 * A.out_back(e, 1.8)))
            ly = self.BY - 90 - lvl * 50
            D.rect(c, x - 1, ly + 40, x + 1, self.BY - sz / 2, th.accent, 0.6 * min(1, e * 2) * e_out)
            D.blit(c, K.icon("ball", sz, th.ink), x - sz / 2, self.BY - sz / 2, e_out)
            D.text(c, txt, th.label, 26, th.ink, lx, ly, min(1, e * 2) * e_out, tracking=0.06, anchor="c")


# ============================================================ 6. TWO PLAYERS (compare)

@K.safe
def detect_compare(story, a, b):
    if b - a != 2:
        return None
    s1, s2 = story.sentences[a], story.sentences[a + 1]
    n1, n2 = K.lead_name(s1.text), K.lead_name(s2.text)
    if not n1 or not n2 or _same(n1, n2) or K.is_club(n1) or K.is_club(n2):
        return None
    per = K.cache(story, "fb-stats")
    for s in (s1, s2):
        if s.i not in per:
            per[s.i] = F._stats_in(s.text)
    l = {}
    for _, st in per[s1.i]:
        l.setdefault(st["label"], st)
    r = {}
    for _, st in per[s2.i]:
        r.setdefault(st["label"], st)
    rows = []
    for lab, ls in l.items():
        if lab in r and ls.get("prefix", "") == r[lab].get("prefix", ""):
            rows.append({"label": lab, "left": ls, "right": r[lab]})
    if len(rows) < 2:
        return None
    rows = rows[:5]
    for row in rows:
        ln, rn = row["left"]["num"], row["right"]["num"]
        row["edge"] = 0 if ln > rn else 1 if rn > ln else None
    score = min(0.96, 0.9 + 0.02 * (len(rows) - 2))
    return score, {"left": n1, "right": n2, "rows": rows}, [f"{n1} and {n2}: {len(rows)} numbers side by side"]


class CompareGraphic(Graphic):
    def build(self):
        p = self.p
        lt = _times(self, [r["left"]["phrase"] for r in p["rows"]], start=0.6, step=0.5, gap=0.15)
        last = 0
        for r in p["rows"]:
            hit = self.tl.phrase(r["left"]["phrase"], last)
            if hit:
                last = hit[2]
        rt, prev = [], last
        for i, r in enumerate(p["rows"]):
            hit = self.tl.phrase(r["right"]["phrase"], prev)
            if hit:
                prev = hit[2]
            rt.append(max(lt[-1] + 0.5, (hit[0] if hit else lt[-1] + 1.0 + 0.5 * i) - 0.05))
        for i in range(1, len(rt)):
            rt[i] = max(rt[i], rt[i - 1] + 0.15)
        self.rows = [dict(r, tl=a_, tr=b_) for r, a_, b_ in zip(p["rows"], lt, rt)]
        self.t_right = max(lt[-1] + 0.35, self.at(p["right"], last, default=rt[0] - 0.4) - 0.05)
        self.t_right = min(self.t_right, rt[0])
        self.keys = [self.assets.find(person=p[k])[0] for k in ("left", "right")]
        self.has_photo = any(self.keys)
        self.cue(0.05, "whoosh-mid-1", -8, "split")
        self.cue(0.1, "crowd-swell-1", -19, "stadium air")
        self.cue(self.t_right, "whoosh-dir-r", -10, "second player")
        for r in self.rows:
            self.cue(r["tl"], "ticker-1", -16, "count up")
            self.cue(r["tr"], "ticker-1", -16, "count up")
            self.cue(r["tr"] + 0.6, "click-mech-2", -10, "pair compared")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        x0, x1 = (500, 1420) if self.has_photo else (160, 1760)
        cx = (x0 + x1) / 2
        # photos at the two edges, each with its credit
        for side, key, t0 in ((0, self.keys[0], 0.0), (1, self.keys[1], self.t_right)):
            if not key:
                continue
            ep = A.ease(t, t0, 0.5, A.out_quint)
            img = D.photo(self.assets.path(key), 440, 1080, focus=(0.5, 0.3))
            img = K.slanted(img, 90, right=side == 0)
            off = (-440 if side == 0 else 440) * (1 - ep)
            D.blit(c, img, (0 if side == 0 else 1480) + off, 0, e_out * ep)
            K.credit(c, self.assets, key, 24 if side == 0 else 1896, 1040, "#FFFFFF", 0.85 * e_out * ep, anchor="l" if side == 0 else "r")
        half = (x1 - x0) / 2 - 30
        for side, name, t0 in ((0, p["left"], 0.15), (1, p["right"], self.t_right)):
            e = A.ease(t, t0, 0.45)
            words = K.short_name(name).upper()
            fs = K.fit(words, th.display, half, 104, 44)
            first = name[: -len(K.short_name(name))].strip().upper()
            xa = x0 if side == 0 else x1
            anc = "l" if side == 0 else "r"
            if first:
                D.text(c, first, th.label, 24, th.accent if side == 0 else th.accent2, xa, 120, e * e_out, tracking=0.18, anchor=anc)
            D.text(c, words, th.display, fs, th.ink, xa, 156 + (104 - fs) * 0.6, e * e_out, anchor=anc,
                   clip=(x0 if side == 0 else cx + 30, 140, cx - 30 if side == 0 else x1, 300) if e < 1 else None)
        D.rect(c, cx - 1, 130, cx + 1, 130 + 150 * A.ease(t, 0.2, 0.5), th.muted, 0.5 * e_out)
        n = len(self.rows)
        y0, rh = 360, min(150, 640 / n)
        for i, r in enumerate(self.rows):
            y = y0 + i * rh
            el, er = A.ease(t, r["tl"], A.FAST), A.ease(t, r["tr"], A.FAST)
            if el <= 0:
                continue
            D.text(c, r["label"], th.label, 22, th.muted, cx, y, el * e_out, tracking=0.14, anchor="c")
            big = max(r["left"]["num"], r["right"]["num"]) or 1
            span = half - 170  # the bars between the two numbers, never under them
            vs = int(min(64, rh * 0.42))
            for side, st, e, t0 in ((0, r["left"], el, r["tl"]), (1, r["right"], er, r["tr"])):
                if e <= 0:
                    continue
                pc = A.prog(t, t0, 0.7)
                lead = r["edge"] == side
                colr = (th.accent if side == 0 else th.accent2) if lead or r["edge"] is None else th.muted
                ln = span * st["num"] / big * A.out_cubic(pc)
                by = y + 40
                if side == 0:
                    D.rect(c, cx - 8 - ln, by, cx - 8, by + 12, colr, e * e_out)
                else:
                    D.rect(c, cx + 8, by, cx + 8 + ln, by + 12, colr, e * e_out)
                D.text(c, K.counted(st, pc), th.display, vs, th.ink if lead or r["edge"] is None else th.muted,
                       x0 if side == 0 else x1, y + 2 + (rh * 0.42 - vs) * 0.5, e * e_out, anchor="l" if side == 0 else "r")


# ============================================================ 7. TRANSFERS (transfer) and 10. CLUB CAREER (road)

MOVEV = (r"joined|rejoined|signed for|signed with|moved to|was sold to|completed a (?:move|transfer) to|transferred to|returned to|"
         r"came back to|was loaned to|went on loan to|left for|began (?:his|her) career at|started (?:his|her) career at|"
         r"came through the (?:ranks|academy) at|made (?:his|her) debut for")
MOVE_RE = re.compile(rf"\b(?P<v>{MOVEV})\s+(?P<to>{TEAM})(?:\s+from\s+(?P<frm>{TEAM}))?")
FEE_RE = re.compile(r"^\s*,?\s*(?:on loan\s+)?(?:for|in a deal worth|in a)\s+(?:a\s+)?(?:fee of\s+|reported\s+|around\s+|about\s+)?"
                    r"([£$€])\s?(\d[\d,]*(?:\.\d+)?)\s*(million|billion|m|bn)?\b")
RECORD_RE = re.compile(r"\b(?:a\s+|then\s+a\s+)?((?:club|world|British|league|national|Premier League)[- ]record(?:\s+(?:fee|transfer|deal|signing))?)", re.I)
YEAR_AFTER = re.compile(rf"^[^.;]*?\bin\s+({K.YEAR})\b")
YEAR_ANY = re.compile(rf"\b({K.YEAR})\b")


def _moves(text):
    """[{verb, to, from, year, fee, note, phrase}] every club move a sentence gives, each with the year it names."""
    ms = list(MOVE_RE.finditer(text))
    out = []
    for i, m in enumerate(ms):
        to = _team(m.group("to"))
        if not to:
            continue
        nxt = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        prv = ms[i - 1].end() if i else 0
        after, before = text[m.end():nxt], text[prv:m.start()]
        ya = YEAR_AFTER.match(after)
        yb = YEAR_ANY.findall(before)
        year = int(ya.group(1)) if ya else int(yb[-1]) if yb else None
        fee = None
        fm = FEE_RE.match(after)
        if fm:
            fee = K.stat_number(fm.group(2), fm.group(3), fm.group(1))
            if fee:
                fee["phrase"] = fm.group(0).strip(" ,")
        rm = RECORD_RE.search(after[:80])
        out.append({"verb": m.group("v").lower(), "to": to, "from": _team(m.group("frm") or ""), "year": year, "fee": fee,
                    "note": rm.group(1) if rm else "", "phrase": m.group(0)})
    return out


def _career(story, a, b):
    """The subject's dated moves in the window, or None when one is undated or someone else's or out of order."""
    per = K.cache(story, "fb-moves")
    subject = K.subject_of(story, a, b)
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = _moves(s.text)
        mv = per[s.i]
        if mv and not _lead_ok(story, s, subject):
            return None, None, []
        found.append(mv)
    if not found[0] or not found[-1]:
        return None, None, []
    moves = [m for lst in found for m in lst]
    if any(m["year"] is None for m in moves):
        return None, None, []
    if any(moves[i]["year"] > moves[i + 1]["year"] for i in range(len(moves) - 1)):
        return None, None, []
    return subject, moves, found


@K.safe
def detect_transfer(story, a, b):
    subject, moves, _ = _career(story, a, b)
    if not moves or len(moves) < 2 or not any(m["fee"] for m in moves):
        return None
    moves = moves[:5]
    score = min(0.95, 0.88 + 0.03 * sum(1 for m in moves if m["fee"]))
    return score, {"subject": subject, "moves": moves}, [f"{len(moves)} dated moves, {sum(1 for m in moves if m['fee'])} with a fee"]


@K.safe
def detect_road(story, a, b):
    subject, moves, _ = _career(story, a, b)
    if not moves or len(moves) < 3 or any(m["fee"] for m in moves):
        return None
    moves = moves[:6]
    score = min(0.95, 0.86 + 0.03 * (len(moves) - 3))
    return score, {"subject": subject, "stops": [{k: m[k] for k in ("verb", "to", "year", "phrase")} for m in moves]}, \
        [f"{len(moves)} dated club stops"]


class TransferGraphic(Graphic):
    Y = 560  # the line

    def build(self):
        p = self.p
        ts = _times(self, [m["phrase"] for m in p["moves"]], start=0.6, step=1.2, gap=0.5)
        self.moves = []
        for m, t0 in zip(p["moves"], ts):
            tf = max(t0 + 0.3, self.at(m["fee"]["phrase"], default=t0 + 0.6) - 0.05) if m["fee"] else None
            tn = max(t0 + 0.4, self.at(m["note"], default=(tf or t0) + 0.5) - 0.05) if m["note"] else None
            self.moves.append(dict(m, t=t0, tf=tf, tn=tn))
        n = len(self.moves)
        self.cw = min(420, (1680 - 40 * (n - 1)) / n)
        self.xs = [120 + i * (self.cw + 40) + (1680 - n * self.cw - (n - 1) * 40) / 2 for i in range(n)]
        self.cue(0.05, "whoosh-dir-r", -8, "line")
        for m in self.moves:
            self.cue(m["t"], "click-mech-2", -9, "move")
            if m["tf"]:
                self.cue(m["tf"], "ticker-1", -15, "fee counts up")
                self.cue(m["tf"] + 0.7, "impact-tr-2", -11, "fee lands")
            if m["tn"]:
                self.cue(m["tn"], "click-mech-1", -10, "record tag")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ek = A.ease(t, 0.1, A.FAST)
        D.text(c, "TRANSFERS", th.label, 24, th.accent, 120, 104, ek * e_out, tracking=0.22)
        name = (p.get("subject") or "").upper()
        ns = K.fit(name, th.display, 1680, 84, 40)
        if D.measure(name, th.display, ns)[0] > 1680:  # v0.5.1 a longer name (your own words) still fits the width
            ns = K.fit(name, th.display, 1680, 40, 18)
        D.text(c, name, th.display, ns, th.ink, 120, 140 + (84 - ns) * 0.6, e_out, clip=(120, 130, 120 + 1700 * A.ease(t, 0.15, 0.45), 260))
        first, last = self.xs[0], self.xs[-1] + self.cw
        pr = A.ease(t, 0.2, max(0.6, self.moves[-1]["t"] - 0.2), A.in_out_cubic) if len(self.moves) > 1 else A.ease(t, 0.2, 0.6)
        D.rect(c, first, self.Y - 2, first + (last - first) * pr, self.Y + 2, th.muted, 0.7 * e_out)
        for m, x in zip(self.moves, self.xs):
            e = A.ease(t, m["t"], A.FAST)
            if e <= 0:
                continue
            w = self.cw
            sz = max(2, int(26 * A.out_back(min(1, e * 1.4), 1.8)))
            D.blit(c, D.disc(sz, th.c("accent"), th.c("bg"), 3), x - sz / 2 + 13, self.Y - sz / 2, e_out)
            yr = str(m["year"])
            ysz = 76 if D.measure(yr, th.display, 76)[0] <= w - 10 else K.fit(yr, th.display, w - 10, 76, 20)
            D.text(c, yr, th.display, ysz, th.ink, x, self.Y - 150 + (76 - ysz) * 0.6 + 14 * (1 - e), e * e_out)
            if m["from"]:
                frm = m["from"].upper()
                fs = K.fit(frm, th.label, w - 10, 24, 16, tracking=0.1)
                if D.measure(frm, th.label, fs, 0.1)[0] <= w - 10:
                    D.text(c, frm, th.label, fs, th.muted, x, self.Y + 40, e * e_out, tracking=0.1)
                else:  # v0.5.1 longer words: two smaller lines in the same room, never into the next stop
                    fs = K.fit(frm, th.label, w - 10, 16, 10, tracking=0.1, lines=2)
                    fl = D.wrap(frm, th.label, fs, int(w - 10), 0.1)[:2]
                    for j, line in enumerate(fl):
                        D.text(c, line, th.label, fs, th.muted, x, self.Y + 26 + j * D.lead(th.label, fs * 1.3), e * e_out, tracking=0.1)
            to = m["to"].upper()
            ts, lines = K.fit_block(to, th.heading, int(w - 10), 44, 22, 2, 2, floor=14)
            ty = self.Y + 80
            for j, line in enumerate(lines):
                D.text(c, line, th.heading, ts, th.ink, x, ty + j * D.lead(th.heading, ts * 1.15), e * e_out)
            ty += len(lines) * D.lead(th.heading, ts * 1.15) + 18
            if m["tf"]:
                ef = A.ease(t, m["tf"], A.FAST)
                if ef > 0:
                    pc = A.prog(t, m["tf"], 0.8)
                    fsz = K.fit(m["fee"]["value"], th.display, w - 10, 76, 36)
                    D.text(c, K.counted(m["fee"], pc), th.display, fsz, th.accent, x, ty, ef * e_out)
                    ty += fsz * 1.3
            if m["tn"]:
                en = A.prog(t, m["tn"], A.SNAP)
                if en > 0:
                    note = m["note"].upper()
                    nfs = K.fit(note, th.label, w - 44, 22, 14, tracking=0.08)
                    nw = D.measure(note, th.label, nfs, 0.08)[0] + 28
                    if nw - 28 <= w - 44:
                        D.blit(c, D.rounded(int(min(w, nw)), 44, 6, (0, 0, 0, 0), D.col(th.accent2), 2), x, ty, min(1, en * 2) * e_out)
                        D.text(c, note, th.label, nfs, th.accent2, x + 14, ty + 22 - nfs * 0.62, min(1, en * 2) * e_out, tracking=0.08)
                    else:  # v0.5.1 a longer note (your own words): a taller chip, every word in it
                        nfs = K.fit(note, th.label, w - 44, 16, 11, tracking=0.08, lines=3)
                        nl = D.wrap(note, th.label, nfs, int(w - 44), 0.08)[:3]
                        lh = D.lead(th.label, nfs * 1.35)
                        hh = int(len(nl) * lh + 22)
                        D.blit(c, D.rounded(int(w), hh, 6, (0, 0, 0, 0), D.col(th.accent2), 2), x, ty, min(1, en * 2) * e_out)
                        for j, line in enumerate(nl):
                            D.text(c, line, th.label, nfs, th.accent2, x + 14, ty + 11 + j * lh, min(1, en * 2) * e_out, tracking=0.08)


_ROAD_COLORS = ("accent", "accent2", "muted")


class RoadGraphic(Graphic):
    X0, X1, Y = 120, 1800, 560

    def build(self):
        p = self.p
        ts = _times(self, [s["phrase"] for s in p["stops"]], start=0.6, step=1.0, gap=0.45)
        self.stops = [dict(s, t=t0) for s, t0 in zip(p["stops"], ts)]
        years = [s["year"] for s in self.stops]
        spans = [max(1, years[i + 1] - years[i]) for i in range(len(years) - 1)]
        spans.append(max(1, round(sum(spans) / max(1, len(spans)) * 0.6)))  # the last stop: open-ended, a short block
        total = sum(spans)
        w = self.X1 - self.X0 - 12 * (len(spans) - 1)
        minw = 270
        raw = [w * s / total for s in spans]
        short = sum(minw - r for r in raw if r < minw)
        big = sum(r for r in raw if r >= minw) or 1
        widths = [minw if r < minw else r - short * r / big for r in raw]
        self.xs, x = [], self.X0
        for wd in widths:
            self.xs.append((x, x + wd))
            x += wd + 12
        clubs = []
        for s in self.stops:
            if s["to"] not in clubs:
                clubs.append(s["to"])
        self.col = [_ROAD_COLORS[clubs.index(s["to"]) % len(_ROAD_COLORS)] for s in self.stops]
        th = self.th
        n = len(self.stops)
        self.yrs = [f"{s['year']}–{self.stops[i + 1]['year']}" if i + 1 < n else str(s["year"]) for i, s in enumerate(self.stops)]
        self.cfs = min(K.fit(s["to"].upper(), th.heading, xb - xa - 8, 46, 20, lines=2) for s, (xa, xb) in zip(self.stops, self.xs))
        self.yfs = min(K.fit(y, th.display, xb - xa - 8, 52, 24) for y, (xa, xb) in zip(self.yrs, self.xs))
        self.cue(0.05, "whoosh-dir-r", -8, "road")
        for i, s in enumerate(self.stops):
            back = s["to"] in [q["to"] for q in self.stops[:i]]
            self.cue(s["t"], "riser-3" if back else "click-mech-2", -14 if back else -9, "returns" if back else "club stop")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ek = A.ease(t, 0.1, A.FAST)
        D.text(c, "CLUB CAREER", th.label, 24, th.accent, self.X0, 104, ek * e_out, tracking=0.22)
        name = (p.get("subject") or "").upper()
        ns = K.fit(name, th.display, 1680, 84, 40)
        if D.measure(name, th.display, ns)[0] > 1680:  # v0.5.1 a longer name (your own words) still fits the width
            ns = K.fit(name, th.display, 1680, 40, 18)
        D.text(c, name, th.display, ns, th.ink, self.X0, 140 + (84 - ns) * 0.6, e_out, clip=(120, 130, 120 + 1700 * A.ease(t, 0.15, 0.45), 260))
        n = len(self.stops)
        for i, (s, (xa, xb)) in enumerate(zip(self.stops, self.xs)):
            e = A.ease(t, s["t"], 0.45, A.out_quint)
            if e <= 0:
                continue
            colr = getattr(th, self.col[i])
            D.rect(c, xa, self.Y - 34, xa + (xb - xa) * e, self.Y + 34, colr, 0.92 * e_out)
            ea = A.ease(t, s["t"] + 0.15, A.FAST)
            club = s["to"].upper()
            cw = xb - xa - 8
            fs, lines = K.fit_block(club, th.heading, int(cw), self.cfs, self.cfs, 2, 2, floor=14)
            lh = D.lead(th.heading, fs * 1.12)
            for j, line in enumerate(lines):
                D.text(c, line, th.heading, fs, th.ink, xa, self.Y - 60 - (len(lines) - j) * lh + 12 * (1 - ea), ea * e_out)
            yrs, ys = self.yrs[i], self.yfs
            D.text(c, yrs, th.display, ys, th.ink, xa, self.Y + 60, ea * e_out)
            if i and s["to"] in [q["to"] for q in self.stops[:i]]:
                er = A.prog(t, s["t"] + 0.3, A.SNAP)
                if er > 0:
                    D.blit(c, K.icon("star", 34, th.ink), xa + 10, self.Y - 17, min(1, er * 2) * e_out)
        # the ball travelling the road as each stop is said: it rolls into the newest club's block
        if n and t >= self.stops[0]["t"]:
            k = max(i for i, s in enumerate(self.stops) if t >= s["t"])
            eb = A.ease(t, self.stops[k]["t"], 0.45, A.in_out_cubic)
            xa = self.xs[k][1] - 46
            prev = (self.xs[k - 1][1] - 46) if k else self.X0
            bx = prev + (xa - prev) * eb
            D.blit(c, K.icon("ball", 40, th.ink), bx, self.Y - 20, e_out)


# ============================================================ 8. HONOURS (trophies)

TROPHY_NOUN = (r"titles|trophies|cups|Cups|Ballons? d['’]Or|Golden Boots?|Golden Balls?|medals|championships|Champions Leagues|"
               r"European Cups|FA Cups|Super Cups|Supercups|crowns|doubles|trebles")
_TQUAL = r"(?:[A-Z][\w'’.-]*|league|domestic|European|world|international|major|continental|national|top-flight|Olympic|gold|winner's)"
TROPHY_RE = re.compile(rf"\b({K.NUMW_I})\s+((?:{_TQUAL}\s+){{0,3}}?)({TROPHY_NOUN})\b")
WON_RE = re.compile(r"\b(?:won|wins|winning|lifted|collected|claimed|picked up|clinched|honours|trophy cabinet)\b", re.I)


def _icon_for(label):
    l = label.lower()
    if "ballon" in l or "boot" in l or "golden" in l:
        return "star"
    if "medal" in l:
        return "disc"
    return "trophy"


def _trophies_in(text):
    out = []
    for m in TROPHY_RE.finditer(text):
        sn = K.stat_number(m.group(1))
        if not sn or sn["num"] <= 0 or (1900 <= sn["num"] < 2100 and not m.group(2)):
            continue
        qual = (m.group(2) or "").strip()
        label = (qual + " " + m.group(3)).strip().upper().replace("’", "'")
        out.append(dict(sn, label=label, phrase=m.group(0), icon=_icon_for(label)))
    return out


@K.safe
def detect_trophies(story, a, b):
    per = K.cache(story, "fb-trophies")
    found = []
    for s in story.sentences[a:b]:
        if s.i not in per:
            per[s.i] = _trophies_in(s.text)
        found.append(per[s.i])
    if not found[0] or not found[-1]:
        return None
    leads = {K.short_name(n) for n in (K.lead_name(s.text) for s in story.sentences[a:b]) if n and not K.is_club(n)}
    if len(leads) > 1:
        return None  # two players' honours: side by side, not one cabinet
    text = story.window_text(a, b)
    if not WON_RE.search(text):
        return None
    rows, labels = [], set()
    for lst in found:
        for tr in lst:
            if tr["label"] not in labels:
                labels.add(tr["label"])
                rows.append(tr)
    if len(rows) < 2:
        return None
    rows = rows[:5]
    subject = K.subject_of(story, a, b)
    score = min(0.96, 0.9 + 0.02 * (len(rows) - 2))
    return score, {"subject": subject, "rows": rows}, [f"{len(rows)} kinds of trophy" + (f" for {subject}" if subject else "")]


class TrophiesGraphic(Graphic):
    def build(self):
        p = self.p
        ts = _times(self, [r["phrase"] for r in p["rows"]], start=0.6, step=0.7, gap=0.35)
        self.rows = [dict(r, t=t0) for r, t0 in zip(p["rows"], ts)]
        self.photo_key = self.assets.find(person=p["subject"])[0] if p.get("subject") else None
        self.cue(0.05, "whoosh-mid-2", -9, "cabinet")
        for r in self.rows:
            self.cue(r["t"], "ticker-1", -15, "count")
            k = min(12, int(r["num"]))
            for j in range(0, k, 3):
                self.cue(r["t"] + 0.08 * j, "pop-soft-1" if j % 2 == 0 else "pop-soft-2", -14, "trophies")
            self.cue(r["t"] + 0.6, "click-mech-1", -10, "shelf filled")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ek = A.ease(t, 0.1, A.FAST)
        right = 1800
        if self.photo_key:
            e = A.ease(t, 0.2, 0.45)
            img = K.circle_photo(D.photo(self.assets.path(self.photo_key), 170, 170, focus=(0.5, 0.3), sat=0.9))
            D.blit(c, D.disc(182, th.c("accent")), 1800 - 182, 86, e * e_out)
            D.blit(c, img, 1800 - 176, 92, e * e_out)
            right = 1580
        D.text(c, "HONOURS", th.label, 24, th.accent, 120, 104, ek * e_out, tracking=0.22)
        name = (p.get("subject") or "").upper()
        ns = K.fit(name, th.display, right - 140, 84, 40)
        D.text(c, name, th.display, ns, th.ink, 120, 140 + (84 - ns) * 0.6, e_out, clip=(120, 130, 120 + 1700 * A.ease(t, 0.15, 0.45), 260))
        n = len(self.rows)
        rh = min(156, 700 / n)
        y0 = 300 + (700 - rh * n) / 2
        for i, r in enumerate(self.rows):
            y = y0 + i * rh
            e = A.ease(t, r["t"], A.FAST)
            # the shelf
            D.rect(c, 120, y + rh - 18, 120 + 1680 * A.ease(t, 0.15 + 0.08 * i, 0.5, A.out_quint), y + rh - 12, th.c("bg2"), e_out)
            D.rect(c, 120, y + rh - 12, 120 + 1680 * A.ease(t, 0.15 + 0.08 * i, 0.5, A.out_quint), y + rh - 10, th.accent, 0.5 * e_out)
            if e <= 0:
                continue
            pc = A.prog(t, r["t"], 0.6)
            big = int(min(96, rh * 0.62))
            D.text(c, K.counted(r, pc), th.display, big, th.ink, 300, y + (rh - 18 - big * 1.05) / 2, e * e_out, anchor="r")
            ls_, lines = K.fit_block(r["label"], th.label, 380, 22, 22, 2, 2, floor=14)
            lh = D.lead(th.label, 28)
            ly = y + (rh - 18 - lh * len(lines)) / 2
            for j, line in enumerate(lines):
                D.text(c, line, th.label, ls_, th.muted, 330, ly + j * lh, e * e_out, tracking=0.12)
            k = min(12, int(r["num"]))
            sz = int(min(96, rh - 34))
            gap = min(sz + 14, (1800 - 760) / max(1, k))
            for j in range(k):
                ej = A.prog(t, r["t"] + 0.08 * j, 0.3)
                if ej <= 0:
                    break
                s_ = max(2, int(sz * A.out_back(ej, 1.6)))
                D.blit(c, K.icon(r["icon"], s_, th.accent), 760 + j * gap + (sz - s_) / 2, y + rh - 18 - s_, e_out)


# ============================================================ 9. LINE-UP (lineup)

ROLE_RE = re.compile(r"\b(in goal|between the (?:posts|sticks)|at the back|in defen[cs]e|across the back|in midfield|in the middle|"
                     r"up front|in attack|in front|leading the line)\b", re.I)
ROLE_OF = {"in goal": "gk", "between the posts": "gk", "between the sticks": "gk", "at the back": "def", "in defence": "def",
           "in defense": "def", "across the back": "def", "in midfield": "mid", "in the middle": "mid", "up front": "att",
           "in attack": "att", "in front": "att", "leading the line": "att"}
LINEUP_CTX = re.compile(r"\b(lined up|line-up|lineup|started|named|fielded|set up|went with|took the field)\b", re.I)
OCCASION = re.compile(r"\b(?:[Ff]or|[Ii]n)\s+the\s+((?:\d{4}\s+)?(?:[A-Z][\w'’.-]+\s+){0,3}(?:final|semi-final|derby|opener|decider|Final))\b")
PNAME = re.compile(r"[A-Z][\w'’.-]+(?:\s+(?:van|de|da|di|von|dos|del)?\s*[A-Z][\w'’.-]+)?")


def _names(chunk):
    return [n for n in PNAME.findall(chunk) if n.split()[0] not in K._NOT_NAME and n.split()[0] not in _LEAD_JUNK]


@K.safe
def detect_lineup(story, a, b):
    s = story.sentences[a]
    forms = F._formations(s.text)
    if not forms or not LINEUP_CTX.search(s.text):
        return None
    f = forms[0]
    rest = s.text[f["start"] + len(f["phrase"]):]
    shape = f["shape"]
    parts = ROLE_RE.split(rest)
    groups = {}
    if len(parts) > 1:
        for i in range(1, len(parts), 2):
            role = ROLE_OF[parts[i].lower()]
            groups.setdefault(role, []).extend(_names(parts[i - 1]))
        if len(groups.get("def", [])) != shape[0] or len(groups.get("att", [])) != shape[-1] or \
                len(groups.get("mid", [])) != sum(shape[1:-1]) or len(groups.get("gk", [])) > 1:
            return None
        gk = groups.get("gk", [])
        mids, k = [], 0
        for cnt in shape[1:-1]:
            mids.append(groups["mid"][k: k + cnt])
            k += cnt
        lines = [groups["def"]] + mids + [groups["att"]]
    else:
        m = re.match(r"^[^:]{0,30}:\s*(.+)$", rest)
        if not m:
            return None
        names = _names(m.group(1))
        if len(names) == sum(shape) + 1:
            gk, names = names[:1], names[1:]
        elif len(names) == sum(shape):
            gk = []
        else:
            return None
        lines, k = [], 0
        for cnt in shape:
            lines.append(names[k: k + cnt])
            k += cnt
    team = ""
    tm = re.search(rf"({TEAM})\s+(?:lined up|started|fielded|named|set up|went with|took the field)", s.text)
    if tm:
        team = _team(tm.group(1))
    oc = OCCASION.search(s.text)
    occasion = oc.group(1) if oc else ""
    payload = {"team": team, "formation": f["text"], "formation_phrase": f["phrase"], "occasion": occasion,
               "gk": gk, "lines": lines}
    return 0.92, payload, [f"{f['text']} with all {len(gk) + sum(len(x) for x in lines)} players named"]


class LineupGraphic(Graphic):
    PX0, PY0, PW, PH = 1000, 96, 800, 900   # the pitch, seen from behind our goal (it is at the bottom)

    def build(self):
        p = self.p
        names = (p["gk"] or []) + [n for ln in p["lines"] for n in ln]
        ts = _times(self, names, start=0.9, step=0.25, gap=0.08)
        self.t_form = max(0.4, self.at(p["formation_phrase"], default=0.5) - 0.05)
        ts = [max(self.t_form + 0.25, x) for x in ts]
        self.players, k = [], 0
        rows = ([(0.86, p["gk"])] if p["gk"] else []) + [
            (0.72 - 0.5 * i / max(1, len(p["lines"]) - 1), ln) for i, ln in enumerate(p["lines"])]
        for y, ln in rows:
            for j, n in enumerate(ln):
                x = (j + 0.5) / len(ln)
                self.players.append({"name": n, "x": 0.08 + 0.84 * x, "y": y, "t": ts[k], "gk": y == 0.86 and bool(p["gk"])})
                k += 1
        self.cue(0.05, "whistle-1", -16, "kick off")
        self.cue(0.1, "whoosh-mid-2", -9, "board")
        self.cue(self.t_form, "impact-tr-2", -12, "formation")
        last = -9
        for pl in self.players:
            if pl["t"] - last > 0.18:
                self.cue(pl["t"], "pop-soft-1", -12, "player")
                last = pl["t"]
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def P(self, x, y):
        return self.PX0 + x * self.PW, self.PY0 + y * self.PH

    def _pitch(self, c, th, alpha, ep):
        x0, y0, w, h = self.PX0, self.PY0, self.PW, self.PH
        clip_h = h * ep
        for k in range(0, 10, 2):
            D.rect(c, x0, y0 + k * h / 10, x0 + w, min(y0 + clip_h, y0 + (k + 1) * h / 10), th.bg2, 0.9 * alpha)
        for k in range(1, 10, 2):
            D.rect(c, x0, y0 + k * h / 10, x0 + w, min(y0 + clip_h, y0 + (k + 1) * h / 10), th.bg2, 0.6 * alpha)
        lc = th.c("ink", 110)
        if ep >= 1:
            D.outline(c, x0, y0, x0 + w, y0 + h, lc, 3, alpha)
            D.rect(c, x0, y0 + h / 2 - 1, x0 + w, y0 + h / 2 + 2, lc, alpha)
            r = w * 0.13
            D.polyline(c, [(x0 + w / 2 + r * math.cos(a_ * math.pi / 30), y0 + h / 2 + r * math.sin(a_ * math.pi / 30)) for a_ in range(61)], lc, 3, alpha)
            for top in (True, False):
                bw, bh = w * 0.58, h * 0.15
                gw, gh = w * 0.27, h * 0.05
                yb = y0 if top else y0 + h - bh
                D.outline(c, x0 + (w - bw) / 2, yb, x0 + (w + bw) / 2, yb + bh, lc, 3, alpha)
                yg = y0 if top else y0 + h - gh
                D.outline(c, x0 + (w - gw) / 2, yg, x0 + (w + gw) / 2, yg + gh, lc, 3, alpha)

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        ep = A.ease(t, 0.05, 0.5, A.out_quint)
        self._pitch(c, th, e_out, ep)
        ek = A.ease(t, 0.1, A.FAST)
        D.text(c, "LINE-UP", th.label, 24, th.accent, 120, 120, ek * e_out, tracking=0.22)
        y = 160
        if p.get("team"):
            words = p["team"].upper()
            fs = K.fit(words, th.display, 780, 84, 40, lines=2)
            for j, line in enumerate(D.wrap(words, th.display, fs, 780)[:2]):
                D.text(c, line, th.display, fs, th.ink, 120, y + j * D.lead(th.display, fs * 1.08), ek * e_out)
            y += len(D.wrap(words, th.display, fs, 780)[:2]) * D.lead(th.display, fs * 1.08) + 36
        if p.get("occasion"):
            occ = p["occasion"].upper()
            if D.measure(occ, th.heading, 32, 0.06)[0] <= 780:
                D.text(c, occ, th.heading, 32, th.muted, 120, y, ek * e_out, tracking=0.06)
                y += 70
            else:  # v0.5.1 a longer occasion (your own words) wraps left of the pitch
                os_, ol = K.fit_block(occ, th.heading, 760, 32, 22, 2, 3, floor=16)
                for j, line in enumerate(ol):
                    D.text(c, line, th.heading, os_, th.muted, 120, y + j * D.lead(th.heading, os_ * 1.25), ek * e_out, tracking=0.06)
                y += len(ol) * D.lead(th.heading, os_ * 1.25) + 34
        ef = A.ease(t, self.t_form, A.FAST)
        if ef > 0:
            form = p["formation"] or ""
            fy = max(y + 10, 500) + 24 * (1 - A.out_smooth(ef))
            if D.measure(form, th.display, 200)[0] <= 780:
                D.text(c, form, th.display, 200, th.accent, 120, fy, ef * e_out)
            else:  # v0.5.1 longer words stay left of the pitch and above the foot of the frame
                fs2, fl = K.fit_block(form, th.display, 780, 200, 40, 2, 3, floor=24)
                while fs2 > 24 and fy + len(fl) * D.lead(th.display, fs2 * 1.05) > 1000:
                    fs2, fl = fs2 - 4, D.wrap(form, th.display, fs2 - 4, 780)
                for j, line in enumerate(fl):
                    D.text(c, line, th.display, fs2, th.accent, 120, fy + j * D.lead(th.display, fs2 * 1.05), ef * e_out)
        for pl in self.players:
            e = A.prog(t, pl["t"], 0.3)
            if e <= 0:
                continue
            x, yy = self.P(pl["x"], pl["y"])
            sz = max(2, int(54 * A.out_back(e, 1.8)))
            D.blit(c, D.disc(sz, th.c("accent2" if pl["gk"] else "accent"), th.c("ink"), 3), x - sz / 2, yy - sz / 2, e_out)
            nm = K.short_name(pl["name"]).upper()
            fs = K.fit(nm, th.heading, self.PW / 4.6, 26, 15)
            D.text(c, nm, th.heading, fs, th.ink, x, yy + 34, min(1, e * 2) * e_out, anchor="c")


# ============================================================ registration

THEMES = {
    "score": Theme("fb-score", bg="#0B0F14", bg2="#151B23", ink="#F4F6F8", muted="#8F9AA8", accent="#3DDC84", accent2="#FF5A5F",
                   display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "compare": Theme("fb-compare", bg="#0E0B16", bg2="#1A1626", ink="#F5F3FA", muted="#9890AE", accent="#5CC8FF", accent2="#FF8A3D",
                     display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "transfer": Theme("fb-transfer", bg="#0C1210", bg2="#16201C", ink="#F1F6F3", muted="#8FA69B", accent="#F2C14E", accent2="#5FD3A4",
                      display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
    "trophies": Theme("fb-trophies", bg="#100D08", bg2="#2A2214", ink="#F7F1E4", muted="#A89C84", accent="#E8B53A", accent2="#F07B5A",
                      display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "lineup": Theme("fb-lineup", bg="#08150F", bg2="#0F2A1C", ink="#F3F8F4", muted="#9DBBA9", accent="#F7F7F2", accent2="#F7D046",
                    display="oswald", heading="inter-bold", body="inter-bold", label="inter-bold"),
    "road": Theme("fb-road", bg="#0D0D11", bg2="#18181F", ink="#F6F4EF", muted="#8D8C99", accent="#D9483B", accent2="#3A7BD5",
                  display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
}

_set = F._set
_TYPE = {"size": (0.85, 1.15)}
LOOKS = {
    "score": {"palettes": [
        ("A", "Night & pitch green", None),
        ("B", "Navy & gold", _set("#0A1224", "#121C34", "#F4F6FB", "#8E9AB6", "#F2C14E", "#FF6B6B")),
        ("C", "Black & red", _set("#0C0C0E", "#17171B", "#F6F4EF", "#9A9AA2", "#E5484D", "#5CC8FF"))],
        **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "a result, its ground and the goals across the whole width"}},
    "compare": {"palettes": [
        ("A", "Violet night, blue & orange", None),
        ("B", "Black, red & white", _set("#0C0C0E", "#17171B", "#F6F4EF", "#9A9AA2", "#E5484D", "#E8E6E1")),
        ("C", "Navy, cyan & gold", _set("#081A3A", "#0F2552", "#F4F7FF", "#9DB0D6", "#6FD3FF", "#FFD166"))],
        **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "two players face to face, their numbers between them"}},
    "transfer": {"palettes": [
        ("A", "Deep green & gold", None),
        ("B", "Navy & cyan", _set("#0A1020", "#121A2E", "#F0F4FA", "#8E9AB3", "#4CC3F0", "#F2B33D")),
        ("C", "Charcoal & red", _set("#111214", "#1A1C1F", "#F2F2F0", "#8C9097", "#FF6A55", "#F2C14E"))],
        **_TYPE, "fonts": ("sans", "condensed", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "the moves in order with their fees"}},
    "trophies": {"palettes": [
        ("A", "Cabinet black & gold", None),
        ("B", "Navy & silver", _set("#0A1020", "#18223A", "#F3F5FA", "#93A0BC", "#C9D2E3", "#F2B33D")),
        ("C", "Claret & gold", _set("#1A0A10", "#2E1520", "#F8EEF1", "#B4979F", "#F2C14E", "#7FD0FF"))],
        **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "a trophy cabinet, shelf by shelf"}},
    "lineup": {"palettes": [
        ("A", "Pitch green & white", None),
        ("B", "Night blue & gold", _set("#07122B", "#0E1E44", "#F2F5FF", "#93A0C4", "#F2F5FF", "#F2C14E")),
        ("C", "Black & red", _set("#0C0C0E", "#1E1E24", "#F6F4EF", "#9A9AA2", "#FF5A5F", "#F2C14E"))],
        **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
        "present": {"prefer": "own", "lock": True, "why": "a pitch board needs the whole screen"}},
    "road": {"palettes": [
        ("A", "Charcoal, red & blue", None),
        ("B", "Navy, gold & teal", _set("#0A1020", "#121A2E", "#F0F4FA", "#8E9AB3", "#F2B33D", "#2BC4B4")),
        ("C", "Black, green & violet", _set("#0B0C0B", "#161816", "#F2F4F1", "#8D958B", "#4FBF7F", "#9B7BFF"))],
        **_TYPE, "fonts": ("sans", "condensed", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "a career's clubs across the whole width"}},
}


def slots_compare(p):
    return [_person(p[k], f"Photo of {p[k]} (side by side)") for k in ("left", "right") if p.get(k)]


def slots_trophies(p):
    return [_person(p["subject"], f"Small portrait of {p['subject']}")] if p.get("subject") else []


def slots_none(p):
    return []


def add_to(coll):
    coll.add(Category("score", "Match score card", THEMES["score"], detect_score, ScoreGraphic, max_window=3, min_window=1,
                      slots=slots_none, about="One match with its score, the date, ground and competition, and each goal on a 90-minute line.",
                      looks=LOOKS["score"]))
    coll.add(Category("compare", "Two players", THEMES["compare"], detect_compare, CompareGraphic, max_window=2, min_window=2,
                      slots=slots_compare, about="Two players with the same numbers (goals, games, titles), side by side.",
                      looks=LOOKS["compare"]))
    coll.add(Category("transfer", "Transfers", THEMES["transfer"], detect_transfer, TransferGraphic, max_window=3, min_window=1,
                      slots=slots_none, about="A player's dated moves in order, with the fees the narration gives.", looks=LOOKS["transfer"]))
    coll.add(Category("trophies", "Honours", THEMES["trophies"], detect_trophies, TrophiesGraphic, max_window=2, min_window=1,
                      slots=slots_trophies, about="Each kind of trophy won with its count, on the shelves of a cabinet.", looks=LOOKS["trophies"]))
    coll.add(Category("lineup", "Line-up", THEMES["lineup"], detect_lineup, LineupGraphic, max_window=1, min_window=1,
                      slots=slots_none, about="A formation with every player named, on a pitch seen from behind the goal.", looks=LOOKS["lineup"]))
    coll.add(Category("road", "Club career", THEMES["road"], detect_road, RoadGraphic, max_window=3, min_window=1,
                      slots=slots_none, about="Three or more dated club stops, as a road divided by club.", looks=LOOKS["road"]))


if "score" not in REGISTRY["football"].categories:  # once, whichever of the two modules is imported first
    add_to(REGISTRY["football"])
