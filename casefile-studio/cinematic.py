"""v0.4.62 Cinematic motion graphics: the story-aware cinegfx engine inside the Motion section.

A cinematic graphic is one more kind of motion item (`template: "cinematic"`) in `project["motion"]`, so
it shares everything the classic templates have: suggested -> draft -> approved, "Add approved graphics to
the export", caption hiding, the preview layer, the content-addressed cache and the export overlay.

    {id, template: "cinematic", status, start, end, hide_captions, source, reason,
     collection, category, score, reasons, window: [a, b], text, payload,
     words: [[text, start, end, a, b]] (seconds from the graphic's start; characters in `text`),
     dur, pauses: [[start, end]], photos: {slot key: {asset_id, credit, month, auto}}, label}

* The story is read from the narration on the timeline (`motion.timeline_words`: the episode's word clock,
  else the captions, else the scene's narration spread over the scene), so a graphic's reveals land on the
  words as they are actually spoken in this edit, and nothing else is analysed.
* An item carries everything it is drawn from (content, word times, photo choices), so the editor's
  preview and the export draw exactly the same frames: same code, same inputs, only the size differs.
* Words on screen come from the narration itself (cinegfx detectors); photos only from the project, in the
  slots the producer fills (matched by file name or chosen by hand), with the credit they type. A slot
  left empty is simply not drawn: nothing is generated or substituted.
* Frames are pure functions of time: the export draws them in parallel worker processes (spawn-safe on
  macOS and Windows) and streams them to one FFmpeg.
* v0.4.63 Look: a project look (`motion.look`: colour set per category, automatic variation, your own accent and
  text colours, what the graphics are drawn over) and, per graphic, `look` overrides of any of it. Both resolve into
  the item's `style` (cinegfx/look.py: tested sets, readability check), which is what is drawn and cached.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import multiprocessing as mp
import os
import re
import threading
from collections import OrderedDict
from pathlib import Path

from PIL import Image

import cinelines as CL
import cinephotos
import cinetyped as CT
import motion
from cinegfx import anim as A
from cinegfx import core
from cinegfx import draw as D
from cinegfx import look as L
from cinegfx import story as S
from cinegfx import text as T
from cinegfx.timing import Timeline, Word

TYPED_ENGINE = 1    # v0.5.1 bump when only graphics of your own words draw differently (theirs are made again, no others)
ENGINE = 5          # bump when the drawing or the item format changes: cached frames are made again
FPS = motion.FPS    # the app's motion layer rate (frames are sampled from the graphic at this rate)
LEAD = 0.45         # the graphic comes up this long before the first narrated word of its passage
TAIL = 0.25         # ... and its narration ends this long before the graphic's own exit
FADE_IN, FADE_OUT = 0.2, 0.3   # the whole graphic over the picture (no blur: an opacity ramp)
MIN_PAUSE = 0.12    # a gap between two words at least this long is a pause (the graphics hold on it)
LAST_HOLD = 1.0     # the last word stays on screen at least this long (from when it lands) before the exit
HOLD = 0.7          # back to back: the earlier graphic's last word stays readable this long before the next covers it
MIN_LEAD = 0.1      # ... for which the next graphic's lead-in may shrink to this
DEFAULT_COLLECTION = "truecrime"
MAX_PAYLOAD = 60_000


def registry():
    return core.load_collections()


def catalog():
    """The collections and their categories, for the editor (new niches appear here on their own)."""
    return {"collections": [
        {"key": c.key, "label": c.label,
         "categories": [{"key": k.key, "label": k.label, "about": k.about, "looks": _looks(k),
                         # v0.5.0 the words you can type (cinetyped) and the other layouts of the same words
                         "fields": CT.public(c.key, k.key),
                         "alts": [{"collection": a, "category": b, "label": registry()[a].categories[b].label}
                                  for a, b, _ in CT.alternatives(c.key, k.key) if b in registry()[a].categories]}
                        for k in c.categories.values()]}
        for c in sorted(registry().values(), key=lambda c: (c.key != DEFAULT_COLLECTION, c.label))], "default": DEFAULT_COLLECTION,
        "dim": {"min": L.DIM[0], "max": L.DIM[1], "default": L.DIM[2]},
        "type": {"styles": [{"key": k, "label": lab} for k, (lab, _) in L.STYLES.items()], "size": list(L.SIZE),
                 "place": list(L.PLACE), "free": list(L.FREE_PLACE)},
        # v0.4.96 each graphic's own motion, sound and stacking (normalise_fx)
        "fx": {"enters": ENTERS, "exits": EXITS, "sfx": SFX_MODES, "limits": {k: list(v) for k, v in FX_LIMITS.items()},
               "default": FX_DEFAULT, "early": EARLY},
        "photos": cinephotos.catalog()}  # v0.6.2 your own photos on any cinematic graphic


def _looks(cat):
    """v0.4.63 What the editor can offer for a category's look."""
    lk = cat.looks or {}
    return {"palettes": [{"key": k, "label": lab, "colors": c, "light": L.is_light(c)} for k, lab, c in L.palettes(cat)],
            "backdrops": list(L.backdrops(cat)), "backdrop_note": lk.get("backdrop_note") or "",
            # v0.4.64 type and layout
            "fonts": [{"key": k, "label": lab} for k, lab in L.fonts_of(cat)], "size": list(L.size_range(cat)),
            "mirror": lk.get("mirror") or "", "place": bool(lk.get("place")), "dim": L.default_dim(cat)}


def _category(item):
    c = registry().get(item.get("collection") or "")
    return c.categories.get(item.get("category") or "") if c else None


# ====================================================================== the story, from the timeline

_STORY: "OrderedDict[str, tuple]" = OrderedDict()
_STORY_LOCK = threading.Lock()

_NOT_NAMES = {"The", "This", "That", "Chief", "Judge", "Police", "Under", "After", "Before", "When", "At", "In", "On",
              "Subscribe", "Chapter", "State", "City", "County", "Department", "Office", "Court", "New", "North", "South",
              "East", "West", "Street", "Avenue", "Mayor", "Detective", "Officer", "Attorney", "District", "Assistant"}
_MONTH_WORDS = set(T.MONTHS) | {m.capitalize() for m in T.MONTHS}


def _subject(project, text):
    """Whose story it is: the project's topic when it is a name the narration uses, else the person the
    narration names most (full name plus first-name mentions)."""
    names = {}
    for m in re.finditer(r"\b([A-Z][a-z]+)\s([A-Z][a-z]+)\b", text):
        a, b = m.group(1), m.group(2)
        if a in _NOT_NAMES or b in _NOT_NAMES or a in _MONTH_WORDS or b in _MONTH_WORDS:
            continue
        names[f"{a} {b}"] = names.get(f"{a} {b}", 0) + 1
    for topic in (project.get("topic"), project.get("title")):
        t = re.sub(r"\s+", " ", str(topic or "")).strip()
        if t in names:
            return t
    if not names:
        return ""
    score = {n: c * 2 + len(re.findall(rf"\b{re.escape(n.split()[0])}\b", text)) for n, c in names.items()}
    return max(score, key=lambda n: (score[n], n))


