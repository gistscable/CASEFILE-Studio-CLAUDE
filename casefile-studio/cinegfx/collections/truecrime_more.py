"""v0.4.80 Five more true-crime graphics, added to the true-crime collection (truecrime.TrueCrime calls `add_to`).

  dossier     Person file            a person the case turns on: age, relationship to the victim, occupation, where
                                     they lived, and their status (suspect, person of interest, charged ...)
  transcript  Call / recording       a line spoken on a 911 call, a voicemail, an interview or in court, quoted word
                                     for word: a waveform that follows the narration and the line lit as it is read
  messages    Messages and calls     two or more timestamped texts (quoted) or calls between people, as a thread
  distance    Distance and window    point A to point B: the distance and travel time the narration gives, and the
                                     window between two clock times it names (schematic, never a real map)
  money       Financial trail        two or more sums tied to insurance, transfers, withdrawals or debts, with the
                                     policy dates and the beneficiary when the narration names them

Same rules as the first six: every word on screen is the narration's own (cut from its sentences, never written
for it) or one of the graphic's fixed labels; a figure the narration does not give is never shown (the only
arithmetic is the gap between two clock times it names); photos only from the project. Not a collection itself:
nothing here registers, so the module can sit in collections/ without being a niche."""
from __future__ import annotations

import math
import re
import zlib

from PIL import Image

from .. import anim as A
from .. import draw as D
from ..core import REGISTRY, Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import truecrime as TC

NAME = r"[A-Z][\w'’.-]+(?:\s+[A-Z][\w'’.-]+){0,2}"
CLOCK = r"(\d{1,2}:\d{2})\s*(a\.m\.|am|p\.m\.|pm|AM|PM)"
AGE_W = "|".join(sorted(TC.WORD_AGES, key=len, reverse=True)) if hasattr(TC, "WORD_AGES") else "seventeen"
MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
QUOTE = r"[“\"]([^”\"]{6,240})[”\"]"


def clock(hm, half):
    """"2:14 AM" from the narration's "2:14 a.m."."""
    return f"{hm} {'AM' if half.lower().startswith('a') else 'PM'}"


def minutes_of(c):
    hm, half = c.split()
    h, m = (int(x) for x in hm.split(":"))
    h = h % 12 + (12 if half == "PM" else 0)
    return h * 60 + m


def gap_text(a, b):
    """The time between two clock times the narration names ("1 HR 9 MIN"); None when it is not a plain gap."""
    g = minutes_of(b) - minutes_of(a)
    if g < 0:
        g += 24 * 60
    if not 0 < g < 12 * 60:
        return None
    h, m = divmod(g, 60)
    return ((f"{h} HR " if h else "") + (f"{m} MIN" if m else "")).strip()


def upper(s):
    return re.sub(r"\s+", " ", s).strip().upper()


def _cap(s, n):
    s = re.sub(r"\s+", " ", s).strip().rstrip(".,;:")
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _sentence_date(story, s):
    """The date the sentence itself gives, as written: "March 3, 2023", "January 2023", "Two weeks before her death"."""
    m = re.search(rf"\b{MONTHS}\s+\d{{1,2}}(?!\d)(?:st|nd|rd|th)?(?:,\s*\d{{4}})?|\b{MONTHS}\s+\d{{4}}\b", s.text)
    if m:
        return m.group(0)
    m = re.search(r"\b(?:\w+\s+)?(?:days?|weeks?|months?|years?)\s+(?:before|after)\s+(?:her|his|their|the)\s+"
                  r"(?:death|murder|killing|disappearance|shooting|stabbing|arrest)\b", s.text, re.I)
    return T_cap(m.group(0)) if m else ""


def T_cap(s):
    return s[:1].upper() + s[1:]


_SPR = {}


def _panel(w, h, r, fill, border=None, bw=0):
    key = (w, h, r, fill, border, bw)
    if key not in _SPR:
        _SPR[key] = D.rounded(w, h, r, fill, border, bw)
        if len(_SPR) > 256:
            _SPR.pop(next(iter(_SPR)))
    return _SPR[key]


def _mid(key, size, box_h):
    """Top of a line of `key` text centred in a box `box_h` tall (by the font's ascent and descent)."""
    asc, desc = D.measure("X", key, size)[1]
    return (box_h - asc - desc) / 2


def _e_out(g, t):
    return 1 - A.out_cubic(A.prog(t, g.out, A.EXIT))


# ============================================================ 7. PERSON FILE (dossier)

RELATION = (r"(?:former\s+|ex-|estranged\s+|longtime\s+|then-|late\s+)?(?:husband|wife|boyfriend|girlfriend|partner|fianc[ée]e?|"
            r"neighbou?r|roommate|co-?worker|colleague|best friend|friend|landlord|tenant|employer|boss|business partner|"
            r"stepfather|stepmother|stepson|stepdaughter|brother|sister|son|daughter|father|mother|cousin|uncle|aunt|nephew|niece|"
            r"brother-in-law|sister-in-law|son-in-law|father-in-law|mother-in-law|ex)")
OCCUPATION = (r"(?:driver|worker|nurse|teacher|mechanic|guard|manager|owner|contractor|student|clerk|technician|salesman|"
              r"saleswoman|accountant|pastor|preacher|farmer|electrician|plumber|chef|cook|soldier|veteran|realtor|engineer|"
              r"doctor|surgeon|dentist|banker|bartender|waitress|waiter|cashier|janitor|firefighter|paramedic|pilot|"
              r"carpenter|welder|trucker|businessman|businesswoman|entrepreneur|investor|coach|caretaker|nanny|babysitter)")
STATUS = [(r"\bprime suspect\b", "PRIME SUSPECT"), (r"\bpersons? of interest\b", "PERSON OF INTEREST"),
          (r"\b(?:was|were|been)\s+charged\b|\bcharged\s+(?:him|her)\b|\b(?:[Pp]rosecutors|[Pp]olice)\s+charged\b", "CHARGED"),
          (r"\b(?:was|were|been)\s+arrested\b|\barrested\s+(?:him|her)\b|\b(?:[Pp]olice|deputies|detectives|officers|agents|investigators)\s+arrested\b", "ARRESTED"),
          (r"\b(?:was|were|been)\s+convicted\b", "CONVICTED"), (r"\bthe\s+(?:only\s+)?suspect\b|\ba\s+suspect\b|\bsuspects?\b", "SUSPECT"),
          (r"\bkey witness\b|\bthe witness\b|\ba witness\b", "WITNESS")]


def _status(text):
    for pat, label in STATUS:
        m = re.search(pat, text, re.I)
        if m:
            return label, m.group(0)
    return "", ""


