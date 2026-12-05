"""v0.4.96 Narration-synced motion graphics.

* Seven clean true-crime designs (truecrime_clean.py) are found on their script, after the approved ones: the
  Javits and sheriff plans keep every graphic they had (tiers), and the order of the types never depends on imports.
* The frame check finds faces in the footage and nothing on an empty picture; a graphic over a face moves to a free
  side or goes full screen.
* Each graphic's own timing, motion, sound and layer: stored only when changed; moving its start keeps every word on
  the narration (to the millisecond); sound-only changes never redraw it.
* 2K and 4K export sizes, landscape and portrait.
"""
import json
from pathlib import Path

import pytest
from PIL import Image

import cinematic
import effects
import framecheck
import motion
import presentation
from cinegfx import core
from graphic_examples import TRUECRIME_CLEAN
import niche_scripts as N
from test_cinematic import javits_project
from test_truecrime_wider import sheriff_project

HERE = Path(__file__).resolve().parents[1]
PHOTOS = HERE / "qa" / "cinegfx-demos" / "photos"
SIX = {"findings", "timeline", "contradiction", "legal", "digital", "turning"}
CLEAN = ["keyfact", "steps", "listing", "quote", "relations", "location", "evidence"]


@pytest.fixture(scope="module")
def clean():
    p = N.project(TRUECRIME_CLEAN, subject="Clara Voss")
    return p, {x["category"]: x for x in cinematic.suggest(p, [])}


# ------------------------------------------------------------------ the designs and the plan

def test_every_clean_design_is_found_on_its_script(clean):
    _, by = clean
    assert set(CLEAN) <= set(by), sorted(by)
    assert by["location"]["payload"] and "Hollow Creek Motel" in json.dumps(by["location"]["payload"])


def test_approved_plans_keep_their_graphics():
    cats = [x["category"] for x in cinematic.suggest(javits_project(), [])]
    assert set(cats) == SIX | {"quote"}  # the father's quote fills a gap; nothing else moved
    assert {x["category"] for x in cinematic.suggest(sheriff_project(), [])} == SIX


def test_the_clean_designs_are_a_later_tier_and_the_order_is_fixed():
    tc = core.load_collections()["truecrime"]
    assert all(tc.categories[k].tier > 1 for k in CLEAN)
    assert all(tc.categories[k].tier == 1 for k in SIX)
    keys = list(tc.categories)
    assert keys == sorted(keys, key=lambda k: tc.order.index(k) if k in tc.order else len(tc.order))


# ------------------------------------------------------------------ the frame check

needs_model = pytest.mark.skipif(not framecheck.available(), reason="onnxruntime or the face model is missing")


@needs_model
def test_faces_are_found_and_an_empty_picture_has_none():
    found = framecheck.faces(Image.open(PHOTOS / "kenny.jpg").convert("RGB"))
    assert len(found) == 1
    x0, y0, x1, y1 = found[0][:4]
    assert 0.55 < (x0 + x1) / 2 < 0.85 and 0.2 < (y0 + y1) / 2 < 0.6
    assert framecheck.faces(Image.new("RGB", (1280, 720), (30, 30, 34))) == []
    assert framecheck.faces(Image.open(PHOTOS / "courthouse.jpg").convert("RGB")) == []


@needs_model
def test_a_graphic_over_a_face_moves_aside_or_goes_full_screen():
    p = javits_project()
    p["assets"] = [{"id": "kenny", "kind": "image", "name": "kenny.jpg"}]
    for sc in p["scenes"]:
        sc["asset_id"] = "kenny"
    items = cinematic.suggest(p, [])
    for it in items:
        it["look"] = {"background": "footage"}
    p["motion"] = motion.normalise({"enabled": True, "items": items})
    props = presentation.propose(p, asset_path=lambda a: str(PHOTOS / a["name"]))
    assert props and all("protection" in x for x in props)
    for x in props:
        it = next(i for i in p["motion"]["items"] if i["id"] == x["id"])
        if x["mode"] == "own":
            continue
        look = presentation.apply(it.get("look"), x)
        r = framecheck.check(p, it, look, asset_path=lambda a: str(PHOTOS / a["name"]))
        assert r["faces_checked"] and not [h for h in r["hits"] if h["kind"] == "face"], (x["category"], r)
    assert any(x["current"] != x["mode"] for x in props)  # the face made at least one change


