"""v0.4.90 Try a graphic type before adding it: click a type in the Graphics tab and it plays on the screen.

* The passage you chose, else your narration's passage nearest the playhead that the type fits, else a made-up example.
* Every type of every kind of story (cinematic categories, sports kinds, the four classic templates) has an example.
* An example is never your words and can never be added; "Add this graphic" adds exactly what the screen showed.
* Nothing is saved by trying.
"""
import json
import re
import subprocess
from pathlib import Path

import pytest

import cinematic
import graphic_examples as EX
import motion
import motiontry as T
import niche_scripts as N
from cinegfx.sports.families import FAMILIES

APP = Path(__file__).resolve().parents[1]
EMPTY = {"id": "e", "title": "", "scenes": [], "assets": []}


# ------------------------------------------------------------------ examples

@pytest.mark.parametrize("collection", sorted(cinematic.registry()))
def test_every_cinematic_type_has_an_example(collection):
    for cat in cinematic.registry()[collection].categories:
        r = T.sample(EMPTY, "cinematic", collection, cat)
        assert r["origin"] == "example" and r["passage"] is None and r["item"]["example"] is True, (collection, cat)
        assert r["item"]["category"] == cat and r["item"]["words"] and r["label"]


def test_every_sports_kind_and_classic_template_has_an_example():
    for fam in FAMILIES:
        r = T.sample(EMPTY, "sports", family=fam)
        assert r["origin"] == "example" and r["item"]["family"] == fam
    for tpl in motion.TEMPLATES:
        r = T.sample(EMPTY, tpl)
        assert r["origin"] == "example" and r["item"]["template"] == tpl and r["item"]["lines"]
    # the example shows what the template is for: dates on a timeline, outcomes on a legal graphic
    assert all(x["label"] for x in T.sample(EMPTY, "timeline")["item"]["lines"])
    assert {x["label"] for x in T.sample(EMPTY, "legal")["item"]["lines"]} >= {"CHARGED", "CONVICTED"}


def test_examples_are_made_up():
    src = (APP / "graphic_examples.py").read_text()
    real = ["Messi", "Ronaldo", "Liverpool", "Klopp", "Tyson", "Jake Paul", "Undertaker", "WrestleMania", "Michael Jackson",
            "Thriller", "Nokia", "Apple", "Microsoft", "Javits", "Frimpong", "Crotona"]
    assert [w for w in real if w in src] == []


def test_the_tests_scripts_are_the_examples_unchanged():
    assert N.TRUECRIME_MORE is EX.TRUECRIME_MORE and N.FAITH_MORE is EX.FAITH_MORE
    assert N.TRUECRIME_MORE.startswith("# The Quiet Road — Lena Marsh\n")


# ------------------------------------------------------------------ your narration first

@pytest.fixture
def quiet_road(isolated):
    client, root = isolated
    pid = client.post("/api/projects", json={"title": "The Quiet Road — Lena Marsh", "topic": "Lena Marsh"}).json()["id"]
    src = N.project(N.TRUECRIME_MORE, subject="Lena Marsh")
    client.patch(f"/api/projects/{pid}", json={"scenes": src["scenes"]})
    return client, root, pid


def test_your_own_passage_nearest_the_playhead(quiet_road):
    client, _, pid = quiet_road
    r = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "money", "near": 60}).json()
    assert r["origin"] == "yours" and r["item"]["category"] == "money" and "750,000" in json.dumps(r["item"]["payload"])
    assert r["item"].get("example") is None and r["passage"]["window"]
    # "Automatic": the nearest passage any type fits; a later playhead finds a later one
    a = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "auto", "near": 0}).json()
    b = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "auto", "near": 140}).json()
    assert a["origin"] == b["origin"] == "yours" and a["passage"]["start"] < b["passage"]["start"]
    # classic: a timeline from the narration's own times
    t = client.post(f"/api/projects/{pid}/motion/try", json={"template": "timeline"}).json()
    assert t["origin"] == "yours" and [x["label"] for x in t["item"]["lines"]][:3] == ["9:12 P.M.", "9:20 P.M.", "9:31 P.M."]