@K.safe
def detect_dossier(story, a, b):
    sents = story.sentences[a:b]
    first = sents[0]
    m = re.search(rf"(?P<name>{NAME}),\s+(?P<age>\d{{1,2}}),\s+(?P<desc>[^.;]+)", first.text)
    occ = ""
    if m:
        name, age, desc = m.group("name"), m.group("age"), m.group("desc")
    else:
        m = re.search(rf"\b(?P<age>\d{{1,2}}|(?i:{AGE_W}))-year-old\s+(?P<occ>(?:[a-z][\w-]*\s+){{0,3}}?)(?P<name>{NAME})\b", first.text)
        if not m or not m.group("name")[0].isupper():
            return None
        name, age, desc = m.group("name"), m.group("age"), first.text[m.end():]
        occ = m.group("occ").strip() if re.search(OCCUPATION + r"$", m.group("occ").strip(), re.I) else ""
    known = name in story.people or any(name in p.aliases for p in story.people.values())
    if not known and (len(name.split()) < 2 or re.search(rf"\b{MONTHS}\b|\b(?:Street|Avenue|Road|County|Police|Court|Office)\b", name)):
        return None  # a full name as the narration writes it ("Tom Grady"), or a person the story already knows
    full = name if name in story.people or not known else next(p.name for p in story.people.values() if name in p.aliases)
    rows = [{"key": "age", "label": "AGE", "value": str(K.number(age) and int(K.number(age)) or age) if not age.isdigit() else age,
             "phrase": age}]
    rel = re.search(rf"(?:(?:the victim|{NAME})['’]s|\bher|\bhis|\btheir)\s+{RELATION}(?:\s+of\s+(?:\w+|\d+)\s+(?:years|months))?", desc)
    if rel:
        rows.append({"key": "relation", "label": "RELATIONSHIP", "value": T_cap(rel.group(0).strip()), "phrase": rel.group(0)[:30]})
    if not occ:
        om = re.search(rf"\b(?:a|an)\s+((?:[\w-]+\s+){{0,2}}?{OCCUPATION})\b", desc, re.I)
        occ = om.group(1) if om else ""
    if occ:
        rows.append({"key": "occupation", "label": "OCCUPATION", "value": T_cap(occ), "phrase": occ})
    lm = re.search(r"\bwho\s+(?:lived|lives|was living)\s+((?:on|in|at|near|with)\s+[^,.;]{3,40})", desc)
    if lm:
        rows.append({"key": "lived", "label": "LIVED", "value": T_cap(lm.group(1)), "phrase": lm.group(1)[:30]})
    txt = " ".join(s.text for s in sents)
    status, st_phrase = _status(txt)
    if (not rel and not status) or len(rows) < 2:
        return None  # a name and an age (and a status) alone are not a file
    chapter = story.chapters[first.chapter]
    payload = {"name": full, "rows": rows, "status": status, "status_phrase": st_phrase, "chapter": chapter.title,
               "chapter_no": chapter.number}
    score = 0.62 + 0.07 * len(rows) + (0.08 if status else 0) + (0.04 if rel else 0)
    return min(0.97, score), payload, [f"person file: {full}, {len(rows)} facts, status {status or '-'}"]


class DossierGraphic(Graphic):
    def build(self):
        p = self.p
        self.photo_key, _ = self.assets.find(person=p["name"])
        self.t_name = 0.15
        self.rows = []
        last = 0.4
        for r in p["rows"]:
            t0 = self.at(r["phrase"], default=None)
            t0 = max(last + 0.25, t0 if t0 is not None else last + 0.6)
            self.rows.append(dict(r, t=t0))
            last = t0
        self.t_stamp = self.at(p["status_phrase"], default=None) if p.get("status_phrase") else None
        if p.get("status"):
            self.t_stamp = max(last + 0.4, self.t_stamp if self.t_stamp is not None else last + 0.8)
            self.t_stamp = min(self.t_stamp, self.out - 0.6)
        self.cue(0.0, "paper-2", -7, "file opens")
        self.cue(self.t_name, "whoosh-short-1", -10, "name")
        for i, r in enumerate(self.rows):
            self.cue(r["t"], f"type-strike-{i % 6 + 1}", -9, "file row")
        if self.t_stamp is not None:
            self.cue(self.t_stamp, "impact-tr-1", -6, "status stamp")
        self.cue(self.out, "rwhoosh-2", -9, "out")

    def _stamp(self, th, text):
        key = ("stamp", text, th.name)
        if key not in _SPR:
            with K.no_record():
                w, _ = D.measure(text, th.display, 54, 0.06)
                im = Image.new("RGBA", (int(w) + 64, 104), (0, 0, 0, 0))
                im.alpha_composite(_panel(int(w) + 64, 104, 6, (0, 0, 0, 0), th.c("accent2"), 5))
                im.alpha_composite(D.sprite(text, th.display, 54, th.c("accent2"), 0.06), (32, 16))
                _SPR[key] = im.rotate(-5, resample=Image.BICUBIC, expand=True)
        return _SPR[key]

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        D.blit(c, TC._grid(th.c("ink", 8), 72), 0, 0, e_out)
        flip = th.traits.get("mirror")
        has = bool(self.photo_key)
        x0, width = ((120 if flip else 780), 1020) if has else (300, 1320)
        # portrait: a file photo clipped to its folder tab
        if has:
            px, py, pw, ph = (1300 if flip else 120), 150, 500, 680
            e = A.ease(t, 0.0, 0.45)
            D.blit(c, _panel(pw + 24, ph + 24, 8, th.c("bg2"), th.c("accent", 120), 2), px - 12, py - 12, e * e_out)
            img = D.photo(self.assets.path(self.photo_key), pw, ph, focus=(0.5, 0.38), zoom=A.drift(t, self.duration, 0.05), sat=0.85, contrast=1.05)
            D.blit(c, img, px, py, e_out, clip=(px, py, px + pw, py + ph * e))
            D.rect(c, px, py + ph - 8, px + pw * e, py + ph, th.accent, e_out)
            cr = self.assets.credit(self.photo_key)
            if cr:
                D.text(c, cr, "mono", 14, th.muted, px, py + ph + 26, A.ease(t, 0.4, A.FAST) * e_out)
        # kicker + name
        ek = A.ease(t, 0.05, A.FAST)
        kick = "PERSON FILE" + (f" · CHAPTER {p['chapter_no']}" if p.get("chapter_no") else "") + (f" · {p['chapter'].upper()}" if p.get("chapter") else "")
        ks = K.fit(kick, th.label, width, 22, 14, 0.16)
        D.text(c, kick, th.label, ks, th.accent, x0 + 20 * (1 - ek), 150, ek * e_out, tracking=0.16)
        name = p["name"].upper()
        ns = K.fit(name, th.display, width, 124, 56)
        en = A.ease(t, self.t_name, 0.4)
        ny = 196
        D.text(c, name, th.display, ns, th.ink, x0, ny + (124 - ns) * 0.5, e_out, clip=(x0, ny - 20, x0 + width * en + 4, ny + 190))
        rule = ny + 170
        D.rect(c, x0, rule, x0 + width * A.ease(t, 0.25, 0.5), rule + 3, th.accent, 0.9 * e_out)
        # rows
        y = rule + 34
        lw = D.measure("RELATIONSHIP", th.label, 20, 0.14)[0] + 40
        vw = width - lw
        for i, r in enumerate(self.rows):
            er = A.ease(t, r["t"], A.FAST)
            vs, lines = K.fit_block(r["value"], th.heading, vw, 46, 26, 2, 2, floor=16)
            lh = D.lead(th.heading, int(vs * 1.22))
            h = max(lh * len(lines), D.lead(th.label, 30)) + 26
            ls, llines = 20, [r["label"]]
            if D.measure(r["label"], th.label, 20, 0.14)[0] > lw - 24:  # v0.5.1 a longer label (your own): in its column
                ls = K.fit(r["label"], th.label, lw - 24, 20, 13, 0.14, lines=2)
                llines = D.wrap(r["label"], th.label, ls, lw - 24, 0.14)
                h = max(h, D.lead(th.label, int(ls * 1.35)) * len(llines) + 30)
            if er > 0:
                for j, ln in enumerate(llines):
                    D.text(c, ln, th.label, ls, th.muted, x0, y + 10 + j * D.lead(th.label, int(ls * 1.35)), er * e_out, tracking=0.14)
                for j, line in enumerate(lines):
                    D.text(c, line, th.heading, vs, th.ink, x0 + lw + 30 * (1 - er), y + j * lh, er * e_out)
                D.rect(c, x0, y + h - 12, x0 + width * er, y + h - 11, th.ink, 0.14 * e_out)
            y += h
        # status stamp
        if self.t_stamp is not None and p.get("status"):
            es = A.prog(t, self.t_stamp, A.SNAP * 1.6)
            if es > 0:
                st = self._stamp(th, p["status"])
                s = 1 + 0.35 * (1 - A.out_back(es, 1.4))
                w, h = max(1, int(st.width * s)), max(1, int(st.height * s))
                im = st.resize((w, h), Image.BICUBIC) if s != 1 else st
                sy = min(y + 18, D.H - 60 - st.height)
                D.blit(c, im, x0 - (w - st.width) / 2, sy - (h - st.height) / 2, min(1, es * 2.5) * e_out)


