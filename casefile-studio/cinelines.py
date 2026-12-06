"""v0.4.97 Each line of a cinematic graphic on its own time.

A cinematic graphic reveals its lines (a list item, a step, a date, an outcome, the marked words of a finding ...) when
the narration says them: every reveal is read from the graphic's word clock (cinegfx `Graphic.at` / `span` /
`Timeline.phrase` / the words themselves). So a line is a stretch of the graphic's own words, and moving a line means
those words are treated as landing at another time:

  * `lines(item)` finds the lines in the item's narration text, from the design's own fields (`SPECS` per category,
    a generic reading of the payload otherwise): [{key, label, text, at, hold, i0, i1, ia}]
      - `at`: when the line's anchor word is said, on the timeline, to the millisecond (the narration's timing);
      - words i0..i1-1 belong to the line (from its first phrase up to the next line's), ia is the anchor word;
      - `hold`: how long the graphic must last after `at` for this line to be read (its last word + TAIL, or
        LAST_HOLD after it lands).
  * An item's `line_at` = {key: timeline seconds} holds only the lines you moved (`clean_line_at` keeps each between
    the lines before and after it, and not before the graphic comes up). Nothing moved: no `line_at`, and the graphic is
    drawn exactly as before (same words, same frames, same cache key).
  * `moved_words(item)` gives the word clock the graphic is built from: each moved line's words shifted together by
    (its time - its narration time), nothing else touched. Preview, export and the graphic's sound cues are all built
    from that one clock, so they match.

The words on screen never change: only when a line comes in.
"""
from __future__ import annotations

import re

from cinegfx.timing import find

TAIL = 0.25        # cinematic.TAIL / LAST_HOLD (kept here so this module has no import cycle)
LAST_HOLD = 1.0
MIN_PAUSE = 0.12


def _s(v):
    return v.strip() if isinstance(v, str) else ""


def L(kind, show, anchor, start=(), group=None, sentence=False, alts=(), fixed=False):
    """One line the design reveals: `anchor` is the phrase it comes in on; `start` phrases said just before it that belong
    to it (a timeline event's "At 6:10 p.m." before its clock); `group` searches the phrases in order after the previous
    one of the same group (a list read in order); `sentence`: the line comes in when its sentence starts; `alts`: other
    wordings of the anchor tried in turn when it is not found ("Judge Alan Reyes", else "Alan Reyes"); `fixed`: the design
    brings this line in with the graphic itself whatever is said (a listing's heading), so it moves with "Comes up at"."""
    return {"kind": kind, "show": _s(show) or _s(anchor), "anchor": _s(anchor), "start": [_s(x) for x in start if _s(x)],
            "group": group, "sentence": sentence, "alts": [_s(x) for x in alts if _s(x)], "fixed": fixed}


# ---------------------------------------------------------------- what each design reveals (true crime)

def _findings(p):
    out = [L("Finding", f"{_s(it.get('label'))} — {_s(it.get('status'))}".strip(" —"), it.get("phrase"), group="items")
           for it in p.get("items") or [] if isinstance(it, dict)]
    q = p.get("quote")
    if isinstance(q, dict) and _s(q.get("quote")):
        out.append(L("Quote", q["quote"], q["quote"]))
    return out


def _timeline(p):
    out = []
    for e in p.get("events") or []:
        if not isinstance(e, dict):
            continue
        date = _s(e.get("phrase_date"))
        show = " · ".join(x for x in (date, _s(e.get("label"))) if x)
        clause = _s(e.get("phrase_clause"))[:24]
        # the card comes in with its clause ("At 6:10 p.m., a coworker ..."), the date lands on its words
        out.append(L("Date", show, clause or date, start=[date] if clause else [], group="events"))
    return out


def _contradiction(p):
    out = []
    for side in ("official", "family"):
        for k in p.get(side) or []:
            if isinstance(k, dict):
                out.append(L("Statement", f"{_s(k.get('who'))}: {_s(k.get('text'))}".strip(": "), k.get("phrase"), sentence=True))
    return out


def _legal(p):
    out = [L("Date", p.get("date_phrase"), p.get("date_phrase"))] if _s(p.get("date_phrase")) else []
    out += [L("Outcome", p.get("outcome"), _s(p.get("outcome")))] if _s(p.get("outcome")) else []
    out += [L("Charge", c, c, group="charges") for c in p.get("charges") or [] if _s(c)]
    if _s(p.get("attrib")):
        out.append(L("Attribution", p["attrib"], p["attrib"]))
    if _s(p.get("court")):
        out.append(L("Court", p["court"], p["court"]))
    if _s(p.get("judge")):
        title = _s(p.get("judge_title")) or "Judge"
        out.append(L("Judge", f"{title} {p['judge']}", f"{title} {p['judge']}", alts=[p["judge"]]))  # else the name alone
    return out


