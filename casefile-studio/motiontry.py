"""v0.4.90 Try a graphic type before you add it: the preview on the screen when you pick a type.

You pick a type (a classic motion graphic, a cinematic category or a sports kind) and the monitor plays it. Where it
comes from, in this order:

1. "chosen":  the passage you clicked (first and last sentence), made exactly as "Make ..." would make it.
2. "yours":   the passage of your own narration nearest the playhead that this type can be made from (the same
              detectors the suggestions use), so you see your own words in it. "Add this graphic" adds exactly it.
3. "example": your narration has no passage for this type (yet): a made-up example (graphic_examples.py), labelled
              "Example" on the screen. It can never be added: nothing in your edit is made up.

Nothing is saved: a preview is drawn like any graphic (motion.preview_plan) and forgotten when you close the picker.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading

import cinematic
import graphic_examples as EX
import motion

TRY_ID = "try"
_LOCK = threading.Lock()
_PROJECTS: dict[str, dict] = {}


# ------------------------------------------------------------------ the example projects

def example_project(niche, script):
    """A project made from an example script: one scene per paragraph, at a narrator's pace (as the tests build them)."""
    key = hashlib.sha1((niche + "\n" + script).encode()).hexdigest()[:12]
    with _LOCK:
        hit = _PROJECTS.get(key)
    if hit:
        return hit
    scenes, chapter = [], None
    for line in script.splitlines():
        m = re.match(r"## Chapter \d+ — (.+)", line)
        if m:
            chapter = m.group(1).strip().upper()
            continue
        if line.startswith("#") or line.startswith("**"):
            continue
        if chapter and line.strip():
            words = line.split()
            scenes.append({"id": f"s{len(scenes)}", "title": "", "chapter": chapter, "narration": line.strip(),
                           "duration": round(len(words) * 0.38 + 0.4, 2)})
    head = next((ln[2:] for ln in script.splitlines() if ln.startswith("# ")), "")
    subject = head.split(" — ", 1)[1].strip() if " — " in head else ""
    p = {"id": "example-" + key, "title": head, "topic": subject, "niche": niche, "created_at": "2026-11-24T09:00:00",
         "scenes": scenes, "assets": [], "motion": {"enabled": False, "items": []}}
    with _LOCK:
        _PROJECTS[key] = p
    return p


# ------------------------------------------------------------------ finding a passage

def _distance(a, b, near):
    """How far the passage [a, b] is from the playhead (0 when the playhead is inside it; an example: no playhead)."""
    if near is None:
        return 0.0
    return 0.0 if a <= near <= b else min(abs(a - near), abs(b - near))


def _bites(project):
    scenes = project.get("scenes") or []
    offsets, _ = motion.scene_offsets(scenes)
    return [(offsets[i], offsets[i] + float(s.get("duration") or 0)) for i, s in enumerate(scenes) if s.get("insert_audio")]


def _cinematic_in(project, collection, category, near):
    from cinegfx import core
    coll = cinematic.registry().get(collection)
    if not coll:
        raise ValueError("Unknown kind of story.")
    st, times, _ = cinematic.story_for(project)
    if not st.sentences:
        return None
    bites = _bites(project)
    best = None
    for beat in core.candidates(st, coll):
        if category != "auto" and beat.category != category:
            continue
        t0, t1 = times[beat.a][0], times[beat.b - 1][1]
        if t0 is None or t1 is None:
            continue
        crosses = any(t0 < e and s < t1 for s, e in bites)  # a soundbite inside the passage: only if nothing else
        key = (crosses, round(_distance(t0, t1, near), 3), -beat.score, beat.a)
        if best is None or key < best[0]:
            best = (key, beat, t0, t1)
    if not best:
        return None
    _, beat, t0, t1 = best
    it = cinematic.make_item(project, beat, item_id=TRY_ID, source="manual", status="draft")
    if not it:
        return None
    return it, {"start": round(t0, 3), "end": round(t1, 3), "window": [beat.a, beat.b], "category": beat.category}


def _sports_in(project, family, near):
    import sportsgfx
    _, els = sportsgfx.elements(project)
    els = [e for e in els if family == "auto" or e.family == family]
    if not els:
        return None
    el = min(els, key=lambda e: (round(_distance(e.t_in, e.t_out, near), 3), e.t_in))
    it = sportsgfx.make_item(el, source="manual", status="draft", item_id=TRY_ID)
    if not it:
        return None
    return it, {"start": round(el.t_in, 3), "end": round(el.t_in + 0.01, 3), "family": el.family}


def _classic_fits(template, sents):
    """How many of the sentences carry what the template shows (0: it does not fit)."""
    texts = [s["text"] for s in sents]
    if template == "timeline":
        n = sum(1 for t in texts if motion.DATE.search(t))
        return n if n >= 2 else 0
    if template == "legal":
        return sum(1 for t in texts if any(re.search(p, t, re.I) for _, p in motion.LEGAL))
    if template == "contrast":
        said = sum(1 for t in texts if re.search(motion.STATED, t, re.I))
        found = sum(1 for t in texts if re.search(motion.FOUND, t, re.I))
        return said + found if said and found else 0
    n = sum(1 for t in texts if re.search(motion.FIND, t, re.I))  # findings
    return n if n >= 2 else 0


