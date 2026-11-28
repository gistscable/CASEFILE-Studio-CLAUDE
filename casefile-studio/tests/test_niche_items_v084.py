"""v0.4.84 Step 2, items for every niche: the sound pack and the original intro/outro stingers, the caption
presets, the chapter title cards, the thumbnail templates and the script starters. All of them are defaults or
tools the producer chooses to use: nothing already placed changes, nothing is placed automatically, the
narration is never touched, and nothing is invented (the starters are structure only, the thumbnails use the
project's own photos and the producer's own words)."""
import io
import re

import numpy as np
import pytest
from PIL import Image

import captionstyle
import effects
import episode
import niches
import sfxlib
import sound
import stickers
import storage
import thumbnails

KEYS = [n["key"] for n in niches.NICHES]
CHAPTERS = {"truecrime": "tt-chapter-file", "football": "tt-chapter-match", "boxing": "tt-chapter-round", "wrestling": "tt-chapter-arena",
            "entertainment": "tt-chapter-marquee", "history": "tt-chapter-archive", "business": "tt-chapter-ledger",
            "psychology": "tt-chapter-mind", "faith": "tt-chapter-light", "general": "tt-chapter"}


# ------------------------------------------------------------------ the niches' new fields

def test_every_niche_has_all_six_items():
    presets = {p["id"] for p in captionstyle.SPEC["presets"]}
    for n in niches.NICHES:
        k = n["key"]
        assert n["stingers"] == {"intro": f"stinger-{k}-in", "outro": f"stinger-{k}-out"}
        assert n["pack"][:2] == [n["stingers"]["intro"], n["stingers"]["outro"]]
        assert len(n["pack"]) >= 10 and len(set(n["pack"])) == len(n["pack"])
        assert all(sid in sfxlib.BY_ID for sid in n["pack"]), k
        assert n["caption"] in presets, k
        assert n["chapter"] == CHAPTERS[k] and n["chapter"] in stickers.CATALOG
        assert n["thumbnail"] in thumbnails.BY_ID and thumbnails.BY_ID[n["thumbnail"]]["niche"] == k
        assert n["starter"]["about"] and len(n["starter"]["sections"]) == 6
    assert len({n["thumbnail"] for n in niches.NICHES}) == 10  # one template per niche


def test_the_catalog_gives_the_editor_the_new_fields():
    for c in niches.catalog()["niches"]:
        assert {"caption", "chapter", "thumbnail", "starter"} <= set(c)
        assert c["sound"]["pack"][0] == c["sound"]["stingers"]["intro"]
        assert all({"heading", "purpose", "prompts"} <= set(s) for s in c["starter"]["sections"])
    assert "research" not in niches.catalog()["niches"][0]


# ------------------------------------------------------------------ script starters: structure only

@pytest.mark.parametrize("key", KEYS)
def test_starter_is_structure_only_and_reads_as_an_episode_outline(key):
    n = niches.get(key)
    md = niches.starter_markdown(key)
    # Episode setup reads its headings: an opening and five numbered chapters, nothing above the HOOK
    parsed = episode.parse_script(md)
    assert [s["key"] for s in parsed["sections"]] == ["hook"] + [f"chapter-{i}" for i in range(1, 6)]
    assert md.startswith("## HOOK\n")
    # every guidance line is a quoted note, so it is easy to tell from narration and to delete
    body = [ln for ln in md.splitlines() if ln and not ln.startswith("## ")]
    assert body and all(ln.startswith(">") for ln in body)
    # no facts: no years, figures or dates; the only numbers are the chapter numbers in the headings
    text = " ".join([n["starter"]["about"]] + [s["purpose"] + " " + " ".join(s["prompts"]) for s in n["starter"]["sections"]])
    assert not re.search(r"\d", text), key
    assert all(q.endswith("?") for s in n["starter"]["sections"] for q in s["prompts"])


def test_starter_endpoint(isolated):
    client, _ = isolated
    r = client.get("/api/niches/boxing/starter.md")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/markdown")
    assert "## CHAPTER 3 — Round 3: The title fight" in r.text and "content-disposition" not in r.headers
    r = client.get("/api/niches/history/starter.md", params={"download": 1})
    assert 'filename="history-script-starter.md"' in r.headers["content-disposition"]
    assert client.get("/api/niches/cooking/starter.md").status_code == 404


# ------------------------------------------------------------------ stingers

STINGERS = [c[0] for c in sfxlib.CATALOG if c[1] == "stinger"]