def _reference(project, text):
    years = [int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", text)]
    if years:
        return dt.date(max(years), 12, 31)
    try:
        return dt.date.fromisoformat(str(project.get("created_at") or "")[:10])
    except ValueError:
        return dt.date(dt.date.today().year, 12, 31)


def _chapter(title, i):
    title = re.sub(r"\s+", " ", str(title or "")).strip()
    num = re.search(r"chapter\s+(\d+)", title, re.I)
    name = re.split(r"\s+[—–-]\s+|\s+·\s+", title, maxsplit=1)
    nice = name[-1].strip() if (num and len(name) > 1) else title
    if nice.isupper():
        nice = nice.title().replace("’S", "’s").replace("'S", "'s")
    return S.Chapter(i, nice, int(num.group(1)) if num else None)


def story_for(project):
    """(story, sentence times [(t0, t1, [word index ...])], words) for the narration on the timeline.
    Cached by the narration's words, chapters and times."""
    words = motion.timeline_words(project)
    scenes = project.get("scenes") or []
    free_cues = bool(words and all("cue" in w for w in words))
    key = hashlib.sha1(json.dumps([[w["w"], w["t"], w["e"], w["scene"], w.get("cue")] for w in words] +
                                  [[s.get("chapter") for s in scenes], project.get("topic"), project.get("title"),
                                   str(project.get("created_at") or "")[:10]]).encode()).hexdigest()
    with _STORY_LOCK:
        hit = _STORY.get(key)
        if hit:
            _STORY.move_to_end(key)
            return hit
    # a chapter changes only between sentences: the scene slices of a guide can give a chapter's first word to
    # the scene before it ("Jevario | Buie was fourteen"); each sentence takes the chapter most of its words are in
    titles = [scenes[w["scene"]].get("chapter") if 0 <= w["scene"] < len(scenes) else "" for w in words]
    flat, offs = "", []
    for w in words:
        offs.append(len(flat) + (1 if flat else 0))
        flat = (flat + " " + w["w"]) if flat else w["w"]
    k = 0
    for a, b in T.split_sentences(flat):
        idx = []
        while k < len(words) and offs[k] < b:
            idx.append(k)
            k += 1
        if idx:
            votes = {}
            for j in idx:
                votes[titles[j]] = votes.get(titles[j], 0) + 1
            best = max(votes, key=lambda t: (votes[t], -idx[[titles[j] for j in idx].index(t)]))
            for j in idx:
                titles[j] = best
    chapters, paras, para_words = [], [], []  # para_words: [(char start, char end, word index)] per paragraph
    if free_cues:
        # Each SRT cue stays a separate story paragraph so cinematic selection/timing never
        # glues neighbouring subtitle cards into one synthetic sentence.
        chapters = [_chapter("", 0)]
        groups, current, cue_id = [], [], object()
        for i, word in enumerate(words):
            if current and word["cue"] != cue_id:
                groups.append(current)
                current = []
            cue_id = word["cue"]
            current.append((i, word))
        if current:
            groups.append(current)
        for group in groups:
            text = ""
            spans = []
            for i, word in group:
                start = len(text) + (1 if text else 0)
                text = (text + " " + word["w"]) if text else word["w"]
                spans.append((start, start + len(word["w"]), i))
            paras.append([0, text])
            para_words.append(spans)
    else:
        cur_title = object()
        for i, w in enumerate(words):
            title = titles[i]
            if title != cur_title:
                cur_title = title
                chapters.append(_chapter(title, len(chapters)))
                paras.append([len(chapters) - 1, ""])
                para_words.append([])
            text = paras[-1][1]
            start = len(text) + (1 if text else 0)
            paras[-1][1] = (text + " " + w["w"]) if text else w["w"]
            para_words[-1].append((start, start + len(w["w"]), i))
    full = " ".join(p[1] for p in paras)
    st = S.build(chapters, [tuple(p) for p in paras], title=str(project.get("title") or ""),
                 subject=_subject(project, full), reference=_reference(project, full), preserve_paragraphs=free_cues)
    times = []
    for s in st.sentences:
        a, b = s.span
        idx = [k for (ca, cb, k) in para_words[s.para] if ca >= a and cb <= b]
        times.append((words[idx[0]]["t"], words[idx[-1]]["e"], idx) if idx else (None, None, []))
    out = (st, times, words)
    with _STORY_LOCK:
        _STORY[key] = out
        while len(_STORY) > 6:
            _STORY.popitem(last=False)
    return out


# ====================================================================== items

def _local_timeline(st, times, words, a, b, lead=LEAD):
    """The window's text and its words with times from the graphic's start (cinegfx's word convention:
    punctuation outside the words). Returns (start on the timeline, text, words, duration, pauses)."""
    text = st.window_text(a, b)
    idx = [k for s in range(a, b) for k in times[s][2]]
    if not idx:
        return None
    start = max(0.0, round(words[idx[0]]["t"] - lead, 3))
    start = math.floor(start * FPS + 1e-6) / FPS  # on a frame: the export places it on this frame
    toks = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    if len(toks) != len(idx):  # cannot happen (the text is the timeline's words joined); refuse rather than drift
        return None
    out = []
    for (ca, cb), k in zip(toks, idx):
        w = words[k]
        sub = [(x, ca + p, ca + q) for x, p, q in T.token_spans(text[ca:cb])]
        if not sub:
            continue
        t0, t1 = w["t"] - start, max(w["e"], w["t"] + 0.05) - start
        for j, (x, p, q) in enumerate(sub):
            out.append([x, round(t0 + (t1 - t0) * j / len(sub), 3), round(t0 + (t1 - t0) * (j + 1) / len(sub), 3), p, q])
    if not out:
        return None
    pauses = [[out[i][2], out[i + 1][1]] for i in range(len(out) - 1) if out[i + 1][1] - out[i][2] >= MIN_PAUSE]
    dur = round(max(out[-1][2] + TAIL, out[-1][1] + LAST_HOLD), 3)
    return start, text, out, dur, pauses


def timeline(item) -> Timeline:
    """The word clock the graphic is drawn from. v0.4.97: a line you moved (`line_at`) has its words there
    (cinelines.moved_words); nothing moved, the narration's words exactly as before."""
    words, pauses = CL.moved_words(item) if item.get("line_at") else (item["words"], item.get("pauses") or [])
    return Timeline(item["text"], [Word(w[0], float(w[1]), float(w[2]), int(w[3]), int(w[4])) for w in words],
                    CL.dur_of(item), [tuple(p) for p in pauses])


def full_frames(item):
    """How many frames the graphic lasts on its own (the graphic decides: its narration plus its exit).
    v0.4.97: a line moved later makes it last long enough for that line to be read (cinelines.dur_of)."""
    return max(1, int(round((CL.dur_of(item) + 0.6) * FPS)))


def frames_of(item):
    """How many frames are shown: all of them, or up to where the next graphic has covered this one (`cut`)."""
    n = full_frames(item)
    cut = item.get("cut")
    return max(1, min(n, int(cut))) if cut else n


def handoffs(items):
    """Back to back, the later graphic takes over the screen: each graphic fades in fully opaque over the earlier
    one, which ends once covered (no exit of its own under the new one). Sets or clears `cut` (and `end`) on
    every cinematic item, in place: the next approved cinematic graphic that starts before this one has ended
    covers it. Run on the whole list whenever it changes (motion.normalise), so preview and export agree.
    v0.4.63: a see-through graphic (over the footage) does not cover: the earlier one fades out under it (`cut_fade`)."""
    cine = sorted((x for x in items if x.get("template") == "cinematic"), key=lambda x: x["start"])
    for i, a in enumerate(cine):
        a.pop("cut", None)
        full_end = a["start"] + full_frames(a) / FPS
        nxt = next((b for b in cine[i + 1:] if b["status"] == "approved" and b["id"] != a["id"]), None)
        a.pop("cut_fade", None)
        if nxt and a["start"] < nxt["start"] < full_end - 1e-6:
            cut = int(round((nxt["start"] - a["start"] + FADE_IN) * FPS))
            if cut < full_frames(a):
                a["cut"] = max(1, cut)
                if see_through(nxt):  # v0.4.63: the next one is see-through (over the footage): this one fades out under it
                    a["cut_fade"] = True
        a["end"] = round(a["start"] + frames_of(a) / FPS, 3)
    return items


def _label(cat, payload):
    p = payload
    key = cat.key
    if key == "findings" and p.get("source"):
        return f"What {p['source'].split()[-1]} said"
    if key == "timeline" and p.get("events"):
        d0, d1 = p["events"][0]["date"], p["events"][-1]["date"]
        if p.get("clock"):
            e0, e1 = p["events"][0], p["events"][-1]
            return f"{_short(d0)} · {e0['clock'].split('–')[0]}–{e1['clock'].split('–')[-1]} {e1.get('ampm', '')}".strip()
        return f"{_short(d0)} – {_short(d1)}"
    if key == "legal":
        return " · ".join(x for x in [(p.get("outcome") or "").capitalize(), p.get("court") or ""] if x) or cat.label
    if key == "turning" and p.get("question"):
        return p["question"]
    if key == "turning" and p.get("event"):
        return f"{(p.get('who') + ' ' if p.get('who') else '')}{p['event']} · {_short(p['date'])}".capitalize()
    if key == "contradiction":
        return "Conflicting accounts"
    if key == "digital":
        return "Evidence and route" if p.get("route") else f"Evidence log · {len(p.get('items') or [])} items"
    # v0.4.76 the niche collections (football, combat sports, entertainment, documentary)
    if key in ("stats", "impact", "figures") and p.get("stats"):
        who = p.get("work") or p.get("subject") or p.get("team") or ""
        return f"{who} · {len(p['stats'])} numbers" if who else f"{cat.label} · {len(p['stats'])} numbers"
    if key == "bracket" and p.get("rounds"):
        r = p["rounds"]
        return " · ".join(x for x in [p.get("competition") or "Road to the final", f"{len(r)} rounds"] if x)
    if key == "tactics" and p.get("formations"):
        return "Tactics · " + " v ".join(f["text"] for f in p["formations"])
    if key == "tape" and p.get("left") and p.get("right"):
        return f"{p['left']} v {p['right']}"
    if key in ("risefall", "career", "arc", "legacy", "journey"):
        pts = p.get("points") or p.get("moments") or []
        if pts:
            span = f"{pts[0]['year']}–{pts[-1]['year']}" if pts[0]["year"] != pts[-1]["year"] else str(pts[0]["year"])
            return " · ".join(x for x in [p.get("subject") or cat.label, span] if x)
    return cat.label


def _short(iso):
    try:
        d = dt.date.fromisoformat(iso)
        return f"{T.MONTH_ABBR[d.month].title()} {d.day}"
    except (TypeError, ValueError):
        return ""


def make_item(project, beat, item_id=None, source="auto", status="suggested", prev=None, lead=LEAD):
    st, times, words = story_for(project)
    loc = _local_timeline(st, times, words, beat.a, beat.b, lead)
    if not loc:
        return None
    start, text, wl, dur, pauses = loc
    cat = registry()[beat.collection].categories[beat.category]
    payload = json.loads(json.dumps(beat.payload, default=str))
    it = {
        "id": item_id or "cg" + hashlib.sha1(f"{beat.category}|{beat.a}|{beat.b}|{text}".encode()).hexdigest()[:10],
        "template": "cinematic", "status": status, "start": start, "end": 0.0, "hide_captions": True,
        "source": source, "reason": "; ".join(str(r) for r in beat.reasons)[:240],
        "collection": beat.collection, "category": beat.category, "score": round(float(beat.score), 3),
        "window": [beat.a, beat.b], "text": text, "payload": payload, "words": wl, "dur": dur, "pauses": pauses,
        "photos": {}, "label": _label(cat, payload)[:120],
    }
    it["end"] = round(start + frames_of(it) / FPS, 3)
    it["photos"] = auto_photos(project, it, st, keep=(prev or {}).get("photos"))
    if (prev or {}).get("extra_photos"):  # v0.6.2 your own photos stay when it is made again
        it["extra_photos"] = prev["extra_photos"]
    return normalise_item(it) or it  # exactly what the server keeps (a save changes nothing)


def _soundbite_spans(project):
    scenes = project.get("scenes") or []
    offsets, _ = motion.scene_offsets(scenes)
    return [(offsets[i], offsets[i] + max(1, round(float(s.get("duration") or 0) * FPS)) / FPS)
            for i, s in enumerate(scenes) if s.get("insert_audio")]


def _span(times, a, b):
    t0 = times[a][0]
    t1 = times[b - 1][1]
    return (None, None) if t0 is None or t1 is None else (max(0.0, t0 - LEAD), t1 + max(TAIL, LAST_HOLD) + 0.6)


def suggest(project, existing=(), collection=DEFAULT_COLLECTION, use_guide=False, report=None):
    """Read the whole narration and place this collection's graphics where they are meaningful
    (cinegfx `core.select`): never over another graphic you keep, never across a soundbite.
    v0.4.97 `use_guide`: also read the editing guide for where a graphic goes and which type (cineguide); the words
    on screen are still the narration's. `report` (a dict) is filled with what the guide did."""
    coll = registry().get(collection)
    if not coll:
        raise ValueError("Unknown collection.")
    st, times, words = story_for(project)
    if report is not None:
        report.update(guided=0, guide_cues=0, guide_note="")
    if not st.sentences:
        return []
    taken = [(float(x["start"]), float(x["end"])) for x in existing]
    bites = _soundbite_spans(project)

    def allowed(beat):
        a0, a1 = _span(times, beat.a, beat.b)
        if a0 is None:
            return False
        if any(a0 < e and s < a1 for s, e in taken):
            return False
        t0, t1 = times[beat.a][0], times[beat.b - 1][1]
        return not any(t0 < e and s < t1 for s, e in bites)  # a soundbite inside the passage: not here

    guided, hs = {}, []
    if use_guide:
        import cineguide
        if not cineguide.guide_cues(project):
            if report is not None:
                report["guide_note"] = "No editing guide is imported for this project, so the suggestions read the narration only."
        else:
            hs = cineguide.hints(project, st, coll)
            cands = core.candidates(st, coll)
            for beat, h in cineguide.plan(st, coll, cands, hs, allowed):
                guided[(beat.a, beat.b, beat.category)] = h
            g = [k for k in guided]
            plain = allowed
            gap = 2  # the plan's own spacing (core.select min_gap) around what the guide placed

            def allowed(beat):  # noqa: F811 — the guide's graphics come first; the plan fills around them
                return (plain(beat) and not cineguide.vetoed(beat, hs)
                        and all(beat.a - b >= gap or a - beat.b >= gap for a, b, _ in g))
            if report is not None:
                asks = sum(1 for h in hs if h["want"] or h["any"])
                report["guide_cues"] = asks
                report["guide_avoid"] = sum(1 for h in hs if h["avoid"])
                if not asks:
                    report["guide_note"] = ("Your editing guide does not ask for a graphic at any line of this narration"
                                            + (f" (it rules a type out at {report['guide_avoid']}, and none is placed there)."
                                               if report["guide_avoid"] else "."))
    beats = [b for b in core.select(st, coll, allowed=allowed)]
    if guided:
        by = {(b.a, b.b, b.category): b for b in core.candidates(st, coll, categories={k[2] for k in guided})}
        beats = sorted(beats + [by[k] for k in guided if k in by], key=lambda b: b.a)
    out = []
    for beat in beats:
        it = make_item(project, beat)
        if not it:
            continue
        h = guided.get((beat.a, beat.b, beat.category))
        if h:
            it["reason"] = f"Your editing guide ({h['cue']}): {h['why']}"[:240] if h["cue"] else f"Your editing guide: {h['why']}"[:240]
            if report is not None:
                report["guided"] += 1
        prev = out[-1] if out else None
        if prev and it["start"] < prev["end"]:
            # back to back: this graphic will cover the previous one; it comes up later (a shorter lead-in) so the
            # previous graphic's last word stays readable, never before its own first word
            last = prev["start"] + prev["words"][-1][1]
            first = it["start"] + it["words"][0][1]
            lead = min(LEAD, max(MIN_LEAD, first - (last + HOLD)))
            it = dict(make_item(project, beat, lead=lead) or it, reason=it["reason"])
        out.append(it)
    return out


def passage_window(project, start, end):
    """The sentences of the narration between `start` and `end` (timeline seconds): (a, b) or None."""
    st, times, _ = story_for(project)
    inside = [i for i, (t0, t1, _) in enumerate(times) if t0 is not None and t1 > start + 1e-3 and t0 < end - 1e-3]
    return (inside[0], inside[-1] + 1) if inside else None


def options(project, start, end, collection=DEFAULT_COLLECTION, window=None):
    """What the passage can be: [{category, label, score, a, b}], best first (one per category: its best
    window inside the passage). `window`: the sentences (a, b) themselves (remaking a graphic)."""
    coll = registry().get(collection)
    win = _window(project, window) if window else passage_window(project, start, end)
    if not coll or not win:
        return [], win
    st, _, _ = story_for(project)
    a, b = win
    best = {}
    for beat in core.candidates(st, coll):
        if beat.a >= a and beat.b <= b and (beat.category not in best or beat.score > best[beat.category].score):
            best[beat.category] = beat
    out = sorted(best.values(), key=lambda bt: -bt.score)
    return [{"category": bt.category, "label": coll.categories[bt.category].label, "score": bt.score, "a": bt.a, "b": bt.b,
             "beat": bt} for bt in out], win


def _window(project, window):
    try:
        a, b = int(window[0]), int(window[1])
    except (TypeError, ValueError, IndexError):
        return None
    n = len(story_for(project)[0].sentences)
    return (a, b) if 0 <= a < b <= n else None


# v0.5.0 the design a passage gets when nothing in it calls for one (its words go into the design's main field)
FALLBACK = {"truecrime": "steps", "documentary": "document", "entertainment": "post", "football": "stats", "combat": "tape"}
SCRATCH_DUR = 6.0   # seconds: a graphic started from scratch (it grows when a line needs longer)


def draft(project, start, end, collection=DEFAULT_COLLECTION, category="auto", item_id=None, prev=None, window=None):
    """A graphic from a passage you chose: the best category for it ("auto") or the one you asked for.
    Returns (item, options). v0.5.0 never refuses: when the passage has nothing for the design (or for any design),
    the graphic is still made from what the passage has, its words typed by you (`forced`; the item's `note` says so)."""
    coll = registry().get(collection)
    if not coll:
        raise ValueError("Unknown collection.")
    if category != "auto" and category not in coll.categories:
        raise ValueError("Unknown cinematic graphic.")
    opts, win = options(project, start, end, collection, window)
    pub = [{k: v for k, v in o.items() if k != "beat"} for o in opts]
    pick = opts[0] if (category == "auto" and opts) else next((o for o in opts if o["category"] == category), None)
    if pick:
        it = make_item(project, pick["beat"], item_id=item_id, source="manual", status="draft", prev=prev)
        if it:
            return it, pub
    key = category if category != "auto" else (FALLBACK.get(collection) if FALLBACK.get(collection) in coll.categories
                                               else next(iter(coll.categories)))
    return forced(project, start, end, coll, key, win, item_id=item_id, prev=prev), pub


def forced(project, start, end, coll, key, win, item_id=None, prev=None):
    """v0.5.0 A design the passage has nothing (strong enough) for: what its detector can still read in the whole passage,
    drawn from the narration as usual; else the design with your words, the passage's sentences in its main field."""
    cat = coll.categories[key]
    sents = []
    if win:
        st, times, _ = story_for(project)
        a, b = win
        try:
            r = cat.detect(st, a, b)
        except Exception:  # noqa: BLE001 — a detector that cannot read this passage: the words are typed instead
            r = None
        if r:
            score, payload, reasons = r
            it = make_item(project, core.Beat(coll.key, key, a, b, round(float(score), 3), payload, reasons),
                           item_id=item_id, source="manual", status="draft", prev=prev)
            if it:
                return it
        sents = [(st.sentences[i].text, float(times[i][0])) for i in range(a, b) if times[i][0] is not None]
    payload, at = CT.prefill(coll.key, key, sents)
    s0 = max(0.0, (sents[0][1] - LEAD) if sents else float(start))
    span = (max(t for _, t in sents) - s0 + 2.0) if sents else 0.0
    note = (f"This passage has nothing the {cat.label.lower()} reads on its own: its sentences are in the graphic for you "
            f"to edit. Type the words you want; empty fields are not drawn.") if sents else \
        f"A {cat.label.lower()} with your own words: type them in."
    return typed_item(coll.key, key, s0, payload, at, item_id=item_id, dur=max(SCRATCH_DUR, span, float(end) - s0 if end else 0.0),
                      window=win or (0, 0), note=note, prev=prev)


def scratch(collection, category, at, item_id=None):
    """v0.5.0 A new graphic from scratch at the playhead: the design with nothing typed yet (no passage)."""
    coll = registry().get(collection)
    if not coll or category not in coll.categories:
        raise ValueError("Unknown cinematic graphic.")
    return typed_item(collection, category, float(at or 0.0), CT.blank(collection, category), {}, item_id=item_id,
                      dur=SCRATCH_DUR, note=f"A {coll.categories[category].label.lower()} with your own words: type them in.")


def typed_item(collection, category, start, payload, at, item_id=None, dur=None, window=(0, 0), note="", prev=None):
    """A cinematic graphic drawn from words you type (cinetyped), starting at `start` (on a frame)."""
    cat = registry()[collection].categories[category]
    s = math.floor(max(0.0, float(start)) * FPS + 1e-6) / FPS
    it = {"id": item_id or "cg" + hashlib.sha1(f"typed|{collection}|{category}|{s}|{os.urandom(6).hex()}".encode()).hexdigest()[:10],
          "template": "cinematic", "status": "draft", "start": round(s, 3), "end": 0.0, "hide_captions": True, "source": "manual",
          "reason": note[:240], "collection": collection, "category": category, "score": 0.0, "window": [int(window[0]), int(window[1])],
          "text": "", "payload": payload, "words": [], "dur": float(dur or SCRATCH_DUR), "pauses": [],
          "photos": dict((prev or {}).get("photos") or {}), "label": cat.label, "typed": {"at": at},
          **({"extra_photos": prev["extra_photos"]} if (prev or {}).get("extra_photos") else {})}
    out = normalise_item(it)
    if not out:
        raise ValueError("The graphic could not be made.")
    return out


def retype(item, collection=None, category=None, payload=None, at=None):
    """v0.5.0 The same graphic with your words (`payload`, `at`), or another layout of them (`collection`/`category`, one of
    cinetyped.alternatives). A graphic made from the narration keeps its lines' times on the narration."""
    it = json.loads(json.dumps(item))
    coll, key = it["collection"], it["category"]
    pay = payload if isinstance(payload, dict) else it["payload"]
    typed = dict(it.get("typed") or {"from": "narration"})
    if isinstance(at, dict):
        typed["at"] = {**(typed.get("at") or {}), **at}
    if collection or category:
        to = (collection or coll, category or key)
        if to != (coll, key):
            if not it.get("typed"):  # first the lines' times on the narration, then the words carried over
                it = normalise_item(dict(it, typed=typed, payload=pay)) or it
                typed, pay = dict(it["typed"]), it["payload"]
            conv, new_at = CT.convert(coll, key, pay, *to, at=typed.get("at"))
            if conv is None:
                raise ValueError("That design does not show these words.")
            cat = registry()[to[0]].categories[to[1]]
            it.update(collection=to[0], category=to[1], label=cat.label, payload=conv)
            it.pop("line_at", None)
            typed = {"at": new_at}
            pay = conv
    out = normalise_item(dict(it, payload=pay, typed=typed))
    if not out:
        raise ValueError("The graphic could not be made.")
    return out


def _needs(coll):
    return " ".join(f"{c.label}: {c.about}" for c in coll.categories.values())


# ====================================================================== the data

def _num(v, lo, hi, d):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return d
    return d if not math.isfinite(x) else max(lo, min(hi, x))


def _typed_words(it, typed):
    """v0.5.0 A graphic with your own words (cinetyped): what you typed cleaned, each line's time, and the word clock
    the graphic is drawn from made of your words. `typed.from == "narration"`: you have just started typing into a graphic
    made from the narration, so its lines keep the times the narration gave them."""
    coll, key = it["collection"], it["category"]
    payload = CT.clean(coll, key, it.get("payload") if isinstance(it.get("payload"), dict) else {})
    start = round(_num(it.get("start"), 0.0, 86400.0, 0.0), 3)
    at = typed.get("at") if isinstance(typed.get("at"), dict) else {}
    if typed.get("from") == "narration" and isinstance(it.get("text"), str) and isinstance(it.get("words"), list) and it["words"]:
        try:
            tl = Timeline(it["text"], [Word(str(w[0]), float(w[1]), float(w[2]), int(w[3]), int(w[4])) for w in it["words"]],
                          float(it.get("dur") or 1.0), [])
            at = {**CT.narration_at(coll, key, it.get("payload") or {}, tl, start), **at}
        except (TypeError, ValueError, IndexError, KeyError):
            pass
    at = CT.clean_at(coll, key, payload, at, start)
    _, text, words, pauses, need = CT.compile(coll, key, payload, at, start)
    dur = max(_num(it.get("dur"), 0.5, 600.0, need), need, 0.5)
    out = dict(it, payload=payload, text=text, words=words, pauses=pauses, dur=round(dur, 3), typed={"at": at}, start=start)
    out.pop("line_at", None)
    return out


def is_typed(item):
    return isinstance(item.get("typed"), dict)


def normalise_item(it, n=0, image_assets=None):
    if not isinstance(it, dict) or it.get("template") != "cinematic":
        return None
    cat = _category(it)
    typed = bool(cat and isinstance(it.get("typed"), dict) and CT.spec(it.get("collection"), it.get("category")))
    if typed:
        it = _typed_words(it, it["typed"])
    words = it.get("words")
    text = it.get("text")
    if not cat or not isinstance(text, str) or not isinstance(words, list) or not words or not isinstance(it.get("payload"), dict):
        return None
    try:
        payload = json.loads(json.dumps(it["payload"]))
        if len(json.dumps(payload)) > MAX_PAYLOAD:
            return None
        wl = []
        for w in words[:4000]:
            a, b = int(w[3]), int(w[4])
            if not (0 <= a < b <= len(text)):
                return None
            wl.append([str(w[0])[:60], round(float(w[1]), 3), round(float(w[2]), 3), a, b])
    except (TypeError, ValueError, IndexError):
        return None
    start = round(_num(it.get("start"), 0.0, 86400.0, 0.0), 3)
    dur = round(_num(it.get("dur"), 0.5, 600.0, wl[-1][2] + TAIL), 3)
    photos = {}
    for k, v in (it.get("photos") or {}).items() if isinstance(it.get("photos"), dict) else []:
        if not isinstance(v, dict):
            continue
        aid = str(v.get("asset_id") or "")
        if image_assets is not None and aid and aid not in image_assets:
            aid = ""
        photos[str(k)[:160]] = {"asset_id": aid, "credit": re.sub(r"\s+", " ", str(v.get("credit") or "")).strip()[:120],
                                "month": re.sub(r"\s+", " ", str(v.get("month") or "")).strip()[:30], "auto": v.get("auto") is True}
    out = {
        "id": re.sub(r"[^\w-]", "", str(it.get("id") or ""))[:24] or f"cg{n + 1}",
        "template": "cinematic",
        "status": it.get("status") if it.get("status") in ("suggested", "draft", "approved") else "draft",
        "start": start, "end": 0.0,
        "hide_captions": it.get("hide_captions") is not False,
        "source": "auto" if it.get("source") == "auto" else "manual",
        "reason": re.sub(r"\s+", " ", str(it.get("reason") or "")).strip()[:240],
        "collection": it["collection"], "category": it["category"],
        "score": round(_num(it.get("score"), 0.0, 10.0, 0.0), 3),
        "window": [int(_num((it.get("window") or [0, 0])[0], 0, 1e6, 0)), int(_num((it.get("window") or [0, 0])[-1], 0, 1e6, 0))],
        "text": text[:20000], "payload": payload, "words": wl, "dur": dur,
        "pauses": [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in (it.get("pauses") or [])[:2000]
                   if isinstance(p, (list, tuple)) and len(p) == 2],
        "photos": photos, "label": re.sub(r"\s+", " ", str(it.get("label") or cat.label)).strip()[:120],
    }
    # v0.4.97 each line on its own time: the lines the design reveals (derived: what the editor lists) and the ones you
    # moved (`line_at`, timeline seconds to the millisecond; kept only when moved, so an untouched graphic is unchanged)
    if typed:  # v0.5.0 your own words: every line has its time in `typed.at` (cinetyped)
        out["typed"] = it["typed"]
        out["lines"] = []
    else:
        lns = CL.lines(out)
        out["lines"] = CL.public(lns)
        la = CL.clean_line_at(it.get("line_at"), lns, start)
        if la:
            out["line_at"] = la
    try:  # where the next graphic covers it (motion.normalise sets it from the list; kept for the preview)
        cut = int(it.get("cut") or 0)
    except (TypeError, ValueError):
        cut = 0
    if 0 < cut < full_frames(out):
        out["cut"] = cut
        if it.get("cut_fade") is True:
            out["cut_fade"] = True
    look = normalise_look(it.get("look"), image_assets=image_assets)
    if look:
        out["look"] = look
    extra = cinephotos.normalise(it.get("extra_photos"), image_assets)  # v0.6.2 your own photos, anywhere on it
    if extra:
        out["extra_photos"] = extra
    fx = normalise_fx(it.get("fx"))
    if fx:
        out["fx"] = fx
    out["end"] = round(start + frames_of(out) / FPS, 3)
    return out


# ====================================================================== v0.4.96 per-graphic motion, sound and timing

ENTERS = [("design", "As designed"), ("fade", "Fade in"), ("rise", "Slide up"), ("slide", "Slide in from the side"),
          ("zoom", "Zoom in"), ("wipe", "Wipe in")]
EXITS = [("design", "As designed"), ("fade", "Fade out"), ("sink", "Slide down"), ("slide", "Slide out to the side"),
         ("zoom", "Zoom out"), ("wipe", "Wipe out")]
SFX_MODES = [("design", "As designed"), ("subtle", "Subtle (quieter, no typing)"), ("minimal", "Only in and out"), ("off", "Off")]
FX_DEFAULT = {"opacity": 1.0, "layer": 0, "enter": "design", "exit": "design", "speed": 1.0, "sfx": "design", "sfx_gain": 0.0}
FX_LIMITS = {"opacity": (0.3, 1.0), "layer": (-5, 5), "speed": (0.5, 2.0), "sfx_gain": (-12.0, 6.0)}
VISUAL_FX = ("opacity", "enter", "exit", "speed")   # what changes the frames (the rest is sound and stacking)
MOVE = 0.42            # seconds: a chosen entrance or exit at speed 1 (the design's own: FADE_IN / FADE_OUT)
EARLY = 3.0            # seconds: a graphic may start at most this long before its first word


def normalise_fx(v):
    """A graphic's own motion, sound and stacking as stored: only what differs from the design
    {opacity 0.3-1, layer -5..5 (higher is on top), enter, exit, speed 0.5-2 (of the entrance and exit; the reveals
    stay on the words), sfx: design|subtle|minimal|off, sfx_gain -12..+6 dB}."""
    if not isinstance(v, dict):
        return {}
    out = {}
    for k in ("opacity", "speed", "sfx_gain"):
        if v.get(k) is not None:
            x = round(_num(v.get(k), *FX_LIMITS[k], FX_DEFAULT[k]), 2)
            if x != FX_DEFAULT[k]:
                out[k] = x
    if v.get("layer") is not None:
        x = int(round(_num(v.get("layer"), *FX_LIMITS["layer"], 0)))
        if x:
            out["layer"] = x
    for k, opts in (("enter", ENTERS), ("exit", EXITS), ("sfx", SFX_MODES)):
        if v.get(k) in {o[0] for o in opts} and v.get(k) != FX_DEFAULT[k]:
            out[k] = v[k]
    return out


def fx_of(item):
    return {**FX_DEFAULT, **(item.get("fx") or {})}


def retime(item, start=None, end=None):
    """The graphic shown from `start` to `end` (timeline seconds; None keeps that side), its words still on the
    narration: moving the start shifts the graphic's own clock the other way, so every word, date and reveal lands
    when it is said (words said before the new start show at once). The start goes on a frame, between EARLY before
    the first word and the last word; the end gives the graphic its exit there (at least 0.5 s after the start)."""
    it = json.loads(json.dumps(item))
    it.pop("cut", None)
    it.pop("cut_fade", None)
    s0 = float(it["start"])
    old_end = s0 + max(1, int(round((float(it["dur"]) + 0.6) * FPS))) / FPS  # v0.4.97 its own end (a moved line may hold it longer)
    if start is not None and it.get("typed"):  # v0.5.0 your own words: it may come up anywhere (its lines keep their times)
        s = math.floor(_num(start, 0.0, 86400.0, s0) * FPS + 1e-6) / FPS
        it["start"] = round(s, 3)
    elif start is not None:
        first, last = s0 + it["words"][0][1], s0 + it["words"][-1][1]
        s = _num(start, max(0.0, first - EARLY), max(0.0, last), s0)
        s = math.floor(s * FPS + 1e-6) / FPS
        d = round(s - s0, 6)
        if abs(d) > 1e-9:
            it["words"] = [[w[0], round(w[1] - d, 3), round(w[2] - d, 3), w[3], w[4]] for w in it["words"]]
            it["pauses"] = [[round(a - d, 3), round(b - d, 3)] for a, b in it.get("pauses") or [] if b - d > 0]
            it["start"] = round(s, 3)
            it["dur"] = round(max(0.5, float(it["dur"]) - d), 3)
    s = float(it["start"])
    target = old_end if end is None else _num(end, s + 0.5 + 0.6, s + 600.0, old_end)
    if end is not None or start is not None:
        it["dur"] = round(max(0.5, min(600.0, target - s - 0.6)), 3)
    if end is not None and isinstance(it.get("typed"), dict) and isinstance(it["typed"].get("at"), dict):
        # v0.5.0 your own words: a line timed after the new end comes in early enough to be read before it goes
        need = round(s + float(it["dur"]) - LAST_HOLD, 3)
        it["typed"]["at"] = {k: (round(max(s, need), 3) if isinstance(v, (int, float)) and v > need else v)
                             for k, v in it["typed"]["at"].items()}
    if end is not None and it.get("line_at"):
        # v0.4.97 "Goes at" set: a line you moved later is brought back so it is still read before the graphic goes
        # (never earlier than its narration time; a line already on screen by then is left where it is)
        for ln in CL.lines(it):
            x = it["line_at"].get(ln["key"])
            if x is not None:
                need = s + float(it["dur"]) - (float(ln["hold"]))
                if x > need:
                    it["line_at"][ln["key"]] = round(max(ln["at"], need), 3)
    return normalise_item(it) or it


def _moved(im, t, total, fx, see, cut_at=None):
    """The chosen entrance/exit, speed and opacity on a finished frame (RGBA at the export size)."""
    from PIL import ImageChops
    W, H = im.size
    sp = float(fx["speed"])
    d_in = (FADE_IN if fx["enter"] == "design" else MOVE) / sp
    d_out = (FADE_OUT if fx["exit"] == "design" else MOVE) / sp
    p_in = A.out_cubic(A.clamp(t / d_in))
    p_out = A.out_cubic(A.clamp((total - t) / d_out))
    alpha = float(fx["opacity"])
    dx = dy = 0.0
    zoom = 1.0
    wipe = None   # (edge 0..1, True: visible left of it)
    for kind, p, enter in ((fx["enter"], p_in, True), (fx["exit"], p_out, False)):
        if p >= 1.0:
            continue
        if kind in ("design", "fade"):
            alpha *= p
        elif kind in ("rise", "sink"):
            alpha *= p
            dy += (1 - p) * 0.06 * H
        elif kind == "slide":
            alpha *= p
            dx += (1 - p) * 0.08 * W * (1 if enter else -1)
        elif kind == "zoom":
            alpha *= p
            zoom *= 0.94 + 0.06 * p
        elif kind == "wipe":
            wipe = (p, True) if enter else (1 - p, False)
    if cut_at is not None:
        alpha *= A.out_cubic(A.clamp((cut_at - t) / FADE_IN))
    if zoom != 1.0 or dx or dy:
        z = im.resize((max(1, round(W * zoom)), max(1, round(H * zoom))), Image.BILINEAR) if zoom != 1.0 else im
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out.paste(z, (round((W - z.width) / 2 + dx), round((H - z.height) / 2 + dy)))
        im = out
    if wipe is not None:
        edge, left = wipe
        soft = max(1, round(W * 0.06))
        ramp = Image.new("L", (soft, 1))
        ramp.putdata([round(255 * (1 - i / max(1, soft - 1))) for i in range(soft)])  # 255 -> 0, left to right
        row = Image.new("L", (W + 2 * soft, 1), 0)
        x = round(edge * (W + soft)) - soft
        row.paste(255, (0, 0, max(0, x + soft), 1))
        row.paste(ramp, (x + soft, 0))
        mask = row.crop((soft, 0, soft + W, 1))
        if not left:
            mask = ImageChops.invert(mask)
        im.putalpha(ImageChops.multiply(im.getchannel("A"), mask.resize((W, H))))
    if alpha < 0.999:
        if see or im.getchannel("A").getextrema()[0] < 255:
            im.putalpha(im.getchannel("A").point(lambda v: int(round(v * alpha))))
        else:
            im.putalpha(int(round(255 * alpha)))
    return im


# ====================================================================== look (v0.4.63)

_KEY = re.compile(r"[A-Za-z0-9_-]{1,12}")


def normalise_look(v, project=False, image_assets=None):
    """A look as stored: only the choices made (an empty look follows the project / the design).
    Project: {vary, seed, palettes: {category: set}, accent, text, background, photo_id, dim}.
    Graphic: {palette, accent, text ("own": the design's own, over the project's), background, photo_id, still_at, dim}."""
    if not isinstance(v, dict):
        return {}
    out = {}
    if project:
        if v.get("vary") is True:
            out["vary"] = True
            out["seed"] = re.sub(r"[^\w-]", "", str(v.get("seed") or ""))[:40]
        pals = v.get("palettes") if isinstance(v.get("palettes"), dict) else {}
        pals = {re.sub(r"[^\w-]", "", str(k))[:40]: x for k, x in list(pals.items())[:40] if isinstance(x, str) and _KEY.fullmatch(x)}
        if pals:
            out["palettes"] = pals
    elif isinstance(v.get("palette"), str) and _KEY.fullmatch(v["palette"]):
        out["palette"] = v["palette"]
    for k in ("accent", "text"):
        x = v.get(k)
        if L.is_hex(x):
            out[k] = x.upper()
        elif not project and x == "own":
            out[k] = "own"
    bg = v.get("background")
    if bg in L.BACKDROPS:
        out["background"] = bg
        if bg == "photo":
            pid = re.sub(r"[^\w-]", "", str(v.get("photo_id") or ""))[:40]
            out["photo_id"] = pid if (image_assets is None or pid in image_assets) else ""
        if bg == "still" and not project and v.get("still_at") is not None:
            out["still_at"] = round(_num(v.get("still_at"), 0.0, 86400.0, 0.0), 3)
    if v.get("dim") is not None:
        out["dim"] = round(_num(v.get("dim"), L.DIM[0], L.DIM[1], L.DIM[2]), 2)
    # v0.4.64 type and layout. Project: {font, size, mirror, place}; a graphic's own: the same, where font "design",
    # size 1, mirror False or a full-size place mean "as designed" over the project's choice.
    f = v.get("font")
    if isinstance(f, str) and (f in L.STYLES or (f == "design" and not project)):
        out["font"] = f
    if v.get("size") is not None:
        sz = round(_num(v.get("size"), L.SIZE[0], L.SIZE[1], 1.0), 2)
        if sz != 1.0 or not project:
            out["size"] = sz
    if isinstance(v.get("mirror"), bool) and (v["mirror"] or not project):
        out["mirror"] = v["mirror"]
    pl = v.get("place")
    if isinstance(pl, dict):
        free = pl.get("free") is True  # v0.5.0 placed by you: any design, a wider size range (cinegfx look.FREE_PLACE)
        lo, hi = L.FREE_PLACE if free else L.PLACE
        q = {"scale": round(_num(pl.get("scale"), lo, hi, 1.0), 3),
             "x": round(_num(pl.get("x"), -1.0, 1.0, 0.0), 3), "y": round(_num(pl.get("y"), -1.0, 1.0, 0.0), 3)}
        if q != {"scale": 1.0, "x": 0.0, "y": 0.0} or not project:
            if free:
                q["free"] = True
            out["place"] = q
    return out


def style_of(item, look=None):
    """What the graphic is drawn with: its own choices over the project's over the design's
    {palette, colors, background, dim, photo_id, still_at, notes, picked, from}."""
    cat = _category(item)
    G = item.get("look") or {}
    P = look or {}
    src = {}
    if G.get("palette"):
        pal, src["palette"] = G["palette"], "graphic"
    elif (P.get("palettes") or {}).get(cat.key):
        pal, src["palette"] = P["palettes"][cat.key], "project"
    elif P.get("vary"):
        pal, src["palette"] = L.varied(cat, P.get("seed") or ""), "vary"
    else:
        pal, src["palette"] = None, "design"
    picks = {}
    for k in ("accent", "text"):
        if G.get(k):
            picks[k], src[k] = (None if G[k] == "own" else G[k]), "graphic"
        else:
            picks[k], src[k] = P.get(k), ("project" if P.get(k) else "design")
    if G.get("background"):
        bg, photo, still, src["background"] = G["background"], G.get("photo_id") or "", G.get("still_at"), "graphic"
    else:
        bg, photo, still, src["background"] = P.get("background") or "own", P.get("photo_id") or "", None, ("project" if P.get("background") else "design")
    dim = G.get("dim") if G.get("dim") is not None else P.get("dim")
    r = L.resolve(cat, pal, picks["accent"], picks["text"], bg, dim)
    # v0.4.64 type and layout: the graphic's own over the project's over the design
    ty = {}
    for k in ("font", "size", "mirror", "place"):
        if k in G:
            ty[k], src[k] = G[k], "graphic"
        elif k in P:
            ty[k], src[k] = P[k], "project"
        else:
            ty[k], src[k] = None, "design"
    rt = L.resolve_type(cat, ty["font"], ty["size"], ty["mirror"], ty["place"])
    if src["mirror"] == "project" and not (cat.looks or {}).get("mirror"):
        rt["notes"] = [n for n in rt["notes"] if "mirrored" not in n]  # "mirror where it can": no note on the ones that cannot
    out = {"palette": r["palette"], "colors": r["colors"], "background": r["backdrop"], "notes": r["notes"] + rt["notes"], "picked": r["picked"],
           "from": src, "type": {"font": rt["font"], "fonts": rt["fonts"], "size": rt["size"], "mirror": rt["mirror"], "place": rt["place"]}}
    if r["backdrop"] in L.PICTURE:
        out["dim"] = r["dim"]
    if r["backdrop"] == "photo":
        out["photo_id"] = photo
    if r["backdrop"] == "still":
        out["still_at"] = round(float(still if still is not None else item["start"]), 3)
    return out


def see_through(item):
    """Drawn over the footage itself (the darkened video shows through): it does not cover what is under it."""
    return (item.get("style") or {}).get("background") == "footage"


def describe(it):
    s = max(0, int(it.get("start") or 0))
    cat = _category(it)
    name = f"cinematic {(cat.label if cat else 'graphic').lower()}"
    lab = str(it.get("label") or "").strip()
    return f"{name}" + (f" \u201c{lab}\u201d" if lab else "") + f" at {s // 60}:{s % 60:02d}"


# ====================================================================== photos (slots)

_GENERIC = {"street", "st", "station", "avenue", "ave", "road", "boulevard", "park", "place", "court", "courthouse", "the", "east",
            "west", "north", "south", "of", "and", "criminal", "supreme", "family", "county", "city", "hall", "square"}
_TAGS = {"vigil": {"vigil", "candle", "candles", "candlelight", "memorial"}, "memorial": {"memorial", "vigil", "candles", "tribute"},
         "funeral": {"funeral", "service"}}


def slots(item):
    cat = _category(item)
    return cat.photo_slots(item.get("payload") or {}) if cat else []


def _tokens(name):
    return set(re.findall(r"[a-z0-9]+", Path(str(name)).stem.lower()))


def auto_photos(project, item, st=None, keep=None):
    """Fill the graphic's photo slots from the project's own pictures whose file name names that person,
    place or event ("kenny.jpg" -> Joseph Kenny). A person is matched only by a name that identifies one
    person in the story (a surname shared by father and son matches neither). Choices you made are kept."""
    keep = keep or {}
    images = [a for a in project.get("assets") or [] if a.get("kind") == "image"]
    if st is None:
        st = story_for(project)[0]
    out = {}
    for sl in slots(item):
        k = sl["key"]
        if k in keep and (keep[k].get("asset_id") or not keep[k].get("auto")):
            out[k] = dict(keep[k])
            continue
        want = set()
        if sl["kind"] == "person":
            p = st.people.get(sl["value"])
            want = {x.lower() for x in (p.aliases if p else set()) if len(x) > 2}  # aliases are unique to one person
        elif sl["kind"] == "place":
            want = {w for w in re.findall(r"[a-z0-9]+", sl["value"].lower()) if w not in _GENERIC and len(w) > 2}
        elif sl["kind"] == "tag":
            want = _TAGS.get(sl["value"], {sl["value"]})
        hit = next((a for a in images if want and want & _tokens(a.get("name"))), None)
        out[k] = {"asset_id": hit["id"] if hit else "", "credit": str(hit.get("license") or "").strip()[:120] if hit else "",
                  "month": "", "auto": True}
    return out


BACKDROP = "__backdrop__"   # v0.4.63: the picture behind the graphic (a project photo or a still), in `files`


def photo_files(project, item, asset_path, data=None):
    """{slot key: {file, credit, month}} for the slots with a photo whose file is on this machine (what the
    graphic is drawn with; part of its cache key). v0.4.63: plus BACKDROP: {file}, the photo or footage still
    its look puts behind it (motion.background_path: taken once with FFmpeg and cached), when found."""
    assets = {a["id"]: a for a in project.get("assets") or [] if a.get("kind") == "image"}
    out = {}
    for k, v in (item.get("photos") or {}).items():
        a = assets.get(v.get("asset_id"))
        if not a:
            continue
        try:
            path = Path(asset_path(a))
        except (OSError, ValueError, KeyError):
            continue
        if path.is_file():
            out[k] = {"file": str(path), "credit": v.get("credit") or "", "month": v.get("month") or ""}
    empty = [sl["key"] for sl in slots(item) if sl["key"] not in out] if item.get("extra_photos") else []
    for v in item.get("extra_photos") or []:  # v0.6.2 your own photos (drawn by cinephotos)
        a = assets.get(v.get("asset_id"))
        if not a:
            continue
        try:
            path = Path(asset_path(a))
        except (OSError, ValueError, KeyError):
            continue
        if not path.is_file():
            continue
        if v.get("mode") == "auto" and empty:  # Auto: into the design's own empty photo slot, drawn as the design draws it
            out[empty.pop(0)] = {"file": str(path), "credit": v.get("credit") or "", "month": "", "extra": v["id"]}
        else:
            out[cinephotos.EXTRA + v["id"]] = {"file": str(path), "credit": "", "month": ""}
    st = item.get("style") or {}
    if st.get("background") in ("photo", "still") and data is not None:
        src = {"background": st["background"], "photo_id": st.get("photo_id") or "", "still_at": st.get("still_at", item.get("start", 0)),
               "start": item.get("start", 0)}
        f = motion.background_path(project, src, data, asset_path)
        if f:
            out[BACKDROP] = {"file": str(f), "credit": "", "month": ""}
    return out


def backdrop_used(item, files):
    """What the graphic is actually drawn over: its own background, the footage, or the photo / still when
    its file was found (else its own background: nothing is made up)."""
    bg = (item.get("style") or {}).get("background") or "own"
    if bg in ("photo", "still") and BACKDROP not in (files or {}):
        return "own"
    return bg


def _assets(item, files):
    items = {}
    by_key = {sl["key"]: sl for sl in slots(item)}
    for k, f in (files or {}).items():
        sl = by_key.get(k)
        if not sl:
            continue
        items[k] = {"file": f["file"], "credit": f.get("credit") or "", "month": f.get("month") or "", "subject": sl["value"],
                    "people": [sl["value"]] if sl["kind"] == "person" else [], "places": [sl["value"]] if sl["kind"] == "place" else [],
                    "tags": [sl["value"]] if sl["kind"] == "tag" else []}
    return core.Assets(items=items)


def _photo_sig(files):
    sig = []
    for k in sorted(files or {}):
        f = files[k]
        try:
            stt = os.stat(f["file"])
            sig.append([k, f["file"], stt.st_size, stt.st_mtime_ns, f.get("credit"), f.get("month")])
        except OSError:
            continue
    return sig


def item_hash(item, W, H, files=None):
    keep = {k: v for k, v in item.items() if k not in ("status", "reason", "source", "id", "hide_captions", "label", "photos", "score",
                                                         "lines")}  # v0.4.97 `lines` is derived (line_at is what moves them)
    if "fx" in keep:  # v0.4.96 the sound and the stacking do not change a frame: the drawn frames are kept
        keep["fx"] = {k: v for k, v in keep["fx"].items() if k in VISUAL_FX}
        if not keep["fx"]:
            keep.pop("fx")
    sig = [ENGINE, motion.ENGINE, keep, W, H, _photo_sig(files)]
    if any(p.get("mode") == "auto" for p in keep.get("extra_photos") or []):
        sig.append(["photos", cinephotos.ENGINE])  # v0.6.2 drawn again when the auto layout changes
    if keep.get("typed"):
        sig.append(TYPED_ENGINE)  # v0.5.1 a graphic of your own words is drawn again when their drawing changes
    return hashlib.sha1(json.dumps(sig, sort_keys=True).encode()).hexdigest()[:20]


# ====================================================================== drawing

_GRAPHICS: "OrderedDict[str, object]" = OrderedDict()
_GRAPHICS_LOCK = threading.Lock()


def build(item, files=None):
    """The cinegfx Graphic for an item (cached: building lays out the type and reads the photos once)."""
    key = item_hash(item, 0, 0, files)
    with _GRAPHICS_LOCK:
        g = _GRAPHICS.get(key)
        if g is not None:
            _GRAPHICS.move_to_end(key)
            return g
    cat = _category(item)
    if not cat:
        raise ValueError("Unknown cinematic graphic.")
    payload = item["payload"]
    graphic = cat.graphic
    if item.get("typed"):  # v0.5.0 your own words, drawn as typed (cinetyped: the design's numbers worked out from them)
        payload = CT.compile(item["collection"], item["category"], payload, item["typed"].get("at"), float(item["start"]))[0]
        if not CT.ready(item["collection"], item["category"], payload):
            graphic = Untyped  # what the design needs is not typed yet: its background only
    beat = core.Beat(item["collection"], item["category"], *item["window"], item.get("score", 0.0), payload, [])
    beat.typed = bool(item.get("typed"))  # v0.5.1 known while the design builds (g.typed below is set after)
    style = item.get("style") or {}
    g = graphic(beat, L.theme_for(cat, style.get("colors"), style.get("type")), timeline(item), _assets(item, files))
    g.typed = bool(item.get("typed"))  # v0.5.1 a design may lay out your own words differently (never the narration's)
    if item.get("typed"):
        g.draw = D.guard(g.draw)  # v0.5.1 your own words stay inside their boxes and the frame, whatever their length
    g.place = L.placement((style.get("type") or {}).get("place"), D.W, D.H) if (style.get("type") or {}).get("place") else None  # v0.4.64
    used = backdrop_used(item, files)
    dim = float(style.get("dim") or L.DIM[2])
    g.backdrop = None  # v0.4.63: None (its own background), ("footage", dim) or ("picture", darkened picture)
    if used == "footage":
        g.backdrop = ("footage", dim)
    elif used in ("photo", "still"):
        g.backdrop = ("picture", _picture(files[BACKDROP]["file"], dim))
    extra, g.photo_report = item.get("extra_photos"), {}
    if extra and any(p.get("mode") == "auto" for p in extra):  # v0.6.2 Auto: placed where the design leaves room
        extra, g.photo_report = cinephotos.auto_layout(extra, files, lambda t: _content(g, t), full_frames(item) / FPS,
                                                       D.W, D.H, g.th.c("bg"))
    g.extra = cinephotos.prepare(extra, files, g.th, D.W, D.H)  # v0.6.2 your own photos
    with _GRAPHICS_LOCK:
        _GRAPHICS[key] = g
        while len(_GRAPHICS) > 8:
            _GRAPHICS.popitem(last=False)
    return g


def _content(g, t):
    """The design's own layer at t where it lands on the frame (transparent where it draws nothing)."""
    layer = Image.new("RGBA", (D.W, D.H), (0, 0, 0, 0))
    g.draw(layer, t)
    place = getattr(g, "place", None)
    if place is None:
        return layer
    sc, dx, dy = place
    if sc != 1.0:
        layer = layer.resize((max(1, round(D.W * sc)), max(1, round(D.H * sc))), Image.LANCZOS)
    top = Image.new("RGBA", (D.W, D.H), (0, 0, 0, 0))
    top.paste(layer, (dx, dy))
    return top


class Untyped(core.Graphic):
    """v0.5.0 A graphic whose words are not typed yet (the design needs them to be drawn): its background only."""
    def build(self):
        pass

    def draw(self, canvas, t):
        pass


def _picture(path, dim):
    """A photo or still behind the graphic: covering the frame with room for a slow push-in, darkened."""
    from PIL import ImageOps
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src).convert("RGB")
    size = (round(D.W * PUSH), round(D.H * PUSH))
    im = ImageOps.fit(im, size, Image.LANCZOS)
    return Image.blend(im, Image.new("RGB", size, (8, 8, 10)), dim).convert("RGBA")


