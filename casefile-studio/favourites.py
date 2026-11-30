"""v0.4.89 Your favourites: star a transition, filter, effect, sticker, caption style, music track or
sound effect once and it comes first (and under "★ Favourites") in every project.

Stored in <data>/favourites.json (one file for the whole app, like presets.json), as a list of ids per
kind in the order you starred them. Only ids are kept, never files: a favourite that no longer exists
(a removed download, a renamed sound) is simply not shown by the panel.
"""
from __future__ import annotations

import json
import re
import threading

import storage
from storage import atomic_json

KINDS = ("transition", "look", "effect", "sticker", "caption", "music", "sfx")
MAX = 300  # per kind
_ID = re.compile(r"^[\w][\w:.\-/]{0,159}$")
_LOCK = threading.Lock()


def path():
    return storage.DATA / "favourites.json"  # read each time (tests point DATA elsewhere)


def clean_id(v):
    s = str(v or "").strip()
    return s if _ID.match(s) and ".." not in s else None


def normalise(value):
    raw = value.get("favourites") if isinstance(value, dict) else None
    out = {k: [] for k in KINDS}
    if not isinstance(raw, dict):
        return out
    for kind in KINDS:
        seen = set()
        for v in raw.get(kind) if isinstance(raw.get(kind), list) else []:
            i = clean_id(v)
            if i and i not in seen:
                seen.add(i)
                out[kind].append(i)
        out[kind] = out[kind][:MAX]
    return out


def load():
    try:
        return normalise(json.loads(path().read_text()))
    except (OSError, ValueError):
        return normalise({})


def set_favourite(kind, item_id, on=True):
    """Star (on) or unstar one item; returns every favourite."""
    if kind not in KINDS:
        raise ValueError("Unknown kind of favourite.")
    i = clean_id(item_id)
    if not i:
        raise ValueError("That item can't be a favourite.")
    with _LOCK:
        fav = load()
        items = [x for x in fav[kind] if x != i]
        if on:
            if len(items) >= MAX:
                raise ValueError(f"You can keep up to {MAX} favourites of one kind. Unstar some first.")
            items.append(i)
        fav[kind] = items
        atomic_json(path(), {"version": 1, "favourites": fav})
    return fav
