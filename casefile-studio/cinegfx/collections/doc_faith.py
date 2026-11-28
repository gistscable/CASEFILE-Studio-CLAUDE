"""v0.4.82 Faith graphics, added to the documentary collection.

  verse      Verse card           a scripture reference with the words quoted ("John 3:16: "For God so loved the world ...""):
                                  the reference set like a book's margin, the quoted words appearing as they are read
  sacred     Place card           a named house of worship or holy site with when it was built and where ("The Monastery of
                                  Saint Aurel, built in 1126 on a cliff above the Varna valley, ..."): the project's own photo
                                  of it when there is one, the name, the year and the setting
  ages       Ages timeline        three or more things dated in one passage, in centuries, AD/BC years or plain years ("The
                                  first chapel there was raised around 400 AD, the walls in the 12th century, and the library
                                  in 1650"): evenly spaced marks (ages are not drawn to scale), each with the narration's words

Only the narration's words and the project's photos are shown: no translation is named unless it is said, no verse is
filled in from memory, and a hedged date ("around 400 AD") keeps its hedge.
"""
from __future__ import annotations

import re

from .. import anim as A
from .. import draw as D
from ..core import Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import documentary as _DOC  # the collection is registered before these are added

# ============================================================ 1. VERSE CARD (verse)

BOOKS = ("Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|Samuel|Kings|Chronicles|Ezra|Nehemiah|Esther|Job|Psalms?|"
         "Proverbs|Ecclesiastes|Song of Solomon|Song of Songs|Isaiah|Jeremiah|Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|"
         "Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|Romans|Corinthians|Galatians|Ephesians|"
         "Philippians|Colossians|Thessalonians|Timothy|Titus|Philemon|Hebrews|James|Peter|Jude|Revelation|Sirach|Tobit|Wisdom|Maccabees|"
         "Quran|Qur['’]an|Surah\\s+[A-Z][\\w'’-]+(?:[- ][A-Z][\\w'’-]+)?")
REF_RE = re.compile(rf"\b(?P<ref>(?:(?:[123]|First|Second|Third|I{{1,3}})\s+)?(?:{BOOKS})\s+(?P<ch>\d{{1,3}})\s*:\s*(?P<v>\d{{1,3}}(?:\s*[-–]\s*\d{{1,3}})?))\b")
QUOTE_RE = re.compile(r"[“\"](?P<q>[^”\"]{12,400})[”\"]")
TRANS_RE = re.compile(r"\b(?:the\s+)?(?P<tr>King James(?: Version)?|KJV|New International Version|NIV|English Standard Version|ESV|Douay-Rheims|"
                      r"Revised Standard Version|RSV|New King James(?: Version)?|NKJV)\b")


@K.safe
def detect_verse(story, a, b):
    s = story.sentences[a]
    m = REF_RE.search(s.text)
    if not m:
        return None
    text = story.window_text(a, b)
    q = QUOTE_RE.search(text, m.end())
    if not q or q.start() - m.end() > 60:
        return None  # a reference with no words quoted beside it: nothing to set
    words = q.group("q").strip()
    tr = TRANS_RE.search(text)
    return 0.9, {"ref": m.group("ref"), "quote": words, "trans": tr.group("tr") if tr else "", "phrase": m.group("ref")}, [f"quotes {m.group('ref')}"]