PUSH = 1.04   # v0.4.63: a picture behind a graphic pushes in this much over the graphic (like the classic templates)


def _canvas(g, t, total):
    """The graphic at time t over what its look puts behind it (1920x1080 RGBA)."""
    bd = getattr(g, "backdrop", None)
    place = getattr(g, "place", None)
    back = [p for p in getattr(g, "extra", None) or [] if p["layer"] == "back"]
    if place is not None:  # v0.4.64: made smaller / placed: the layout is drawn on its own layer, the background stays full-frame
        return _placed(g, t, total, bd, place)
    if bd is None:
        if not back:
            return g.frame(t)  # its own background (the approved path, unchanged)
        canvas = Image.new("RGBA", (D.W, D.H), g.th.c("bg"))  # v0.6.2 your photos between its background and its words
        cinephotos.draw(canvas, back, t, total, "back", D.W, D.H)
        g.draw(canvas, t)
        return canvas
    if bd[0] == "footage":  # see-through: the darkening only; the video shows through in the preview and the export
        canvas = Image.new("RGBA", (D.W, D.H), (8, 8, 10, int(round(255 * bd[1]))))
    else:
        pic = bd[1]
        z = 1.0 + (PUSH - 1.0) * A.clamp(t / max(1.0, total))
        pw, ph = pic.size
        cw, ch = pw / z, ph / z
        box = ((pw - cw) / 2, (ph - ch) / 2, (pw + cw) / 2, (ph + ch) / 2)
        canvas = pic.resize((D.W, D.H), Image.BILINEAR, box=box)
    if back:
        cinephotos.draw(canvas, back, t, total, "back", D.W, D.H)
    g.draw(canvas, t)
    return canvas


