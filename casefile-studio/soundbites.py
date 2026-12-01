"""v0.4.91 Soundbites on the Edit page.

A soundbite is a clip that plays with its own sound inside the edit. At a point in the
narration (``narr_at``) the narration stops, the clip plays (``in`` to ``out`` inside its
file), then the narration continues from ``narr_resume``. When ``narr_resume`` is later
than ``narr_at`` the narrator's words in between are skipped: that is how the narrator's
version of a quote is replaced by the real voice. Everything after a soundbite moves.

Soundbites live in ``project["episode"]["soundbites"]``. They are built into the edit by
``episode.build`` as ``insert_audio`` scenes (the same kind of scene a guide
"Audio break:" makes), so the player, the sound mix, the music dip and the export all
treat them the same way.

Playing a clip's original audio needs the producer's own tick (``audio_cleared``) on each
soundbite. Nothing sets it for them. A soundbite that is switched on but not ticked is
left out of the video, and the final export is blocked until it is ticked or switched off.
"""

import math
import re

FPS = 24
MAX_CLIP = 90.0       # the same limits as the Re-cut page (recut.check)
MAX_SKIP = 120.0
MIN_FRAMES = 12       # half a second: anything shorter is not a usable shot
MAX_BITES = 60
CAPTION_WORDS = 7     # words per on-screen caption line for a clip's own words

_ID = re.compile(r"[a-f0-9]{12}")
_SOURCE = re.compile(r"[A-Z][A-Z_-]*\d{1,4}")


def _num(value, default=0.0):
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def _text(value, limit):
    return " ".join(str(value or "").split())[:limit]


def new_id():
    import secrets

    return secrets.token_hex(6)


def normalise(raw, asset_ids=None):
    """One soundbite from the browser or a list, cleaned. Times are kept exactly as given."""
    raw = raw if isinstance(raw, dict) else {}
    sid = str(raw.get("id") or "")
    source = str(raw.get("source_id") or "").strip().upper()
    asset = raw.get("asset_id")
    if asset_ids is not None and asset not in asset_ids:
        asset = None
    start = max(0.0, _num(raw.get("in")))
    end = max(0.0, _num(raw.get("out")))
    at = max(0.0, _num(raw.get("narr_at")))
    resume = max(0.0, _num(raw.get("narr_resume"), at))
    out = {
        "id": sid if _ID.fullmatch(sid) else new_id(),
        "asset_id": asset if isinstance(asset, str) and asset else None,
        "source_id": source if _SOURCE.fullmatch(source) else "",
        "in": start,
        "out": end,
        "narr_at": at,
        "narr_resume": max(at, resume),
        "who": _text(raw.get("who"), 160),
        "name_card": raw.get("name_card") is True,
        "card_name": _text(raw.get("card_name"), 80),
        "card_role": _text(raw.get("card_role"), 80),
        "words": _text(raw.get("words"), 2000),
        "captions": "none" if raw.get("captions") == "none" else "own",
        "audio_cleared": raw.get("audio_cleared") is True,
        "enabled": raw.get("enabled", True) is not False,
        "optional": raw.get("optional") is True,
        "origin": raw.get("origin") if raw.get("origin") in ("list", "hand", "guide") else "hand",
        "rc": _text(raw.get("rc"), 20),
    }
    cut = raw.get("cutaways")
    if isinstance(cut, dict):
        out["cutaways"] = _clean_cutaways(cut, asset_ids)
    return out


def _clean_cutaways(cut, asset_ids=None):
    rows = []
    for row in (cut.get("rows") or [])[:20]:
        if not isinstance(row, dict):
            continue
        start, end = max(0.0, _num(row.get("from"))), max(0.0, _num(row.get("to")))
        if end <= start:
            continue
        asset = row.get("asset_id")
        if asset_ids is not None and asset not in asset_ids:
            asset = None
        show = row.get("show")
        if isinstance(show, dict):  # a row as recut.parse reads it
            show = row.get("label") or ""
        rows.append({
            "from": start,
            "to": end,
            "show": _text(show, 200),
            **({"asset_id": asset} if asset else {}),
        })
    off = sorted({int(n) for n in (cut.get("off") or []) if str(n).isdigit()})[:40]
    pick = {}
    for n, asset in (cut.get("pick") or {}).items() if isinstance(cut.get("pick"), dict) else []:
        if str(n).isdigit() and isinstance(asset, str) and (asset_ids is None or asset in asset_ids):
            pick[str(int(n))] = asset
    return {"auto": cut.get("auto", True) is not False, "rows": rows, "off": off, "pick": pick}


def normalise_all(items, asset_ids=None):
    out, seen = [], set()
    for raw in (items or [])[:MAX_BITES]:
        item = normalise(raw, asset_ids)
        while item["id"] in seen:
            item["id"] = new_id()
        seen.add(item["id"])
        out.append(item)
    out.sort(key=lambda b: (b["narr_at"], b["id"]))
    return out


