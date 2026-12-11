"""v0.5.0 Cinematic graphics you can edit like the motion graphics, in every set (all designs of every collection).

* A: the words — a box for each field and list item, pre-filled from the narration; what you type is drawn exactly as typed,
  lines added and removed, each line on its own time.
* B: any type on any passage — never refused; what the passage has nothing for gets the passage's sentences, to edit.
* C: a new graphic from scratch at the playhead (no passage).
* Free position and a wider size range (full-screen designs too); another layout where a design has one.
* A graphic you leave alone looks and times exactly as before (no new keys, same hash).
"""
import json

import pytest

import cinematic
import cinetyped as CT
import motion
import motiontry as T

EMPTY = {"id": "e", "title": "", "scenes": [], "assets": []}
UNRELATED = {"id": "u", "title": "Rivers", "topic": "", "scenes": [
    {"id": "s0", "title": "", "chapter": "ONE", "narration": "The river ran slowly under the old stone bridge.", "duration": 4.0},
    {"id": "s1", "title": "", "chapter": "ONE", "narration": "Birds settled on the reeds as the light went down.", "duration": 4.0},
    {"id": "s2", "title": "", "chapter": "ONE", "narration": "Nobody in the valley remembers a quieter evening.", "duration": 4.0},
], "assets": [], "motion": {"enabled": False, "items": []}}
DESIGNS = [(c, k) for c in sorted(cinematic.registry()) for k in cinematic.registry()[c].categories]


def frames_ok(it, n=5):
    g = cinematic.build(it)
    total = cinematic.full_frames(it) / cinematic.FPS
    for i in range(n):
        im = cinematic._canvas(g, total * (i + 0.5) / n, total)
        assert im.size == (1920, 1080)
    return g


@pytest.fixture(scope="module")
def examples():
    return {(c, k): T.sample(EMPTY, "cinematic", c, k)["item"] for c, k in DESIGNS}


def test_every_design_of_every_set_can_be_typed():
    assert len(DESIGNS) == 65
    assert sorted(CT.designs()) == sorted(DESIGNS)
    cat = cinematic.catalog()
    for coll in cat["collections"]:
        for k in coll["categories"]:
            assert k["fields"], (coll["key"], k["key"])
            for ln in k["fields"]:
                assert ln["label"] and ln["fields"], (coll["key"], k["key"], ln["id"])
    assert cat["type"]["free"] == [0.3, 1.0]


@pytest.mark.parametrize("coll,key", DESIGNS)
def test_scratch_blank_and_typed_draw(coll, key):
    # C: from scratch (nothing typed: its background, never an error)
    sc = cinematic.scratch(coll, key, 12.5)
    assert sc["typed"] is not None and sc["start"] == 12.5 and sc["window"] == [0, 0] and sc["status"] == "draft"
    frames_ok(sc, 3)
    assert CT.missing(coll, key, sc["payload"]) is not None
    # every field filled with ordinary words, odd ones, then each line alone
    for mode in ("norm", "odd"):
        for n in (1, 3):
            frames_ok(cinematic.typed_item(coll, key, 5.0, _fill(coll, key, mode, n), {}), 3)
    for ln in CT.spec(coll, key):
        frames_ok(cinematic.typed_item(coll, key, 5.0, _fill(coll, key, "norm", 1, only=ln["id"]), {}), 2)


@pytest.mark.parametrize("coll,key", DESIGNS)
def test_untouched_graphics_are_unchanged_and_typing_keeps_them_drawable(coll, key, examples):
    it = examples[(coll, key)]
    again = cinematic.normalise_item(json.loads(json.dumps(it)))
    assert "typed" not in again and again == cinematic.normalise_item(again)
    assert cinematic.item_hash(again, 0, 0, {}) == cinematic.item_hash(cinematic.normalise_item(it), 0, 0, {})
    # A: start typing into it (the same words): each line keeps its time on the narration
    t = cinematic.retype(again, payload=again["payload"])
    assert t["typed"]["at"] and "from" not in t["typed"] and "line_at" not in t
    assert all(again["start"] <= v <= again["start"] + again["dur"] + 0.01 for v in t["typed"]["at"].values()), t["typed"]
    assert t["dur"] >= 0.5 and t["end"] > t["start"]
    frames_ok(t, 3)
    # a save of it changes nothing more
    assert cinematic.normalise_item(json.loads(json.dumps(t))) == t


@pytest.mark.parametrize("coll,key", DESIGNS)
def test_any_type_on_any_passage_is_never_refused(coll, key):
    it, opts = cinematic.draft(UNRELATED, 0.0, 12.0, coll, key)
    assert it["category"] == key and opts == [] and it["status"] == "draft"
    assert it.get("typed") is not None and "edit" in it["reason"]
    frames_ok(it, 2)
    # the passage's sentences went into the design's main field (when it has one to take them)
    blob = json.dumps(it["payload"])
    assert "river" in blob.lower() or not any(f["prime"] for ln in CT.spec(coll, key) for f in ln["fields"]), (coll, key)