def test_without_footage_faces_are_not_read(clean):
    p, by = clean
    r = framecheck.check(p, cinematic.normalise_item(by["keyfact"], 0), {"background": "footage"}, asset_path=lambda a: "")
    assert not [h for h in r["hits"] if h["kind"] == "face"]


# ------------------------------------------------------------------ each graphic's own controls

def test_fx_is_stored_only_when_changed_and_clamped():
    assert cinematic.normalise_fx(None) == {}
    assert cinematic.normalise_fx(dict(cinematic.FX_DEFAULT)) == {}
    fx = cinematic.normalise_fx({"opacity": 0.01, "layer": 99, "speed": 9, "sfx_gain": -40, "enter": "nope", "exit": "zoom"})
    assert fx == {"opacity": 0.3, "layer": 5, "speed": 2.0, "sfx_gain": -12.0, "exit": "zoom"}


def test_retime_keeps_every_word_on_the_narration(clean):
    _, by = clean
    it = cinematic.normalise_item(by["listing"], 0)
    on = [round(it["start"] + w[1], 3) for w in it["words"]]
    later = cinematic.retime(it, start=it["start"] + 0.5)
    assert later["start"] == pytest.approx(it["start"] + 0.5, abs=1 / 24)
    assert [round(later["start"] + w[1], 3) for w in later["words"]] == pytest.approx(on, abs=1e-3)
    assert later["start"] + cinematic.full_frames(later) / cinematic.FPS == pytest.approx(
        it["start"] + cinematic.full_frames(it) / cinematic.FPS, abs=1 / 24)
    longer = cinematic.retime(it, end=it["start"] + cinematic.full_frames(it) / cinematic.FPS + 2)
    assert longer["start"] == it["start"] and longer["words"] == it["words"]
    early = cinematic.retime(it, start=it["start"] - 60)  # at most EARLY before the first word
    assert early["start"] >= it["start"] + it["words"][0][1] - cinematic.EARLY - 1 / 24


def test_sound_and_layer_never_redraw_but_motion_does(clean):
    _, by = clean
    it = cinematic.normalise_item(by["keyfact"], 0)
    quiet = cinematic.normalise_item(dict(it, fx={"sfx": "off", "sfx_gain": -6, "layer": 2}), 0)
    assert cinematic.item_hash(quiet, 1920, 1080) == cinematic.item_hash(it, 1920, 1080)
    faded = cinematic.normalise_item(dict(it, fx={"opacity": 0.6}), 0)
    assert cinematic.item_hash(faded, 1920, 1080) != cinematic.item_hash(it, 1920, 1080)


def test_sound_modes(clean):
    _, by = clean
    it = cinematic.normalise_item(by["listing"], 0)
    full = cinematic.cues(it)
    assert full
    assert cinematic.cues(cinematic.normalise_item(dict(it, fx={"sfx": "off"}), 0)) == []
    few = cinematic.cues(cinematic.normalise_item(dict(it, fx={"sfx": "minimal"}), 0))
    assert 1 <= len(few) <= 2 and len(few) <= len(full)
    soft = cinematic.cues(cinematic.normalise_item(dict(it, fx={"sfx": "subtle"}), 0))
    assert all(not c["sfx"].startswith(("key-", "type-")) for c in soft)
    louder = cinematic.cues(cinematic.normalise_item(dict(it, fx={"sfx_gain": 3}), 0))
    assert [c["gain_db"] for c in louder] == pytest.approx([c["gain_db"] + 3 for c in full])


def test_the_catalog_offers_the_controls():
    fx = cinematic.catalog()["fx"]
    assert [k for k, _ in fx["enters"]][0] == "design" and fx["default"] == cinematic.FX_DEFAULT
    assert fx["limits"]["layer"] == [-5, 5]


# ------------------------------------------------------------------ export sizes

def test_2k_and_4k_sizes():
    assert effects.frame_size("1440p", "16:9") == (2560, 1440)
    assert effects.frame_size("2160p", "16:9") == (3840, 2160)
    assert effects.frame_size("1440p", "9:16") == (1440, 2560)
    assert effects.frame_size("2160p", "9:16") == (2160, 3840)


def test_bigger_exports_render_fewer_scenes_at_once(monkeypatch):
    import renderer
    monkeypatch.setattr(renderer, "available_cpus", lambda: 16)
    at_1080 = renderer.render_workers(100)
    at_4k = renderer.render_workers(100, 3840 * 2160)
    assert 1 <= at_4k <= at_1080
