"""v0.4.96 Seven clean true-crime graphics, added to the true-crime collection (truecrime.TrueCrime calls `add_to`).

The look follows the producer's reference ("More Motion Graphics Sample.mp4", studied frame by frame and redrawn
here in code: nothing of the video itself is used): a deep navy screen, one quiet heading, white type, a gold or teal
accent bar, items that slide in one after another exactly when they are spoken, a word-by-word typewriter for
quotes, earlier lines dimming as the next one is read, and a thin progress line along the bottom.

  keyfact    Key fact            one short, striking fact the narration counts ("two accounts", "seventeen wounds"),
                                 in large type with a rule drawn under it, the lead-in above and a short follow-up below
  steps      Sequence of events  three or four short consecutive statements; each lights as it is read, the earlier
                                 ones dim
  listing    Numbered list       one sentence that lists three to five things ("three items were reviewed: ..."),
                                 numbered cards sliding in as each is named
  quote      Statement excerpt   a quoted statement attributed to someone (not a call or recording: that is the
                                 transcript's), typed out word by word in time with the narration
  relations  Relationship map    two or more people tied to one person by the narration ("her husband, Mark Hale"),
                                 a node for each and a line drawn as each relationship is said
  location   Location            one named place the story turns on (found, last seen, lived), a pin dropping on a
                                 schematic grid (never a real map) and the place typed beside it
  evidence   Evidence detail     a piece of physical evidence and what it showed ("DNA on the glove matched ..."),
                                 an evidence card with the finding marked as it is spoken

Same rules as the other true-crime graphics: every word on screen is the narration's own (cut from its sentences,
never written for it) or one of the graphic's fixed labels; nothing is counted or worked out that the narration does
not say; photos only from the project.
"""
from __future__ import annotations

import math
import re

from PIL import Image

from .. import anim as A
from .. import draw as D
from ..core import Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import truecrime as TC

NAME = r"[A-Z][\w'’.-]+(?:\s+[A-Z][\w'’.-]+){0,2}"
QUOTE = r"[“\"]([^”\"]{6,320})[”\"]"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")


def _clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _cap(s, n):
    s = _clean(s).rstrip(".,;:")
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _first_upper(s):
    return s[:1].upper() + s[1:] if s else s


def _sentences(story, a, b):
    return story.sentences[a:b]


# ---------------------------------------------------------------- the shared look

def _progress(g, c, t):
    """The thin progress line along the bottom (the reference's pacing line): it fills over the graphic's time."""
    th = g.th
    a = A.ease(t, 0.0, 0.3) * K.e_out(g, t)
    D.rect(c, 120, 1004, 1800, 1006, th.muted, 0.22 * a)
    p = A.clamp(t / max(0.5, g.out))
    D.rect(c, 120, 1003, 120 + 1680 * p, 1007, th.accent, 0.9 * a)


def _heading(g, c, t, text, y=126, size=46, x=150):
    """The quiet heading top left (white, medium weight), sliding up into place."""
    if not text:
        return
    e = A.ease(t, 0.05, A.FAST)
    s = K.fit(text, g.th.heading, 1600, size, 28)
    D.text(c, text, g.th.heading, s, g.th.ink, x, y + 14 * (1 - e), e * K.e_out(g, t))


def _kicker(g, c, t, text, x=150, y=88, color=None, anchor="l", t0=0.05):
    if not text:
        return
    e = A.ease(t, t0, A.FAST)
    D.text(c, text.upper(), g.th.label, 22, color or g.th.accent, x, y, e * K.e_out(g, t), tracking=0.16, anchor=anchor)


_SPR = {}


def _panel(w, h, r, fill, border=None, bw=0):
    w, h = int(w), int(h)
    key = (w, h, r, fill, border, bw)
    if key not in _SPR:
        _SPR[key] = D.rounded(int(w), int(h), r, fill, border, bw)
        if len(_SPR) > 256:
            _SPR.pop(next(iter(_SPR)))
    return _SPR[key]


def _words_between(g, a, b):
    """The timeline's words from char a to b of the narration (the words of one phrase as they are spoken)."""
    return [w for w in g.tl.words if w.a >= a - 1 and w.b <= b + 1]


def _typed(g, text, hit, t):
    """How much of `text` is typed at time t: word by word in time with the narration (each word typed over the
    time it is spoken), or evenly over the phrase when its words cannot be matched one to one."""
    if not hit:
        return text
    t0, t1, a, b = hit
    words = _words_between(g, a, b)
    parts = text.split(" ")
    if len(words) != len(parts):
        return A.typed_until(text, t, t0, max(t0 + 0.3, t1))
    out, pos = [], 0
    for w, part in zip(words, parts):
        if t < w.start:
            break
        k = len(part) if t >= w.end else max(1, int(round(len(part) * A.clamp((t - w.start) / max(0.04, w.end - w.start)))))
        out.append(part[:k])
        if k < len(part):
            break
        pos += 1
    return " ".join(out)


# ============================================================ 12. KEY FACT

COUNT_NOUN = (r"(?:accounts?|versions?|statements?|wounds?|stab wounds|gunshot wounds|shots|bullets|rounds|witnesses|suspects|"
              r"victims|bodies|calls|messages|texts|times|people|children|"
              r"counts|charges|cars|vehicles|miles|feet|doors|windows|rooms|weapons|guns|knives|names|letters|items|"
              r"pieces of evidence|samples|prints|fingerprints|cameras|phones)")
KEY_RE = re.compile(rf"\b(?P<fact>(?:(?:only|just|exactly|at least|more than)\s+)?(?P<n>{K.NUMW}|a single|one)\s+"
                    rf"(?:[a-z]+(?:-[a-z]+)?\s+)?{COUNT_NOUN})\b")
KEY_VERB = r"\b(?:identified|found|revealed|counted|recovered|heard|fired|uncovered|confirmed|recorded|documented|listed|showed)\b"