def test_automatic_on_a_passage_nothing_calls_for_still_makes_one():
    for coll in cinematic.registry():
        it, opts = cinematic.draft(UNRELATED, 0.0, 12.0, coll, "auto")
        assert it["category"] == cinematic.FALLBACK[coll] and it["typed"] and opts == []
    with pytest.raises(ValueError):
        cinematic.draft(UNRELATED, 0.0, 12.0, "truecrime", "nope")


def test_typed_words_are_drawn_exactly_as_typed_at_their_times():
    it = cinematic.scratch("truecrime", "keyfact", 10.0)
    p = dict(it["payload"], kicker="ON THAT NIGHT", fact="Nobody heard the shot.", tail="", sub="")
    t = cinematic.retype(it, payload=p, at={"kicker": 10.5, "fact": 13.25})
    drawn = CT.compile("truecrime", "keyfact", t["payload"], t["typed"]["at"], t["start"])[0]
    assert drawn["fact"] == "Nobody heard the shot." and drawn["kicker"] == "ON THAT NIGHT" and drawn["tail"] == ""
    words = {w[0]: w for w in t["words"]}
    assert words["nobody"][1] == pytest.approx(3.25, abs=1e-6) and words["on"][1] == pytest.approx(0.5, abs=1e-6)
    assert t["typed"]["at"]["kicker"] == 10.5 and t["typed"]["at"]["fact"] == 13.25
    assert t["text"][words["nobody"][3]:words["nobody"][4]] == "Nobody"
    # the graphic lasts until its last line is read
    assert t["start"] + t["dur"] >= 13.25 + 1.0


def test_lines_added_removed_and_empty_ones_not_drawn():
    it = cinematic.scratch("truecrime", "steps", 0.0)
    p = dict(it["payload"], kicker="WHAT POLICE DID", items=["Searched the house", "", "Called the sister"])
    t = cinematic.retype(it, payload=p, at={"items.0": 1.0, "items.2": 4.0})
    drawn = CT.compile("truecrime", "steps", t["payload"], t["typed"]["at"], t["start"])[0]
    assert drawn["items"] == ["Searched the house", "Called the sister"]
    assert t["payload"]["items"] == ["Searched the house", "", "Called the sister"]  # the empty box stays to type into
    # a list item missing what the design needs (a moment with no year) is not drawn
    j = cinematic.scratch("combat", "journey", 0.0)
    moments = [dict(j["payload"]["moments"][0], year=2001, label="Won the belt"), dict(j["payload"]["moments"][1], label="No year")]
    d = CT.compile("combat", "journey", dict(j["payload"], subject="X", moments=moments), {}, 0.0)[0]
    assert [m["label"] for m in d["moments"]] == ["Won the belt"]


def test_odd_input_is_cleaned():
    p = CT.clean("documentary", "timeline", {"chapter": "  A   B ", "events": [{"date": "April 3, 1961", "label": "x" * 900},
                                                                             {"date": "not a date", "label": "y"}]})
    assert p["chapter"] == "A B" and p["events"][0]["date"] == "1961-04-03" and len(p["events"][0]["label"]) == 300
    assert p["events"][1]["date"] is None
    r = CT.clean("combat", "record", {"rows": [{"label": "BOGUS", "value": "12.6"}]})
    assert r["rows"][0] == {"label": "WINS", "value": 13}
    assert CT.parse_stat("$1.2 billion") == {"value": "$1.2B", "num": 1.2, "digits": "1.2", "decimals": 1, "prefix": "$", "suffix": "B"}
    assert CT.parse_stat("lots")["num"] is None
    # numbers the design measures come from what you typed
    d = CT.compile("documentary", "revenue", {"measure": "REVENUE", "who": "Co", "points": [
        {"value": "$40M", "year": 2019}, {"value": "$1.2B", "year": 2021}]}, {}, 0.0)[0]
    assert [x["amount"] for x in d["points"]] == [40e6, 1.2e9]
    rec = CT.compile("combat", "record", {"name": "A", "rows": [{"label": "WINS", "value": 30}, {"label": "LOSSES", "value": 2}]}, {}, 0)[0]
    assert (rec["w"], rec["l"], rec["d"]) == (30, 2, 0)


def test_another_layout_keeps_the_words(examples):
    for (a, b, _) in [(x, y, r) for x, y, r in CT.ALTS]:
        it = cinematic.normalise_item(examples[a])
        out = cinematic.retype(it, collection=b[0], category=b[1])
        assert out["category"] == b[1] and out["typed"] and out["label"] == cinematic.registry()[b[0]].categories[b[1]].label
        frames_ok(out, 2)
        back = cinematic.retype(out, collection=a[0], category=a[1])
        assert back["category"] == a[1]
    steps = cinematic.retype(cinematic.scratch("truecrime", "steps", 0), payload={"kicker": "K", "items": ["one", "two"]})
    lst = cinematic.retype(steps, collection="truecrime", category="listing")
    assert lst["payload"]["title"] == "K" and lst["payload"]["items"] == ["one", "two"]
    with pytest.raises(ValueError):
        cinematic.retype(steps, collection="truecrime", category="money")


