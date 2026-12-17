"""v0.6.2 your own photos on a cinematic graphic (inside the graphic, not the background): checked and bounded,
drawn by the same code for the preview and the export, and a graphic without them is drawn exactly as before."""
import numpy as np
from PIL import Image

import cinematic
import cinephotos
import storage


def _item(**extra):
    it = cinematic.scratch("truecrime", "findings", 2.0, item_id="cgtest")
    it.update(extra)
    return cinematic.normalise_item(it, image_assets={"red", "blue"})


def _files(tmp_path, *ids):
    out = {}
    for pid, colour in ids:
        f = tmp_path / f"{pid}.png"
        Image.new("RGB", (400, 300), colour).save(f)
        out[cinephotos.EXTRA + pid] = {"file": str(f), "credit": "", "month": ""}
    return out


def test_entries_are_clamped_and_unknown_choices_fall_back():
    out = cinephotos.normalise([{
        "id": "a b!", "asset_id": "red", "x": 4, "y": -2, "w": 9, "aspect": "7:5", "fit": "zoom", "shape": "star",
        "border": "neon", "rotation": 90, "opacity": 0, "layer": "middle", "enter": "spin", "exit": "boom",
        "motion": "shake", "at": -5, "out": 0.1, "credit": "  A   long " + "x" * 200}], {"red"})
    p = out[0]
    assert p["id"] == "ab" and (p["x"], p["y"], p["w"]) == (1.0, 0.0, 1.0)
    assert (p["aspect"], p["fit"], p["shape"], p["border"]) == ("auto", "cover", "rect", "thin")
    assert (p["rotation"], p["opacity"], p["layer"]) == (30.0, 0.1, "front")
    assert (p["enter"], p["exit"], p["motion"]) == ("fade", "fade", "none")
    assert p["at"] == 0.0 and p["out"] == 0.3  # an end is always after the start
    assert p["credit"].startswith("A long x") and len(p["credit"]) == 100
    assert cinephotos.normalise("nope") == [] and cinephotos.normalise([1, None, {}]) == []


def test_only_project_photos_at_most_eight_and_unique_ids():
    many = [{"id": "p", "asset_id": "red"}] * 12 + [{"asset_id": "gone"}]
    out = cinephotos.normalise(many, {"red"})
    assert len(out) == cinephotos.MAX == 8
    assert len({p["id"] for p in out}) == 8
    assert cinephotos.normalise([{"asset_id": "gone"}], {"red"}) == []
    it = _item(extra_photos=[{"asset_id": "gone"}, {"asset_id": "blue", "id": "ph1"}])
    assert [p["asset_id"] for p in it["extra_photos"]] == ["blue"]


def test_catalog_offers_the_choices():
    cat = cinematic.catalog()["photos"]
    assert cat["max"] == 8 and cat["default"]["w"] == 0.3
    for key in ("aspects", "fits", "shapes", "borders", "enters", "exits", "motions", "layers"):
        assert cat[key] and all(len(o) == 2 for o in cat[key])
    assert all(0 <= x <= 1 and 0 <= y <= 1 for x, y in cat["spots"].values())


def test_an_untouched_graphic_keeps_its_hash_and_its_frames(tmp_path):
    plain = _item()
    assert "extra_photos" not in plain
    assert "extra_photos" not in _item(extra_photos=[])  # no empty key either: the same item as before
    h = cinematic.item_hash(plain, 1920, 1080, {})
    assert h == cinematic.item_hash(_item(), 1920, 1080, {})
    withp = _item(extra_photos=[{"id": "ph1", "asset_id": "red"}])
    files = _files(tmp_path, ("ph1", (230, 20, 20)))
    assert cinematic.item_hash(withp, 1920, 1080, files) != h
    moved = _item(extra_photos=[{"id": "ph1", "asset_id": "red", "x": 0.3}])
    assert cinematic.item_hash(moved, 1920, 1080, files) != cinematic.item_hash(withp, 1920, 1080, files)