def _classic_in(project, template, near):
    sents = [s for s in motion.sentences(motion.timeline_words(project)) if s["text"].strip()]
    scenes = project.get("scenes") or []
    chapter = lambda s: scenes[s["scene"]].get("chapter") if s["scene"] < len(scenes) else None  # noqa: E731
    best = None
    for i in range(len(sents)):
        for n in (3, 2, 4):
            win = sents[i:i + n]
            hits = _classic_fits(template, win) if len(win) >= 2 and len({chapter(s) for s in win}) == 1 else 0
            if not hits:
                continue
            # nearest the playhead (three sentences first); an example: the passage that shows the most
            key = ((round(_distance(win[0]["t"], win[-1]["e"], near), 3), n != 3, i) if near is not None else (-hits, n != 3, i))
            if best is None or key < best[0]:
                best = (key, win)
            break
    if not best:
        return None
    win = best[1]
    it = motion.draft(project, template, win[0]["t"], win[-1]["e"], item_id=TRY_ID)
    if not it:
        return None
    return it, {"start": round(win[0]["t"], 3), "end": round(win[-1]["e"], 3)}


def _search(project, template, collection, category, family, near):
    if template == "cinematic":
        return _cinematic_in(project, collection, category, near)
    if template == "sports":
        return _sports_in(project, family, near)
    return _classic_in(project, template, near)


def _chosen(project, template, collection, category, family, start, end):
    """The passage you clicked, made exactly as "Make ..." makes it (ValueError: what the passage lacks)."""
    if template == "cinematic":
        it, _ = cinematic.draft(project, start, end, collection, category, item_id=TRY_ID)
        return it, {"start": start, "end": end, "window": it.get("window"), "category": it["category"]}
    if template == "sports":
        import sportsgfx
        it = sportsgfx.draft(project, start, end, family, item_id=TRY_ID)
        if not it:
            raise ValueError("The passage's words could not be timed.")
        return it, {"start": start, "end": end, "family": it["family"]}
    it = motion.draft(project, template, start, end, item_id=TRY_ID)
    if not it:
        raise ValueError("There is no narration in this passage.")
    return it, {"start": start, "end": end}


def _examples(template, collection):
    if template == "cinematic":
        return EX.SCRIPTS.get(collection) or []
    if template == "sports":
        return EX.SPORTS_SCRIPTS
    return EX.CLASSIC_SCRIPTS


# ------------------------------------------------------------------ the preview

def _what(template, collection, category, family):
    if template == "cinematic":
        coll = cinematic.registry().get(collection)
        cat = coll.categories.get(category) if coll and category != "auto" else None
        return (cat.label if cat else "cinematic graphic"), (cat.about if cat else "")
    if template == "sports":
        return ("sports graphic" if family == "auto" else family), ""
    tpl = motion.TEMPLATES.get(template) or {}
    return tpl.get("label", template), ""


def sample(project, template, collection=None, category="auto", family="auto", start=None, end=None, near=0.0):
    """{item, origin: chosen | yours | example, passage, label, about}. ValueError when it cannot be shown."""
    if template not in ("cinematic", "sports") and template not in motion.TEMPLATES:
        raise ValueError("Choose a type of graphic.")
    collection = collection or cinematic.DEFAULT_COLLECTION
    category = category or "auto"
    family = family or "auto"
    if template == "cinematic" and collection not in cinematic.registry():
        raise ValueError("Unknown kind of story.")
    if template == "sports":
        from cinegfx.sports.families import FAMILIES
        if family != "auto" and family not in FAMILIES:
            raise ValueError("Unknown kind of sports graphic.")
    if template == "cinematic" and category != "auto" and category not in cinematic.registry()[collection].categories:
        raise ValueError("Unknown category.")
    label, about = _what(template, collection, category, family)
    out = {"label": label, "about": about}
    if start is not None and end is not None:
        it, passage = _chosen(project, template, collection, category, family, float(start), float(end))
        return {**out, "item": it, "origin": "chosen", "passage": passage}
    near = float(near or 0)
    got = _search(project, template, collection, category, family, near)
    if got:
        return {**out, "item": got[0], "origin": "yours", "passage": got[1]}
    for niche, script in _examples(template, collection):
        got = _search(example_project(niche, script), template, collection, category, family, None)
        if got:
            it = dict(got[0], example=True)
            return {**out, "item": it, "origin": "example", "passage": None}
    raise ValueError(f"There is no example of a {label.lower()} to show.")


def same_graphic(a, b):
    """Two graphics show the same thing (the preview and the graphic added from it): ids and times aside."""
    drop = {"id", "example", "photos", "score", "reason", "source", "status"}
    clean = lambda x: json.dumps({k: v for k, v in x.items() if k not in drop}, sort_keys=True, default=str)  # noqa: E731
    return clean(a) == clean(b)