def test_free_position_and_size_on_any_design():
    it = cinematic.scratch("truecrime", "contradiction", 0)  # a full-screen design
    lk = cinematic.normalise_look({"place": {"scale": 0.4, "x": -1, "y": 1, "free": True}})
    assert lk["place"] == {"scale": 0.4, "x": -1.0, "y": 1.0, "free": True}
    st = cinematic.style_of(dict(it, look=lk))
    assert st["type"]["place"] == {"scale": 0.4, "x": -1.0, "y": 1.0}
    assert not any("fills the screen" in n for n in st["notes"])
    # without "free" the old rule stands (the design keeps its size)
    st2 = cinematic.style_of(dict(it, look=cinematic.normalise_look({"place": {"scale": 0.8, "x": 0, "y": 0}})))
    assert st2["type"]["place"] is None
    frames_ok(dict(it, style=st), 2)


def test_retime_a_typed_graphic():
    it = cinematic.retype(cinematic.scratch("truecrime", "keyfact", 10.0), payload={"fact": "A fact.", "kicker": "K"},
                          at={"kicker": 10.5, "fact": 18.0})
    moved = cinematic.retime(it, start=4.0)
    assert moved["start"] == 4.0 and moved["typed"]["at"]["fact"] == 18.0  # its lines keep their times
    short = cinematic.retime(it, end=14.0)
    assert short["typed"]["at"]["fact"] <= 14.0 and short["end"] <= 14.1


def test_api_new_retype_and_what_is_missing(isolated):
    client, _ = isolated
    pid = client.post("/api/projects", json={"title": "Typed"}).json()["id"]
    r = client.post(f"/api/projects/{pid}/motion/cinematic/new", json={"collection": "documentary", "category": "timeline", "at": 3.2})
    assert r.status_code == 200
    item = r.json()["item"]
    assert item["start"] == pytest.approx(3.2, abs=1 / 24) and item["typed"]
    plan = client.post(f"/api/projects/{pid}/motion/plan", json={"item": item, "look": {}}).json()
    assert plan["missing"] and plan["frames"]
    item["payload"]["events"][0].update(date="1961-04-12", label="First man in space")
    item["payload"]["events"][1].update(date="1969-07-20", label="The Moon")
    rt = client.post(f"/api/projects/{pid}/motion/cinematic/retype", json={"item": item, "at": {"events.1": 7.5}})
    assert rt.status_code == 200 and rt.json()["item"]["typed"]["at"]["events.1"] == 7.5
    assert client.post(f"/api/projects/{pid}/motion/plan", json={"item": rt.json()["item"], "look": {}}).json()["missing"] == []
    # saved with the project, exactly as the server keeps it
    m = {"enabled": False, "items": [rt.json()["item"]]}
    saved = client.patch(f"/api/projects/{pid}", json={"motion": m}).json()["motion"]["items"][0]
    assert saved["typed"]["at"]["events.1"] == 7.5 and saved["payload"]["events"][1]["label"] == "The Moon"
    assert client.post(f"/api/projects/{pid}/motion/cinematic/new", json={"collection": "documentary", "category": "nope"}).status_code == 422
    assert client.post(f"/api/projects/{pid}/motion/cinematic/retype", json={"item": {"template": "x"}}).status_code == 422


def test_untouched_projects_keep_their_motion_bytes():
    import graphic_examples as EX
    niche, script = EX.SCRIPTS["truecrime"][0]
    items = cinematic.suggest(T.example_project(niche, script))
    assert items
    m = motion.normalise({"items": items})
    assert all("typed" not in x for x in m["items"])
    assert json.dumps(motion.normalise(m), sort_keys=True) == json.dumps(m, sort_keys=True)


# ------------------------------------------------------------------ helpers

LONG = ("Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore " * 4)[:300]


def _sample(f, mode):
    k = f["kind"]
    if k == "int":
        return {"norm": 7, "odd": -5}[mode]
    if k == "stat":
        return {"norm": "$1.2B", "odd": "lots"}[mode]
    if k == "date":
        return {"norm": "2021-03-04", "odd": "not a date"}[mode]
    if k == "choice":
        return (f["opts"] or [[None]])[-1][0]
    if k == "check":
        return True
    if k == "names":
        return {"norm": "Ann, Bob, Cy", "odd": ""}[mode]
    return {"norm": "Typed words", "odd": LONG}[mode]


def _fill(coll, key, mode, n, only=None):
    p = CT.blank(coll, key, n=n)
    for ln in CT.spec(coll, key):
        if only is not None and ln["id"] != only:
            continue
        if ln["t"] in ("s", "g"):
            for f in ln["fields"]:
                if f["kind"] != "clock":
                    CT._set(p, f["k"], _sample(f, mode))
        elif ln["t"] == "ls":
            kind = {"kind": "names"} if (coll, key) == ("football", "lineup") else ln["fields"][0]
            p[ln["id"]] = [_sample(kind, mode) for _ in range(n)]
        else:
            for el in p[ln["id"]]:
                for f in ln["fields"]:
                    if f["kind"] == "clock":
                        el["clock"], el["ampm"] = ("6:10 PM" if mode == "norm" else "noon"), ""
                    else:
                        CT._set(el, f["k"], _sample(f, mode))
    return p