# ============================================================ 8. CALL / RECORDING (transcript)

SOURCES = [(r"\b911\b|\bdispatcher\b|\bemergency (?:call|line|operator)\b", "911 CALL"),
           (r"\bvoicemail\b|\bvoice message\b|\banswering machine\b", "VOICEMAIL"),
           (r"\bjail (?:call|phone)\b|\bcall from jail\b", "JAIL CALL"),
           (r"\binterrogation\b|\bpolice interview\b|\binterview with detectives\b|\btold detectives\b|\btold investigators\b", "INTERVIEW"),
           (r"\bbody ?cam(?:era)?\b|\bdash ?cam(?:era)?\b", "BODY CAMERA"),
           (r"\btestified\b|\btestimony\b|\bon the stand\b|\bthe jury heard\b", "TESTIMONY"),
           (r"\brecording\b|\brecorded\b|\btape\b|\bwiretap\b", "RECORDING")]
ATTRIB = r"(?:said|told|says|asked|screamed|shouted|whispered|cried|pleaded|begged|replied|testified|repeated)"


@K.safe
def detect_transcript(story, a, b):
    sents = story.sentences[a:b]
    txt = " ".join(s.text for s in sents)
    src = next(((lab, re.search(pat, txt, re.I).group(0)) for pat, lab in SOURCES if re.search(pat, txt, re.I)), None)
    if not src:
        return None
    qs = None
    for s in sents:
        m = re.search(QUOTE, s.text)
        if m and len(m.group(1).split()) >= 4:
            qs = (s, m)
            break
    if not qs:
        return None
    s, m = qs
    if re.search(r"\b(?:texted|messaged|wrote|replied:)\b", s.text):
        return None  # a written message is the thread's, not a recording
    quote = m.group(1).strip().rstrip(",")
    after, before = s.text[m.end():], s.text[:m.start()]
    am = re.match(rf"\s*,?\s*(?P<who>{NAME}|she|he|they|the caller|a woman|a man)\s+(?P<v>{ATTRIB})(?:\s+(?P<to>the dispatcher|the operator|detectives|investigators|police|the jury|the court|a deputy|deputies|officers))?", after) or \
        re.search(rf"(?P<who>{NAME}|[Ss]he|[Hh]e|[Tt]hey|[Tt]he caller|[Aa] woman|[Aa] man)\s+(?P<v>{ATTRIB})(?:\s+(?P<to>the dispatcher|the operator|detectives|investigators|police|the jury|the court))?\s*[:,]?\s*$", before)
    who = am.group("who") if am else ""
    to = (am.group("to") or "") if am else ""
    if who.lower() in ("she", "he", "they"):  # the caller as the narration introduced them ("a woman called 911")
        cm = re.search(rf"\b(?P<w>{NAME}|a woman|a man|a neighbou?r|a caller|the caller|her \w+|his \w+)\s+(?:called|dialed|phoned)\s+911\b", txt)
        who = cm.group("w") if cm and not cm.group("w").startswith(("At ", "On ", "In ")) else ""
    when = ""
    cm = re.search(CLOCK, txt)
    if cm:
        when = clock(cm.group(1), cm.group(2))
    date = next((_sentence_date(story, x) for x in sents if _sentence_date(story, x)), "")
    payload = {"source": src[0], "source_phrase": src[1], "quote": quote, "who": who, "to": to, "time": when, "date": date}
    score = 0.7 + (0.15 if src[0] == "911 CALL" else 0.08) + (0.04 if who else 0) + (0.03 if when else 0)
    return min(0.96, score), payload, [f"{src[0].lower()} quote of {len(quote.split())} words"]


class TranscriptGraphic(Graphic):
    def build(self):
        p = self.p
        self.q0, self.q1 = self.span(p["quote"])
        if self.q0 is None:
            self.q0, self.q1 = 0.6, max(1.2, self.out - 0.8)
        self.words = [w for w in self.tl.words if self.q0 - 0.01 <= w.start <= self.q1 + 0.01]
        self.cue(0.0, "scan-1", -12, "line opens")
        self.cue(0.08, "pulse-low-1", -10, "record light")
        self.cue(max(0.2, self.q0 - 0.15), "tick-1", -12, "playback")
        self.cue(self.q1 + 0.05, "pulse-low-2", -11, "line ends")
        self.cue(self.out, "rwhoosh-1", -10, "out")

    def _bars(self, n):
        """Bar heights following the narration: loud on its words, silent in its pauses (no invented audio)."""
        if hasattr(self, "_bh"):
            return self._bh
        span = max(0.5, self.q1 - self.q0)
        out = []
        for i in range(n):
            tt = self.q0 + span * (i + 0.5) / n
            w = next((w for w in self.words if w.start - 0.02 <= tt <= w.end + 0.02), None)
            if not w:
                out.append(0.06)
                continue
            h = zlib.crc32(f"{w.text}{i}".encode()) % 1000 / 1000
            pos = (tt - w.start) / max(0.05, w.end - w.start)
            out.append(0.25 + 0.75 * h * math.sin(math.pi * min(1, max(0, pos))) ** 0.6)
        self._bh = out
        return out

    def _lines(self, size):
        th = self.th
        q = "“" + self.p["quote"] + "”"
        return D.wrap(q, th.body, size, 1500)

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        eh = A.ease(t, 0.0, 0.3)
        # header: record light, source, time
        pu = 0.55 + 0.45 * math.cos(t * 4.0)
        D.blit(c, D.disc(26, th.c("accent")), 150, 132, eh * e_out * pu)
        D.text(c, p["source"], th.label, 26, th.accent, 196, 128, eh * e_out, tracking=0.12)
        meta = " · ".join(x for x in (p.get("date", "").upper(), p.get("time", "")) if x)
        if meta:
            D.text(c, meta, th.label, 22, th.muted, 1770, 132, eh * e_out, anchor="r", tracking=0.08)
        D.rect(c, 150, 190, 150 + 1620 * A.ease(t, 0.05, 0.5), 192, th.ink, 0.18 * e_out)
        # waveform following the narration, with a playhead
        n, x0, x1, mid, amp = 96, 150, 1770, 330, 92
        bars = self._bars(n)
        step = (x1 - x0) / n
        grow = A.ease(t, 0.1, 0.5)
        play = A.clamp((t - self.q0) / max(0.3, self.q1 - self.q0))
        for i, hgt in enumerate(bars):
            bx = x0 + i * step
            hh = max(3, amp * hgt * grow)
            on = (i + 0.5) / n <= play
            D.rect(c, bx + 2, mid - hh, bx + step - 3, mid + hh, th.accent if on else th.muted, (1.0 if on else 0.45) * e_out)
        if 0 < play < 1:
            px = x0 + (x1 - x0) * play
            D.rect(c, px - 1, mid - amp - 22, px + 2, mid + amp + 22, th.ink, 0.9 * e_out)
        # the line, lit word by word as it is read
        size, lines = K.fit_block("“" + p["quote"] + "”", th.body, 1500, 66, 34, 4, 4)  # v0.5.1 = _lines(size)[:4] when that holds it all
        lh = D.lead(th.body, int(size * 1.28))
        y0 = 520
        eq = A.ease(t, self.q0 - 0.3, A.FAST)
        D.rect(c, 150, y0 + 4, 158, y0 + lh * len(lines) - 6, th.accent2, eq * e_out)
        full = " ".join(lines)
        shown = A.typed_until(full, t, self.q0, self.q1)
        cut = len(shown) if len(shown) >= len(full) else (shown.rfind(" ") + 1)
        pos = 0
        for j, line in enumerate(lines):
            lit = max(0, min(len(line), cut - pos))
            head, tail = line[:lit], line[lit:]
            yy = y0 + j * lh
            if head:
                D.text(c, head, th.body, size, th.ink, 190, yy, eq * e_out)
            if tail:
                hx = 190 + (D.measure(head, th.body, size)[0] if head else 0)
                D.text(c, tail.lstrip(" "), th.body, size, th.muted, hx + (D.measure(" ", th.body, size)[0] if tail.startswith(" ") else 0),
                       yy, eq * e_out * 0.75)
            pos += len(line) + 1
        # who said it, to whom
        by = " · ".join(x for x in (upper(p.get("who") or ""), ("TO " + upper(p["to"])) if p.get("to") else "") if x)
        if by:
            D.text(c, "— " + by, th.label, 22, th.muted, 192, y0 + lh * len(lines) + 30, A.ease(t, self.q1 - 0.2, A.FAST) * e_out, tracking=0.12)