def stored(project):
    return [b for b in ((project.get("episode") or {}).get("soundbites") or []) if isinstance(b, dict)]


def label(bite):
    who = bite.get("who") or bite.get("card_name") or ""
    return (who + " · " if who else "") + (bite.get("source_id") or "clip")


def resolve_asset(project, bite):
    """The video file a soundbite plays: its own file, else the file linked to its source."""
    assets = {a["id"]: a for a in project.get("assets", [])}
    if bite.get("asset_id") in assets:
        return assets[bite["asset_id"]]
    sid = bite.get("source_id")
    if not sid:
        return None
    binding = ((project.get("episode") or {}).get("bindings") or {}).get(sid) or {}
    if binding.get("asset_id") in assets:
        return assets[binding["asset_id"]]
    for a in project.get("assets", []):
        m = re.match(r"^([A-Z]{1,3}\d{1,3})(?![A-Za-z0-9])", a.get("name", ""))
        if m and m.group(1) == sid and a.get("kind") == "video":
            return a
    return None


def window_error(asset, bite):
    """Why this soundbite cannot play, or None when it can."""
    if not asset or asset.get("kind") != "video":
        return "There is no video file for this clip in the project yet. Fetch or upload it, or choose the file."
    if not asset.get("has_audio"):
        return "The clip's file has no sound."
    length = bite["out"] - bite["in"]
    if round(length * FPS) < MIN_FRAMES:
        return "The clip must be at least half a second long (its end after its start)."
    if length > MAX_CLIP + 1e-6:
        return f"The clip is longer than {MAX_CLIP:g} seconds."
    duration = _num(asset.get("video_duration") or asset.get("duration"))
    if duration and bite["out"] > duration + 0.05:
        return "The clip's end is past the end of its file."
    if bite["narr_resume"] - bite["narr_at"] > MAX_SKIP + 1e-6:
        return f"More than {MAX_SKIP / 60:g} minutes of narration would be skipped. Check the two narration times."
    return None


def plan(project, target_frames):
    """Which soundbites go into the edit, at which narration frames, and which are left out (why).

    Returns (bites, skipped). Each bite: the stored soundbite plus ``asset``, ``at``/``resume``
    (narration frames) and ``frames`` (the clip's length in frames)."""
    bites, skipped, last = [], [], None
    for bite in sorted(stored(project), key=lambda b: (_num(b.get("narr_at")), str(b.get("id")))):
        if bite.get("enabled") is False:
            continue
        bite = normalise(bite)
        asset = resolve_asset(project, bite)
        at = round(bite["narr_at"] * FPS)
        resume = round(bite["narr_resume"] * FPS)
        reason = window_error(asset, bite)
        if reason is None and at > target_frames:
            reason = "Its narration point is after the end of the narration."
        if reason is None and resume > target_frames:
            reason = "The narration would continue after the end of the recording."
        if reason is None and last is not None and at < last["resume"]:
            reason = "It starts inside the narration the soundbite before it skips."
        if reason is None and last is not None and at == last["at"]:
            reason = "Two soundbites sit at the same narration point."
        if reason is None and bite["audio_cleared"] is not True:
            reason = "You have not ticked that you may play this clip's original audio."
        if reason:
            skipped.append({"id": bite["id"], "label": label(bite), "reason": reason})
            continue
        frames = max(MIN_FRAMES, round((bite["out"] - bite["in"]) * FPS))
        item = {**bite, "asset": asset, "at": at, "resume": resume, "frames": frames}
        bites.append(item)
        last = item
    return bites, skipped


def skip_ranges(bites):
    """Narration ranges (frames) that are skipped, in order."""
    return [(b["at"], b["resume"]) for b in bites if b["resume"] > b["at"]]


def is_skipped(t, ranges):
    """True when narration second `t` falls in a skipped range (the same test the build uses)."""
    return any(a / FPS <= t < b / FPS for a, b in ranges)


def trim_caption(cap, lo, hi, ranges):
    """An imported caption that overlaps a skipped range keeps only the words that are spoken
    inside [lo, hi) seconds and not skipped. Word times are spread evenly over the caption
    (captions carry no word times). Returns the caption text, possibly empty."""
    words = str(cap["text"]).split()
    span = float(cap["end"]) - float(cap["start"])
    if not words or span <= 0:
        return cap["text"]
    keep = []
    for k, word in enumerate(words):
        t = float(cap["start"]) + (k + 0.5) / len(words) * span
        if lo <= t < hi and not is_skipped(t, ranges):
            keep.append(word)
    return " ".join(keep)