def _rgb(g, it, n):
    return np.asarray(cinematic.frame(g, it, n, 960, 540).convert("RGB")).astype(int)


def test_the_photo_is_drawn_where_and_when_you_put_it(tmp_path):
    plain = _item()
    files = _files(tmp_path, ("ph1", (230, 20, 20)))
    it = _item(extra_photos=[{"id": "ph1", "asset_id": "red", "x": 0.75, "y": 0.5, "w": 0.3, "enter": "none",
                              "exit": "none", "border": "none", "at": 1.0}])
    g0, g1 = cinematic.build(plain, {}), cinematic.build(it, files)
    late = int(2.0 * cinematic.FPS)
    a, b = _rgb(g0, plain, late), _rgb(g1, it, late)
    cx, cy = int(0.75 * 960), int(0.5 * 540)
    r, gg, bb = b[cy, cx]
    assert r > 180 and gg < 80 and bb < 80, b[cy, cx]  # the red photo at its centre
    assert np.abs(a[:, :300] - b[:, :300]).mean() < 1.0  # the rest of the graphic is the same
    early = int(0.4 * cinematic.FPS)  # before its start the frame is the graphic alone
    assert np.abs(_rgb(g0, plain, early) - _rgb(g1, it, early)).mean() < 0.5


def test_two_photos_front_and_back(tmp_path):
    files = _files(tmp_path, ("ph1", (230, 20, 20)), ("ph2", (20, 20, 230)))
    it = _item(extra_photos=[
        {"id": "ph1", "asset_id": "red", "x": 0.25, "y": 0.5, "w": 0.2, "enter": "none", "border": "none"},
        {"id": "ph2", "asset_id": "blue", "x": 0.75, "y": 0.5, "w": 0.2, "enter": "none", "border": "none", "layer": "back"}])
    g = cinematic.build(it, files)
    assert len(g.extra) == 2
    im = _rgb(g, it, int(2.0 * cinematic.FPS))
    assert im[270, 240][0] > 180  # red in front
    plan = cinematic.preview_plan(str(tmp_path), {"assets": []}, it, files)
    assert [x["id"] for x in plan["extra"]] == ["ph1", "ph2"] and all(x["filled"] for x in plan["extra"])


def test_retype_keeps_your_photos():
    it = _item(extra_photos=[{"id": "ph1", "asset_id": "red"}])
    other = cinematic.retype(it, payload=it["payload"])
    assert other["extra_photos"] == it["extra_photos"]


def test_api_plan_and_saved_project(isolated):
    client, root = isolated
    p = client.post("/api/projects", json={"mode": "free", "title": "Photos"}).json()
    media = root / "data" / "media" / p["id"]
    media.mkdir(parents=True, exist_ok=True)
    f = media / "red.png"
    Image.new("RGB", (320, 240), (230, 20, 20)).save(f)
    asset = {"id": "redasset", "name": "red.png", "kind": "image", "path": storage.asset_reference(f), "width": 320, "height": 240}
    project = storage.get_project(p["id"])
    project["assets"] = [asset]
    storage.save_project(project)
    assert client.get("/api/motion/catalog").json()["photos"]["max"] == 8
    item = client.post(f"/api/projects/{p['id']}/motion/cinematic/new",
                       json={"collection": "truecrime", "category": "findings", "at": 1}).json()["item"]
    item["extra_photos"] = [{"id": "ph1", "asset_id": "redasset"}, {"id": "ph2", "asset_id": "nope"}]
    plan = client.post(f"/api/projects/{p['id']}/motion/plan", json={"item": item})
    assert plan.status_code == 200, plan.text
    # a photo no longer in the project is reported (the editor flags it) and simply not drawn
    assert plan.json()["extra"] == [{"id": "ph1", "mode": "manual", "filled": True}, {"id": "ph2", "mode": "manual", "filled": False}]


# ---------------------------------------------------------------- Auto: the graphic places your photo itself