@K.safe
def detect_keyfact(story, a, b):
    s = story.sentences[a]
    words = s.text.split()
    if s.question or len(words) > 14 or "$" in s.text or re.search(QUOTE, s.text):
        return None
    m = KEY_RE.search(s.text)
    if not m:
        return None
    fact = m.group("fact")
    after = s.text[m.end():]
    if re.match(r"\s+(?:later|earlier|after|before|ago|old|apart|away|long)\b", after) or re.search(r"\byears? old\b", s.text):
        return None  # a stretch of time or an age: the timeline's and the person file's
    before = s.text[:m.start()].strip(" ,")
    lead = before.split()
    if not 1 <= len(lead) <= 7 or not re.search(KEY_VERB, before, re.I):
        return None
    if re.search(r"\b(?:" + "|".join(MONTHS) + r")\b|\d{1,2}:\d{2}", s.text):
        return None
    sub = ""
    if b > a + 1:
        nxt = story.sentences[a + 1]
        if nxt.chapter == s.chapter and len(nxt.text.split()) <= 10 and not nxt.question and not re.search(QUOTE, nxt.text):
            sub = nxt.text.strip()
        else:
            return None
    tail = _clean(after).strip(" .,;:")
    payload = {"kicker": before, "fact": fact, "tail": tail if len(tail.split()) <= 5 else "", "sub": sub}
    score = 0.7 + (0.08 if re.search(r"\b(?:identified|found|revealed|recovered|counted|uncovered|confirmed)\b", before, re.I) else 0) \
        + (0.05 if sub else 0) + (0.03 if K.number(m.group("n")) and K.number(m.group("n")) >= 2 else 0)
    return min(0.88, score), payload, [f"a counted fact: \u201c{fact}\u201d"]


