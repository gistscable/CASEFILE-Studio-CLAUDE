"""v0.4.89 fast playback (1× 2× 3× 4× 6× 8×) and favourites.

Speed is in the browser only (web/src/speed.js, tests/js/speed.test.mjs); it never changes the
export. Favourites are kept by the server (favourites.py) so a star is there in every project.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import favourites as favlib
import musicbank
import sfxlib

APP = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ favourites: the store

def test_ids_that_can_be_a_favourite():
    for ok in ["fade", "pop-soft-1", "freepd:scary-ambient", "cc0lib:dark-pulse", "studio:tense", "st_12", "a.b"]:
        assert favlib.clean_id(ok) == ok
    for bad in ["", None, " ", "../x", "a..b", "-x", "a b", "<b>", "x" * 161, "a\\b"]:
        assert favlib.clean_id(bad) is None


def test_every_built_in_item_can_be_starred():
    spec = json.loads((APP / "web/src/effectsSpec.json").read_text())
    ids = [t["id"] for k in ("transitions", "looks") for t in spec[k]]
    caps = json.loads((APP / "web/src/captionPresets.json").read_text())
    ids += [p["id"] for p in (caps if isinstance(caps, list) else caps["presets"])]
    ids += [c[0] for c in sfxlib.CATALOG]
    ids += [f"freepd:{musicbank._slug('Horror - Dark Hall (Remix)')}", "studio:tense"]
    assert ids and [i for i in ids if not favlib.clean_id(i)] == []


def test_normalise_drops_junk_duplicates_and_unknown_kinds():
    got = favlib.normalise({"favourites": {"music": ["a", "a", "../x", 5, "b"], "voice": ["x"], "sfx": "nope"}})
    assert got["music"] == ["a", "5", "b"]
    assert got["sfx"] == [] and "voice" not in got
    assert set(got) == set(favlib.KINDS)
    assert favlib.normalise(None) == {k: [] for k in favlib.KINDS}
    many = favlib.normalise({"favourites": {"look": [f"l{i}" for i in range(favlib.MAX + 20)]}})
    assert len(many["look"]) == favlib.MAX


def test_star_unstar_keeps_the_order_you_starred(isolated):
    favlib.set_favourite("transition", "wipe")
    favlib.set_favourite("transition", "fade")
    favlib.set_favourite("transition", "wipe")  # starring again moves it to the end
    assert favlib.load()["transition"] == ["fade", "wipe"]
    favlib.set_favourite("transition", "fade", on=False)
    favlib.set_favourite("transition", "never-starred", on=False)
    assert favlib.load()["transition"] == ["wipe"]
    with pytest.raises(ValueError):
        favlib.set_favourite("voice", "x")
    with pytest.raises(ValueError):
        favlib.set_favourite("music", "../../etc/passwd")


def test_a_kind_is_full_at_the_limit(isolated, monkeypatch):
    monkeypatch.setattr(favlib, "MAX", 3)
    for i in range(3):
        favlib.set_favourite("effect", f"e{i}")
    with pytest.raises(ValueError, match="up to 3"):
        favlib.set_favourite("effect", "e9")
    favlib.set_favourite("effect", "e1")  # one already starred can still be moved
    assert favlib.load()["effect"] == ["e0", "e2", "e1"]


# ------------------------------------------------------------------ favourites: the API

def test_favourites_api_saves_to_one_file_for_every_project(isolated):
    client, root = isolated
    assert client.get("/api/favourites").json()["favourites"] == {k: [] for k in favlib.KINDS}
    r = client.put("/api/favourites/music", json={"id": "freepd:dark-hall"})
    assert r.status_code == 200 and r.json()["favourites"]["music"] == ["freepd:dark-hall"]
    client.put("/api/favourites/sfx", json={"id": "pop-soft-1", "on": True})
    client.put("/api/favourites/music", json={"id": "freepd:dark-hall", "on": False})
    got = client.get("/api/favourites").json()["favourites"]
    assert got["music"] == [] and got["sfx"] == ["pop-soft-1"]
    saved = json.loads((root / "data" / "favourites.json").read_text())
    assert saved["version"] == 1 and saved["favourites"]["sfx"] == ["pop-soft-1"]


def test_favourites_api_refuses_bad_input(isolated):
    client, _ = isolated
    assert client.put("/api/favourites/voice", json={"id": "x"}).status_code == 400
    assert client.put("/api/favourites/look", json={"id": "a b"}).status_code == 400
    assert client.put("/api/favourites/look", json={"id": "x" * 201}).status_code == 422
    assert client.put("/api/favourites/look", json={}).status_code == 422


def test_a_broken_favourites_file_is_ignored(isolated):
    client, root = isolated
    (root / "data" / "favourites.json").write_text("{nope")
    assert client.get("/api/favourites").json()["favourites"]["look"] == []
    assert client.put("/api/favourites/look", json={"id": "noir"}).json()["favourites"]["look"] == ["noir"]


# ------------------------------------------------------------------ the browser side

def _node(script):
    r = subprocess.run(["node", "--input-type=module", "-e", script], cwd=APP, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_speed_helpers_in_the_browser_code():
    got = _node(
        "import * as S from './web/src/speed.js';"
        "console.log(JSON.stringify({speeds:S.SPEEDS, up:S.stepSpeed(4,1), bad:S.cleanSpeed('5'),"
        "s1:S.speedSound(1), s3:S.speedSound(3), s6:S.speedSound(6)}))"
    )
    assert got["speeds"] == [1, 2, 3, 4, 6, 8] and got["up"] == 6 and got["bad"] == 1
    assert got["s1"] == {"narration": True, "music": True, "sfx": True}
    assert got["s3"] == {"narration": True, "music": False, "sfx": False}
    assert got["s6"] == {"narration": False, "music": False, "sfx": False}


def test_node_unit_tests_pass():
    files = ["tests/js/speed.test.mjs", "tests/js/favOrder.test.mjs"]
    r = subprocess.run(["node", "--test", *files], cwd=APP, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


def test_the_players_and_pickers_are_wired_in():
    src = APP / "web" / "src"
    main = (src / "main.jsx").read_text()
    assert "previewRate" in main and "speedSound(previewRate)" in main and "SpeedButtons" in main
    for f in ["Recut.jsx", "EpisodeSetup.jsx"]:
        text = (src / f).read_text()
        assert "<SpeedVideo" in text and "<video" not in text, f
    for f, kind in [("Effects.jsx", '"transition"'), ("Effects.jsx", '"look"'), ("Effects.jsx", '"effect"'),
                    ("StickerDialog.jsx", '"sticker"'), ("CaptionStyles.jsx", '"caption"'),
                    ("MusicLibrary.jsx", '"music"'), ("SoundPanel.jsx", '"sfx"')]:
        assert f"useFavourites({kind})" in (src / f).read_text(), (f, kind)
    built = (APP / "web" / "assets" / "app.js").read_text()
    assert "/api/favourites" in built and "casefile-edit-speed" in built


def test_version_is_the_same_everywhere():  # v0.4.90: no longer pinned to 0.4.89 (test_v090.py pins the current one)
    v = json.loads((APP / "package.json").read_text())["version"]
    assert tuple(int(x) for x in v.split(".")) >= (0, 4, 89)
    import app as server
    assert server.app.version == v
    html = (APP / "web" / "index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