def test_auto_keeps_only_the_photo_and_its_credit_and_is_the_default():
    out = cinephotos.normalise([{"id": "ph1", "asset_id": "red", "mode": "auto", "x": 0.1, "w": 0.9, "credit": " Family "}], {"red"})
    assert out == [{"id": "ph1", "asset_id": "red", "mode": "auto", "credit": "Family"}]
    assert cinephotos.catalog()["default"]["mode"] == "auto"
    assert cinephotos.normalise([{"id": "ph1", "asset_id": "red"}], {"red"})[0]["mode"] == "manual"  # placed by you: as set


def _story():
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
    from test_cinematic import javits_project
    return javits_project()


def _project_with(tmp_path, story=None):
    p = story or _story()
    red, lime = tmp_path / "red.png", tmp_path / "lime.png"
    Image.new("RGB", (400, 300), (230, 20, 20)).save(red)
    Image.new("RGB", (300, 300), (20, 230, 20)).save(lime)
    p["assets"] = [{"id": "red", "kind": "image", "name": "red.png", "path": str(red)},
                   {"id": "lime", "kind": "image", "name": "lime.png", "path": str(lime)}]
    return p


def _ready(p, category, extra):
    it = next(x for x in cinematic.suggest(p, []) if x["category"] == category)
    it = cinematic.normalise_item(dict(it, photos={}, extra_photos=extra), image_assets={"red", "lime"})
    it["style"] = cinematic.style_of(it, None)
    return it, cinematic.photo_files(p, it, lambda a: a["path"])


def test_auto_fills_the_designs_own_empty_photo_slot_first(tmp_path):
    p = _project_with(tmp_path)
    it, files = _ready(p, "legal", [{"id": "ph1", "asset_id": "red", "mode": "auto", "credit": "Court photo"}])
    key = cinematic.slots(it)[0]["key"]
    assert files[key]["extra"] == "ph1" and files[key]["credit"] == "Court photo"  # drawn by the design, like a found photo
    assert cinephotos.EXTRA + "ph1" not in files
    rep = cinematic._extra_report(it, files)
    assert rep[0]["slot"] == cinematic.slots(it)[0]["label"] and "box" not in rep[0]
    plan = cinematic.preview_plan(str(tmp_path), {"assets": []}, it, files)
    assert plan["slots"][0]["filled"] and plan["slots"][0]["by"] == "ph1"


def test_auto_goes_where_the_design_leaves_room_and_clear_of_manual_photos(tmp_path):
    p = _project_with(tmp_path)
    it, files = _ready(p, "quote", [{"id": "ph1", "asset_id": "red", "mode": "auto"}])
    g = cinematic.build(it, files)
    box = g.photo_report["ph1"]["box"]
    assert not g.photo_report["ph1"]["crowded"]
    total = cinematic.full_frames(it) / cinematic.FPS
    occ = cinephotos.occupied(lambda t: cinematic._content(cinematic.build(_ready(p, "quote", [])[0], {}), t), total, 1920, 1080, g.th.c("bg"))
    gh, gw = occ.shape
    bw = box["w"] * gw
    bh = bw * 300 / 400  # square cells
    x0, y0 = int(box["x"] * gw - bw / 2), int(box["y"] * gh - bh / 2)
    assert not occ[y0:int(y0 + bh), x0:int(x0 + bw)].any()  # none of the design under it
    assert 0.12 <= box["w"] <= 0.4 and box["at"] > 0 and box["out"] is None
    # a photo you placed there yourself: Auto goes somewhere else
    man = {"id": "m1", "asset_id": "lime", "x": box["x"], "y": box["y"], "w": box["w"]}
    it2, files2 = _ready(p, "quote", [{"id": "ph1", "asset_id": "red", "mode": "auto"}, man])
    box2 = cinematic.build(it2, files2).photo_report["ph1"]["box"]
    assert abs(box2["x"] - box["x"]) + abs(box2["y"] - box["y"]) > 0.1