def test_twenty_stingers_two_per_niche():
    assert sorted(STINGERS) == sorted(f"stinger-{k}-{w}" for k in KEYS for w in ("in", "out"))
    assert all(sid in sfxlib.TAGS for sid in STINGERS)


@pytest.mark.parametrize("sid", ["stinger-truecrime-in", "stinger-football-out", "stinger-faith-in", "stinger-business-out"])
def test_stinger_sound(sid):
    x, sync = sfxlib.synth(sid)
    assert x.shape[0] == 2 and np.isfinite(x).all()
    assert sync == 0.0  # lined up by its first sample: the intro at 0:00, the outro ending with the video
    secs = x.shape[1] / sfxlib.SR
    assert 2.4 <= secs <= 5.5, secs
    assert abs(20 * np.log10(np.abs(x).max()) - sfxlib.BY_ID[sid][5]) < 0.2
    assert np.abs(x[:, -48:]).max() < 1e-3  # it fades out, never cut off
    a, _ = sfxlib.synth(sid)
    assert np.array_equal(a, x)  # the same recipe and seed: the same sound on every machine


def test_the_automatic_plan_never_places_a_stinger():
    for cat in sfxlib.CATEGORIES:
        if cat == "stinger":
            continue
        assert not any(s.startswith("stinger") for s in sound._candidates(cat, 0.2) + sound._candidates(cat, 0.9))
    for n in niches.NICHES:
        assert "stinger" not in n["sound"]["flavour"].values()
    # no palette, movement or rule of the planner names the category: only your own choice adds one
    from pathlib import Path
    assert '"stinger"' not in Path(sound.__file__).read_text()


def test_a_stinger_added_by_hand_is_kept(isolated):
    st = sound.normalise({"enabled": True, "mode": "manual", "items": [{"anchor": "t:0", "sound": "stinger-boxing-in", "kind": "manual"}]})
    assert st["items"][0]["sound"] == "stinger-boxing-in"


# ------------------------------------------------------------------ caption presets

def test_niche_caption_presets_are_complete_and_shared():
    ids = [p["id"] for p in captionstyle.SPEC["presets"]]
    assert ids[:10] == ["documentary", "clean", "highlight", "pop", "green", "yellow", "typewriter", "news", "serif", "minimal"]  # unchanged
    for pid in ("matchday", "fight-night", "arena", "red-carpet", "archive", "boardroom", "inner", "scripture"):
        p = captionstyle.PRESETS[pid]
        assert p["niche"] in KEYS
        st = captionstyle.normalise({"preset": pid})
        assert st["preset"] == pid
        for k, v in p["style"].items():  # every value survives the safety check (fonts, colours, limits)
            assert st[k] == (v.upper() if isinstance(v, str) and v.startswith("#") else v), (pid, k)


def test_new_project_starts_with_its_niche_caption_preset(isolated):
    p = storage.new_project("Derby", "topic", 25, niche="football")
    assert p["caption_style"]["preset"] == "matchday"
    q = storage.new_project("Case", "topic", 25, niche="truecrime")
    assert "caption_style" not in q  # the documentary style is the default: nothing stored, as before
    r = storage.new_project("Old", "topic", 25)
    assert "caption_style" not in r and "niche" not in r


def test_changing_the_niche_leaves_the_caption_style(isolated):
    client, _ = isolated
    p = client.post("/api/projects", json={"title": "X", "mode": "topic", "target_minutes": 25, "niche": "history"}).json()
    assert p["caption_style"]["preset"] == "archive"
    q = client.patch(f"/api/projects/{p['id']}", json={"niche": "boxing"}).json()
    assert q["niche"] == "boxing" and q["caption_style"]["preset"] == "archive"


# ------------------------------------------------------------------ chapter cards

NEW_CARDS = [v for v in CHAPTERS.values() if v != "tt-chapter"]


def test_chapter_cards_in_the_text_templates():
    cat = [c for c in effects.SPEC["stickers"]["catalog"] if c["tab"] == "text"]
    ids = [c["id"] for c in cat]
    assert ids.index("tt-chapter") + 1 == ids.index(NEW_CARDS[0])
    for kind in NEW_CARDS:
        c = stickers.CATALOG[kind]
        assert c["once"] and c["animated"] and c["fields"] == ["Kicker", "Title"] and c["niche"] in KEYS
        assert not re.search(r"\d", " ".join(c["lines"]))  # placeholders, no invented content


