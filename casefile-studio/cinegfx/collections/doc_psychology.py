"""v0.4.82 Psychology graphics, added to the documentary collection.

  concept    Concept definition   a term the narration defines ("Cognitive dissonance is the discomfort we feel when ...",
                                  "This ... is known as apophenia"): the term large, the definition as it is read
  study      Study citation       a study or experiment with what it found ("In a 1974 study at Halden University, Mara
                                  Quill followed 240 volunteers for six months and found that ..."): year, institution,
                                  researcher, participants and the finding, each only when said
  ring       Statistic ring       one share of people ("68 per cent of the volunteers defended ...", "1 in 4 adults ..."):
                                  a ring filling to the per cent (or a row of figures, N lit of M), with the narration's words
  brain      Brain region         a brain region the narration names and describes ("The amygdala, the brain's alarm
                                  system, ..."): a plain side-view diagram of a brain with that region lit and labelled

Everything on screen is the narration's or a fixed label; per cents are not turned into fractions or back. The brain
is a generic diagram (no scan, no person's brain).
"""
from __future__ import annotations

import functools
import re

from PIL import Image, ImageDraw

from .. import anim as A
from .. import draw as D
from ..core import Category, Graphic
from ..theme import Theme
from . import _kit as K
from . import documentary as _DOC  # the collection is registered before these are added

N = K.NUMW_I
YR = r"(?:19[0-9]{2}|20[0-4][0-9]|18[0-9]{2})"
PEOPLE = (r"participants|people|adults|children|kids|patients|respondents|subjects|students|volunteers|women|men|teenagers|teens|"
          r"parents|users|voters|employees|workers|Americans|Britons|Europeans|survivors|veterans|smokers|twins|infants|babies|"
          r"mothers|fathers|couples|soldiers|doctors|nurses|prisoners|inmates|those surveyed|those asked|those tested|those studied")


# ============================================================ 1. CONCEPT DEFINITION (concept)

TERM_HEADS = (r"effect|bias|dissonance|syndrome|disorder|fallacy|heuristic|paradox|complex|conditioning|helplessness|attachment|"
              r"reinforcement|projection|denial|repression|priming|anchoring|framing|conformity|obedience|empathy|resilience|"
              r"rumination|mindset|flow|placebo|nocebo|amnesia|dissociation|neuroplasticity|theory|hypothesis|principle|instinct|"
              r"reflex|response|phenomenon|threshold|gap|trap|spiral|loop|fatigue|blindness|illusion|apophenia|pareidolia|"
              r"catharsis|transference|sublimation|narcissism|anxiety|grief|trauma|shame|guilt|habituation|extinction")
DEF_HEADS = (r"tendency|phenomenon|discomfort|feeling|belief|state|process|condition|habit|pattern|ability|capacity|idea|"
             r"instinct|urge|need|fear|way|failure|inability|act|practice|experience|sense|illusion|error|shortcut|reaction|"
             r"response|drive|mechanism|strategy|disorder|stress|anxiety|bias|habit|loss|change|gap|reluctance|willingness")
CONCEPT_RE = re.compile(rf"^(?P<term>(?:[A-Z][a-z’'-]+|[A-Z]{{2,}})(?:\s+[a-z’'-]+){{0,3}})\s+(?:is|describes|refers to)\s+(?:the|a|an|our|that)\s+"
                        rf"(?P<def>(?:[a-z’'-]+\s+){{0,3}}?(?:{DEF_HEADS})\b[^.;]{{0,200}})")
KNOWN_RE = re.compile(r"^(?P<def>(?:This|The|That|Such an?)\s+[^,;]{8,160}?)\s+(?:is|has been|was)\s+(?:known as|called|termed|named|dubbed)\s+"
                      r"(?:the\s+)?[“\"]?(?P<term>[a-zA-Z][a-z’'-]+(?:\s+[a-z’'-]+){0,3})[”\"]?\s*[.,;]?")
_NOT_TERM = {"He", "She", "It", "They", "We", "This", "That", "There", "Here", "What", "Which", "Who", "His", "Her", "Their", "Its", "One"}