def overlaps(cap, ranges):
    return any(float(cap["start"]) < b / FPS and float(cap["end"]) > a / FPS for a, b in ranges if b > a)


def own_captions(words, seconds):
    """The clip's own words as timed caption lines over its length (none when empty)."""
    tokens = str(words or "").split()
    if not tokens or seconds <= 0:
        return []
    lines = [tokens[i:i + CAPTION_WORDS] for i in range(0, len(tokens), CAPTION_WORDS)]
    total = len(tokens)
    out, done = [], 0
    for line in lines:
        start = seconds * done / total
        done += len(line)
        end = seconds * done / total
        out.append({"start": round(start, 6), "end": round(end, 6), "text": " ".join(line)})
    return out


def card(bite, name_cards=None):
    """The name card for a soundbite scene, or None: the card typed on the soundbite, else its
    speaker ("Name (role)"), else the project's name card for its source."""
    if not bite.get("name_card"):
        return None
    name, role = bite.get("card_name") or "", bite.get("card_role") or ""
    if not name and not bite.get("who") and bite.get("source_id"):
        person = ((name_cards or {}).get("people") or {}).get(bite["source_id"]) or {}
        name, role = str(person.get("name") or ""), str(person.get("role") or "")
    if not name and bite.get("who"):
        import effects

        split = effects.split_who(bite["who"])
        name, role = split["name"], split["role"]
    if not name:
        return None
    return {"name": name[:80], "role": (role or "")[:100]}


def summary(bites, skipped):
    """What the plan records about soundbites."""
    return {
        "soundbites": [
            {
                "id": b["id"],
                "label": label(b),
                "at": b["at"] / FPS,
                "resume": b["resume"] / FPS,
                "in": b["in"],
                "out": b["in"] + b["frames"] / FPS,
                "seconds": b["frames"] / FPS,
                "skipped_seconds": (b["resume"] - b["at"]) / FPS,
            }
            for b in bites
        ],
        "soundbites_skipped": skipped,
    }


def plan_skips(project):
    """Narration skips recorded in the current plan: {at_frame: resume_frame}."""
    plan_ = (project.get("episode") or {}).get("plan") or {}
    out = {}
    for b in plan_.get("soundbites") or []:
        at, resume = round(_num(b.get("at")) * FPS), round(_num(b.get("resume")) * FPS)
        if resume > at:
            out[at] = resume
    return out


def sources_map(project):
    """Guide source IDs mapped to their video files (as the Re-cut page finds them)."""
    assets = {a["id"]: a for a in project.get("assets", [])}
    out = {}
    for sid, b in (((project.get("episode") or {}).get("bindings")) or {}).items():
        a = assets.get((b or {}).get("asset_id"))
        if a and a.get("kind") == "video":
            out[sid] = a
    for a in project.get("assets", []):
        m = re.match(r"^([A-Z]{1,3}\d{1,3})(?![A-Za-z0-9])", a.get("name", ""))
        if m and a.get("kind") == "video" and m.group(1) not in out:
            out[m.group(1)] = a
    return out


def cutaway_plan(project, file_path, bites=None):
    """{soundbite id: {"cutaways": [...], "warnings": [...], "auto": bool}} for the soundbites in
    the edit. The same rules as the Re-cut page (cutaways.py): planned rows from the list first,
    else automatic base-image cutaways on clips of 12 s or more; pictures rotate across the video.
    Each cutaway: from/to (seconds into the clip), asset_id, kind, start, path, label."""
    import basefill
    import cutaways

    if bites is None:
        planned = {b.get("id") for b in ((project.get("episode") or {}).get("plan") or {}).get("soundbites") or []}
        bites = [normalise(b) for b in stored(project) if b.get("id") in planned]
    setup = ((project.get("episode") or {}).get("guide") or {}).get("setup") or {}
    avoid = set(setup.get("avoid_tags") or [])
    pool = [i for i in basefill.pool(project) if not avoid.intersection(i["tags"])]
    sources = sources_map(project)
    assets = {a["id"]: a for a in project.get("assets", [])}
    victim, suspect = " ".join(setup.get("victims") or []), " ".join(setup.get("suspects") or [])
    used, out = {}, {}
    for bite in sorted(bites, key=lambda b: b["narr_at"]):
        cut = bite.get("cutaways") or {"auto": True, "rows": [], "off": [], "pick": {}}
        length = max(MIN_FRAMES, round((bite["out"] - bite["in"]) * FPS)) / FPS
        rows = []
        for row in cut.get("rows") or []:
            show = {"kind": "asset", "asset_id": row["asset_id"], "name": assets[row["asset_id"]]["name"]} \
                if row.get("asset_id") in assets else cutaways.parse_show(row.get("show"))
            if show and show["kind"] != "face":
                rows.append({"from": row["from"], "to": row["to"], "show": show})
        has_card = bool(card(bite, project.get("name_cards")))
        is_auto = not rows and cut.get("auto", True) is not False
        plan = rows if rows else cutaways.auto_plan(length, bite.get("who", ""), bite.get("words", ""), victim, suspect, has_card) if is_auto else []
        plan, warnings = cutaways.clean(
            [{**c, "from": float(c["from"]), "to": float(c["to"]), "label": c.get("label") or cutaways.show_label(c["show"])} for c in plan],
            length, bite.get("who", ""))
        off = {int(n) for n in cut.get("off") or []}
        picks = cut.get("pick") or {}
        for n, c in enumerate(plan):
            c["n"] = n
            chosen = picks.get(str(n))
            if chosen in assets:
                c["show"] = {"kind": "asset", "asset_id": chosen, "name": assets[chosen]["name"]}
                c["label"] = assets[chosen]["name"]
        kept = [c for c in plan if c["n"] not in off]
        done, more = cutaways.resolve(kept, pool, sources, used, lambda a: file_path(assets[a["id"]]))
        out[bite["id"]] = {
            "cutaways": done,
            "planned": [{"n": c["n"], "from": c["from"], "to": c["to"], "label": c["label"], "off": c["n"] in off} for c in plan],
            "warnings": warnings + more,
            "auto": is_auto,
            "why": next((c["why"] for c in plan if c.get("why")), ""),
        }
    return out