def _digital(p):
    out = [L("Evidence item", it.get("label"), it.get("phrase"), start=[it.get("status_phrase")], group="items")
           for it in p.get("items") or [] if isinstance(it, dict)]
    out += [L("Route step", r.get("what") or r.get("phrase"), r.get("phrase"), group="route")
            for r in p.get("route") or [] if isinstance(r, dict)]
    return out


def _turning(p):
    out = [L("Question", p.get("question"), p.get("question"))] if _s(p.get("question")) else []
    for k, kind in (("date_phrase", "The answer"), ("event_phrase", "Event"), ("event", "Event"), ("charge", "Charge")):
        if _s(p.get(k)):
            out.append(L(kind, p[k], p[k]))
    return out


def _dossier(p):
    out = [L(_s(r.get("label")).capitalize() or "Row", f"{_s(r.get('label')).capitalize()}: {_s(r.get('value'))}".strip(": "),
             r.get("phrase"), group="rows") for r in p.get("rows") or [] if isinstance(r, dict)]
    if _s(p.get("status_phrase")):
        out.append(L("Status", p.get("status") or p["status_phrase"], p["status_phrase"]))
    return out


def _messages(p):
    return [L("Message", e.get("text") or f"{_s(e.get('kind'))} {_s(e.get('length'))}".strip(), e.get("phrase"), group="entries")
            for e in p.get("entries") or [] if isinstance(e, dict)]


def _distance(p):
    out = []
    for k, kind in (("a_phrase", "From"), ("b_phrase", "To"), ("dist_phrase", "Distance"), ("travel", "Travel time")):
        if _s(p.get(k)):
            out.append(L(kind, p[k], p[k]))
    w = p.get("window")
    if isinstance(w, list) and w and _s(w[0]):
        out.append(L("Time window", " – ".join(_s(x) for x in w), _s(w[0]).split()[0]))
    return out


def _money(p):
    out = []
    for it in p.get("items") or []:
        if isinstance(it, dict):
            out.append(L("Amount", f"{_s(it.get('amount'))} · {_s(it.get('label'))}".strip(" ·"), it.get("phrase"), group="items"))
            if _s(it.get("ben_phrase")):
                out.append(L("Beneficiary", it.get("beneficiary") or it["ben_phrase"], it["ben_phrase"]))
    return out


def _keyfact(p):
    return [L(kind, p.get(k), p.get(k)) for k, kind in (("kicker", "Lead-in"), ("fact", "Fact"), ("sub", "Follow-up")) if _s(p.get(k))]


def _steps(p):
    return [L("Step", s, s, group="items") for s in p.get("items") or [] if _s(s)]


def _listing(p):
    return ([L("Heading", p.get("title"), p.get("title"), fixed=True)] if _s(p.get("title")) else []) + \
        [L("Item", s, s, group="items") for s in p.get("items") or [] if _s(s)]


def _quote(p):
    return [L("Quote", p.get("quote"), p.get("quote"))] if _s(p.get("quote")) else []


def _relations(p):
    out = [L("Centre", p.get("center"), p.get("center"))] if _s(p.get("center")) else []
    return out + [L("Link", f"{_s(x.get('rel'))}: {_s(x.get('name'))}".strip(": "), x.get("name"), group="links")
                  for x in p.get("links") or [] if isinstance(x, dict)]


def _location(p):
    out = []
    if _s(p.get("event")):
        out.append(L("What happened", p["event"], p["event"].split()[-1]))
    if _s(p.get("place")):
        out.append(L("Place", p["place"], p["place"]))
    if _s(p.get("region")):
        out.append(L("Region", p["region"], p["region"].split(",")[0]))
    return out


def _evidence(p):
    # the card comes in on the finding's first words; the marked words are their own line inside it
    out = [L("Finding", p.get("finding"), " ".join(_s(p.get("finding")).split()[:3]))] if _s(p.get("finding")) else []
    return out + ([L("Marked words", p.get("mark"), _s(p.get("mark")).rstrip("…"))] if _s(p.get("mark")) else [])


SPECS = {
    "truecrime": {"findings": _findings, "timeline": _timeline, "contradiction": _contradiction, "legal": _legal,
                  "digital": _digital, "turning": _turning, "dossier": _dossier, "messages": _messages, "distance": _distance,
                  "money": _money, "keyfact": _keyfact, "steps": _steps, "listing": _listing, "quote": _quote,
                  "transcript": _quote, "relations": _relations, "location": _location, "evidence": _evidence},
    "documentary": {"timeline": _timeline},
}