def test_auto_layout_is_deterministic_and_the_hash_follows_the_mode(tmp_path):
    p = _project_with(tmp_path)
    a, fa = _ready(p, "quote", [{"id": "ph1", "asset_id": "red", "mode": "auto"}])
    b, fb = _ready(p, "quote", [{"id": "ph1", "asset_id": "red", "mode": "auto"}])
    assert cinematic._extra_report(a, fa) == cinematic._extra_report(b, fb)
    m, fm = _ready(p, "quote", [{"id": "ph1", "asset_id": "red", "mode": "manual"}])
    assert cinematic.item_hash(a, 1920, 1080, fa) != cinematic.item_hash(m, 1920, 1080, fm)


# ---------------------------------------------------------------- the export has them (both pages)

def _lime_item(extra_more=()):
    it = cinematic.scratch("truecrime", "findings", 0.5, item_id="cgx")
    it["status"] = "approved"
    it["extra_photos"] = [{"id": "ph1", "asset_id": "green", "mode": "manual", "x": 0.5, "y": 0.5, "w": 0.3, "aspect": "1:1",
                           "border": "none", "enter": "none", "at": 0.0}, *extra_more]
    return it


def test_free_edit_export_draws_your_photos(tmp_path, monkeypatch):
    import freeedit
    from test_free_edit_v060 import _ff, assets_of, project_of, render, pixel, near
    import storage as st
    folder = st.ROOT / "qa" / ("cinephotos-" + tmp_path.name)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        _ff("-f", "lavfi", "-i", "color=c=red:s=640x360", "-frames:v", "1", str(folder / "red.png"))
        _ff("-f", "lavfi", "-i", "color=c=lime:s=320x320", "-frames:v", "1", str(folder / "green.png"))
        _ff("-f", "lavfi", "-i", "color=c=blue:s=640x360:r=30:d=6", "-f", "lavfi", "-i", "sine=f=440:d=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(folder / "blue.mp4"))
        _ff("-f", "lavfi", "-i", "sine=f=220:d=10", str(folder / "music.mp3"))
        monkeypatch.setattr(freeedit, "DATA", tmp_path / "app-data")
        p = project_of(folder, [{"id": "base", "track": "V", "asset_id": "blue", "start": 0, "dur": 4}])
        it = cinematic.normalise_item(_lime_item([{"id": "ph2", "asset_id": "red", "mode": "auto"}]), image_assets={"red", "green"})
        p["motion"] = {"enabled": True, "items": [it]}
        import renderer
        files = cinematic.photo_files(p, it, renderer.asset_path)
        box = next(r for r in cinematic._extra_report(dict(it, style=cinematic.style_of(it, None)), files) if r["id"] == "ph2")["box"]
        out, info = render(p, tmp_path)
        assert info["warnings"] == []
        assert near(pixel(out, 2.5, 0.5, 0.5), (0, 255, 0), 50), "your manual photo is in the export"
        assert near(pixel(out, 2.5, box["x"], box["y"]), (255, 0, 0), 60), "your Auto photo is in the export, where Auto put it"
    finally:
        __import__("shutil").rmtree(folder, ignore_errors=True)


def test_guided_export_layer_draws_your_photos(tmp_path):
    import subprocess
    import motion as motiongfx
    p = _project_with(tmp_path)
    p["assets"].append({"id": "green", "kind": "image", "name": "g.png", "path": p["assets"][1]["path"]})
    it = cinematic.normalise_item(_lime_item(), image_assets={"red", "lime", "green"})
    p["motion"] = {"enabled": True, "items": [it]}

    def background_of(x):  # as renderer.render does
        return motiongfx.background_path(p, x, tmp_path, lambda a: a["path"])

    layers = motiongfx.prepare(p, 640, 360, tmp_path, tmp_path / "motion", background_of)
    assert len(layers) == 1
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "2.0", "-i", str(layers[0]["file"]), "-frames:v", "1", "-vf", "scale=160:90",
                          "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True, check=True).stdout
    i = (45 * 160 + 80) * 4
    r, g, b, a = raw[i:i + 4]
    assert g > 180 and r < 90 and b < 90 and a > 200, (r, g, b, a)