def _background(g, t, total, bd):
    if bd is None:
        return Image.new("RGBA", (D.W, D.H), g.th.c("bg"))
    if bd[0] == "footage":
        return Image.new("RGBA", (D.W, D.H), (8, 8, 10, int(round(255 * bd[1]))))
    pic = bd[1]
    z = 1.0 + (PUSH - 1.0) * A.clamp(t / max(1.0, total))
    pw, ph = pic.size
    cw, ch = pw / z, ph / z
    return pic.resize((D.W, D.H), Image.BILINEAR, box=((pw - cw) / 2, (ph - ch) / 2, (pw + cw) / 2, (ph + ch) / 2))


def _placed(g, t, total, bd, place):
    """The layout at its size and position over the full-frame background (its own, the darkened footage, a picture).
    Downscaled with Lanczos (sharp, no blur filter); at full size only moved."""
    sc, dx, dy = place
    layer = Image.new("RGBA", (D.W, D.H), (0, 0, 0, 0))
    g.draw(layer, t)
    if sc != 1.0:
        layer = layer.resize((max(1, round(D.W * sc)), max(1, round(D.H * sc))), Image.LANCZOS)
    canvas = _background(g, t, total, bd)
    if getattr(g, "extra", None):  # v0.6.2 your photos behind the words
        cinephotos.draw(canvas, g.extra, t, total, "back", D.W, D.H)
    top = Image.new("RGBA", (D.W, D.H), (0, 0, 0, 0))
    top.paste(layer, (dx, dy))
    canvas.alpha_composite(top)
    return canvas