@K.safe
def detect_concept(story, a, b):
    s = story.sentences[a]
    m = CONCEPT_RE.match(s.text)
    if m:
        term = m.group("term")
        head = term.split()[-1].lower()
        if term.split()[0] in _NOT_TERM or term in story.people or K.is_club(term):
            return None
        if not re.fullmatch(TERM_HEADS, head) and len(term.split()) > 2:
            return None
        definition = s.text[m.start("term"):].strip()
        return 0.86 + (0.04 if re.fullmatch(TERM_HEADS, head) else 0), {"term": term, "def": definition, "phrase": term}, [f"defines {term}"]
    m = KNOWN_RE.match(s.text)
    if m:
        term = m.group("term")
        return 0.86, {"term": term, "def": s.text.strip(), "phrase": term}, [f"names {term}"]
    return None


class ConceptGraphic(Graphic):
    def build(self):
        p, th = self.p, self.th
        self.t0, self.t1 = K.read_window(self, p["def"])
        self.t_term = max(0.3, self.at(p["phrase"], default=0.5) - 0.05)
        self.fs, self.lines = K.fit_block(p["def"], th.body, 1560, 64, 30, 4, 5)
        self.ts = K.fit(p["term"], th.display, 1600, 170, 60)
        lh = int(D.lead(th.body, self.fs) * 1.25)
        self.top = max(200, 540 - (self.ts * 1.32 + 60 + lh * len(self.lines)) / 2)
        self.cue(0.05, "whoosh-short-1", -12, "card")
        self.cue(self.t_term, "pulse-low-1", -12, "the term")
        self.cue(self.out, "rwhoosh-2", -11, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        e = A.ease(t, self.t_term, 0.5, A.out_quint)
        term = p["term"][0].upper() + p["term"][1:]
        ts, y = self.ts, self.top
        D.text(c, "DEFINITION", th.label, 24, th.accent, 160, y - 60, A.ease(t, 0.1, A.FAST) * e_out, tracking=0.3)
        D.text(c, term, th.display, ts, th.ink, 160, y, e * e_out, clip=(150, y - 20, 160 + 1640 * e + 20, y + ts * 1.5))
        el = A.ease(t, self.t_term + 0.2, 0.5, A.out_cubic)
        D.rect(c, 160, y + ts * 1.32, 160 + 220 * el, y + ts * 1.32 + 6, th.c("accent"), e_out)
        lh = int(D.lead(th.body, self.fs) * 1.25)
        K.reveal(c, self.lines, th.body, self.fs, th.muted, 160, y + ts * 1.32 + 60, lh, t, self.t0, self.t1, e_out)


# ============================================================ 2. STUDY CITATION (study)

STUDY_W = r"study|experiment|survey|trial|clinical trial|meta-analysis|review|paper|research project|poll"
STUDY_RE = re.compile(rf"\b(?:a|an|the|one|their|her|his)\s+(?:(?P<y>{YR})\s+)?(?:(?:landmark|famous|small|large|major|new|longitudinal|controversial|follow-up|national|decades-long|ten-year)\s+)*(?P<w>{STUDY_W})\b", re.I)
INST_RE = re.compile(r"\b(?:at|by|from)\s+(?:the\s+)?(?P<inst>University of [A-Z][\w-]+(?:\s+[A-Z][\w-]+)?|[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+){0,3}\s+(?:University|College|Institute|Hospital|School|Center|Centre|Laboratory|Lab|Clinic))\b")
RESEARCHER_RE = re.compile(r"\b(?:Dr\.?|Professor|psychologist|researcher|psychiatrist|neuroscientist|scientist)\s+(?P<who>[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+){0,2})")
PART_RE = re.compile(rf"\b(?P<n>\d[\d,]*|{N})\s+(?P<who>{PEOPLE})\b")
DUR_RE = re.compile(rf"\bfor\s+(?P<d>(?:\d+|{N}|(?:[a-z]+-)?[a-z]+)\s+(?:days|weeks|months|years|decades))\b")
FIND_RE = re.compile(r"\b(?P<v>found|showed|discovered|concluded|revealed|suggested|reported|demonstrated)\s+(?:that\s+)?(?P<f>[^.;]{8,220})")
LEAD_YR = re.compile(rf"^\s*In\s+({YR}),")


@K.safe
def detect_study(story, a, b):
    s = story.sentences[a]
    m = STUDY_RE.search(s.text)
    if not m:
        return None
    text = story.window_text(a, b)
    fm = FIND_RE.search(text, m.end())
    if not fm or (b - a > 1 and fm.start() < len(s.text)):
        return None
    year = m.group("y") or (LEAD_YR.match(s.text).group(1) if LEAD_YR.match(s.text) else "")
    im = INST_RE.search(s.text)
    rm = RESEARCHER_RE.search(s.text)
    who = rm.group("who") if rm else next((p for p in s.people if p not in (im.group("inst") if im else "")), "")
    pm = PART_RE.search(s.text)
    part = None
    if pm:
        v = K.number(pm.group("n").replace(",", ""))
        if v and v >= 2:
            part = {"n": pm.group("n"), "who": pm.group("who"), "phrase": pm.group(0)}
    dm = DUR_RE.search(s.text)
    dur = ""
    if dm:
        n0 = dm.group("d").split()[0]
        if K.number(n0) is not None or "-" in n0 or n0.isdigit():
            dur = dm.group("d")
    fields = sum(bool(x) for x in (year, im, who, part))
    if fields < 2:
        return None
    return 0.86 + 0.02 * min(3, fields - 2), {"kind": m.group("w").upper(), "year": year, "inst": im.group("inst") if im else "", "who": who,
                                              "part": part, "dur": dur, "verb": fm.group("v"), "finding": fm.group("f").strip(),
                                              "said": fm.group(0).strip(),
                                              "phrase": m.group(0)}, [f"a {m.group('w')} with {fields} details and its finding"]


class StudyGraphic(Graphic):
    def build(self):
        p, th = self.p, self.th
        self.t0 = max(0.3, self.at(p["phrase"], default=0.5) - 0.05)
        self.t_part = max(self.t0 + 0.4, self.at(p["part"]["phrase"], default=self.t0 + 1.0) - 0.05) if p.get("part") else None
        said = p.get("said") or (p["verb"] + " " + p["finding"])
        fin = said[0].upper() + said[1:]
        self.f0, self.f1 = K.read_window(self, p["finding"])
        self.f0 = max(self.f0, self.t0 + 0.6)
        self.fs, self.lines = K.fit_block(fin, th.body, 1680, 60, 28, 3, 4)
        self.cue(0.05, "paper-1", -12, "card")
        self.cue(self.t0, "click-muted-1", -12, "the study")
        if self.t_part:
            self.cue(self.t_part, "ticker-2", -14, "participants")
        self.cue(self.f0, "pulse-low-2", -13, "the finding")
        self.cue(self.out, "rwhoosh-2", -11, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        kick = p["kind"] + (" · " + p["year"] if p.get("year") else "")
        title = (p.get("inst") or p.get("who") or "").upper()
        K.header(c, th, kick, title, t, e_out)
        y = 290
        if p.get("who") and p.get("inst"):
            D.text(c, p["who"].upper(), th.heading, 48, th.muted, 120, y, A.ease(t, self.t0 + 0.2, A.FAST) * e_out, tracking=0.04)
            y += 110
        x = 120
        if self._row_wide():
            return self._draw_stacked(c, t, y, e_out)
        if self.t_part and p.get("part"):
            ep = A.ease(t, self.t_part, A.FAST)
            pt = p["part"]
            num = pt["n"].upper()
            D.text(c, num, th.display, 150, th.accent, x, y, ep * e_out)
            nw = D.measure(num, th.display, 150)[0] * 1.06 + 24
            D.text(c, pt["who"].upper(), th.heading, 44, th.ink, x + nw, y + 92, ep * e_out)
            x += nw + D.measure(pt["who"].upper(), th.heading, 44)[0] * 1.08 + 80
        if p.get("dur"):
            ed = A.ease(t, (self.t_part or self.t0) + 0.4, A.FAST)
            D.text(c, "FOR " + p["dur"].upper(), th.heading, 44, th.muted, x, y + 92, ed * e_out)
        D.rect(c, 120, 660, 120 + 1680 * A.ease(t, self.f0 - 0.2, 0.5, A.out_cubic), 663, th.c("muted"), e_out * 0.6)
        lh = int(D.lead(th.body, self.fs) * 1.25)
        K.reveal(c, self.lines, th.body, self.fs, th.ink, 120, 710, lh, t, self.f0, self.f1, e_out)

    def _row_wide(self):
        """v0.5.1 whether the number, who and duration (your own words) overrun the one row they share."""
        th, p = self.th, self.p
        w = 0
        if self.t_part and p.get("part"):
            pt = p["part"]
            w += D.measure(pt["n"].upper(), th.display, 150)[0] * 1.06 + 24 + D.measure(pt["who"].upper(), th.heading, 44)[0] * 1.08 + 80
        if p.get("dur"):
            w += D.measure("FOR " + p["dur"].upper(), th.heading, 44)[0]
        return w > 1680

    def _draw_stacked(self, c, t, y, e_out):
        """v0.5.1 the same parts one under the other, each fitted to the width, above the rule at 660."""
        th, p = self.th, self.p
        rows = []
        if self.t_part and p.get("part"):
            pt = p["part"]
            rows.append((pt["n"].upper(), th.display, 150, 50, th.accent, A.ease(t, self.t_part, A.FAST)))
            rows.append((pt["who"].upper(), th.heading, 44, 20, th.ink, A.ease(t, self.t_part, A.FAST)))
        if p.get("dur"):
            rows.append(("FOR " + p["dur"].upper(), th.heading, 44, 20, th.muted, A.ease(t, (self.t_part or self.t0) + 0.4, A.FAST)))
        sizes = [K.fit(txt, key, 1680, start, lo) for txt, key, start, lo, _, _ in rows]
        total = sum(D.lead(r[1], sz * 1.3) for r, sz in zip(rows, sizes))
        k = min(1.0, (640 - y) / max(1, total))  # the room down to the rule
        for (txt, key, start, lo, col, e), sz in zip(rows, sizes):
            sz = max(14, int(sz * k))
            D.text(c, txt, key, sz, col, 120, y, e * e_out)
            y += D.lead(key, sz * 1.3)
        D.rect(c, 120, 660, 120 + 1680 * A.ease(t, self.f0 - 0.2, 0.5, A.out_cubic), 663, th.c("muted"), e_out * 0.6)
        lh = int(D.lead(th.body, self.fs) * 1.25)
        K.reveal(c, self.lines, th.body, self.fs, th.ink, 120, 710, lh, t, self.f0, self.f1, e_out)


# ============================================================ 3. STATISTIC RING (ring)

RING_RE = re.compile(rf"\b(?P<n>\d{{1,3}}(?:\.\d+)?)\s*(?:%|per cent|percent)\s+of\s+(?P<who>(?:the\s+|all\s+|those\s+)?(?:[a-z]+\s+)?(?:{PEOPLE}))\b(?P<rest>[^.;]{{0,110}})")
INM_RE = re.compile(rf"\b(?P<n>{N})\s+(?:in|out of)\s+(?P<m>{N})\s+(?P<who>(?:[a-z]+\s+)?(?:{PEOPLE}))\b(?P<rest>[^.;]{{0,110}})", re.I)


@K.safe
def detect_ring(story, a, b):
    s = story.sentences[a]
    m = RING_RE.search(s.text)
    if m:
        v = float(m.group("n"))
        if not 0 < v <= 100:
            return None
        return 0.84, {"mode": "pct", "n": m.group("n"), "who": m.group("who"), "rest": m.group("rest").strip(), "phrase": m.group(0)[:30]}, [f"{m.group('n')}% of {m.group('who')}"]
    m = INM_RE.search(s.text)
    if m:
        n, mm = K.number(m.group("n")), K.number(m.group("m"))
        if not n or not mm or not (1 <= n < mm <= 20) or n != int(n) or mm != int(mm):
            return None
        return 0.84, {"mode": "inm", "n": int(n), "m": int(mm), "n_word": m.group("n"), "m_word": m.group("m"), "who": m.group("who"),
                      "rest": m.group("rest").strip(), "phrase": m.group(0)[:30]}, [f"{m.group('n')} in {m.group('m')} {m.group('who')}"]
    return None


def _person(size, color):
    S = 4
    im = Image.new("RGBA", (size * S, int(size * 1.6) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = size * S
    d.ellipse([w * 0.28, 0, w * 0.72, w * 0.44], fill=color)
    d.rounded_rectangle([w * 0.12, w * 0.52, w * 0.88, w * 1.6], radius=int(w * 0.3), fill=color)
    return im.resize((size, int(size * 1.6)), Image.LANCZOS)


class RingGraphic(Graphic):
    def build(self):
        p = self.p
        self.t0 = max(0.3, self.at(p["phrase"], default=0.6) - 0.05)
        self.cue(0.05, "whoosh-short-1", -12, "panel")
        self.cue(self.t0, "sweep-up-1", -13, "the ring fills")
        self.cue(self.t0 + 1.0, "heartbeat-1", -12, "lands")
        self.cue(self.out, "rwhoosh-2", -11, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        e = A.ease(t, self.t0 - 0.2, 0.4)
        f = A.out_cubic(A.prog(t, self.t0, 1.0))
        if p["mode"] == "pct":
            cx, cy, r = 560, 540, 300
            D.blit(c, D.disc(2 * r, th.c("bg2")), cx - r, cy - r, e * e_out)
            D.blit(c, D.disc(2 * r - 72, th.c("bg")), cx - r + 36, cy - r + 36, e * e_out)
            frac = float(p["n"]) / 100 * f
            if frac > 0:
                S = 2
                im = Image.new("RGBA", (2 * r * S, 2 * r * S), (0, 0, 0, 0))
                ImageDraw.Draw(im).arc([0, 0, 2 * r * S - 1, 2 * r * S - 1], -90, -90 + 360 * frac, fill=D.col(th.accent), width=36 * S)
                D.blit(c, im.resize((2 * r, 2 * r), Image.LANCZOS), cx - r, cy - r, e_out)
            dec = len(p["n"].split(".")[1]) if "." in p["n"] else 0
            num = p["n"] if f >= 1 else K.fmt_value(float(p["n"]) * f, dec)
            D.text(c, num + "%", th.display, 170, th.ink, cx, cy - 120, e * e_out, anchor="c")
            tx = 980
        else:
            n, m = p["n"], p["m"]
            per = min(m, 10)
            size = int(min(110, 760 / per - 20))
            rows = (m + per - 1) // per
            x0, y0 = 120, 540 - (rows * size * 1.7) / 2
            for j in range(m):
                lit = j < n and f * m >= j + 0.5
                col, row = j % per, j // per
                ej = A.prog(t, self.t0 - 0.2 + 0.04 * j, 0.3)
                D.blit(c, _person(size, D.col(th.accent if lit else th.muted)), x0 + col * (size + 20), y0 + row * size * 1.7, A.out_cubic(ej) * e_out * (1 if lit else 0.45))
            D.text(c, f"{p['n_word'].upper()} IN {p['m_word'].upper()}", th.display, 120, th.ink, 120, y0 - 170, e * e_out)
            tx = 120 + per * (size + 20) + 60
        ew = A.ease(t, self.t0 + 0.4, A.FAST)
        who = ("OF " if p["mode"] == "pct" else "") + p["who"].upper()
        ws = K.fit(who, th.heading, 1800 - tx, 64, 30)
        D.text(c, who, th.heading, ws, th.accent, tx, 380, ew * e_out)
        if p.get("rest"):
            fs, lines = K.fit_block(p["rest"], th.body, 1800 - tx, 48, 26, 4, 5)
            lh = int(D.lead(th.body, fs) * 1.2)
            for j, ln in enumerate(lines):
                D.text(c, ln, th.body, fs, th.ink, tx, 380 + ws * 1.5 + j * lh, A.ease(t, self.t0 + 0.6 + 0.1 * j, A.FAST) * e_out)


# ============================================================ 4. BRAIN REGION (brain)

# where each region sits on the side-view diagram (front of the head to the left), in the diagram's 900 x 640 box
REGIONS = {
    "prefrontal cortex": (150, 230), "frontal lobe": (240, 170), "frontal lobes": (240, 170), "motor cortex": (420, 92), "parietal lobe": (580, 140),
    "parietal lobes": (580, 140), "occipital lobe": (800, 300), "visual cortex": (800, 320), "temporal lobe": (420, 440), "temporal lobes": (420, 440),
    "cerebellum": (660, 505), "brainstem": (560, 575), "brain stem": (560, 575), "amygdala": (390, 405), "hippocampus": (470, 400),
    "hypothalamus": (420, 365), "thalamus": (480, 315), "insula": (380, 320), "anterior cingulate cortex": (330, 225), "cingulate cortex": (380, 215),
    "Broca's area": (235, 335), "Wernicke's area": (610, 340), "nucleus accumbens": (330, 335), "striatum": (400, 290), "basal ganglia": (410, 300),
    "corpus callosum": (450, 230), "orbitofrontal cortex": (170, 330), "pituitary gland": (400, 420), "pineal gland": (520, 300),
}
_REG_ALT = "|".join(sorted((re.escape(k).replace("'", "['’]") for k in REGIONS), key=len, reverse=True))
BRAIN_RE = re.compile(rf"\b(?:the\s+|its\s+|our\s+|their\s+)?(?P<r>{_REG_ALT})\b(?:\s*,\s*(?P<app>(?:the|a|an|our)\s+[^,;.]{{4,70}}?)\s*,)?(?P<pred>[^.;]{{0,140}})", re.I)
PRED_RE = re.compile(r"^\s*(?:(?:which|that)\s+|(?:is|are)\s+(?:responsible for|involved in|key to|central to|linked to)\s+|"
                     r"(?:controls|regulates|handles|processes|governs|stores|helps|shapes|drives|detects|manages|coordinates|reacted|reacts|fires|fired|lit up|lights up|activates|activated))")


@K.safe
def detect_brain(story, a, b):
    s = story.sentences[a]
    m = BRAIN_RE.search(s.text)
    if not m:
        return None
    key = next(k for k in REGIONS if re.fullmatch(re.escape(k).replace("'", "['’]"), m.group("r"), re.I))
    app = (m.group("app") or "").strip()
    pred = (m.group("pred") or "").strip().lstrip(",").strip()
    if not app and not PRED_RE.match(pred):
        return None  # a region named in passing, with nothing said about it, is not a label
    pred = K.headline(pred, limit=60) if pred else ""
    return 0.86 + (0.04 if app else 0), {"region": key, "said": m.group("r"), "app": app, "pred": pred, "phrase": m.group("r")}, [f"the {key} described"]


@functools.lru_cache(maxsize=16)
def _brain(fill, line, w=900, h=640):
    """A plain side-view brain: the cerebrum, the temporal lobe, the cerebellum and the stem, with a few folds."""
    S = 3
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f, ln = fill, line
    lw = 5 * S
    shapes = [("e", (60, 70, 480, 470)), ("e", (300, 30, 780, 390)), ("e", (560, 120, 870, 460)), ("e", (200, 250, 680, 525)),
              ("e", (120, 120, 760, 470)), ("e", (520, 410, 800, 590))]
    for kind, (x0, y0, x1, y1) in shapes:  # outlines first, then fills, so the union reads as one outline
        d.ellipse([(x0 - 5) * S, (y0 - 5) * S, (x1 + 5) * S, (y1 + 5) * S], fill=ln)
    d.rounded_rectangle([525 * S, 470 * S, 600 * S, 640 * S], radius=30 * S, fill=ln)
    for kind, (x0, y0, x1, y1) in shapes:
        d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], fill=f)
    d.rounded_rectangle([530 * S, 470 * S, 595 * S, 640 * S], radius=28 * S, fill=f)
    d.ellipse([520 * S, 410 * S, 800 * S, 590 * S], outline=ln, width=lw)  # the cerebellum's edge
    # folds: the central and lateral sulci and a few gyri
    for arc in ((330, 60, 560, 420, 200, 300), (180, 120, 520, 380, 210, 290), (520, 100, 820, 420, 240, 330),
                (120, 160, 360, 420, 180, 260), (560, 200, 860, 470, 260, 350), (250, 260, 640, 470, 190, 250)):
        x0, y0, x1, y1, a0, a1 = arc
        d.arc([x0 * S, y0 * S, x1 * S, y1 * S], a0, a1, fill=ln, width=lw)
    for k in range(4):  # the cerebellum's folia
        d.arc([(545 + k * 8) * S, (430 + k * 30) * S, (775 - k * 8) * S, (560 + k * 6) * S], 200, 340, fill=ln, width=3 * S)
    return im.resize((w, h), Image.LANCZOS)


class BrainGraphic(Graphic):
    def build(self):
        p = self.p
        self.t0 = max(0.3, self.at(p["phrase"], default=0.6) - 0.05)
        self.cue(0.05, "whoosh-short-1", -12, "diagram")
        self.cue(self.t0, "pulse-low-1", -11, "the region lights")
        self.cue(self.t0 + 0.4, "heartbeat-2", -14, "label")
        self.cue(self.out, "rwhoosh-2", -11, "out")

    def draw(self, c, t):
        th, p = self.th, self.p
        e_out = K.e_out(self, t)
        e = A.ease(t, 0.1, 0.5, A.out_cubic)
        bx, by = 80, 250
        D.blit(c, _brain(D.col(th.bg2), D.col(th.muted)), bx, by + (1 - e) * 30, e * e_out)
        rx, ry = REGIONS[p["region"]]
        x, y = bx + rx, by + ry
        el = A.ease(t, self.t0, 0.5, A.out_back)
        if el > 0:
            pulse = 1 + 0.06 * (1 - abs(((t - self.t0) % 1.6) / 0.8 - 1)) if t > self.t0 + 0.5 else 1
            for k, (rad, al) in enumerate(((95, 0.18), (70, 0.3), (48, 0.55))):
                d = int(2 * rad * min(1.2, el) * pulse)
                D.blit(c, D.disc(d, th.c("accent")), x - d / 2, y - d / 2, al * e_out)
            D.blit(c, D.disc(34, th.c("accent"), th.c("ink"), 4), x - 17, y - 17, min(1, el) * e_out)
        ea = A.ease(t, self.t0 + 0.3, 0.45, A.out_cubic)
        lx = 1080
        if ea > 0:
            D.polyline(c, [(x + 20, y), (x + 20 + (lx - 40 - x - 20) * ea, y)], th.c("accent"), 4, e_out)
            name = p["said"].upper()
            ns = K.fit(name, th.display, 1800 - lx, 110, 48)
            D.text(c, name, th.display, ns, th.ink, lx, y - ns * 0.75, ea * e_out)
            sub = p.get("app") or p.get("pred") or ""
            if sub:
                fs = K.fit(sub, th.body, 1800 - lx, 48, 26, lines=3)
                for j, ln in enumerate(D.wrap(sub, th.body, fs, 1800 - lx)[:3]):
                    D.text(c, ln, th.body, fs, th.accent, lx, y + ns * 0.55 + j * D.lead(th.body, fs) * 1.2, A.ease(t, self.t0 + 0.6, A.FAST) * e_out)
        D.text(c, "THE BRAIN", th.label, 24, th.accent, 120, 104, A.ease(t, 0.1, A.FAST) * e_out, tracking=0.22)


# ============================================================ registration

THEMES = {
    "concept": Theme("doc-concept", bg="#0A0E14", bg2="#141A24", ink="#F1F5FA", muted="#AAB4C3", accent="#7FB8FF", accent2="#C6A6FF",
                     display="oswald", heading="oswald-md", body="caladea", label="inter-bold"),
    "study": Theme("doc-study", bg="#0B0E12", bg2="#151A21", ink="#F1F4F8", muted="#9AA4B2", accent="#7FB8FF", accent2="#F4C152",
                   display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "ring": Theme("doc-ring", bg="#0A0D13", bg2="#1A2130", ink="#F2F5FA", muted="#97A1B3", accent="#62D0E8", accent2="#C6A6FF",
                  display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
    "brain": Theme("doc-brain", bg="#090C12", bg2="#1A2130", ink="#F1F4FA", muted="#7F8BA0", accent="#FF7AA8", accent2="#7FB8FF",
                   display="oswald", heading="oswald-md", body="dm-sans", label="inter-bold"),
}
_F = ("bg", "bg2", "ink", "muted", "accent", "accent2")


def _set(*colors):
    return dict(zip(_F, colors))


def _looks(name, b, c, why, lock=False):
    return {"palettes": [("A", name, None), b, c], "size": (0.85, 1.15), "fonts": ("condensed", "sans", "serif"), "place": True,
            "present": {"prefer": "own", "why": why, **({"lock": True} if lock else {})}}


LOOKS = {
    "concept": _looks("Cold blue", ("B", "Warm paper dark", _set("#120E0B", "#211A15", "#FAF5EF", "#B0A598", "#F4A152", "#E58A8A")),
                      ("C", "Violet", _set("#100B1A", "#1C1530", "#FBF7FF", "#ADA3C2", "#C6A6FF", "#7FB8FF")),
                      "the term large, the definition as it is read"),
    "study": _looks("Lab blue", ("B", "Graphite & gold", _set("#0D0E10", "#1A1C20", "#F4F5F7", "#9499A3", "#F4C152", "#7FB8FF")),
                    ("C", "Green", _set("#08130F", "#11221B", "#EEF6F2", "#93A89F", "#3DD6A3", "#F4C152")),
                    "a study's details and what it found"),
    "ring": _looks("Cyan ring", ("B", "Violet ring", _set("#100B1A", "#221B38", "#FBF7FF", "#ADA3C2", "#C6A6FF", "#62D0E8")),
                   ("C", "Amber ring", _set("#0E0B06", "#221C12", "#FBF6EA", "#A79C86", "#F4C152", "#62D0E8")),
                   "a ring filling to the share of people"),
    "brain": _looks("Neural pink", ("B", "Cold cyan", _set("#090C12", "#1A2130", "#F1F4FA", "#7F8BA0", "#62D0E8", "#FF7AA8")),
                    ("C", "Amber", _set("#0E0B06", "#221C12", "#FBF6EA", "#8F8572", "#F4C152", "#62D0E8")),
                    "a plain brain diagram with the region lit", lock=True),
}


def slots_none(p):
    return []


def add_to(coll):
    for key, label, det, gfx, mw, about in (
        ("concept", "Concept definition", detect_concept, ConceptGraphic, 1, "A term the narration defines: the term large, the definition as it is read."),
        ("study", "Study citation", detect_study, StudyGraphic, 2,
         "A study or experiment and what it found, with its year, institution, researcher and participants when said."),
        ("ring", "Statistic ring", detect_ring, RingGraphic, 1, "One share of people (a per cent, or N in M) as a ring or a row of figures."),
        ("brain", "Brain region", detect_brain, BrainGraphic, 1, "A brain region the narration names and describes, lit on a plain diagram."),
    ):
        coll.add(Category(key, label, THEMES[key], det, gfx, max_window=mw, min_window=1, slots=slots_none, about=about, looks=LOOKS[key]))


K.add_once(_DOC.Documentary.key, "concept", add_to, order=_DOC.ORDER)