# Designs whose first line comes in with the graphic itself, whatever is said (found by moving every line of every
# design and comparing frames, tests/test_v097.py): that line moves with "Comes up at", not on its own.
FIXED_FIRST = {("combat", "legacy"), ("combat", "record"), ("combat", "result"), ("documentary", "timeline"),
               ("documentary", "era"), ("documentary", "concept")}


# ---------------------------------------------------------------- any other design: read its payload

_PRI = ("phrase_date", "year_phrase", "date_phrase", "phrase", "phrase_l", "phrase_m", "phrase_k", "status_phrase",
        "phrase_clause")
_SHOW = ("label", "text", "title", "name", "value", "verb", "round", "date")


def _singular(k):
    k = k.replace("_", " ").strip()
    if k.endswith("ies"):
        k = k[:-3] + "y"
    elif k.endswith("s") and not k.endswith("ss"):
        k = k[:-1]
    return k.capitalize() or "Line"


def _generic(p):
    out = []
    for k, v in p.items():
        if isinstance(v, list) and v:
            kind = _singular(k)
            for el in v:
                if isinstance(el, str) and len(el.strip()) > 1:
                    out.append(L(kind, el, el, group=k))
                elif isinstance(el, dict):
                    pri = [el[x] for x in _PRI if _s(el.get(x))]
                    if not pri:
                        continue
                    show = next((_s(el[x]) for x in _SHOW if _s(el.get(x))), pri[0])
                    out.append(L(kind, show, pri[0], start=pri[1:], group=k))
        elif isinstance(v, str) and ("phrase" in k) and len(v.strip()) > 1:
            name = re.sub(r"_?phrase_?", " ", k).replace("_", " ").strip()
            out.append(L(name.capitalize() if name else "Line", v, v))
    return out


# ---------------------------------------------------------------- finding the lines in the narration

def _sentence_start(text, pos):
    m = None
    for m in re.finditer(r"[.?!][”\"’']?\s+", text[:pos]):
        pass
    return m.end() if m else 0


def _word_at(words, pos):
    """The index of the word containing char `pos`, else the next word (len(words) when past the last)."""
    for k, w in enumerate(words):
        if int(w[4]) > pos:
            return k
    return len(words)


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())[:16] or "line"


def lines(item):
    """The graphic's lines in reading order: [{key, label, text, at, hold, fixed, i0, i1, ia}] (see the module notes)."""
    text, words, p = item.get("text") or "", item.get("words") or [], item.get("payload") or {}
    if not text or not words or not isinstance(p, dict):
        return []
    spec = (SPECS.get(item.get("collection")) or {}).get(item.get("category"))
    try:
        cands = spec(p) if spec else _generic(p)
    except (TypeError, KeyError, AttributeError, IndexError, ValueError):
        cands = []
    after, found = {}, []
    for order, c in enumerate(cands):
        if not c["anchor"]:
            continue
        lo = after.get(c["group"], 0) if c["group"] else 0
        a, anchor = -1, ""
        for anchor in [c["anchor"]] + c["alts"]:
            a = find(text, anchor, lo)
            if a >= 0:
                break
        if a < 0:
            continue
        if c["group"]:
            after[c["group"]] = a + len(anchor)
        s0 = min([a] + [x for x in (find(text, s, lo) for s in c["start"]) if 0 <= x <= a])
        span = (a, a + len(anchor))
        if c["sentence"]:
            s0 = a = _sentence_start(text, a)
            if s0 == 0:  # the graphic's first sentence: its card comes in with the graphic (the design's own floor)
                c = dict(c, fixed=True)
        found.append((_word_at(words, s0), order, _word_at(words, a), c, span))
    found = [f for f in found if f[0] < len(words)]
    found.sort(key=lambda f: (f[0], f[1]))
    kept, seen = [], set()
    for f in found:
        # one line per word; a phrase inside another line's own phrase is part of that line ("12," in "October 12, 2023")
        if f[0] in seen or any(k[4][0] <= f[4][0] and f[4][1] <= k[4][1] for k in kept):
            continue
        seen.add(f[0])
        kept.append(f)
    if kept and (item.get("collection"), item.get("category")) in FIXED_FIRST:
        kept[0] = kept[0][:3] + (dict(kept[0][3], fixed=True),) + kept[0][4:]
    out, counts = [], {}
    for c in kept:
        counts[c[3]["kind"]] = counts.get(c[3]["kind"], 0) + 1
    n_of = {}
    start = float(item.get("start") or 0.0)
    for i, (i0, _, ia, c, _) in enumerate(kept):
        i1 = kept[i + 1][0] if i + 1 < len(kept) else len(words)
        ia = min(max(ia, i0), i1 - 1)
        kind = c["kind"]
        n_of[kind] = n_of.get(kind, 0) + 1
        at0 = float(words[ia][1])
        last = words[i1 - 1]
        hold = max(float(last[2]) - at0 + TAIL, float(last[1]) - at0 + LAST_HOLD)
        show = re.sub(r"\s+", " ", c["show"]).strip()
        out.append({
            "key": f"{_slug(kind)}{n_of[kind]}",
            "label": kind if counts[kind] == 1 else f"{kind} {n_of[kind]}",
            "text": show if len(show) <= 90 else show[:89].rsplit(" ", 1)[0] + "…",
            "at": round(start + at0, 3), "hold": round(hold, 3), "fixed": bool(c["fixed"]), "i0": i0, "i1": i1, "ia": ia,
        })
    return out