# ============================================================ 9. MESSAGES AND CALLS (thread)

PRON = r"(?:[Ss]he|[Hh]e|[Tt]hey)"
WHO = rf"(?:{NAME}|[Hh]er \w+|[Hh]is \w+|[Tt]heir \w+|{PRON})"
TEXT_RE = re.compile(rf"(?:\b[Aa]t\s+{CLOCK},?\s+)?(?P<who>{WHO})\s+(?P<v>texted|messaged|wrote|replied|responded|answered|"
                     rf"sent (?:a|another) (?:text|message))(?:\s+(?:to\s+)?(?P<to>{WHO}))?\s*(?:,|:|back:|back,)?\s*{QUOTE}")
CALL_RE = re.compile(rf"\b[Aa]t\s+{CLOCK},?\s+(?P<who>{WHO})\s+(?P<v>called|phoned|rang|tried to call|missed a call from)\s+(?P<to>{WHO})"
                     rf"(?:[^.;]*?\bthe call lasted\s+(?P<len>(?:about\s+)?(?:\d+|{K.NUMW})\s+(?:minutes?|seconds?)))?")
MISSED_RE = re.compile(rf"\ba missed call from\s+(?P<who>{WHO})\s+at\s+{CLOCK}")


@K.safe
def detect_messages(story, a, b):
    sents = story.sentences[a:b]
    entries = []
    for s in sents:
        for m in TEXT_RE.finditer(s.text):
            entries.append({"kind": "text", "who": m.group("who"), "to": m.group("to") or "", "text": m.group(m.lastindex).strip(),
                            "time": clock(m.group(1), m.group(2)) if m.group(1) else "", "phrase": m.group(m.lastindex)[:24], "at": (s.i, m.start())})
        for m in CALL_RE.finditer(s.text):
            if re.match(r"911|police|the police|dispatch", m.group("to"), re.I):
                continue
            entries.append({"kind": "missed" if "missed" in m.group("v") or "tried" in m.group("v") else "call", "who": m.group("who"),
                            "to": m.group("to"), "length": m.group("len") or "", "time": clock(m.group(1), m.group(2)),
                            "phrase": m.group(0)[:24], "at": (s.i, m.start())})
        for m in MISSED_RE.finditer(s.text):
            entries.append({"kind": "missed", "who": m.group("who"), "to": "", "time": clock(m.group(2), m.group(3)), "length": "",
                            "phrase": m.group(0)[:24], "at": (s.i, m.start())})
    entries.sort(key=lambda e: e["at"])
    if len(entries) < 2 or not any(e["kind"] == "text" for e in entries) and not all(e["time"] for e in entries):
        return None
    if not any(e["time"] for e in entries) and sum(e["kind"] == "text" for e in entries) < 2:
        return None
    # the two sides of the thread: the first sender on the right (whose phone it reads as)
    names = []
    last = ""
    for e in entries:  # "she replied": the last person named as a sender
        if re.fullmatch(PRON, e["who"]):
            if not last:
                return None
            e["who"] = last
        if e.get("to") and re.fullmatch(PRON, e["to"]):
            e["to"] = ""
        last = e["who"]
    for e in entries:
        for k in ("who", "to"):
            v = (e.get(k) or "").strip()
            if v and v.lower() not in [n.lower() for n in names]:
                names.append(v)
    if not names:
        return None
    me = entries[0]["who"]
    for e in entries:
        e["side"] = "right" if e["who"].lower() == me.lower() else "left"
        e.pop("at", None)
    other = next((n for n in names if n.lower() != me.lower()), "")
    entries = entries[:5]
    payload = {"entries": entries, "me": me, "other": other,
               "date": next((_sentence_date(story, s) for s in sents if _sentence_date(story, s)), "")}
    score = 0.66 + 0.08 * len(entries) + 0.04 * sum(1 for e in entries if e["time"])
    return min(0.97, score), payload, [f"thread of {len(entries)} ({', '.join(e['kind'] for e in entries)})"]


def _call_line(e):
    head = {"call": "CALL", "missed": "MISSED CALL"}[e["kind"]]
    return " · ".join(x for x in (head, e.get("time", ""), upper(e.get("length") or "")) if x)