@pytest.mark.parametrize("kind", NEW_CARDS)
def test_chapter_card_intro_plays_once_holds_and_uses_your_words(kind):
    n = stickers.cycle_frames(kind)
    first = np.asarray(stickers.draw(kind, 0, 300))
    last = np.asarray(stickers.draw(kind, (n - 1) / 24, 300))
    assert last[..., 3].max() == 255 and last[..., 3].sum() > first[..., 3].sum()
    assert stickers.frame_index(kind, n + 40) == n - 1
    mine = np.asarray(stickers.draw(kind, (n - 1) / 24, 300, lines=["PART TWO", "The trial"]))
    assert (mine != last).any()
    long = np.asarray(stickers.draw(kind, (n - 1) / 24, 300, lines=["X" * 60, "Y" * 60]))  # long lines shrink to fit
    assert long.shape == last.shape


def test_chapter_card_preview_endpoint(isolated):
    client, _ = isolated
    r = client.get("/api/stickers/tt-chapter-round/10.png", params=[("l", "ROUND TWO"), ("l", "The rematch")])
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"


# ------------------------------------------------------------------ thumbnails

def _photo():
    im = Image.new("RGB", (900, 600), (90, 120, 150))
    im.paste((220, 200, 160), (500, 100, 800, 550))
    return im


@pytest.mark.parametrize("tpl", [t["id"] for t in thumbnails.TEMPLATES])
def test_thumbnail_templates(tpl):
    a = thumbnails.render(tpl, _photo(), ["The long road back from the edge", "Kicker line"])
    b = thumbnails.render(tpl, None, ["The long road back from the edge", "Kicker line"])
    c = thumbnails.render(tpl, _photo(), ["", ""])
    for im in (a, b, c):
        assert im.size == (1280, 720) and im.mode == "RGB"
    assert np.asarray(a).std() > 10 and (np.asarray(a) != np.asarray(c)).any()  # the words are drawn
    assert thumbnails.render(tpl, _photo(), ["x" * 80, "y" * 80]).size == (1280, 720)  # long words still fit
    assert thumbnails.render(tpl, None, ["x"], 640).size == (640, 360)


def test_thumbnail_design_is_normalised():
    d = thumbnails.normalise({"template": "nope", "asset_id": "zz", "t": "-4", "lines": ["  a \n b ", "k" * 200, "extra"]}, {"a1"})
    assert d == {"template": None, "asset_id": None, "t": 0.0, "lines": ["a b", "k" * 80]}
    assert thumbnails.normalise({"template": "case", "asset_id": "a1", "t": 3.333}, {"a1"})["asset_id"] == "a1"


def test_thumbnail_endpoint_uses_only_the_projects_own_pictures(isolated):
    client, _ = isolated
    p = client.post("/api/projects", json={"title": "Derby day", "mode": "topic", "target_minutes": 25, "niche": "football"}).json()
    buf = io.BytesIO()
    _photo().save(buf, "PNG")
    up = client.post(f"/api/projects/{p['id']}/upload", files=[("files", ("pitch.png", buf.getvalue(), "image/png"))])
    assert up.status_code == 200, up.text
    asset = next(a for a in up.json()["assets"] if a["kind"] == "image")
    url = f"/api/projects/{p['id']}/thumbnail.png"
    r = client.get(url, params=[("template", "matchday"), ("asset", asset["id"]), ("l", "Derby day"), ("l", "The final"), ("w", "640")])
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(r.content)).size == (640, 360)
    r = client.get(url, params={"template": "clean", "download": 1})
    assert Image.open(io.BytesIO(r.content)).size == (1280, 720)
    assert 'filename="Derby-day-thumbnail.png"' in r.headers["content-disposition"]
    assert client.get(url, params={"template": "nope"}).status_code == 422
    assert client.get(url, params={"template": "case", "asset": "not-mine"}).status_code == 404
    other = client.post("/api/projects", json={"title": "Other", "mode": "topic", "target_minutes": 25}).json()
    assert client.get(f"/api/projects/{other['id']}/thumbnail.png", params={"asset": asset["id"]}).status_code == 404
    # the design is saved with the project, safely
    q = client.patch(f"/api/projects/{p['id']}", json={"thumbnail_design": {"template": "case", "asset_id": asset["id"], "lines": ["A", "B"]}}).json()
    assert q["thumbnail_design"] == {"template": "case", "asset_id": asset["id"], "t": 0.0, "lines": ["A", "B"]}
    q = client.patch(f"/api/projects/{p['id']}", json={"thumbnail_design": {"asset_id": "not-mine"}}).json()
    assert q["thumbnail_design"]["asset_id"] is None
    assert client.get("/api/thumbnails").json()["templates"][0]["id"] == "case"