PUBLIC = ("key", "label", "text", "at", "hold", "fixed")


def public(lns):
    """What the item keeps (and the editor reads): key, label, text, at (narration), hold, fixed (comes up with the
    graphic: no time of its own)."""
    return [{k: ln[k] for k in PUBLIC} for ln in lns]


def clean_line_at(v, lns, start):
    """Only the lines you moved, each kept between the lines before and after it (their times as moved) and not before
    the graphic comes up: {key: timeline seconds, to the millisecond}. A line set back on its narration time is dropped."""
    if not isinstance(v, dict) or not lns:
        return {}
    want = {}
    for ln in lns:
        x = None if ln.get("fixed") else v.get(ln["key"])
        try:
            x = float(x)
        except (TypeError, ValueError):
            continue
        if x == x and abs(x) != float("inf"):
            want[ln["key"]] = x
    eff = [want.get(ln["key"], ln["at"]) for ln in lns]
    out = {}
    for i, ln in enumerate(lns):
        if ln["key"] not in want:
            continue
        lo = max(float(start), eff[i - 1] if i else float(start))
        hi = eff[i + 1] if i + 1 < len(lns) else float(start) + 600.0 - ln["hold"]
        x = want[ln["key"]] if lo > hi else min(max(want[ln["key"]], lo), hi)
        x = round(x, 3)
        eff[i] = x
        if abs(x - ln["at"]) >= 0.0005:
            out[ln["key"]] = x
    return out


def dur_of(item):
    """The graphic's narration length, made longer when a moved line needs it to be read (never shorter)."""
    d = float(item["dur"])
    la = item.get("line_at")
    if la:
        s = float(item["start"])
        for ln in item.get("lines") or []:
            if ln["key"] in la:
                d = max(d, float(la[ln["key"]]) - s + float(ln["hold"]))
    return round(min(600.0, d), 3)


def moved_words(item, lns=None):
    """(words, pauses) the graphic is built from: each moved line's words shifted together, nothing else touched.
    Nothing moved: the item's own words and pauses, untouched."""
    la = item.get("line_at")
    if not la:
        return item["words"], item.get("pauses") or []
    lns = lns if lns is not None else lines(item)
    words = [list(w) for w in item["words"]]
    s = float(item["start"])
    moved = set()
    for ln in lns:
        if ln["key"] not in la or ln.get("fixed"):
            continue
        d = (float(la[ln["key"]]) - s) - float(item["words"][ln["ia"]][1])
        if abs(d) < 0.0005:
            continue
        for k in range(ln["i0"], ln["i1"]):
            words[k][1] = round(float(words[k][1]) + d, 3)
            words[k][2] = round(float(words[k][2]) + d, 3)
            moved.add(k)
    if not moved:
        return item["words"], item.get("pauses") or []
    # the narration's own pauses where nothing moved; around a moved line, the gaps as they now fall
    old = item["words"]
    pauses = []
    for a, b in item.get("pauses") or []:
        i = next((k for k in range(len(old) - 1) if float(old[k][2]) <= a + 1e-6 and float(old[k + 1][1]) >= b - 1e-6), None)
        if i is None or (i not in moved and i + 1 not in moved):
            pauses.append([a, b])
    for i in range(len(words) - 1):
        if (i in moved or i + 1 in moved) and words[i + 1][1] - words[i][2] >= MIN_PAUSE:
            pauses.append([words[i][2], words[i + 1][1]])
    pauses.sort()
    return words, pauses