def test_a_type_your_story_lacks_shows_the_labelled_example(quiet_road):
    client, _, pid = quiet_road
    r = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "turning"}).json()
    assert r["origin"] == "example" and r["passage"] is None and r["item"]["example"] is True
    assert r["about"] and "Lena" not in r["about"]


def test_the_passage_you_chose_or_what_it_lacks(quiet_road):
    client, _, pid = quiet_road
    s = client.get(f"/api/projects/{pid}/motion/narration").json()["sentences"]
    money = next(i for i, x in enumerate(s) if "750,000" in x["text"])
    ok = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "money",
                                                              "start": s[money]["start"], "end": s[money + 2]["end"]})
    assert ok.status_code == 200 and ok.json()["origin"] == "chosen"
    bad = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "timeline",
                                                               "start": s[money]["start"], "end": s[money]["end"]})
    # v0.5.0 never refused: the passage's words go in it for you to edit (the item says so)
    assert bad.status_code == 200 and bad.json()["origin"] == "chosen" and bad.json()["item"]["category"] == "timeline"
    assert bad.json()["item"].get("typed") and "edit" in bad.json()["item"]["reason"]


def test_add_this_graphic_adds_exactly_what_was_shown(quiet_road):
    client, _, pid = quiet_road
    for body in [{"template": "cinematic", "category": "messages", "near": 70}, {"template": "cinematic", "category": "auto", "near": 140},
                 {"template": "timeline"}, {"template": "contrast", "near": 100}]:
        r = client.post(f"/api/projects/{pid}/motion/try", json=body).json()
        assert r["origin"] == "yours", body
        ps, it = r["passage"], r["item"]
        draft = ({"template": "cinematic", "category": ps["category"], "start": ps["start"], "end": ps["end"], "window": ps["window"]}
                 if it["template"] == "cinematic" else {"template": it["template"], "start": ps["start"], "end": ps["end"]})
        made = client.post(f"/api/projects/{pid}/motion/draft", json=draft).json()["item"]
        assert made["id"] != "try" and T.same_graphic(made, it), body