def _envelope(t, total, cut_fade=None):
    a_in = A.out_cubic(A.clamp(t / FADE_IN))
    a_out = A.out_cubic(A.clamp((total - t) / FADE_OUT))
    if cut_fade is not None:  # v0.4.63: fading out under a see-through graphic, over its fade-in
        a_out = min(a_out, A.out_cubic(A.clamp((cut_fade - t) / FADE_IN)))
    return min(a_in, a_out)


def frame(g, item, n, W, H):
    """Frame `n` (at the app's FPS) as RGBA at W x H. The composition is 16:9 at 1920x1080: other 16:9
    sizes are a sharp (Lanczos) resize of it; a tall or square video gets it as a full-width panel on the
    category's own background."""
    t = n / FPS
    total = full_frames(item) / FPS  # a covered graphic (`cut`) has no exit: the next one is over it by then
    im = _canvas(g, t, total)
    if getattr(g, "extra", None):  # v0.6.2 your photos in front of the words
        cinephotos.draw(im, g.extra, t, total, "front", D.W, D.H)
    see = getattr(g, "backdrop", None) is not None and g.backdrop[0] == "footage"
    if (W, H) != (D.W, D.H):
        if abs(W / H - D.W / D.H) < 0.01:
            im = im.resize((W, H), Image.LANCZOS)
        else:
            h = round(W * D.H / D.W)
            if h > H:  # wider than 16:9: full height
                w = round(H * D.W / D.H)
                panel, pos = im.resize((w, H), Image.LANCZOS), ((W - w) // 2, 0)
            else:
                panel, pos = im.resize((W, h), Image.LANCZOS), (0, (H - h) // 2)
            bg = Image.new("RGBA", (W, H), (8, 8, 10, int(round(255 * g.backdrop[1]))) if see else g.th.c("bg"))
            bg.paste(panel, pos)
            im = bg
    fx = item.get("fx") or {}
    if any(k in fx for k in VISUAL_FX):  # v0.4.96 its own entrance, exit, speed and opacity
        return _moved(im, t, total, fx_of(item), see, frames_of(item) / FPS if item.get("cut_fade") else None)
    a = _envelope(t, total, frames_of(item) / FPS if item.get("cut_fade") else None)
    if a < 0.999:
        if see:  # see-through: scale its own transparency
            im.putalpha(im.getchannel("A").point(lambda v: int(round(v * a))))
        else:
            im.putalpha(int(round(255 * a)))
    return im


# ====================================================================== preview (the editor)

def preview_plan(data, project, item, files=None):
    W, H = motion.preview_size(project)
    h = item_hash(item, W, H, files)
    folder = motion.cache_root(data) / h
    folder.mkdir(parents=True, exist_ok=True)
    spec = folder / "item.json"
    if not spec.exists():
        tmp = spec.with_suffix(f".{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps({"engine": "cinematic", "item": item, "W": W, "H": H, "files": files or {}}))
        os.replace(tmp, spec)
    n = frames_of(item)
    sl = slots(item)
    st = item.get("style") or {}
    return {"hash": h, "width": W, "height": H, "fps": FPS, "frames": list(range(n)), "unique": n, "start": item["start"],
            "layout": "cinematic", "layouts": [], "background": "cinematic",
            "slots": [dict(s, filled=s["key"] in (files or {}), **({"by": files[s["key"]]["extra"]} if (files or {}).get(s["key"], {}).get("extra") else {}))
                      for s in sl],
            "extra": _extra_report(item, files),
            "style": st, "backdrop": backdrop_used(item, files)}


def _extra_report(item, files):
    """v0.6.2 Each of your photos for the editor: drawn or missing, and where Auto put it (a slot of the design or a box)."""
    extra = item.get("extra_photos") or []
    if not extra:
        return []
    files = files or {}
    by_slot = {f["extra"]: k for k, f in files.items() if isinstance(f, dict) and f.get("extra")}
    report = {}
    if any(p.get("mode") == "auto" and p["id"] not in by_slot and cinephotos.EXTRA + p["id"] in files for p in extra):
        try:
            report = build(item, files).photo_report or {}
        except (OSError, ValueError):
            report = {}
    labels = {sl["key"]: sl["label"] for sl in slots(item)}
    out = []
    for x in extra:
        r = {"id": x["id"], "mode": x.get("mode", "manual"), "filled": x["id"] in by_slot or cinephotos.EXTRA + x["id"] in files}
        if x["id"] in by_slot:
            r["slot"] = labels.get(by_slot[x["id"]], "the design's photo")
        elif x["id"] in report and "box" in report[x["id"]]:
            r["box"], r["crowded"] = report[x["id"]]["box"], report[x["id"]]["crowded"]
        out.append(r)
    return out


def preview_frame(folder, spec, k, out):
    """Draw unique frame `k` of a planned cinematic graphic into `out` (WebP), like motion.preview_frame."""
    item = spec["item"]
    n = frames_of(item)
    if not 0 <= int(k) < n:
        raise KeyError(k)
    g = build(item, spec.get("files"))
    tmp = out.with_suffix(f".{threading.get_ident()}.tmp")
    frame(g, item, int(k), spec["W"], spec["H"]).save(tmp, "WEBP", quality=88, method=0, alpha_quality=90)
    os.replace(tmp, out)
    return out


# ====================================================================== export

_W = {}


def _worker_init(item, files, W, H):
    _W.update(g=build(item, files), item=item, W=W, H=H)


def _worker_frame(n):
    return frame(_W["g"], _W["item"], n, _W["W"], _W["H"]).tobytes()


def workers_for(n_frames):
    """Frame-drawing processes for an export: all cores but one (each frame is independent), at most 6
    (memory: ~120 MB each), and in-process for short graphics or small machines, where starting the
    workers would cost more than it saves. CASEFILE_CINEMATIC_WORKERS overrides."""
    env = os.environ.get("CASEFILE_CINEMATIC_WORKERS")
    if env and env.isdigit():
        return max(1, int(env))
    cpus = os.cpu_count() or 2
    if cpus <= 2 or n_frames < 96:
        return 1
    return max(1, min(6, cpus - 1))


def encode(item, files, W, H, out, cancelled=lambda: False, workers=None):
    """Every frame of the graphic into one video with transparency (the same container the classic
    graphics use, so the export's overlay is unchanged). Returns the number of frames drawn."""
    import subprocess
    n = frames_of(item)
    out = Path(out)
    tmp = out.with_name(f"{out.stem}.{threading.get_ident()}.tmp.mov")
    log = out.with_name(f"{out.stem}.{threading.get_ident()}.log")
    with open(log, "wb") as err:
        proc = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb",
                                 "-g", str(FPS), "-f", "mov", str(tmp)], stdin=subprocess.PIPE, stderr=err)
    ok = False
    workers = workers or workers_for(n)
    try:
        if workers <= 1:
            g = build(item, files)
            for k in range(n):
                if cancelled():
                    raise RuntimeError("Cancelled by you. No output was published.")
                proc.stdin.write(frame(g, item, k, W, H).tobytes())
        else:
            ctx = mp.get_context("spawn")  # the macOS default; also safe under Windows and inside the server
            with ctx.Pool(workers, initializer=_worker_init, initargs=(item, files, W, H)) as pool:
                for buf in pool.imap(_worker_frame, range(n), chunksize=4):
                    if cancelled():
                        pool.terminate()
                        raise RuntimeError("Cancelled by you. No output was published.")
                    proc.stdin.write(buf)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg could not write the cinematic graphic: " + log.read_text(errors="replace")[-300:])
        os.replace(tmp, out)
        ok = True
    except (BrokenPipeError, OSError) as e:
        raise RuntimeError(f"FFmpeg could not write the cinematic graphic: {e} {log.read_text(errors='replace')[-300:]}")
    finally:
        if not ok:
            proc.kill()
            proc.wait()
            tmp.unlink(missing_ok=True)
        log.unlink(missing_ok=True)
    return n


def prepare_one(item, files, width, height, data, cancelled=lambda: False):
    """One exported cinematic graphic as a transparent video at the export size, cached by content.
    Returns the layer dict motion.prepare returns for every graphic."""
    h = item_hash(item, width, height, files)
    cache = motion.cache_root(data) / h
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / "export.mov"
    drawn = 0
    if not out.exists():
        drawn = encode(item, files, width, height, out, cancelled)
    else:
        os.utime(cache)
    n = frames_of(item)
    s0 = round(item["start"] * FPS) / FPS
    out = {"start": s0, "end": s0 + n / FPS, "file": out, "frames": n, "unique": n, "drawn": drawn, "id": item["id"]}
    if (item.get("fx") or {}).get("layer"):
        out["layer"] = item["fx"]["layer"]  # v0.4.96 stacking: motion.prepare puts the higher ones on top
    return out


# ====================================================================== sound (the graphic's own design)

def cues(item, files=None):
    """The graphic's designed sound cues: [{t (seconds from its start), sfx, gain_db, why}]. Built from the
    same Graphic the frames come from, so every sync point lands on its visual event."""
    g = build(item, files)
    until = (frames_of(item) / FPS - FADE_IN) if item.get("cut") else float("inf")  # covered: the rest is not seen
    out = [{"t": float(c.t), "sfx": c.sfx, "gain_db": float(c.gain_db), "why": c.why} for c in g.cues if c.t < until - 1e-6]
    fx = item.get("fx") or {}
    mode, gain = fx.get("sfx", "design"), float(fx.get("sfx_gain", 0.0))
    if mode == "off" or not out:  # v0.4.96 the graphic's own sound choice
        return []
    if mode == "subtle":
        out = [dict(c, gain_db=c["gain_db"] - 6.0) for c in out if not c["sfx"].startswith(("key-", "type-"))]
    elif mode == "minimal":
        out = sorted(out, key=lambda c: c["t"])
        outs = [c for c in out if c["why"] == "out"]
        out = [out[0]] + ([outs[-1]] if outs and outs[-1] is not out[0] else [])
    if gain:
        out = [dict(c, gain_db=round(c["gain_db"] + gain, 2)) for c in out]
    return out
