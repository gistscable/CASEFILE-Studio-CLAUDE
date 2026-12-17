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
    assert plan.json()["extra"] == [{"id": "ph1", "filled": True}, {"id": "ph2", "filled": False}]