def test_trying_saves_nothing_and_previews_draw(quiet_road):
    client, root, pid = quiet_road
    before = (root / "data" / "projects" / f"{pid}.json").read_bytes()
    r = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "dossier"}).json()
    ex = client.post(f"/api/projects/{pid}/motion/try", json={"template": "cinematic", "category": "legal"}).json()
    assert (root / "data" / "projects" / f"{pid}.json").read_bytes() == before
    assert not (client.get(f"/api/projects/{pid}").json().get("motion") or {}).get("items")
    for res in (r, ex):  # drawn like any graphic: the plan, then a frame
        plan = client.post(f"/api/projects/{pid}/motion/plan", json={"item": res["item"], "look": {}}).json()
        assert plan["frames"] and plan["width"] > 0
        k = plan["frames"][len(plan["frames"]) // 2]
        img = client.get(f"/api/motion/{plan['hash']}/{k}.webp")
        assert img.status_code == 200 and img.content[:4] == b"RIFF"


def test_bad_requests(quiet_road):
    client, _, pid = quiet_road
    post = lambda b: client.post(f"/api/projects/{pid}/motion/try", json=b)  # noqa: E731
    assert post({"template": "nope"}).status_code == 422
    assert post({"template": "cinematic", "category": "nope"}).status_code == 422
    assert post({"template": "cinematic", "collection": "nope"}).status_code == 422
    assert post({"template": "sports"}).status_code == 422  # a true-crime project
    assert post({"template": "findings", "start": "x", "end": 3}).status_code == 422
    assert client.post("/api/projects/nope/motion/try", json={"template": "findings"}).status_code == 404


def test_sports_projects_try_sports_kinds(isolated):
    client, _ = isolated
    pid = client.post("/api/projects", json={"title": "The Number Nine", "topic": "Dario Velez", "niche": "football"}).json()["id"]
    client.patch(f"/api/projects/{pid}", json={"niche": "football", "scenes": T.example_project("football", EX.SPORTS)["scenes"]})
    r = client.post(f"/api/projects/{pid}/motion/try", json={"template": "sports", "family": "impact"})
    assert r.status_code == 200 and r.json()["origin"] == "yours" and r.json()["item"]["family"] == "impact"


# ------------------------------------------------------------------ the browser side

def test_node_unit_tests_pass():
    r = subprocess.run(["node", "--test", "tests/js/motionTry.test.mjs"], cwd=APP, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


def test_the_picker_and_the_screen_are_wired_in():
    src = APP / "web" / "src"
    panel = (src / "MotionPanel.jsx").read_text()
    assert "mg-types" in panel and "tryRequest(" in panel and "addFromTry(" in panel and "Add this graphic" in panel
    assert 'label="Category" value={pick.category' not in panel  # the type tiles replace the list
    main = (src / "main.jsx").read_text()
    assert "<MotionTry" in main and "/motion/try" in main and "setMotionTry(null)" in main
    # the type you try is declared before it is used (a TDZ error would blank the editor)
    assert main.index("[motionTry, setMotionTry]") < main.index("const tryOn")
    built = (APP / "web" / "assets" / "app.js").read_text()
    assert "/motion/try" in built and "made-up words, not your narration" in built


def test_version_is_0_4_90():
    v = json.loads((APP / "package.json").read_text())["version"]
    assert v >= "0.4.90"  # v0.4.91 pins the exact version in test_soundbites_edit.py
    import app as server
    assert server.app.version == v
    html = (APP / "web" / "index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
    assert re.search(rf"\(v{re.escape(v)}\)", (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text())


# ------------------------------------------------------------------ v0.4.90 the logo in several places, a bigger centre

import shutil  # noqa: E402

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import renderer  # noqa: E402
import storage  # noqa: E402
import watermark  # noqa: E402


def test_watermark_spots_and_the_bigger_centre():
    old = watermark.normalise({"enabled": True, "position": "top-left", "size": 0.2})
    assert old["positions"] == ["top-left"] and watermark.spots(old) == [("top-left", 0.2, 0.85)]  # an older project
    w = watermark.normalise({"positions": ["center", "bottom-right", "x", "center", "top-left"], "size": 0.9,
                             "center_size": 3, "center_opacity": 0.01, "opacity": 0.7})
    assert w["positions"] == ["top-left", "center", "bottom-right"] and w["position"] == "top-left"
    assert (w["size"], w["center_size"], w["center_opacity"]) == (0.4, 0.9, 0.1)  # the centre goes far bigger
    assert watermark.spots(w) == [("top-left", 0.4, 0.7), ("center", 0.9, 0.1), ("bottom-right", 0.4, 0.7)]
    assert watermark.normalise({"positions": []})["positions"] == ["bottom-right"]
    assert watermark.box(1920, 1080, 500, 500, "center", 0.9)[2] == 972


def test_watermark_is_saved_with_its_spots(isolated):
    client, root = isolated
    pid = client.post("/api/projects", json={"title": "Logo"}).json()["id"]
    p = client.patch(f"/api/projects/{pid}", json={"watermark": {"enabled": True, "positions": ["center", "top-right"],
                                                                 "center_size": 0.6, "center_opacity": 0.3}}).json()
    assert p["watermark"]["positions"] == ["top-right", "center"] and p["watermark"]["center_size"] == 0.6


def test_export_has_the_logo_in_every_spot_and_the_centre_bigger(tmp_path):
    folder = storage.ROOT / "qa" / ("wm90-" + tmp_path.name)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        Image.new("RGB", (640, 360), "#2050a0").save(folder / "bg.png")
        logo = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(logo).ellipse((0, 0, 199, 199), fill=(255, 220, 0, 255))
        logo.save(folder / "logo.png")
        assets = [{"id": "bg", "kind": "image", "path": str(folder / "bg.png"), "name": "bg.png"},
                  {"id": "lg", "kind": "image", "path": str(folder / "logo.png"), "name": "logo.png", "width": 200, "height": 200}]
        scenes = [{"id": "a", "title": "", "narration": "", "duration": 1.5, "asset_id": "bg", "motion": "none", "show_title": False}]
        p = {"id": "w", "title": "W", "look": "natural", "captions": False, "music_volume": 0, "assets": assets, "scenes": scenes,
             "watermark": {"enabled": True, "asset_id": "lg", "positions": ["top-left", "center"], "size": 0.14, "opacity": 1,
                           "center_size": 0.6, "center_opacity": 1}}
        out = tmp_path / "o.mp4"
        renderer.render(p, {"resolution": "480p", "draft": False, "captions": False}, out, lambda *a: None, lambda: False)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(out), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    f = np.frombuffer(raw, dtype=np.uint8).reshape(480, 854, 3).astype(int)
    yellow = lambda px: px[0] > 200 and px[1] > 180 and px[2] < 90  # noqa: E731
    x, y, w, h = watermark.box(854, 480, 200, 200, "top-left", 0.14)
    assert yellow(f[y + h // 2, x + w // 2])
    cx, cy, cw, ch = watermark.box(854, 480, 200, 200, "center", 0.6)
    assert cw > 4 * w and yellow(f[cy + ch // 2, cx + cw // 2]) and yellow(f[cy + ch // 2, cx + cw // 2 + cw // 3])
    assert f[480 - 40, 854 - 40][2] > 120  # bottom right: not picked, the blue picture


def test_the_built_app_has_the_multi_spot_logo():
    js = (Path(__file__).resolve().parent.parent / "web" / "assets" / "app.js").read_text()
    for s in ("Centre logo size", "Corner & edge size", "Tap more spots to add them.", "center_opacity", "opacities", "fx-wm-opacity"):
        assert s in js


def test_each_spot_has_its_own_opacity():
    w = watermark.normalise({"positions": ["center", "top-left", "bottom-right"], "opacity": 0.6, "center_opacity": 0.3,
                             "opacities": {"top-left": 1, "center": 0.02, "bottom-right": "x", "top-right": 0.5}})
    assert w["opacities"] == {"top-left": 1.0, "center": 0.1, "bottom-right": 0.6}  # only picked spots; limits; a bad value falls back
    assert watermark.spots(w) == [("top-left", 0.14, 1.0), ("center", 0.4, 0.1), ("bottom-right", 0.14, 0.6)]
    assert watermark.normalise({"position": "top-left", "opacity": 0.5})["opacities"] == {"top-left": 0.5}  # an older project


def test_export_uses_each_spots_opacity(tmp_path):
    logo = tmp_path / "logo.png"
    Image.new("RGBA", (100, 100), (255, 255, 255, 255)).save(logo)
    p = {"watermark": {"enabled": True, "positions": ["top-left", "top-right"], "opacities": {"top-left": 1, "top-right": 0.25}}}
    out = watermark.layer(p, logo, 640, 360, tmp_path / "wm.png")
    im = Image.open(out)
    a = lambda pos: im.getpixel(tuple(v + 10 for v in watermark.box(640, 360, 100, 100, pos, 0.14)[:2]))[3]  # noqa: E731
    assert a("top-left") == 255 and 60 <= a("top-right") <= 68


def test_the_page_stamps_the_app_file_so_an_update_is_never_stale(isolated):
    client, _ = isolated
    r = client.get("/")
    assert r.headers["cache-control"] == "no-cache"
    stamp = int((Path(__file__).resolve().parent.parent / "web" / "assets" / "app.js").stat().st_mtime)
    assert re.search(rf'/assets/app\.js\?v=\d+\.\d+\.\d+\.{stamp}"', r.text)
    assert re.search(r'/assets/app\.css\?v=\d+\.\d+\.\d+\.\d+"', r.text)