class VerseGraphic(Graphic):
    def build(self):
        p, th = self.p, self.th
        self.t_ref = max(0.3, self.at(p["phrase"], default=0.5) - 0.05)
        self.q0, self.q1 = K.read_window(self, p["quote"])
        self.q0 = max(self.q0, self.t_ref + 0.4)
        q = "“" + p["quote"] + "”"
        self.fs = K.fit(q, th.body, 1440, 76, 34, lines=4)
        self.lines = D.wrap(q, th.body, self.fs, 1440)[:5]
        self.lh = int(D.lead(th.body, self.fs) * 1.28)
        self.top = 540 - (self.lh * len(self.lines)) / 2 + 30
        self.cue(0.05, "paper-1", -12, "page")
        self.cue(self.t_ref, "pulse-low-1", -13, "the reference")
        self.cue(self.q1, "bell-3", -18, "the verse is read")
        self.cue(self.out, "rwhoosh-2", -12, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        e = A.ease(t, 0.05, 0.6, A.out_cubic)
        for x in (220, 1700):  # the page's margin rules
            D.rect(c, x, 540 - 380 * e, x + 2, 540 + 380 * e, th.c("muted"), 0.5 * e_out)
        er = A.ease(t, self.t_ref, 0.5, A.out_cubic)
        ref = p["ref"].upper()
        D.text(c, ref, th.heading, 52, th.accent, 960, self.top - 120 + (1 - er) * 16, er * e_out, anchor="c", tracking=0.12)
        D.rect(c, 960 - 60 * er, self.top - 36, 960 + 60 * er, self.top - 33, th.c("accent"), e_out)
        K.reveal(c, self.lines, th.body, self.fs, th.ink, 960, self.top, self.lh, t, self.q0, self.q1, e_out, anchor="c")
        if p.get("trans"):
            D.text(c, p["trans"].upper(), th.label, 22, th.muted, 960, self.top + self.lh * len(self.lines) + 40,
                   A.ease(t, self.q1, A.FAST) * e_out, anchor="c", tracking=0.3)


# ============================================================ 2. SACRED PLACE (sacred)

KINDS = (r"Monastery|Abbey|Cathedral|Church|Chapel|Basilica|Mosque|Temple|Shrine|Synagogue|Priory|Convent|Sanctuary|Mission|"
         r"Tabernacle|Minster|Oratory|Hermitage|Pagoda|Gurdwara|Mandir|Stupa|Cave|Grotto|Well|Spring|Mount|Mountain")
NAME_W = r"(?:Saint|St\.?|Holy|Our|Lady|Blessed|the|of|Great|[A-Z][\w'’-]+)"
_GEN = r"(?!(?:The|This|That|His|Her|Their|Its|A|An|Every|Each|Our|Your|My|One|No)\b)"
SACRED_OF = re.compile(rf"\b(?P<name>(?:(?:Saint|St\.?|Holy|Great|Blue|Grand)\s+)?(?:{KINDS})\s+of\s+(?:{NAME_W}\s+){{0,3}}[A-Z][\w'’-]+)\b")
SACRED_PRE = re.compile(rf"\b(?P<name>{_GEN}(?:(?:Saint|St\.?)\s+)?[A-Z][\w'’-]+(?:['’]s)?(?:\s+[A-Z][\w'’-]+){{0,2}}\s+(?:{KINDS}))\b")
DATE_W = r"(?:\d{1,4}\s*(?:AD|BC|BCE|CE)\b|(?:AD|A\.D\.)\s*\d{1,4}|(?:the\s+)?\d{1,2}(?:st|nd|rd|th)\s+century(?:\s+(?:AD|BC|BCE|CE))?|1[0-9]{3}\b|20[0-2][0-9]\b)"
BUILT_RE = re.compile(rf"\b(?P<v>built|founded|consecrated|completed|raised|erected|established|carved|dedicated|rebuilt|begun)\s+"
                      rf"(?P<h>in|around|about|circa|by|during)\s+(?P<d>{DATE_W})")
WHERE_RE = re.compile(r"^\s*,?\s*(?P<w>(?:on|in|at|above|beside|near|overlooking|atop|high above|deep in)\s+(?:a|an|the)?\s*[^,.;]{3,70}?)\s*(?=[,.;]|$)")
WHERE_ANY = re.compile(r"\b(?P<w>(?:on|above|beside|overlooking|atop|high above|deep in)\s+(?:a|an|the)\s+[^,.;]{3,70}?)\s*(?=[,.;]|$)")
_GENERIC = {"The", "This", "That", "His", "Her", "Their", "Its", "A", "An", "Every", "Each"}


@K.safe
def detect_sacred(story, a, b):
    s = story.sentences[a]
    m = SACRED_OF.search(s.text) or SACRED_PRE.search(s.text)
    if not m:
        return None
    name = m.group("name").strip()
    first = name.split()[0]
    if first in _GENERIC or name in story.people:
        return None
    bm = BUILT_RE.search(s.text, m.end())
    where = ""
    if bm:
        wm = WHERE_RE.match(s.text[bm.end():])
        where = wm.group("w") if wm else ""
    if not where:
        wm = WHERE_ANY.search(s.text, m.end())
        where = wm.group("w") if wm else ""
    if not bm and not where:
        return None  # a name in passing
    built = {"verb": bm.group("v"), "hedge": bm.group("h"), "date": bm.group("d")} if bm else None
    return 0.84 + (0.04 if bm else 0) + (0.02 if where else 0), {"name": name, "built": built, "where": where, "phrase": name}, [f"{name} described"]


class SacredGraphic(Graphic):
    def build(self):
        p = self.p
        self.key, _ = self.assets.find(place=p["name"])
        self.t0 = max(0.2, self.at(p["phrase"], default=0.4) - 0.05)
        self.tb = max(self.t0 + 0.4, self.at(p["built"]["date"], default=self.t0 + 0.9) - 0.05) if p.get("built") else None
        self.tw = max(self.t0 + 0.6, self.at(p["where"], default=(self.tb or self.t0) + 0.8) - 0.05) if p.get("where") else None
        self.cue(0.05, "whoosh-short-1", -12, "card")
        if self.key:
            self.cue(0.1, "shutter-1", -14, "photo")
        if self.tb:
            self.cue(self.tb, "pulse-low-2", -13, "the year")
        self.cue(self.out, "rwhoosh-2", -11, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        maxw = 1600
        if self.key:
            ep = A.ease(t, 0.1, 0.7, A.out_cubic)
            pw, ph = 860, 1080
            img = D.photo(self.assets.path(self.key), pw, ph, focus=(0.5, 0.45), zoom=1.0 + 0.06 * A.prog(t, 0, self.out), sat=0.85)
            D.blit(c, img, 1920 - pw, 0, ep * e_out)
            D.blit(c, D.gradient(220, ph, th.c("bg", 255), th.c("bg", 0), vertical=False), 1920 - pw, 0, ep * e_out)
            K.credit(c, self.assets, self.key, 1890, 1040, th.muted, ep * e_out, anchor="r")
            maxw = 1920 - pw - 200
        e = A.ease(t, self.t0, 0.5, A.out_cubic)
        name = p["name"].upper()
        ns = K.fit(name, th.display, maxw, 120, 48, lines=2)
        lines = D.wrap(name, th.display, ns, maxw)[:2]
        lh = ns * 1.12
        top = 400 - (lh * (len(lines) - 1)) / 2
        D.text(c, "THE PLACE", th.label, 24, th.accent, 120, top - 60, A.ease(t, 0.1, A.FAST) * e_out, tracking=0.3)
        for j, ln in enumerate(lines):
            D.text(c, ln, th.display, ns, th.ink, 120, top + j * lh + (1 - e) * 20, e * e_out)
        y = top + lh * (len(lines) - 1) + ns * 1.4 + 50
        if self.tb:
            eb = A.ease(t, self.tb, A.FAST)
            bt = p["built"]
            D.text(c, (bt["verb"] + " " + bt["hedge"]).upper(), th.label, 24, th.muted, 120, y, eb * e_out, tracking=0.2)
            D.text(c, bt["date"].upper(), th.heading, 88, th.accent, 120, y + 36, eb * e_out)
            y += 170
        if self.tw:
            ew = A.ease(t, self.tw, A.FAST)
            w = p["where"][0].upper() + p["where"][1:]
            fs = K.fit(w, th.body, maxw, 46, 26, lines=2)
            for j, ln in enumerate(D.wrap(w, th.body, fs, maxw)[:2]):
                D.text(c, ln, th.body, fs, th.ink, 120, y + j * D.lead(th.body, fs) * 1.2, ew * e_out)


# ============================================================ 3. AGES TIMELINE (ages)

ORD_W = (r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|"
         r"sixteenth|seventeenth|eighteenth|nineteenth|twentieth|twenty-first")
AGE_RE = re.compile(rf"(?:\b(?P<h>around|about|circa|c\.|in|by|from|during|until|since)\s+)?(?P<d>\d{{1,4}}\s*(?:AD|BC|BCE|CE)\b|\b(?:AD|A\.D\.)\s*\d{{1,4}}\b|"
                    rf"(?:\bthe\s+)?(?:early\s+|late\s+|mid-)?\b(?:\d{{1,2}}(?:st|nd|rd|th)|(?:{ORD_W}))\s+century(?:\s+(?:AD|BC|BCE|CE)\b)?|\b1[0-9]{{3}}\b|\b20[0-2][0-9]\b)", re.I)
SPLIT_RE = re.compile(r"\s*(?:,\s*(?:and\s+then|and|then|while)?\s*|;\s*|\s+and\s+then\s+)")
TAIL_RE = re.compile(r"\s+(?:was|were|in|on|at|by|around|about|circa|during|from|until|since|the|of)$", re.I)


def _ages(text):
    out = []
    for clause in SPLIT_RE.split(text.rstrip(". ")):
        found = list(AGE_RE.finditer(clause))
        if len(found) != 1:
            continue
        m = found[0]
        label = (clause[:m.start()] + clause[m.end():]).strip(" ,")
        while True:
            new = TAIL_RE.sub("", label)
            if new == label:
                break
            label = new
        if len(label.split()) < 2:
            continue
        date = re.sub(r"^the\s+", "", m.group("d"), flags=re.I)
        hedge = (m.group("h") or "").lower()
        out.append({"date": date, "hedge": hedge if hedge in ("around", "about", "circa", "c.", "by", "until", "since") else "",
                    "label": label[0].upper() + label[1:], "phrase": m.group(0).strip()})
    return out


@K.safe
def detect_ages(story, a, b):
    s = story.sentences[a]
    if not any(re.search(r"\b(?:AD|BC|BCE|CE)\b|century", x, re.I) for x in (s.text,)):
        return None  # plain years alone are the documentary timeline's; this one is for ages
    items = _ages(s.text)
    if len(items) < 3:
        return None
    return 0.88 + 0.02 * min(3, len(items) - 3), {"items": items[:6]}, [f"{len(items)} ages dated"]


class AgesGraphic(Graphic):
    def build(self):
        p = self.p
        self.ts = []
        prev = 0.3
        for it in p["items"]:
            t0 = max(prev + 0.35, self.at(it["phrase"], default=prev + 0.8) - 0.1)
            self.ts.append(t0)
            prev = t0
        self.cue(0.05, "whoosh-short-1", -12, "line")
        for k, t0 in enumerate(self.ts):
            self.cue(t0, f"click-muted-{k % 2 + 1}", -12, "an age")
        self.cue(self.out, "rwhoosh-2", -11, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        n = len(p["items"])
        cw = 420 if n <= 4 else int(1560 / n)
        x0, x1, y = 120 + cw / 2, 1800 - cw / 2, 560
        step = (x1 - x0) / max(1, n - 1)
        el = A.ease(t, 0.1, 0.8, A.out_cubic)
        D.rect(c, x0 - 60, y - 2, x0 - 60 + (x1 - x0 + 120) * el, y + 2, th.c("muted"), 0.7 * e_out)
        D.text(c, "THROUGH THE AGES", th.label, 24, th.accent, 120, 140, A.ease(t, 0.1, A.FAST) * e_out, tracking=0.3)
        cw = min(cw, step - 30) if n > 1 else 600
        for k, it in enumerate(p["items"]):
            x = x0 + step * k
            e = A.ease(t, self.ts[k], 0.45, A.out_back)
            D.blit(c, D.disc(30, th.c("accent"), th.c("bg"), 5), x - 15, y - 15, min(1, e) * e_out)
            date = it["date"].upper()
            ds = K.fit(date, th.display, cw, 84, 36)
            up = k % 2 == 0  # alternate above and below so long labels never collide
            ef = A.ease(t, self.ts[k], A.FAST)
            if it.get("hedge"):
                D.text(c, it["hedge"].upper(), th.label, 20, th.muted, x, (y - 60 - ds * 1.2 - 30) if up else (y + 48), ef * e_out, anchor="c", tracking=0.25)
            D.text(c, date, th.display, ds, th.ink, x, (y - 50 - ds * 1.2) if up else (y + 50 + (30 if it.get("hedge") else 0)), ef * e_out, anchor="c")
            fs = K.fit(it["label"], th.body, cw, 36, 22, lines=3)
            lines = D.wrap(it["label"], th.body, fs, cw)[:3]
            lh = D.lead(th.body, fs) * 1.2
            ly = (y - 90 - ds * 1.2 - (34 if it.get("hedge") else 0) - lh * len(lines)) if up else (y + 70 + ds * 1.2 + (30 if it.get("hedge") else 0))
            for j, ln in enumerate(lines):
                D.text(c, ln, th.body, fs, th.accent, x, ly + j * lh, A.ease(t, self.ts[k] + 0.2, A.FAST) * e_out, anchor="c")


# ============================================================ registration

THEMES = {
    "verse": Theme("doc-verse", bg="#0E0B07", bg2="#1C1710", ink="#FBF5E8", muted="#A89C86", accent="#E8C27A", accent2="#C9A0A0",
                   display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
    "sacred": Theme("doc-sacred", bg="#0C0B09", bg2="#1A1814", ink="#F7F3EA", muted="#A39C8E", accent="#E8C27A", accent2="#9CC2E0",
                    display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
    "ages": Theme("doc-ages", bg="#0D0B08", bg2="#1B1813", ink="#F9F4EA", muted="#A39A88", accent="#E8C27A", accent2="#9CC2E0",
                  display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
}
_F = ("bg", "bg2", "ink", "muted", "accent", "accent2")


def _set(*colors):
    return dict(zip(_F, colors))


def _looks(name, b, c, why):
    return {"palettes": [("A", name, None), b, c], "size": (0.85, 1.15), "fonts": ("serif", "condensed", "sans"), "place": True,
            "present": {"prefer": "own", "why": why}}


LOOKS = {
    "verse": _looks("Candle gold", ("B", "Parchment", _set("#F3EAD7", "#E6D9BE", "#1E1710", "#5E5444", "#7A4E12", "#6A2F2F")),
                    ("C", "Night blue", _set("#080C14", "#121A28", "#F2F5FA", "#9AA6B8", "#9CC2E0", "#E8C27A")),
                    "the reference, then the quoted words as they are read"),
    "sacred": _looks("Stone & gold", ("B", "Dawn", _set("#120C0C", "#221817", "#FBF3EE", "#B09F98", "#F0A07A", "#E8C27A")),
                     ("C", "Slate", _set("#0A0D10", "#161B21", "#F1F4F7", "#98A2AE", "#9CC2E0", "#E8C27A")),
                     "the place's own photo with its name, year and setting"),
    "ages": _looks("Candle gold", ("B", "Parchment", _set("#F3EAD7", "#E6D9BE", "#1E1710", "#5E5444", "#7A4E12", "#2F4F6A")),
                   ("C", "Slate", _set("#0A0D10", "#161B21", "#F1F4F7", "#98A2AE", "#9CC2E0", "#E8C27A")),
                   "ages evenly spaced, each with the narration's words"),
}


def slots_none(p):
    return []


def slots_sacred(p):
    return [{"key": "place:" + p["name"], "kind": "place", "value": p["name"], "label": f"Photo of {p['name']} (optional)"}]


def add_to(coll):
    for key, label, det, gfx, mw, slots, about in (
        ("verse", "Verse card", detect_verse, VerseGraphic, 2, slots_none,
         "A scripture reference with the words quoted beside it: the reference, then the words as they are read."),
        ("sacred", "Place card", detect_sacred, SacredGraphic, 1, slots_sacred,
         "A named house of worship or holy site with when it was built and where, with the project's own photo if there is one."),
        ("ages", "Ages timeline", detect_ages, AgesGraphic, 1, slots_none,
         "Three or more things dated in centuries, AD/BC or years in one passage, evenly spaced (not to scale)."),
    ):
        coll.add(Category(key, label, THEMES[key], det, gfx, max_window=mw, min_window=1, slots=slots, about=about, looks=LOOKS[key]))


K.add_once(_DOC.Documentary.key, "verse", add_to, order=_DOC.ORDER)