def merge(old, inserts, origin, sources=None, asset_ids=None):
    """Soundbites read from a re-cut list or the guide's Soundbites section ("list" / "guide"),
    replacing the earlier ones of that origin. Only the ones marked required come in switched on;
    the original-audio tick is never set here. A soundbite already in (same RC, or same clip and
    narration point) keeps what you set on it: times, ticks, name card, captions, file, cutaways."""
    def key(b):
        return ("rc", b["rc"]) if b.get("rc") else (b.get("source_id") or "", round(_num(b.get("narr_at")), 1))

    before = {key(b): b for b in old if b.get("origin") == origin}
    out, carded = [b for b in old if b.get("origin") != origin], set()
    def spot(b):
        return (b.get("source_id") or "", round(_num(b.get("narr_at")), 1))

    # the same clip at the same narration point from another way in (hand, guide, list): kept once
    others = {key(b) for b in out} | {spot(b) for b in out if b.get("source_id")}
    for ins in inserts:
        sid = str(ins.get("source_id") or "")
        first = sid not in carded
        carded.add(sid)
        fresh = {
            "asset_id": ((sources or {}).get(sid) or {}).get("id"), "source_id": sid, "in": ins.get("start"), "out": ins.get("end"),
            "narr_at": ins.get("at"), "narr_resume": ins.get("until", ins.get("at")), "who": ins.get("who") or "",
            "words": ins.get("words") or "", "name_card": bool(first and ins.get("who")), "captions": "own",
            "audio_cleared": False, "enabled": not ins.get("optional"), "optional": bool(ins.get("optional")),
            "origin": origin, "rc": ins.get("rc") or "",
            "cutaways": {"auto": True, "rows": [{"from": c["from"], "to": c["to"], "show": c.get("label") or ""}
                                                for c in ins.get("cutaways") or [] if isinstance(c, dict)], "off": []},
        }
        if key(fresh) in others or spot(fresh) in others:
            continue
        prev = before.get(key(fresh))
        if prev:
            fresh = {**fresh, **{k: prev[k] for k in ("id", "in", "out", "narr_at", "narr_resume", "audio_cleared", "enabled", "name_card",
                                                     "card_name", "card_role", "captions", "words", "asset_id", "cutaways") if k in prev}}
        out.append(fresh)
    return normalise_all(out, asset_ids) if asset_ids is not None else normalise_all(out)


def retime_for_new_voice(scenes, bites=None):
    """A different narration recording was chosen: each narrated scene starts in the recording where
    the one before it ended (estimated timing). A soundbite (or a guide audio break) plays its own
    sound, so the narration does not move on under it; the narration a soundbite skips ("continues
    from" − "stops at", from the soundbite itself) stays skipped, and its own captions stay.
    Changes the scenes in place."""
    skips = {b.get("id"): max(0.0, min(MAX_SKIP, _num(b.get("narr_resume")) - _num(b.get("narr_at")))) for b in bites or []}
    cursor = 0.0
    for s in scenes:
        if s.get("insert_audio"):
            s["audio_start"] = round(cursor, 3)
            cursor += skips.get(s.get("soundbite_id"), 0.0)  # a guide audio break skips nothing
            continue
        s.update(audio_start=round(cursor, 3), audio_duration=s["duration"], timing="estimated", captions=[])
        cursor += s["duration"]
    return scenes