class MessagesGraphic(Graphic):
    W0, PX, PY, PW, PH = 0, 1040, 96, 700, 888

    def build(self):
        self.items = []
        last = 0.3
        for e in self.p["entries"]:
            t0 = self.at(e["phrase"], default=None)
            t0 = max(last + 0.35, t0 - 0.1 if t0 is not None else last + 0.9)
            self.items.append(dict(e, t=t0))
            last = t0
        self.cue(0.0, "whoosh-mid-2", -9, "phone in")
        for e in self.items:
            if e["kind"] == "text":
                self.cue(e["t"], "phone-ding" if e["side"] == "right" else "phone-chirp", -8, "message")
            else:
                self.cue(e["t"], "phone-trio" if e["kind"] == "call" else "pulse-low-1", -9, "call log")
        self.cue(self.out, "rwhoosh-1", -9, "out")

    def _layout(self):
        th = self.th
        bw = self.PW - 150
        out = []
        for e in self.items:
            if e["kind"] == "text":
                size = K.fit(e["text"], th.body, bw - 44, 30, 22, lines=3)
                lines = D.wrap(e["text"], th.body, size, bw - 44)
                if len(lines) > 3:  # v0.5.1 a longer message (your own words): all of it, the thread scrolls (draw)
                    size = 22
                    lines = D.wrap(e["text"], th.body, size, bw - 44)
                lh = D.lead(th.body, int(size * 1.3))
                w = min(bw, int(max(D.measure(ln, th.body, size)[0] for ln in lines)) + 44)
                h = lh * len(lines) + 30
                out.append(dict(e, size=size, lines=lines, lh=lh, w=w, h=h, foot=D.lead(th.label, 30) if e["time"] else 0))
            else:
                out.append(dict(e, h=D.lead(th.label, 50), foot=0))
        return out

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        # left: who, and when
        ek = A.ease(t, 0.05, A.FAST)
        D.text(c, "MESSAGES · CALLS", th.label, 22, th.accent, 160, 200, ek * e_out, tracking=0.16)
        me, other = upper(p.get("me") or ""), upper(p.get("other") or "")
        ms = K.fit(me, th.display, 760, 96, 44)
        D.text(c, me, th.display, ms, th.ink, 160, 250, A.ease(t, 0.12, A.FAST) * e_out)
        yb = 250 + D.lead(th.display, int(ms * 1.25))
        if other:
            D.text(c, "AND", th.label, 22, th.muted, 162, yb + 6, A.ease(t, 0.2, A.FAST) * e_out, tracking=0.16)
            os_ = K.fit(other, th.display, 760, 96, 44)
            D.text(c, other, th.display, os_, th.ink, 160, yb + 46, A.ease(t, 0.25, A.FAST) * e_out)
            yb += 46 + D.lead(th.display, int(os_ * 1.25))
        if p.get("date"):
            D.text(c, upper(p["date"]), th.label, 22, th.muted, 162, yb + 20, A.ease(t, 0.3, A.FAST) * e_out, tracking=0.1)
        # the phone: a plain device, no platform marks
        ep = A.ease(t, 0.0, 0.45, A.out_quint)
        px, py = self.PX + 60 * (1 - ep), self.PY
        D.blit(c, _panel(self.PW, self.PH, 54, th.c("bg2"), th.c("muted", 90), 3), px, py, ep * e_out)
        D.blit(c, _panel(150, 10, 5, th.c("muted", 110)), px + self.PW / 2 - 75, py + 26, ep * e_out)
        hs = K.fit(other or me, th.heading, self.PW - 120, 30, 20)
        D.text(c, (other or me).title(), th.heading, hs, th.ink, px + self.PW / 2, py + 62, ep * e_out, anchor="c")
        D.rect(c, px + 30, py + 122, px + self.PW - 30, py + 123, th.ink, 0.15 * ep * e_out)
        y = py + 150
        lay = self._layout()
        # v0.5.1 a thread longer than the screen scrolls up as each message comes in, like a phone (never past its glass)
        bottom = py + self.PH - 34
        shown = sum((e["h"] + e["foot"] + 18) * A.out_cubic(min(1.0, A.prog(t, e["t"], A.FAST) * 1.5)) for e in lay)
        scroll = max(0.0, y + shown - 18 - bottom)
        clip = (px, py + 128, px + self.PW, bottom + 16) if scroll > 0 or y + sum(e["h"] + e["foot"] + 18 for e in lay) - 18 > bottom else None
        y -= scroll
        for e in lay:
            ee = A.prog(t, e["t"], A.FAST)
            if ee <= 0:
                y += e["h"] + e["foot"] + 18
                continue
            s = A.out_back(ee, 1.3)
            if e["kind"] == "text":
                right = e["side"] == "right"
                bx = px + (self.PW - 40 - e["w"] if right else 40)
                fill = th.c("accent") if right else th.c("bg", 255)
                D.blit(c, _panel(e["w"], e["h"], 26, fill), bx, y + 14 * (1 - s), min(1, ee * 2) * e_out, clip=clip)
                ink = "#FFFFFF" if right else th.ink
                for j, ln in enumerate(e["lines"]):
                    D.text(c, ln, th.body, e["size"], ink, bx + 22, y + 13 + j * e["lh"] + 14 * (1 - s), min(1, ee * 2) * e_out, clip=clip)
                if e["time"]:
                    D.text(c, e["time"], th.label, 16, th.muted, bx + (e["w"] - 6 if right else 6), y + e["h"] + 8,
                           A.ease(t, e["t"] + 0.2, A.FAST) * e_out, anchor="r" if right else "l", tracking=0.08, clip=clip)
            else:
                line = _call_line(e)
                ls = K.fit(line, th.label, self.PW - 140, 18, 13, 0.1)
                w = D.measure(line, th.label, ls, 0.1)[0] + 70
                cx = px + self.PW / 2
                D.blit(c, _panel(int(w), 40, 20, th.c("bg"), th.c("accent2" if e["kind"] == "missed" else "muted", 160), 2), cx - w / 2, y, min(1, ee * 2) * e_out, clip=clip)
                D.blit(c, D.disc(14, th.c("accent2" if e["kind"] == "missed" else "accent")), cx - w / 2 + 20, y + 13, min(1, ee * 2) * e_out, clip=clip)
                D.text(c, line, th.label, ls, th.ink, cx - w / 2 + 46, y + _mid(th.label, ls, 40),
                       min(1, ee * 2) * e_out, tracking=0.1, clip=clip)
            y += e["h"] + e["foot"] + 18


# ============================================================ 10. DISTANCE AND TIME WINDOW

DIST = rf"(?P<num>\d[\d,]*(?:\.\d+)?|{K.NUMW})[- ](?P<unit>miles?|kilomet(?:er|re)s?|km|blocks?)\b"
PLACE = r"(?:the\s+|her\s+|his\s+|their\s+|a\s+)?(?:[\w'’-]+\s+){0,4}?[\w'’-]+"
TRAVEL = (rf"\b(?:(?:about|around|roughly|nearly|almost|just over|just under|under|over|less than|more than)\s+)?(?:an?\s+)?(?:an?|{K.NUMW}|\d+)"
          rf"[- ](?:minute|hour)s?(?:[- ]long)?\s+(?:drive|walk|ride|trip|journey|flight|bus ride|train ride)\b")


@K.safe
def detect_distance(story, a, b):
    sents = story.sentences[a:b]
    txt = " ".join(s.text for s in sents)
    dm = re.search(DIST, txt)
    if not dm or (K.number(dm.group("num")) or 0) <= 0:
        return None
    s_of = next(s for s in sents if dm.group(0) in s.text)
    pa = pb = None
    m = re.search(rf"\bfrom\s+(?P<a>{PLACE})\s+to\s+(?P<b>{PLACE})(?=\s+(?:is|was|are|were|takes|took|would)\b|,|\.|\s+in\b)", s_of.text)
    if m:
        pa, pb = m.group("a"), m.group("b")
    if not pa:
        m = re.search(rf"\bbetween\s+(?P<a>{PLACE})\s+and\s+(?P<b>{PLACE})(?=\s+(?:is|was)\b|,|\.)", s_of.text)
        if m:
            pa, pb = m.group("a"), m.group("b")
    if not pa:
        m = re.search(rf"(?P<a>(?:[Tt]he|[Hh]er|[Hh]is|[Tt]heir)\s+(?:[\w'’-]+\s+){{0,2}}?[\w'’-]+|[A-Z][\w'’-]+(?:\s[A-Z][\w'’-]+){{0,2}})\s+(?:is|was|lies|sits)\s+(?:about\s+|roughly\s+|nearly\s+|only\s+|just\s+)?"
                      rf"{DIST}\s+(?:away\s+)?from\s+(?P<b>{PLACE})(?=,|\.|\s+(?:and|but)\b)", s_of.text)
        if m:
            pa, pb = m.group("a").strip(), m.group("b")
    if not pa or not pb or pa.lower() == pb.lower():
        return None
    tm = re.search(TRAVEL, txt, re.I)
    clocks = [clock(x.group(1), x.group(2)) for x in re.finditer(CLOCK, txt)]
    window = clocks[:2] if len(clocks) >= 2 and clocks[0] != clocks[1] else []
    gap = gap_text(*window) if window else None
    if window and not gap:
        window = []
    unit = dm.group("unit").lower()
    unit = "MILES" if unit.startswith("mile") else "KM" if unit in ("km",) or unit.startswith("kilomet") else "BLOCKS"
    if K.number(dm.group("num")) == 1:
        unit = unit.rstrip("S") if unit != "KM" else unit
    payload = {"a": pa.strip(), "b": pb.strip(), "num": dm.group("num"), "value": K.number(dm.group("num")), "unit": unit,
               "dist_phrase": dm.group(0), "travel": tm.group(0).strip() if tm else "", "window": window, "gap": gap or "",
               "a_phrase": pa.strip()[:24], "b_phrase": pb.strip()[:24]}
    score = 0.74 + (0.08 if tm else 0) + (0.1 if window else 0)
    return min(0.96, score), payload, [f"{pa} → {pb}: {dm.group(0)}" + (f", window {gap}" if gap else "")]


