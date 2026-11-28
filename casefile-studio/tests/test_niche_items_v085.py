"""v0.4.85 More items per niche: two more caption presets, a second chapter card and two more thumbnail templates
for every niche. Like v0.4.84's, they are tools and defaults: nothing placed changes, the niche's default stays
first (a new project still starts with it) and nothing is invented (your words, your photos)."""
import re

import numpy as np
import pytest
from PIL import Image

import captionstyle
import effects
import niches
import stickers
import storage
import texttemplates
import thumbnails

KEYS = [n["key"] for n in niches.NICHES]
SECOND = {"truecrime": "tt-chapter-redacted", "football": "tt-chapter-pitch", "boxing": "tt-chapter-corners",
          "wrestling": "tt-chapter-ropes", "entertainment": "tt-chapter-premiere", "history": "tt-chapter-stamp",
          "business": "tt-chapter-chart", "psychology": "tt-chapter-ripple", "faith": "tt-chapter-dawn",
          "general": "tt-chapter-focus"}


def test_every_niche_lists_its_items_default_first():
    for n in niches.NICHES:
        k = n["key"]
        assert n["captions"][0] == n["caption"] and len(n["captions"]) == 3 and len(set(n["captions"])) == 3
        assert n["chapters"] == [n["chapter"], SECOND[k]]
        assert n["thumbnails"][0] == n["thumbnail"] and len(n["thumbnails"]) == 3
        for pid in n["captions"][1:]:
            assert captionstyle.PRESETS[pid]["niche"] == k
        assert stickers.CATALOG[SECOND[k]]["niche"] == k
        assert all(thumbnails.BY_ID[t]["niche"] == k for t in n["thumbnails"])
    # nothing is shared between niches except the general Documentary caption default
    extra = [c for n in niches.NICHES for c in n["captions"][1:]]
    assert len(extra) == len(set(extra)) == 20
    assert len({t for n in niches.NICHES for t in n["thumbnails"]}) == 30 == len(thumbnails.TEMPLATES)


def test_the_catalog_carries_the_lists():
    for c in niches.catalog()["niches"]:
        assert c["captions"][0] == c["caption"] and c["chapters"][0] == c["chapter"] and c["thumbnails"][0] == c["thumbnail"]


def test_a_new_project_still_starts_with_the_niche_default(isolated):
    assert storage.new_project("Derby", "topic", 25, niche="football")["caption_style"]["preset"] == "matchday"
    assert "caption_style" not in storage.new_project("Case", "topic", 25, niche="truecrime")


# ------------------------------------------------------------------ caption presets

def test_the_original_presets_are_unchanged_and_the_new_ones_follow():
    ids = [p["id"] for p in captionstyle.SPEC["presets"]]
    assert ids[:18] == ["documentary", "clean", "highlight", "pop", "green", "yellow", "typewriter", "news", "serif", "minimal",
                        "matchday", "fight-night", "arena", "red-carpet", "archive", "boardroom", "inner", "scripture"]
    assert len(ids) == 38 == len(set(ids))


@pytest.mark.parametrize("pid", [c for n in niches.NICHES for c in n["captions"][1:]])
def test_each_new_caption_preset_survives_the_safety_check(pid):
    p = captionstyle.PRESETS[pid]
    st = captionstyle.normalise({"preset": pid})
    assert st["preset"] == pid
    fonts = captionstyle.SPEC["fonts"]
    assert p["style"].get("font", "dejavu") in fonts   # only fonts the captions already ship with
    for k, v in p["style"].items():
        assert st[k] == (v.upper() if isinstance(v, str) and v.startswith("#") else v), (pid, k)


# ------------------------------------------------------------------ the second chapter cards

def test_second_chapter_cards_follow_the_first_ones_in_the_catalog():
    ids = [c["id"] for c in effects.SPEC["stickers"]["catalog"] if c["tab"] == "text"]
    assert ids.index("tt-chapter-light") + 1 == ids.index("tt-chapter-redacted")
    assert set(SECOND.values()) == set(texttemplates.CHAPTERS_MORE)
    for kind in SECOND.values():
        c = stickers.CATALOG[kind]
        assert c["once"] and c["animated"] and c["fields"] == ["Kicker", "Title"] and c["niche"] in KEYS
        assert not re.search(r"\d", " ".join(c["lines"]))


@pytest.mark.parametrize("kind", list(SECOND.values()))
def test_second_chapter_card_plays_once_holds_and_uses_your_words(kind):
    n = stickers.cycle_frames(kind)
    first = np.asarray(stickers.draw(kind, 0, 300))
    last = np.asarray(stickers.draw(kind, (n - 1) / 24, 300))
    assert last[..., 3].max() == 255 and last[..., 3].sum() > first[..., 3].sum()
    assert stickers.frame_index(kind, n + 40) == n - 1
    held = np.asarray(stickers.draw(kind, (n + 30) / 24, 300))
    assert np.abs(held.astype(int) - last.astype(int)).max() <= 8   # the intro is over by the end of its cycle
    mine = np.asarray(stickers.draw(kind, (n - 1) / 24, 300, lines=["PART TWO", "The trial"]))
    assert (mine != last).any()
    long = np.asarray(stickers.draw(kind, (n - 1) / 24, 300, lines=["X" * 60, "Y" * 60]))
    assert long.shape == last.shape
    empty = np.asarray(stickers.draw(kind, (n - 1) / 24, 300, lines=["", ""]))  # empty lines never fail
    assert empty.shape == last.shape


def test_second_chapter_card_preview_endpoint(isolated):
    client, _ = isolated
    r = client.get("/api/stickers/tt-chapter-stamp/12.png", params=[("l", "PART TWO"), ("l", "The siege")])
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"


# ------------------------------------------------------------------ the new thumbnails
# (every template, old and new, is also rendered by test_niche_items_v084.test_thumbnail_templates)

def _photo():
    im = Image.new("RGB", (900, 600), (90, 120, 150))
    im.paste((220, 200, 160), (500, 100, 800, 550))
    return im


@pytest.mark.parametrize("tpl", list(thumbnails.MORE))
def test_new_thumbnail_uses_your_photo_and_your_words(tpl):
    with_photo = np.asarray(thumbnails.render(tpl, _photo(), ["", ""])).astype(int)
    without = np.asarray(thumbnails.render(tpl, None, ["", ""])).astype(int)
    assert np.abs(with_photo - without).mean() > 3                 # the photo is in it
    worded = np.asarray(thumbnails.render(tpl, _photo(), ["Forty-one days", "Part two"])).astype(int)
    assert np.abs(worded - with_photo).mean() > 0.5                 # and so are the words
    one = np.asarray(thumbnails.render(tpl, _photo(), ["Forty-one days", ""])).astype(int)
    assert (one != worded).any()                                    # the kicker is optional and drawn when given


def test_new_thumbnail_endpoint(isolated):
    client, _ = isolated
    p = client.post("/api/projects", json={"title": "The siege", "mode": "topic", "target_minutes": 25, "niche": "history"}).json()
    r = client.get(f"/api/projects/{p['id']}/thumbnail.png", params=[("template", "museum"), ("l", "The siege"), ("l", ""), ("w", "320")])
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