class KeyFactGraphic(Graphic):
    def build(self):
        p = self.p
        self.t_k = max(0.3, self.at(p["kicker"], default=0.5) - 0.05)
        self.t_f = max(self.t_k + 0.25, self.at(p["fact"], default=self.t_k + 0.8) - 0.04)
        self.t_s = max(self.t_f + 0.6, self.at(p["sub"], default=self.t_f + 1.2) - 0.05) if p.get("sub") else None
        self.cue(self.t_k, "click-muted-1", -16, "lead-in")
        self.cue(self.t_f, "thump-deep-2", -13, "the fact")
        self.cue(self.t_f + 0.18, "sweep-up-1", -18, "rule")
        if self.t_s:
            self.cue(self.t_s, "pop-soft-1", -17, "follow-up")
        self.cue(self.out, "rwhoosh-2", -14, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        eo = K.e_out(self, t)
        ek = A.ease(t, self.t_k, A.FAST)
        D.text(c, p["kicker"].upper(), th.label, 26, th.muted, 960, 388 + 10 * (1 - ek), ek * eo, tracking=0.14, anchor="c")
        fact = p["fact"].upper()
        size = K.fit(fact, th.display, 1500, 132, 60)
        ef = A.ease(t, self.t_f, 0.32, A.out_back) if t >= self.t_f else 0.0
        if ef > 0:
            sp = D.sprite(fact, th.display, size, D.col(th.ink))
            z = 0.92 + 0.08 * min(1.0, ef)
            w, h = max(1, int(sp.width * z)), max(1, int(sp.height * z))
            im = sp.resize((w, h), Image.LANCZOS) if z < 0.999 else sp
            D.blit(c, im, 960 - w / 2, 452 + (sp.height - h) / 2, min(1.0, ef) * eo)
        # the rule draws out from the centre under the fact
        er = A.ease(t, self.t_f + 0.16, 0.42)
        fw = D.measure(fact, th.display, size)[0]
        half = (fw / 2 + 12) * er
        y_rule = 452 + int(size * 1.12)
        D.rect(c, 960 - half, y_rule, 960 + half, y_rule + 5, th.accent2, eo)
        if p.get("tail"):
            et = A.ease(t, self.t_f + 0.3, A.FAST)
            D.text(c, p["tail"], th.body, 30, th.muted, 960, y_rule + 30, et * eo, anchor="c")
        if p.get("sub") and self.t_s:
            es = A.ease(t, self.t_s, A.FAST)
            ss = K.fit(p["sub"], th.body, 1400, 34, 24)
            D.text(c, p["sub"], th.body, ss, th.ink, 960, y_rule + (86 if p.get("tail") else 46) + 10 * (1 - es), es * eo * 0.92, anchor="c")
        _progress(self, c, t)


# ============================================================ 13. SEQUENCE OF EVENTS (steps)

SEQ = r"^(?:First|Then|Next|After that|Afterwards|Later|Soon|Finally|Eventually|Within (?:hours|days|minutes)|By (?:morning|nightfall|noon|evening|then)|Hours later|Days later|Minutes later|The next (?:day|morning|week))\b"
PAST = re.compile(r"\b(?:was|were|had)\s+\w+ed\b|\b\w{3,}ed\b|\b(?:went|came|took|left|ran|drove|found|saw|made|gave|told|held|sent|kept|began|brought|got|lost|fell|broke)\b")


@K.safe
def detect_steps(story, a, b):
    sents = _sentences(story, a, b)
    if len(sents) < 3:
        return None
    marks = 0
    for s in sents:
        n = len(s.text.split())
        if s.question or n > 10 or n < 3 or re.search(QUOTE, s.text) or s.text.rstrip().endswith(":"):
            return None
        if not PAST.search(s.text):
            return None
        if re.match(SEQ, s.text):
            marks += 1
    if marks < 2:
        return None
    items = [s.text.strip() for s in sents]
    title = story.chapter_of(sents[0]).title or ""
    payload = {"kicker": title if len(title) <= 40 else "", "items": items}
    score = 0.7 + 0.05 * min(3, marks) + (0.02 if len(sents) == 4 else 0)
    return min(0.88, score), payload, [f"{len(items)} short steps read one after another"]


class StepsGraphic(Graphic):
    def build(self):
        self.ts = K.said(self, self.p["items"], start=0.5, step=1.4, gap=0.35)
        for i, t0 in enumerate(self.ts):
            self.cue(t0, ("tick-1", "tick-2")[i % 2], -16, "step")
        self.cue(self.out, "rwhoosh-1", -14, "out")

    def draw(self, c, t):
        th = self.th
        eo = K.e_out(self, t)
        _kicker(self, c, t, self.p.get("kicker"))
        items = self.p["items"]
        size = min(K.fit(x, th.heading, 1500, 54, 30) for x in items)
        lh = int(size * 1.95)
        y0 = 540 - lh * len(items) // 2
        cur = max([i for i, t0 in enumerate(self.ts) if t >= t0] or [-1])
        for i, (txt, t0) in enumerate(zip(items, self.ts)):
            e = A.ease(t, t0, A.FAST)
            if e <= 0:
                continue
            nxt = self.ts[i + 1] if i + 1 < len(self.ts) else None
            dim = A.ease(t, nxt, 0.25) if nxt is not None and i < cur else 0.0
            y = y0 + i * lh + 18 * (1 - e)
            col = th.ink
            alpha = e * eo * (1.0 - 0.5 * dim)
            bar = th.accent2 if i == cur else th.muted
            D.rect(c, 150, y + 6, 156, y + int(size * 1.12), bar, e * eo * (1.0 if i == cur else 0.55))
            D.text(c, txt, th.heading, size, col if dim < 0.5 else th.muted, 184, y, alpha)
        _progress(self, c, t)


# ============================================================ 14. NUMBERED LIST (listing)

LIST_RE = re.compile(r"^(?P<head>[^:;“\"]{6,80}?)(?::\s*|\s+(?:including|were|are)\s+)(?P<items>[^:;“\"]+?)\.?$")


def _split_items(s):
    s = re.sub(r",?\s+and\s+(?=[^,]+$)", ", ", s.strip().rstrip("."))
    parts = [p.strip() for p in s.split(",") if p.strip()]
    return parts


@K.safe
def detect_listing(story, a, b):
    s = story.sentences[a]
    if s.question or re.search(QUOTE, s.text):
        return None
    m = LIST_RE.match(s.text.strip())
    if not m:
        return None
    items = _split_items(m.group("items"))
    if not 3 <= len(items) <= 5 or any(not 1 <= len(x.split()) <= 7 for x in items):
        return None
    head = m.group("head").strip()
    count = re.search(rf"\b({K.NUMW})\b", head, re.I)
    n = K.number(count.group(1)) if count else None
    colon = ":" in s.text
    if not colon and n != len(items):
        return None  # a plain list in a sentence is not a numbered list without the narration's colon or count
    if n is not None and n != len(items):
        return None
    if re.search(r"\b(?:surveillance|cell phone|phone records|tower|GPS|license plate)\b", s.text, re.I):
        return None  # evidence of that kind is the digital evidence log's
    payload = {"title": _first_upper(head), "items": items}
    score = 0.74 + (0.08 if n == len(items) else 0) + (0.03 if colon else 0)
    return min(0.88, score), payload, [f"a list of {len(items)} named in one sentence"]


class ListingGraphic(Graphic):
    def build(self):
        self.t_h = max(0.3, self.at(self.p["title"], default=0.5) - 0.05)
        self.ts = K.said(self, self.p["items"], start=self.t_h + 0.8, step=0.9, gap=0.25)
        self.cue(self.t_h, "click-muted-2", -16, "heading")
        for i, t0 in enumerate(self.ts):
            self.cue(t0, ("click-muted-1", "click-muted-3", "click-muted-2")[i % 3], -15, "item")
        self.cue(self.out, "rwhoosh-3", -14, "out")

    def draw(self, c, t):
        th = self.th
        eo = K.e_out(self, t)
        _heading(self, c, t, self.p["title"], y=150, size=50)
        items = self.p["items"]
        rh, gap = 96, 22
        y0 = 290 + max(0, (5 - len(items)) * (rh + gap) // 3)
        size = min(K.fit(x, th.body, 1300, 40, 26) for x in items)
        if len(items) > 5 or any(D.measure(x, th.body, size)[0] > 1300 for x in items):
            return self._draw_long(c, t, items, eo)  # v0.5.1 longer items than a list of names (your own words)
        for i, (txt, t0) in enumerate(zip(items, self.ts)):
            e = A.ease(t, t0, A.FAST)
            if e <= 0:
                continue
            y = y0 + i * (rh + gap)
            x = 150 - 36 * (1 - e)
            D.blit(c, _panel(1500, rh, 10, th.c("bg2")), x, y, e * eo)
            D.text(c, f"{i + 1:02d}", th.label, 28, th.accent, x + 34, y + (rh - 34) / 2, e * eo, tracking=0.06)
            D.text(c, txt, th.body, size, th.ink, x + 112, y + (rh - size * 1.2) / 2, e * eo)
        _progress(self, c, t)


    def _draw_long(self, c, t, items, eo):
        """v0.5.1 Items too long for one line: each wraps (up to three lines), every row the same type size, the rows
        as tall as their lines and the list kept between the heading and the progress line."""
        th = self.th
        top, bottom = 250, 975
        n = len(items)
        for size, minimum in ((40, 26), (26, 20)):
            size = min(K.fit_lines(x, th.body, 1300, size, minimum, 2)[0] for x in items)
            wrapped = [D.wrap(x, th.body, size, 1300) for x in items]
            lh = int(size * 1.25)
            hs = [max(84, len(w) * lh + 36) for w in wrapped]
            gap = max(10, min(22, (bottom - top - sum(hs)) // max(1, n - 1)))
            if sum(hs) + gap * (n - 1) <= bottom - top:
                break
        y = top + max(0, (bottom - top - sum(hs) - gap * (n - 1)) // 3)
        for i, (lines, h, t0) in enumerate(zip(wrapped, hs, self.ts)):
            e = A.ease(t, t0, A.FAST)
            if e > 0:
                x = 150 - 36 * (1 - e)
                D.blit(c, _panel(1500, h, 10, th.c("bg2")), x, y, e * eo)
                D.text(c, f"{i + 1:02d}", th.label, 28, th.accent, x + 34, y + (h - 34) / 2, e * eo, tracking=0.06)
                ty = y + (h - len(lines) * lh) / 2 + (lh - size * 1.2) / 2
                for j, ln in enumerate(lines):
                    D.text(c, ln, th.body, size, th.ink, x + 112, ty + j * lh, e * eo)
            y += h + gap
        _progress(self, c, t)


# ============================================================ 15. STATEMENT EXCERPT (quote)

ATTRIB = r"(?:said|says|told|wrote|stated|testified|recalled|admitted|insisted|explained|added|described|remembered|confessed|claimed|warned)"
NOT_QUOTE_SRC = r"\b(?:911|dispatcher|voicemail|recording|recorded|tape|wiretap|body ?cam|dash ?cam|texted|messaged|text message|on the call)\b"


@K.safe
def detect_quote(story, a, b):
    s = story.sentences[a]
    m = re.search(QUOTE, s.text)
    if not m:
        return None
    quote = m.group(1).strip().rstrip(",")
    n = len(quote.split())
    if not quote[:1].isupper():
        return None  # a phrase quoted inside a sentence ("described it as \u201ca deliberate act\u201d") is not a statement
    if not 5 <= n <= 45 or re.search(NOT_QUOTE_SRC, s.text, re.I):
        return None  # a call, recording or message is the transcript's or the thread's
    before, after = s.text[:m.start()], s.text[m.end():]
    am = re.match(rf"\s*,?\s*(?P<who>{NAME}|[Ss]he|[Hh]e|[Tt]hey|(?:his|her|their|the) [a-z]+(?: [a-z]+)?)\s+(?P<v>{ATTRIB})\b", after) or \
        re.match(rf"\s*,?\s*(?P<v>{ATTRIB})\s+(?P<who>{NAME}|(?:his|her|their|the) [a-z]+(?: [a-z]+)?)\b", after) or \
        re.search(rf"(?P<who>{NAME}|[Ss]he|[Hh]e|[Tt]hey|(?:[Hh]is|[Hh]er|[Tt]heir|[Tt]he) [a-z]+(?: [a-z]+)?)\s+(?P<v>{ATTRIB})(?:\s+\w+){{0,3}}\s*[:,]?\s*$", before)
    if not am:
        return None
    who = am.group("who")
    if who.lower() in ("she", "he", "they"):
        who = ""
    payload = {"quote": quote, "who": who, "verb": am.group("v")}
    score = 0.74 + (0.06 if who else 0) + (0.04 if 8 <= n <= 30 else 0)
    return min(0.86, score), payload, [f"a quoted statement of {n} words"]


class QuoteGraphic(Graphic):
    def build(self):
        p = self.p
        self.hit = self.tl.phrase(p["quote"])
        if self.hit:
            self.q0, self.q1 = self.hit[0], self.hit[1]
        else:
            self.q0, self.q1 = 0.6, max(1.4, self.out - 1.0)
        self.t_bar = max(0.15, self.q0 - 0.45)
        self.cue(self.t_bar, "paper-2", -17, "card")
        n = 0
        for w in _words_between(self, self.hit[2], self.hit[3]) if self.hit else []:
            self.cue(w.start, f"key-soft-{1 + n % 6}", -20, "key")
            n += 1
        self.cue(self.q1 + 0.1, "pop-soft-2", -18, "attribution")
        self.cue(self.out, "rwhoosh-1", -14, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        eo = K.e_out(self, t)
        label = (p.get("who") or "Statement").upper()
        _kicker(self, c, t, label, x=190, y=300, t0=self.t_bar)
        full = "\u201c" + p["quote"] + "\u201d"
        size, lines = K.fit_block(full, th.body, 1440, 64, 34, 5, 5)
        lh = D.lead(th.body, int(size * 1.3))
        y0 = 352
        eb = A.ease(t, self.t_bar, 0.4)
        D.rect(c, 150, y0, 157, y0 + (lh * len(lines) + 4) * eb, th.accent, eo)
        shown = "\u201c" + _typed(self, p["quote"], self.hit, t) if t >= self.q0 - 0.02 else ""
        if t >= self.q1:
            shown = full
        pos = 0
        for j, line in enumerate(lines):
            take = max(0, min(len(line), len(shown) - pos))
            if take:
                D.text(c, line[:take], th.body, size, th.ink, 190, y0 + j * lh, eo)
            pos += len(line) + 1
        # the caret while typing
        if self.q0 <= t < self.q1 + 0.3 and shown != full:
            j = 0
            pos = 0
            for j, line in enumerate(lines):
                if len(shown) - pos <= len(line):
                    break
                pos += len(line) + 1
            cx = 190 + D.measure(lines[j][:max(0, len(shown) - pos)], th.body, size)[0] + 6
            if int(t * 3) % 2 == 0:
                D.rect(c, cx, y0 + j * lh + 6, cx + 4, y0 + j * lh + int(size * 1.05), th.accent, eo)
        if p.get("who"):
            ea = A.ease(t, self.q1 + 0.1, A.FAST)
            D.text(c, "\u2014 " + p["who"], th.label, 24, th.muted, 192, y0 + lh * len(lines) + 34, ea * eo, tracking=0.06)
        _progress(self, c, t)


# ============================================================ 16. RELATIONSHIP MAP (relations)

REL = TC.__dict__.get("RELATION_WORDS") or (
    r"(?:former\s+|ex-|estranged\s+|longtime\s+)?(?:husband|wife|boyfriend|girlfriend|partner|fianc[ée]e?|ex-husband|ex-wife|"
    r"neighbou?r|roommate|co-?worker|colleague|best friend|friend|landlord|employer|boss|business partner|stepfather|"
    r"stepmother|brother|sister|son|daughter|father|mother|cousin|uncle|aunt|nephew|niece|brother-in-law|sister-in-law|"
    r"half-brother|half-sister|grandmother|grandfather)")
LINK_A = re.compile(rf"(?P<name>{NAME}),\s+(?P<pos>her|his|their)\s+(?P<rel>{REL})\b")
LINK_B = re.compile(rf"\b(?P<pos>[Hh]er|[Hh]is|[Tt]heir)\s+(?P<rel>{REL}),?\s+(?P<name>{NAME})")
LINK_C = re.compile(rf"(?P<owner>{NAME})['’]s\s+(?P<rel>{REL}),?\s+(?P<name>{NAME})")


@K.safe
def detect_relations(story, a, b):
    sents = _sentences(story, a, b)
    links, owner = [], ""
    for s in sents:
        for rx in (LINK_C, LINK_A, LINK_B):
            for m in rx.finditer(s.text):
                name = m.group("name").strip().rstrip(".,")
                if name.split()[0] in ("The", "A", "An", "On", "In", "At", "When", "After") or name in MONTHS:
                    continue
                own = m.groupdict().get("owner") or ""
                if own:
                    owner = owner or own
                if name not in story.people or any(x["name"] == name for x in links):
                    continue
                links.append({"name": name, "rel": m.group("rel").lower(), "owner": own})
    if len(links) < 2:
        return None
    center = owner or story.subject or ""
    if not center:
        named = [p for s in sents for p in s.people if p not in {x["name"] for x in links}]
        center = named[0] if named else ""
    if not center or any(x["name"] == center for x in links):
        return None
    links = [x for x in links if not x["owner"] or x["owner"] == center or center.endswith(x["owner"]) or x["owner"].endswith(center.split()[-1])][:4]
    if len(links) < 2:
        return None
    payload = {"center": center, "links": [{"name": x["name"], "rel": x["rel"]} for x in links]}
    score = 0.74 + 0.05 * min(2, len(links) - 2) + (0.04 if owner else 0)
    return min(0.88, score), payload, [f"{len(links)} people tied to {center}"]


def _initials(name):
    parts = [p for p in re.split(r"\s+", name) if p[:1].isalpha()]
    return "".join(p[0].upper() for p in parts[:2]) or "?"


class RelationsGraphic(Graphic):
    def build(self):
        p = self.p
        self.t_c = max(0.3, self.at(p["center"], default=0.45) - 0.1)  # the person at the centre: when named, else at once
        names = [x["name"] for x in p["links"]]
        self.ts = K.said(self, names, start=self.t_c + 0.8, step=1.0, gap=0.3)
        self.cue(self.t_c, "pop-soft-3", -15, "centre")
        for i, t0 in enumerate(self.ts):
            self.cue(t0, "sweep-up-2" if i % 2 else "sweep-up-1", -19, "line")
            self.cue(t0 + 0.22, ("pop-soft-1", "pop-soft-2")[i % 2], -16, "person")
        self.cue(self.out, "rwhoosh-2", -14, "out")

    def _spots(self, n):
        cx, cy = 960, 560
        ang = {2: (-35, 215), 3: (-90, 30, 150), 4: (-40, 40, 140, 220)}[max(2, min(4, n))]
        return [(cx + 470 * math.cos(math.radians(a)), cy + 300 * math.sin(math.radians(a))) for a in ang][:n]

    def draw(self, c, t):
        th, p = self.th, self.p
        eo = K.e_out(self, t)
        _kicker(self, c, t, "Connections", t0=self.t_c - 0.2)
        cx, cy = 960, 560
        spots = self._spots(len(p["links"]))
        for (x, y), link, t0 in zip(spots, p["links"], self.ts):
            el = A.ease(t, t0, 0.38)
            if el <= 0:
                continue
            ex, ey = cx + (x - cx) * el, cy + (y - cy) * el
            D.polyline(c, [(cx, cy), (ex, ey)], th.c("muted"), 4, 0.8 * eo)
            en = A.ease(t, t0 + 0.2, A.FAST, A.out_back) if t >= t0 + 0.2 else 0.0
            if en > 0:
                d = int(124 * min(1.0, 0.85 + 0.15 * en))
                D.blit(c, D.disc(d, th.c("bg2"), th.c("accent2"), 4), x - d / 2, y - d / 2, min(1.0, en) * eo)
                D.text(c, _initials(link["name"]), th.display, 40, th.ink, x, y - 24, min(1.0, en) * eo, anchor="c")
                D.text(c, link["name"], th.heading, 32, th.ink, x, y + 74, min(1.0, en) * eo, anchor="c")
                D.text(c, link["rel"].upper(), th.label, 20, th.accent2, x, y + 116, min(1.0, en) * eo, tracking=0.14, anchor="c")
        ec = A.ease(t, self.t_c, A.FAST, A.out_back) if t >= self.t_c else 0.0
        if ec > 0:
            d = int(176 * min(1.0, 0.85 + 0.15 * ec))
            D.blit(c, D.disc(d, th.c("accent")), cx - d / 2, cy - d / 2, min(1.0, ec) * eo)
            D.blit(c, D.disc(d - 12, th.c("bg2")), cx - (d - 12) / 2, cy - (d - 12) / 2, min(1.0, ec) * eo)
            D.text(c, _initials(p["center"]), th.display, 58, th.ink, cx, cy - 36, min(1.0, ec) * eo, anchor="c")
            D.text(c, p["center"], th.heading, 38, th.ink, cx, cy + 104, min(1.0, ec) * eo, anchor="c")
        _progress(self, c, t)


# ============================================================ 17. LOCATION

PLACE_WORD = (r"(?:Street|St\.|Road|Rd\.|Avenue|Ave\.|Lane|Drive|Boulevard|Highway|Route|Park|Motel|Hotel|Inn|Apartments|"
              r"Lake|River|Creek|Woods|Forest|County|Bridge|Station|Mall|Plaza|School|Church|Clinic|Hospital|Farm|Ranch|"
              r"Trail|Beach|Harbor|Harbour|Pier|Marina|Canyon|Reservoir|Quarry|Cemetery|Center|Centre|Bar|Diner|Restaurant)")
PLACE_RE = re.compile(rf"\b(?P<prep>in|at|near|outside|behind|inside|on)\s+(?P<place>(?:the\s+)?(?:[A-Z][\w'’.-]+\s+){{0,3}}{PLACE_WORD}(?:\s+[A-Z][\w'’.-]+)?)"
                      rf"(?:\s+in\s+(?P<town>[A-Z][a-z]+(?:\s[A-Z][a-z]+)?))?(?:,\s+(?P<region>[A-Z][a-z]+(?:\s[A-Z][a-z]+)?))?")
TOWN_RE = re.compile(r"\b(?P<prep>in|near|outside)\s+(?P<place>[A-Z][a-z]+(?:\s[A-Z][a-z]+)?),\s+(?P<region>[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\b")
PLACE_EVENT = (r"\b(?P<ev>was found|were found|was discovered|were discovered|was last seen|were last seen|last seen|lived|grew up|"
               r"was located|was abandoned|was parked|was recovered|took place|happened|vanished|disappeared|was killed|was shot)\b")


@K.safe
def detect_location(story, a, b):
    s = story.sentences[a]
    if s.question or re.search(QUOTE, s.text) or re.search(r"\bmiles?\b|\bkilomet", s.text, re.I):
        return None  # a distance between places is the distance graphic's
    ev = re.search(PLACE_EVENT, s.text, re.I)
    if not ev:
        return None
    after = s.text[ev.end():]
    m = PLACE_RE.search(after) or TOWN_RE.search(after)
    if not m or len(after[:m.start()].split()) > 4:
        return None  # the place must be where the event happened (\u201cwas found in ...\u201d), not elsewhere in the line
    place = re.sub(r"^the\s+", "", m.group("place").strip(), flags=re.I).rstrip(".,")
    if place in MONTHS or place in story.people or len(place) < 3:
        return None
    region = (m.groupdict().get("town") or "")
    reg2 = m.groupdict().get("region") or ""
    region = ", ".join(x for x in (region, reg2) if x)
    if region and any(region.startswith(mo) for mo in MONTHS):
        region = ""
    event = ev.group("ev").lower().replace("was ", "").replace("were ", "")
    payload = {"place": place, "region": region, "event": event}
    score = 0.72 + (0.06 if region else 0) + (0.05 if re.search(r"found|discovered|last seen|killed|shot", event) else 0)
    return min(0.86, score), payload, [f"a named place: {place}"]


class LocationGraphic(Graphic):
    def build(self):
        p = self.p
        self.t_e = max(0.3, self.at((p["event"].split() or [""])[-1], default=0.5) - 0.1)  # v0.5.0 an event not typed (yet)
        self.t_p = max(self.t_e + 0.2, self.at(p["place"], default=self.t_e + 0.6) - 0.05)
        self.hit = self.tl.phrase(p["place"])
        self.t_r = max(self.t_p + 0.5, self.at(p["region"].split(",")[0], default=self.t_p + 0.9) - 0.05) if p.get("region") else None
        self.cue(0.05, "scan-2", -20, "grid")
        self.cue(self.t_p, "pop-soft-3", -14, "pin")
        self.cue(self.t_p + 0.05, "tick-1", -18, "place")
        if self.t_r:
            self.cue(self.t_r, "click-muted-1", -18, "region")
        self.cue(self.out, "rwhoosh-3", -14, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        eo = K.e_out(self, t)
        # a schematic grid (never a real map), drifting slowly
        eg = A.ease(t, 0.0, 0.6) * eo
        off = (t * 6) % 120
        for i in range(-1, 18):
            x = 60 + i * 120 - off
            D.rect(c, x, 200, x + 1, 960, th.muted, 0.12 * eg)
        for j in range(0, 7):
            y = 220 + j * 120
            D.rect(c, 60, y, 1860, y + 1, th.muted, 0.12 * eg)
        D.rect(c, 60, 560, 1860, 563, th.muted, 0.22 * eg)
        D.rect(c, 860, 200, 863, 960, th.muted, 0.22 * eg)
        _kicker(self, c, t, p["event"], x=980, y=430, t0=self.t_e)
        # the pin drops on the crossing, with a ripple
        px, py = 862, 561
        ep = A.ease(t, self.t_p, 0.34, A.out_back) if t >= self.t_p else 0.0
        if ep > 0:
            ripple = A.prog(t, self.t_p + 0.15, 0.9)
            if 0 < ripple < 1:
                d = int(40 + 220 * ripple)
                D.blit(c, D.disc(d, (0, 0, 0, 0), th.c("accent"), 3), px - d / 2, py - d / 2, (1 - ripple) * eo)
            yy = py - 70 - 60 * (1 - min(1.0, ep))
            D.blit(c, D.disc(44, th.c("accent")), px - 22, yy, min(1.0, ep) * eo)
            D.blit(c, D.disc(16, th.c("bg")), px - 8, yy + 14, min(1.0, ep) * eo)
            K.tri(c, [(px - 16, yy + 34), (px + 16, yy + 34), (px, yy + 70)], th.c("accent"), min(1.0, ep) * eo)
            D.blit(c, D.disc(12, th.c("ink")), px - 6, py - 6, min(1.0, ep) * eo)
        name = _typed(self, p["place"], self.hit, t) if t >= self.t_p else ""
        if t >= self.t_p + 1.5:
            name = p["place"]
        size = K.fit(p["place"], th.display, 860, 76, 40)
        if name:
            D.text(c, name, th.display, size, th.ink, 980, 470, eo)
        if p.get("region") and self.t_r:
            er = A.ease(t, self.t_r, A.FAST)
            D.text(c, p["region"], th.body, 34, th.muted, 980, 470 + int(size * 1.25) + 10 * (1 - er), er * eo)
        _progress(self, c, t)


# ============================================================ 18. EVIDENCE DETAIL (evidence)

EVIDENCE = (r"(?P<ev>DNA|fingerprints?|a fingerprint|the fingerprint|blood(?:stains?)?|hairs?|fibers?|fibres?|shell casings?|"
            r"casings?|bullets?|the knife|a knife|the weapon|the murder weapon|the gun|a handgun|the rifle|the autopsy(?: report)?|"
            r"an autopsy|autopsy|toxicology(?: report| results)?|receipts?|a receipt|the receipt|a note|the note|a letter|the letter|"
            r"footprints?|shoe ?prints?|tire tracks|tyre tracks|ballistics?(?: tests?| report)?|the rope|duct tape|gloves?|a glove|"
            r"the glove|a hammer|the hammer|the forensic report|lab results?|the medical examiner['’]s report)")
FINDING = (r"(?P<verb>matched|showed|revealed|confirmed|linked|belonged to|contained|indicated|placed|tested positive|came back|"
           r"proved|ruled|found that|determined|traced)")
EV_RE = re.compile(rf"\b{EVIDENCE}\b(?P<mid>[^.;]{{0,60}}?)\b{FINDING}\b(?P<rest>[^.;]*)", re.I)


@K.safe
def detect_evidence(story, a, b):
    s = story.sentences[a]
    if s.question or re.search(QUOTE, s.text):
        return None
    m = EV_RE.search(s.text)
    if not m:
        return None
    rest = _clean(m.group("rest")).strip(" ,")
    if len(rest.split()) < 2:
        return None
    ev = re.sub(r"^(?:a|an|the)\s+", "", m.group("ev"), flags=re.I)
    finding = _cap(s.text[m.start():].split(".")[0], 150)
    mark = _cap(m.group("verb") + " " + rest, 80)
    payload = {"label": ev.upper(), "finding": _first_upper(finding), "mark": mark}
    score = 0.76 + (0.06 if re.search(r"matched|linked|belonged|placed|traced", m.group("verb"), re.I) else 0)
    return min(0.88, score), payload, [f"evidence and what it showed: {ev}"]


class EvidenceGraphic(Graphic):
    def build(self):
        p = self.p
        self.hit = self.tl.phrase(p["finding"])
        self.t0 = max(0.3, (self.hit[0] if self.hit else 0.6) - 0.35)
        mh = self.tl.phrase(p["mark"])
        self.mh = mh
        self.m0 = mh[0] if mh else self.t0 + 1.2
        self.m1 = max(self.m0 + 0.4, mh[1] if mh else self.m0 + 1.2)
        self.cue(self.t0, "paper-1", -15, "card")
        self.cue(self.m0, "scan-1", -19, "marker")
        self.cue(self.m1, "click-mech-1", -17, "marked")
        self.cue(self.out, "rwhoosh-2", -14, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        eo = K.e_out(self, t)
        e = A.ease(t, self.t0, 0.36)
        size, lines = K.fit_block(p["finding"], th.body, 1320 - 112, 46, 28, 4, 4)
        lh = D.lead(th.body, int(size * 1.36))
        h = 214 + lh * len(lines) + 64
        x0, y0, w = 300, 540 - h / 2 + 30 * (1 - e), 1320
        D.blit(c, _panel(w, h, 14, th.c("bg2"), th.c("muted", 90), 2), x0, y0, e * eo)
        D.rect(c, x0, y0, x0 + w, y0 + 8, th.accent, e * eo)
        D.text(c, "EVIDENCE", th.label, 22, th.muted, x0 + 56, y0 + 52, e * eo, tracking=0.2)
        D.text(c, p["label"], th.display, 44, th.accent, x0 + 56, y0 + 88, e * eo)
        # an evidence tag in the corner
        D.blit(c, _panel(170, 64, 8, th.c("bg"), th.c("accent2"), 3), x0 + w - 226, y0 + 52, e * eo)
        D.text(c, p["label"][:10], th.label, 20, th.accent2, x0 + w - 141, y0 + 72, e * eo, tracking=0.1, anchor="c")
        D.rect(c, x0 + 56, y0 + 170, x0 + w - 56, y0 + 172, th.muted, 0.35 * e * eo)
        ty = y0 + 214
        # the marker sweeps over the finding's key words as they are said
        full = " ".join(lines)
        mk = full.lower().find(p["mark"].lower().rstrip("…"))
        if mk >= 0:
            n = len(p["mark"].rstrip("…"))
            if self.mh:  # word by word: each word is marked while it is said (never ahead of it)
                got = 0.0
                for w in self.tl.words:
                    if w.b <= self.mh[2] or w.a >= self.mh[3] or t < w.start:
                        continue
                    k = A.clamp((t - w.start) / max(0.05, w.end - w.start))
                    lo = max(0, w.a - self.mh[2])
                    got = max(got, lo + (min(n, w.b - self.mh[2]) - lo) * k)
                span_end = mk + int(min(n, got))
            else:
                span_end = mk + int(n * A.ease(t, self.m0, max(0.3, self.m1 - self.m0), A.out_cubic))
            pos = 0
            for j, line in enumerate(lines):
                a0, a1 = max(mk, pos), min(span_end, pos + len(line))
                if a1 > a0:
                    xa = x0 + 56 + D.measure(line[:a0 - pos], th.body, size)[0]
                    xb = x0 + 56 + D.measure(line[:a1 - pos], th.body, size)[0]
                    D.rect(c, xa - 4, ty + j * lh + 2, xb + 4, ty + j * lh + int(size * 1.18), th.accent2, 0.32 * eo)
                pos += len(line) + 1
        if self.hit:
            K.reveal(c, lines, th.body, size, th.ink, x0 + 56, ty, lh, t, self.hit[0], max(self.hit[0] + 0.4, self.hit[1]), e * eo)
        else:
            for j, line in enumerate(lines):
                D.text(c, line, th.body, size, th.ink, x0 + 56, ty + j * lh, e * eo)
        _progress(self, c, t)


# ============================================================ registration

_NAVY = dict(bg="#0B1219", bg2="#16212C", ink="#F1F4F7", muted="#8A97A8", accent="#E8B04B", accent2="#5BC0D0")
THEMES = {
    "keyfact": Theme("keyfact", **_NAVY, display="inter-black", heading="inter-bold", body="inter-bold", label="inter-bold"),
    "steps": Theme("steps", **{**_NAVY, "accent2": "#5BC0D0"}, display="inter-black", heading="inter-bold", body="inter-bold", label="inter-bold"),
    "listing": Theme("listing", **_NAVY, display="inter-black", heading="inter-bold", body="inter-bold", label="inter-bold"),
    "quote": Theme("quote", bg="#120F0C", bg2="#1E1914", ink="#F4EFE8", muted="#A39888", accent="#E8B04B", accent2="#E8B04B",
                   display="inter-black", heading="inter-bold", body="inter-bold", label="inter-bold"),
    "relations": Theme("relations", **{**_NAVY, "accent2": "#5BC0D0"}, display="inter-black", heading="inter-bold", body="inter-bold", label="inter-bold"),
    "location": Theme("location", bg="#0A1013", bg2="#121B20", ink="#EEF3F5", muted="#86969E", accent="#E5534B", accent2="#5BC0D0",
                      display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
    "evidence": Theme("evidence", bg="#0D0F12", bg2="#171A1F", ink="#F2F2EF", muted="#8E939B", accent="#E8B04B", accent2="#F2D35B",
                      display="inter-black", heading="inter-bold", body="dm-sans", label="inter-bold"),
}

_set = TC._set
_TYPE = {"size": (0.85, 1.15)}
_SETS = [("B", "Graphite & red", _set("#101214", "#1A1D21", "#F2F2F0", "#8A9099", "#E5484D", "#F2B33D")),
         ("C", "Forest & brass", _set("#0C1512", "#13201B", "#EFF3EE", "#86A096", "#D9B45B", "#7FC8B4"))]


def _looks(first, prefer="own", why="", place=True, fonts=("sans", "geometric", "condensed"), lock=False):
    out = {"palettes": [("A", first, None)] + _SETS, **_TYPE, "fonts": fonts,
           "present": {"prefer": prefer, "why": why, **({"lock": True} if lock else {})}}
    if place:
        out["place"] = True
    return out


LOOKS = {
    "keyfact": _looks("Navy & gold", why="one fact in large type needs the whole screen"),
    "steps": _looks("Navy & teal", prefer="footage", why="short lines read clearly over darkened footage"),
    "listing": _looks("Navy & gold", why="a column of numbered cards"),
    "quote": _looks("Espresso & gold", prefer="footage", why="a quote typed over darkened footage keeps the moment",
                    fonts=("sans", "serif", "geometric")),
    "relations": _looks("Navy & teal", why="a map of people across the screen"),
    "location": _looks("Slate & red pin", why="a schematic grid with the place beside the pin"),
    "evidence": _looks("Charcoal & marker", why="an evidence card with the finding marked", fonts=("sans", "serif", "mono")),
}


def slots_none(p):
    return []


ORDER = ("keyfact", "steps", "listing", "quote", "relations", "location", "evidence")


def add_to(coll):
    coll.add(Category("keyfact", "Key Fact", THEMES["keyfact"], detect_keyfact, KeyFactGraphic, max_window=2, min_window=1,
                      slots=slots_none, about="One short, striking fact the narration counts, in large type with a rule drawn under it.",
                      tier=2, looks=LOOKS["keyfact"]))
    coll.add(Category("steps", "Sequence of Events", THEMES["steps"], detect_steps, StepsGraphic, max_window=4, min_window=3,
                      slots=slots_none, about="Three or four short steps; each lights up as it is read and the earlier ones dim.",
                      tier=2, looks=LOOKS["steps"]))
    coll.add(Category("listing", "Numbered List", THEMES["listing"], detect_listing, ListingGraphic, max_window=1, min_window=1,
                      slots=slots_none, about="Three to five things named in one sentence, numbered cards sliding in as each is said.",
                      tier=2, looks=LOOKS["listing"]))
    coll.add(Category("quote", "Statement Excerpt", THEMES["quote"], detect_quote, QuoteGraphic, max_window=1, min_window=1,
                      slots=slots_none, about="A quoted statement, typed out word by word in time with the narration.",
                      tier=2, looks=LOOKS["quote"]))
    coll.add(Category("relations", "Relationship Map", THEMES["relations"], detect_relations, RelationsGraphic, max_window=2,
                      min_window=1, slots=slots_none, about="Two or more people tied to one person, a line drawn as each relationship is said.",
                      tier=2, looks=LOOKS["relations"]))
    coll.add(Category("location", "Location", THEMES["location"], detect_location, LocationGraphic, max_window=1, min_window=1,
                      slots=slots_none, about="One named place the story turns on: a pin dropping on a schematic grid (never a real map).",
                      tier=2, looks=LOOKS["location"]))
    coll.add(Category("evidence", "Evidence Detail", THEMES["evidence"], detect_evidence, EvidenceGraphic, max_window=1, min_window=1,
                      slots=slots_none, about="A piece of physical evidence and what it showed, the finding marked as it is spoken.",
                      tier=2, looks=LOOKS["evidence"]))


K.add_once("truecrime", "keyfact", add_to)