class DistanceGraphic(Graphic):
    A_XY, B_XY = (380, 640), (1540, 640)

    def build(self):
        p = self.p
        self.ka, _ = self.assets.find(place=p["a"])
        self.kb, _ = self.assets.find(place=p["b"])
        self.ta = max(0.3, self.at(p["a_phrase"], default=0.5))
        self.tb = max(self.ta + 0.5, self.at(p["b_phrase"], default=self.ta + 0.8))
        self.td = max(self.tb + 0.2, self.at(p["dist_phrase"], default=self.tb + 0.5))
        self.tt = max(self.td + 0.4, self.at(p["travel"], default=self.td + 0.8)) if p.get("travel") else None
        w0 = self.at(p["window"][0].split()[0], default=None) if p.get("window") else None
        self.tw = max(self.td + 0.6, w0 if w0 is not None else self.td + 1.2) if p.get("window") else None
        self.cue(0.0, "scan-2", -12, "map in")
        self.cue(self.ta, "phone-pin", -8, "point A")
        self.cue(self.tb - 0.1, "whoosh-dir-r", -10, "route")
        self.cue(self.tb + 0.45, "phone-pin", -8, "point B")
        self.cue(self.td, "ticker-1", -11, "distance counts")
        if self.tw is not None:
            self.cue(self.tw, "tick-seq-1", -12, "time window")
        self.cue(self.out, "rwhoosh-2", -10, "out")

    def _pin(self, c, xy, key, label, sub, t0, t):
        th = self.th
        e = A.prog(t, t0, A.SNAP * 2)
        if e <= 0:
            return
        x, y = xy
        s = A.out_back(e, 1.6)
        r = 92 if key else 26
        d = max(2, int(2 * r * s))
        if key:
            img = K.circle_photo(D.photo(self.assets.path(key), 2 * r, 2 * r, focus=(0.5, 0.5), sat=0.85))
            if s != 1:
                img = img.resize((d, d), Image.BICUBIC)
            D.blit(c, D.disc(d + 10, th.c("accent")), x - d / 2 - 5, y - d / 2 - 5, _e_out(self, t))
            D.blit(c, img, x - d / 2, y - d / 2, _e_out(self, t))
        else:
            D.blit(c, D.disc(d, th.c("bg"), th.c("accent"), 8), x - d / 2, y - d / 2, _e_out(self, t))
            pu = A.pulse(t, t0 + 0.2, 1.4)
            rd = int(52 + 60 * pu)
            D.blit(c, D.disc(rd, (0, 0, 0, 0), th.c("accent", int(200 * (1 - pu))), 3), x - rd / 2, y - rd / 2, _e_out(self, t))
        el = A.ease(t, t0 + 0.1, A.FAST)
        ly = y + (r + 34)
        D.text(c, sub, th.label, 18, th.accent, x, ly, el * _e_out(self, t), anchor="c", tracking=0.18)
        size, lines = K.fit_block(label, th.heading, 520, 40, 24, 2, 2, floor=16)
        lh = D.lead(th.heading, int(size * 1.2))
        for j, ln in enumerate(lines):
            D.text(c, ln, th.heading, size, th.ink, x, ly + D.lead(th.label, 34) + j * lh, el * _e_out(self, t), anchor="c")
        if key:  # on the outer side of the photo: never on the route or the labels
            cr = self.assets.credit(key)
            if cr:
                outer = x < D.W / 2
                cw = D.measure(cr, "mono", 12)[0]
                cx = max(24 + cw, x - r - 18) if outer else min(D.W - 24 - cw, x + r + 18)
                D.text(c, cr, "mono", 12, th.muted, cx, y + r - 20, el * _e_out(self, t), anchor="r" if outer else "l")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        D.blit(c, TC._grid(th.c("accent", 16), 60), 0, 0, A.ease(t, 0, 0.4) * e_out)
        ek = A.ease(t, 0.05, A.FAST)
        D.text(c, "DISTANCE", th.label, 22, th.accent, 120, 96, ek * e_out, tracking=0.18)
        D.text(c, "SCHEMATIC — NOT TO SCALE", th.label, 16, th.muted, 1800, 100, ek * e_out * 0.85, anchor="r", tracking=0.12)
        ka, kb = self.ka, self.kb
        ra, rb = (92 if ka else 26), (92 if kb else 26)
        a0 = (self.A_XY[0], self.A_XY[1] - ra - 6)
        b0 = (self.B_XY[0], self.B_XY[1] - rb - 6)
        pts = K.curve(a0, b0, -0.36, 48)
        pr = A.ease(t, self.tb - 0.1, 0.6, A.out_quint)
        if pr > 0:
            done, part = D.path_point(pts, pr)
            # the route: dashes along the drawn part
            for i in range(0, len(part) - 1, 2):
                D.polyline(c, [part[i], part[i + 1]], th.accent2, 6, e_out, pad=4)
            D.blit(c, D.disc(20, th.c("accent2")), done[0] - 10, done[1] - 10, e_out)
        self._pin(c, self.A_XY, ka, p["a"].upper(), "POINT A", self.ta, t)
        self._pin(c, self.B_XY, kb, p["b"].upper(), "POINT B", self.tb + 0.45, t)
        # the distance, counted to the narration's figure
        ed = A.ease(t, self.td, 0.9, A.out_cubic)
        if ed > 0:
            v = p["value"] or 0
            shown = p["num"] if ed >= 0.999 else (f"{v * ed:.1f}" if v != int(v) else f"{int(round(v * ed)):,}")
            num_txt = shown if not p["num"].isalpha() or ed >= 0.999 else shown
            D.text(c, num_txt.upper(), th.display, 150, th.ink, 960, 330, min(1, ed * 3) * e_out, anchor="c")
            D.text(c, p["unit"], th.label, 26, th.accent2, 960, 530, min(1, ed * 3) * e_out, anchor="c", tracking=0.3)
        if self.tt is not None:
            et = A.ease(t, self.tt, A.FAST)
            tv = upper(p["travel"])
            ts = K.fit(tv, th.body, 760, 30, 20)
            D.text(c, tv, th.body, ts, th.muted, 960, 584, et * e_out, anchor="c")
        # the window between the two clock times the narration names
        if self.tw is not None:
            ew = A.ease(t, self.tw, 0.8, A.out_cubic)
            if ew > 0:
                x0, x1, yb = 380, 1540, 970
                D.rect(c, x0, yb, x1, yb + 6, th.muted, 0.35 * e_out)
                D.rect(c, x0, yb, x0 + (x1 - x0) * ew, yb + 6, th.accent, e_out)
                for xx, lab in ((x0, p["window"][0]), (x1, p["window"][1])):
                    D.rect(c, xx - 2, yb - 14, xx + 2, yb + 20, th.ink, e_out)
                    D.text(c, lab, th.label, 22, th.ink, xx, yb - 52, min(1, ew * 3) * e_out, anchor="c", tracking=0.08)
                D.text(c, p["gap"], th.label, 22, th.accent, 960, yb - 52, A.ease(t, self.tw + 0.6, A.FAST) * e_out, anchor="c", tracking=0.14)


# ============================================================ 11. FINANCIAL TRAIL

MONEY = r"(?:[$£€₦]\s?\d[\d,]*(?:\.\d+)?(?:\s*(?:million|billion|thousand))?|\d[\d,]*(?:\.\d+)?\s+(?:million\s+|thousand\s+)?(?:dollars|pounds|euros))"
FIN = [(r"\b(?:life\s+)?insurance\s+polic(?:y|ies)\b|\binsurance\b|\bpolicy\b", "policy"),
       (r"\btransferred\b|\btransfers?\b|\bwired\b|\bmoved\b", "transfer"),
       (r"\bwithdrew\b|\bwithdrawn\b|\bwithdrawals?\b|\bcashed\b", "withdrawal"),
       (r"\bdeposited\b|\bdeposits?\b", "transfer"),
       (r"\bpayout\b|\bpaid out\b|\bcollected\b|\bclaim\b", "payout"),
       (r"\bloans?\b", "debt"), (r"\bdebts?\b", "debt"), (r"\bmortgage\b", "debt"), (r"\bowed\b", "debt"), (r"\bbehind on\b", "debt"),
       (r"\bembezzl\w+|\bstole\b|\bsiphoned\b|\bmissing from\b", "missing"),
       (r"\binheritance\b|\binherit\w*|\bestate\b|\bwill\b", "estate")]
NOT_FIN = re.compile(r"\b(?:bail|bond|fine[ds]?|restitution|reward|settlement|ticket|ransom)\b", re.I)


@K.safe
def detect_money(story, a, b):
    sents = story.sentences[a:b]
    items = []
    for s in sents:
        if NOT_FIN.search(s.text):
            continue
        for m in re.finditer(MONEY, s.text):
            near = s.text[max(0, m.start() - 70): m.end() + 70]
            kind = label = None
            for pat, k in FIN:
                fm = re.search(pat, near, re.I)
                if fm:
                    kind, label = k, fm.group(0)
                    break
            if not kind:
                continue
            item = {"amount": m.group(0).replace(" ", "") if m.group(0)[0] in "$£€₦" else m.group(0), "kind": kind, "label": upper(label),
                    "phrase": m.group(0), "date": _sentence_date(story, s), "detail": ""}
            fm = re.search(r"\bfrom\s+(.{3,40}?)\s+to\s+(.{3,40}?)(?=[,.;]|$)", s.text[m.end():])
            if fm:
                item["detail"] = f"{upper(fm.group(1))} → {upper(fm.group(2))}"
            elif kind == "debt":
                dm = re.match(r"\s+((?:behind on|owed on|owed to|in|on|for)\s+[^,.;]{3,40})", s.text[m.end():])
                item["detail"] = upper(dm.group(1)) if dm else ""
            bm = re.search(rf"\bnamed\s+(?P<who>himself|herself|{NAME}|her \w+|his \w+)\s+(?:as\s+)?(?:the\s+)?(?:sole\s+|primary\s+|only\s+)?beneficiary", s.text)
            if bm and kind == "policy":
                who = bm.group("who")
                if who in ("himself", "herself"):
                    sub = re.match(rf"(?:(?:In|On|By)\s+[^,]+,\s+)?(?P<n>{NAME})\s", s.text)
                    who = sub.group("n") if sub and sub.group("n") in story.people else ""
                item["beneficiary"] = upper(who) if who else ""
                item["ben_phrase"] = bm.group(0)[:24]
            items.append(item)
    if len(items) < 2:
        return None
    items = items[:4]
    people = [n for s in sents for n in s.people]
    subject = max(set(people), key=people.count) if people else ""
    if subject == story.subject:
        subject = ""
    payload = {"items": items, "who": subject}
    score = 0.66 + 0.08 * len(items) + (0.06 if any(i["kind"] == "policy" for i in items) else 0)
    return min(0.97, score), payload, [f"money trail: {[i['kind'] for i in items]}"]


def _amount_at(amount, e):
    """The narration's amount, counted up (the figure itself once landed)."""
    if e >= 0.999:
        return amount
    m = re.search(r"\d[\d,]*(?:\.\d+)?", amount)
    if not m:
        return amount
    v = float(m.group(0).replace(",", ""))
    cur = v * e
    s = f"{cur:,.2f}" if "." in m.group(0) else f"{int(round(cur)):,}"
    return amount[:m.start()] + s + amount[m.end():]


class MoneyGraphic(Graphic):
    def build(self):
        self.rows = []
        last = 0.3
        for it in self.p["items"]:
            t0 = self.at(it["phrase"], default=None)
            t0 = max(last + 0.4, (t0 - 0.1) if t0 is not None else last + 1.0)
            tb = None
            if it.get("ben_phrase"):
                tb = max(t0 + 0.5, self.at(it["ben_phrase"], default=t0 + 0.9))
            self.rows.append(dict(it, t=t0, tb=tb))
            last = t0
        self.cue(0.0, "doc-1", -8, "ledger in")
        for r in self.rows:
            self.cue(r["t"], "ticker-2", -12, "amount")
            self.cue(r["t"] + 0.7, "click-mech-2", -9, "amount lands")
            if r["tb"] is not None and r.get("beneficiary"):
                self.cue(r["tb"], "pop-soft-2", -9, "beneficiary")
        self.cue(self.out, "rwhoosh-3", -9, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = _e_out(self, t)
        x0, x1 = 230, 1760
        ek = A.ease(t, 0.05, A.FAST)
        D.text(c, "FINANCIAL TRAIL", th.label, 22, th.accent, x0, 110, ek * e_out, tracking=0.2)
        if p.get("who"):
            ws = K.fit(upper(p["who"]), th.display, x1 - x0, 92, 48)
            D.text(c, upper(p["who"]), th.display, ws, th.ink, x0, 150 + (92 - ws) * 0.5, e_out,
                   clip=(x0, 130, x0 + (x1 - x0) * A.ease(t, 0.12, 0.4) + 4, 290))
        top = 300 if p.get("who") else 200
        # column heads
        eh = A.ease(t, 0.2, A.FAST)
        D.text(c, "DATE", th.label, 16, th.muted, x0, top, eh * e_out, tracking=0.16)
        D.text(c, "ENTRY", th.label, 16, th.muted, x0 + 380, top, eh * e_out, tracking=0.16)
        D.text(c, "AMOUNT", th.label, 16, th.muted, x1, top, eh * e_out, anchor="r", tracking=0.16)
        D.rect(c, x0, top + 34, x0 + (x1 - x0) * A.ease(t, 0.2, 0.5), top + 36, th.ink, 0.6 * e_out)
        y = top + 60
        dots = []
        n = len(self.rows)
        row_h = min(170, int((D.H - 70 - y) / max(1, n)))
        for r in self.rows:
            er = A.ease(t, r["t"], A.FAST)
            dots.append((150, y + 34, r["t"]))
            if er > 0:
                if r["date"]:
                    dsz = K.fit(upper(r["date"]), th.label, 340, 20, 14, 0.06, lines=2)
                    for j, ln in enumerate(D.wrap(upper(r["date"]), th.label, dsz, 340, 0.06)[:2]):
                        D.text(c, ln, th.label, dsz, th.ink, x0, y + 18 + j * D.lead(th.label, int(dsz * 1.35)), er * e_out, tracking=0.06)
                ls = K.fit(r["label"], th.heading, 640, 38, 22)
                asz = K.fit(r["amount"], th.display, 520, 72, 40)
                if D.measure(r["amount"], th.display, asz)[0] > 520:  # v0.5.1 a longer amount (your own): smaller
                    asz = K.fit(r["amount"], th.display, 520, 40, 20)
                room = int(x1 - D.measure(r["amount"], th.display, asz)[0] - 40 - (x0 + 380))
                if D.measure(r["label"], th.heading, ls)[0] <= room:
                    D.text(c, r["label"], th.heading, ls, th.ink, x0 + 380 + 30 * (1 - er), y + 8, er * e_out)
                    sub_y = y + 8 + D.lead(th.heading, int(ls * 1.3))
                else:  # v0.5.1 an entry that would run into its amount (your own words): wrapped before it
                    ls, lls = K.fit_block(r["label"], th.heading, max(200, room), 30, 18, 2, 3, floor=14)
                    for j, ln in enumerate(lls):
                        D.text(c, ln, th.heading, ls, th.ink, x0 + 380 + 30 * (1 - er), y + 8 + j * D.lead(th.heading, int(ls * 1.2)), er * e_out)
                    sub_y = y + 8 + D.lead(th.heading, int(ls * 1.2)) * len(lls) + 4
                if r.get("detail"):
                    ds = K.fit(r["detail"], th.body, min(640, max(200, room)), 20, 14)
                    D.text(c, r["detail"], th.body, ds, th.muted, x0 + 382, sub_y, A.ease(t, r["t"] + 0.25, A.FAST) * e_out)
                    sub_y += D.lead(th.body, 32)
                if r.get("beneficiary") and r["tb"] is not None:
                    eb = A.prog(t, r["tb"], A.SNAP)
                    if eb > 0:
                        lab = "BENEFICIARY · " + r["beneficiary"]
                        bs = K.fit(lab, th.label, 600, 16, 12, 0.12)
                        w = D.measure(lab, th.label, bs, 0.12)[0] + 32
                        D.blit(c, _panel(int(w), 34, 17, th.c("accent2", 30), th.c("accent2"), 2), x0 + 380, sub_y + 4, min(1, eb * 3) * e_out)
                        D.text(c, lab, th.label, bs, th.accent2, x0 + 396, sub_y + 4 + _mid(th.label, bs, 34),
                               min(1, eb * 3) * e_out, tracking=0.12)
                ea = A.ease(t, r["t"], 0.7, A.out_cubic)
                amt = _amount_at(r["amount"], ea)
                D.text(c, amt, th.display, asz, th.accent if r["kind"] != "debt" else th.accent2, x1, y + 2, er * e_out, anchor="r")
                D.rect(c, x0, y + row_h - 14, x0 + (x1 - x0) * er, y + row_h - 13, th.ink, 0.18 * e_out)
            y += row_h
        # the trail: one line through the entries, each dot as its sum is read
        for i, (x, yy, t0) in enumerate(dots):
            if i:
                pr = A.ease(t, t0 - 0.2, 0.4)
                if pr > 0:
                    py = dots[i - 1][1]
                    D.rect(c, x - 2, py, x + 2, py + (yy - py) * pr, th.accent, e_out)
            ed = A.prog(t, t0, A.SNAP)
            if ed > 0:
                s = A.out_back(ed, 1.8)
                d = max(2, int(26 * s))
                D.blit(c, D.disc(d, th.c("bg"), th.c("accent"), 5), x - d / 2, yy - d / 2, e_out)


# ============================================================ registration

THEMES = {
    "dossier": Theme("dossier", bg="#121110", bg2="#1C1A17", ink="#F3EEE4", muted="#A0988A", accent="#D9A441", accent2="#E0533D",
                     display="oswald", heading="oswald-md", body="inter-bold", label="inter-bold"),
    "transcript": Theme("transcript", bg="#07080A", bg2="#111317", ink="#F5F5F2", muted="#8E939D", accent="#FF453A", accent2="#F2C14E",
                        display="caladea", heading="inter-bold", body="caladea", label="mono"),
    "messages": Theme("messages", bg="#0D1016", bg2="#171C25", ink="#F2F4F8", muted="#939CAE", accent="#2F7CF6", accent2="#FF6B5E",
                      display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
    "distance": Theme("distance", bg="#0A0F0D", bg2="#111915", ink="#EEF4F0", muted="#88A296", accent="#4FD18B", accent2="#F2B33D",
                      display="oswald", heading="oswald-md", body="dm-sans", label="mono"),
    "money": Theme("money", bg="#F1EEE6", bg2="#E5E0D4", ink="#151511", muted="#625E56", accent="#1E6B45", accent2="#A3262A",
                   display="caladea", heading="inter-bold", body="dm-sans", label="mono"),
}

_set = TC._set
_TYPE = {"size": (0.85, 1.15)}
LOOKS = {
    "dossier": {"palettes": [
        ("A", "Charcoal & manila", None),
        ("B", "Navy & amber", _set("#0B1120", "#121A2E", "#F4F1EA", "#8E9AB3", "#F2B33D", "#FF6A55")),
        ("C", "Graphite & red", _set("#101214", "#1A1D21", "#F2F2F0", "#8A9099", "#E5484D", "#F2B33D"))],
        **_TYPE, "fonts": ("sans", "serif", "geometric"), "mirror": "Photo on the right", "place": True,
        "present": {"prefer": "own", "why": "a person file: a portrait and the facts beside it"}},
    "transcript": {"palettes": [
        ("A", "Black & record red", None),
        ("B", "Navy & amber", _set("#0A0F1A", "#121A28", "#F4F1EA", "#8E9AB3", "#F2B33D", "#6CA6FF")),
        ("C", "Black & teal", _set("#060909", "#0F1515", "#EEF5F3", "#86A09A", "#2BC4B4", "#F2C14E"))],
        **_TYPE, "fonts": ("serif", "sans", "condensed"), "place": True,
        "present": {"prefer": "own", "lock": True, "why": "the line and its waveform need a quiet dark screen"}},
    "messages": {"palettes": [
        ("A", "Night & blue", None),
        ("B", "Graphite & green", _set("#0E1110", "#181D1B", "#F1F5F3", "#8FA199", "#1F8A4C", "#FF6B5E")),
        ("C", "Black & violet", _set("#0C0B10", "#17151E", "#F3F1F8", "#9A94AC", "#7B5CF0", "#FF6B5E"))],
        "on_accent": ("#FFFFFF",),  # sent messages are white on the accent
        **_TYPE, "fonts": ("sans", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "a phone thread beside the names"}},
    "distance": {"palettes": [
        ("A", "Map green & amber", None),
        ("B", "Navy & cyan", _set("#0A1020", "#121A2E", "#F0F4FA", "#8E9AB3", "#4CC3F0", "#F2B33D")),
        ("C", "Charcoal & red", _set("#111214", "#1A1C1F", "#F2F2F0", "#8C9097", "#E5484D", "#F2C14E"))],
        **_TYPE, "fonts": ("condensed", "sans", "geometric"), "place": True,
        "present": {"prefer": "own", "why": "a schematic route across the whole width"}},
    "money": {"palettes": [
        ("A", "Ledger paper & green", None),
        ("B", "Cool paper & navy", _set("#ECEEF0", "#E1E4E8", "#121417", "#5F6670", "#1F3A68", "#A3262A")),
        ("C", "Cream & oxblood", _set("#EFE9DC", "#E6DFCF", "#16130F", "#6E665A", "#8E1B1B", "#1E5B3A")),
        ("D", "Dark ledger", _set("#10130F", "#191D17", "#EEF2EA", "#8F9A8A", "#4FBF7F", "#F07B6E"))],
        **_TYPE, "fonts": ("condensed", "sans", "mono"), "place": True, "dim": 0.75,
        "present": {"prefer": "own", "why": "a ledger of sums and dates"}},
}


def slots_dossier(p):
    return [TC._person(p["name"], f"Photo of {p['name']} (person file)")] if p.get("name") else []


def slots_distance(p):
    return [{"key": "place:" + p[k], "kind": "place", "value": p[k], "label": f"Photo of {p[k]} (point {k.upper()})"} for k in ("a", "b") if p.get(k)]


def slots_none(p):
    return []


def add_to(coll):
    coll.add(Category("dossier", "Person File", THEMES["dossier"], detect_dossier, DossierGraphic, max_window=3, min_window=1,
                      slots=slots_dossier, about="A person the case turns on: age, relationship to the victim, occupation and their status.",
                      looks=LOOKS["dossier"]))
    coll.add(Category("transcript", "Call / Recording", THEMES["transcript"], detect_transcript, TranscriptGraphic, max_window=2, min_window=1,
                      slots=slots_none, about="A line from a 911 call, voicemail, interview or testimony, quoted word for word, lit as it is read.",
                      looks=LOOKS["transcript"]))
    coll.add(Category("messages", "Messages and Calls", THEMES["messages"], detect_messages, MessagesGraphic, max_window=3, min_window=1,
                      slots=slots_none, about="Two or more timestamped texts or calls between people, as a phone thread.", looks=LOOKS["messages"]))
    coll.add(Category("distance", "Distance and Time Window", THEMES["distance"], detect_distance, DistanceGraphic, max_window=2, min_window=1,
                      slots=slots_distance, about="Point A to point B: the distance, travel time and the window between two clock times.",
                      looks=LOOKS["distance"]))
    coll.add(Category("money", "Financial Trail", THEMES["money"], detect_money, MoneyGraphic, max_window=3, min_window=1,
                      slots=slots_none, about="Insurance policies, transfers, withdrawals and debts: each sum, its date and the beneficiary.",
                      looks=LOOKS["money"]))


if "dossier" not in REGISTRY["truecrime"].categories:  # once, whichever of the two modules is imported first
    add_to(REGISTRY["truecrime"])
