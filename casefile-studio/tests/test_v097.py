"""v0.4.97 Each line of a cinematic graphic on its own time, and suggestions that may read the editing guide.

* Every line a design reveals (a list item, a step, a date, an outcome, the marked words ...) is listed with when the
  narration says it, to the millisecond. Moving one line moves only that line: its reveal, its sound, nothing else;
  the preview and the export draw the same frames. "Back to narration" puts it back exactly. A graphic nobody moved
  is drawn and cached exactly as before.
* "Use my editing guide for suggestions" (off unless ticked): the guide's placements say where a graphic goes and
  which type; a type the guide rules out is not put there; the words on screen are still the narration's.
"""
import re
from pathlib import Path

import numpy as np
import pytest

import cineguide
import cinelines
import cinematic
import episode
import motion
import motiontry
import graphic_examples as EX
import niche_scripts as N
from cinegfx import core

HERE = Path(__file__).resolve().parents[1]
FPS = cinematic.FPS


def _best(p, coll="truecrime"):
    st, _, _ = cinematic.story_for(p)
    best = {}
    for b in core.candidates(st, cinematic.registry()[coll]):
        if b.category not in best or b.score > best[b.category].score:
            best[b.category] = b
    return best


@pytest.fixture(scope="module")
def designs():
    """One graphic of each true-crime design, from the example scripts."""
    out = {}
    for script, subject in ((EX.TRUECRIME, "Lena Marsh"), (EX.TRUECRIME_CLEAN, "Clara Voss"), (EX.TRUECRIME_MORE, "Lena Marsh")):
        p = N.project(script, subject=subject)
        for cat, b in _best(p).items():
            if cat not in out:
                it = cinematic.make_item(p, b)
                if it:
                    out[cat] = cinematic.normalise_item(it)
    return out


@pytest.fixture(scope="module")
def steps(designs):
    return designs["steps"]


def _img(item, t, W=320, H=180):
    g = cinematic.build(item)
    return np.asarray(cinematic.frame(g, item, int(round((t - item["start"]) * FPS)), W, H).convert("RGBA"), dtype=np.int16)


def _move(item, key, at):
    return cinematic.normalise_item(dict(item, line_at={key: at}))


# ------------------------------------------------------------------ the lines

def test_every_true_crime_design_lists_its_lines_on_the_narration(designs):
    assert len(designs) == 18
    for cat, it in designs.items():
        lns = it["lines"]
        assert lns, cat
        assert len({ln["key"] for ln in lns}) == len(lns), cat
        ats = [ln["at"] for ln in lns]
        assert ats == sorted(ats), cat
        full = cinelines.lines(it)
        for ln, f in zip(lns, full):
            # `at`: when its word is said (timeline seconds, to the millisecond) — the narration's own timing
            assert ln["at"] == round(it["start"] + it["words"][f["ia"]][1], 3)
            assert set(ln) == {"key", "label", "text", "at", "hold", "fixed"}
            assert ln["text"] and ln["label"]
    assert [ln["text"] for ln in designs["steps"]["lines"]] == [
        "First, the porch light went out.", "Then a car pulled away from the house.", "Minutes later, a dog started barking.",
        "Finally, the street went quiet."]
    assert [ln["label"] for ln in designs["legal"]["lines"]] == ["Date", "Charge", "Outcome", "Judge"]
    assert [ln["label"] for ln in designs["evidence"]["lines"]] == ["Finding", "Marked words"]


def test_a_graphic_nobody_moved_is_exactly_as_before(designs):
    for it in designs.values():
        assert "line_at" not in it
        w, p = cinelines.moved_words(it)
        assert w is it["words"]
        assert cinelines.dur_of(it) == it["dur"]
        bare = {k: v for k, v in it.items() if k != "lines"}
        assert cinematic.item_hash(bare, 640, 360) == cinematic.item_hash(it, 640, 360)
        assert cinematic.full_frames(it) == max(1, int(round((it["dur"] + 0.6) * FPS)))


def test_moving_one_line_moves_only_that_line(steps):
    base = cinematic.cues(steps)
    k = steps["lines"][2]
    m = _move(steps, k["key"], k["at"] + 0.5)
    assert m["line_at"] == {k["key"]: round(k["at"] + 0.5, 3)}
    got = cinematic.cues(m)
    step = lambda cs: [c["t"] for c in cs if c["why"] == "step"]
    b, g = step(base), step(got)
    assert g[:2] == b[:2] and g[3:] == b[3:]
    assert abs(g[2] - (b[2] + 0.5)) < 1e-6
    assert [c for c in got if c["why"] != "step"] == [c for c in base if c["why"] != "step"]
    # the frames: before it, the same; while it waits, it differs; once both have landed, the same again
    s = steps["start"]
    assert np.abs(_img(steps, k["at"] - 0.3) - _img(m, k["at"] - 0.3)).mean() == 0
    assert np.abs(_img(steps, k["at"] + 0.35) - _img(m, k["at"] + 0.35)).mean() > 0.2
    later = steps["lines"][3]["at"] + 0.8
    assert later < s + steps["dur"]
    assert np.abs(_img(steps, later) - _img(m, later)).mean() == 0
    # the words on it never change
    assert m["text"] == steps["text"] and m["payload"] == steps["payload"] and m["words"] == steps["words"]


def test_to_the_millisecond_and_back_to_narration(steps):
    k = steps["lines"][1]
    m = _move(steps, k["key"], k["at"] - 0.2374)
    assert m["line_at"][k["key"]] == round(k["at"] - 0.2374, 3)
    tl = cinematic.timeline(m)
    w = tl.words[cinelines.lines(steps)[1]["ia"]]
    assert abs((m["start"] + w.start) - m["line_at"][k["key"]]) < 1e-6
    back = cinematic.normalise_item(dict(m, line_at={k["key"]: k["at"]}))
    assert "line_at" not in back
    assert cinematic.item_hash(back, 640, 360) == cinematic.item_hash(steps, 640, 360)
    gone = cinematic.normalise_item(dict(m, line_at={}))
    assert "line_at" not in gone


def test_a_line_stays_between_its_neighbours_and_after_the_graphic_comes_up(steps):
    l0, l1, l2 = steps["lines"][:3]
    assert _move(steps, l1["key"], l2["at"] + 5)["line_at"][l1["key"]] == l2["at"]
    assert _move(steps, l1["key"], l0["at"] - 5)["line_at"][l1["key"]] == l0["at"]
    assert _move(steps, l0["key"], 0)["line_at"][l0["key"]] == steps["start"]
    # rubbish is ignored; unknown lines are dropped
    assert "line_at" not in cinematic.normalise_item(dict(steps, line_at={"nope": 3, l1["key"]: "x"}))
    assert "line_at" not in cinematic.normalise_item(dict(steps, line_at=[1, 2]))


def test_a_line_the_design_brings_in_with_the_graphic_cannot_be_moved(designs):
    head = designs["listing"]["lines"][0]
    assert head["label"] == "Heading" and head["fixed"]
    assert "line_at" not in _move(designs["listing"], head["key"], head["at"] + 0.5)
    first = designs["contradiction"]["lines"][0]
    assert first["fixed"] and not designs["contradiction"]["lines"][1]["fixed"]


def test_a_late_line_keeps_the_graphic_up_long_enough_to_read_it(steps):
    last = steps["lines"][-1]
    m = _move(steps, last["key"], last["at"] + 4.0)
    assert m["end"] > steps["end"] + 3.9
    assert cinelines.dur_of(m) == round(m["line_at"][last["key"]] - m["start"] + last["hold"], 3)
    assert cinematic.full_frames(m) == max(1, int(round((cinelines.dur_of(m) + 0.6) * FPS)))


def test_moved_lines_survive_a_new_start_and_a_new_end_brings_them_back_in(steps):
    k = steps["lines"][2]
    m = _move(steps, k["key"], k["at"] + 0.5)
    r = cinematic.retime(m, start=m["start"] + 0.25)
    assert r["start"] != m["start"] and r["line_at"] == m["line_at"]  # absolute: the line stays where you put it
    assert [ln["at"] for ln in r["lines"]] == [ln["at"] for ln in m["lines"]]
    # (the first step is already said when the graphic now comes up: it shows at once, as in v0.4.96)
    assert [c["t"] + r["start"] for c in cinematic.cues(r) if c["why"] == "step"][1:] == pytest.approx(
        [c["t"] + m["start"] for c in cinematic.cues(m) if c["why"] == "step"][1:], abs=1e-6)
    last = steps["lines"][-1]
    late = _move(steps, last["key"], last["at"] + 3.0)
    cut = cinematic.retime(late, end=late["start"] + 6.0)
    got = (cut.get("line_at") or {}).get(last["key"], last["at"])
    assert got < late["line_at"][last["key"]] and got >= last["at"]


def test_the_preview_and_the_export_draw_the_same_moved_graphic(steps):
    k = steps["lines"][1]
    item = dict(steps, status="approved", line_at={k["key"]: k["at"] + 0.4})
    project = {"motion": {"enabled": True, "items": [item]}}
    exported = motion.exported(project)[0]
    previewed = motion.normalise_item(item)  # what the editor's preview sends (app motion_plan adds the look's style)
    previewed["style"] = cinematic.style_of(previewed, motion.normalise(project["motion"]).get("look"))
    assert exported["line_at"] == previewed["line_at"] == {k["key"]: round(k["at"] + 0.4, 3)}
    assert cinematic.item_hash(exported, 640, 360) == cinematic.item_hash(previewed, 640, 360)
    t = k["at"] + 0.3
    assert np.abs(_img(exported, t) - _img(previewed, t)).mean() == 0


def test_every_movable_line_of_every_design_moves_on_screen():
    """Each listed line that is not `fixed` changes the picture when moved (the design reads it from the words)."""
    seen, flagged, n = set(), [], 0
    for coll, scripts in EX.SCRIPTS.items():
        for niche, script in scripts:
            p = motiontry.example_project(niche, script)
            for cat, b in _best(p, coll).items():
                if (coll, cat) in seen:
                    continue
                it = cinematic.make_item(p, b)
                if not it:
                    continue
                seen.add((coll, cat))
                it = cinematic.normalise_item(it)
                lns = it["lines"]
                for i, ln in enumerate(lns):
                    if ln["fixed"]:
                        continue
                    nxt = lns[i + 1]["at"] if i + 1 < len(lns) else ln["at"] + 3
                    target = round(min(ln["at"] + 0.4, (ln["at"] + nxt) / 2), 3)
                    m = _move(it, ln["key"], target)
                    n += 1
                    t = ln["at"] + (target - ln["at"]) * 0.75
                    if not np.abs(_img(it, t, 192, 108) - _img(m, t, 192, 108)).mean() > 0.01:
                        flagged.append((coll, cat, ln["key"]))
    assert n > 150 and not flagged, flagged


def test_old_graphics_get_their_lines_in_what_the_editor_reads(isolated, designs):
    import app as server
    it = {k: v for k, v in designs["steps"].items() if k != "lines"}
    p = {"motion": {"enabled": True, "items": [it]}}
    out = server._with_lines(p)
    assert out["motion"]["items"][0]["lines"] == designs["steps"]["lines"]
    assert "lines" not in p["motion"]["items"][0]  # nothing saved, the project itself untouched


# ------------------------------------------------------------------ the editing guide

GUIDE = [
    {"id": "C01", "anchor": "Sheriff Ruth Calder outlined the investigation", "show": "Put up the investigative findings graphic here.",
     "label": "", "care": ""},
    {"id": "C02", "anchor": "Detectives recovered surveillance video", "show": "Use the gas station footage; no need for an evidence list.",
     "label": "", "care": "Do not make a phone records graphic."},
    {"id": "C03", "anchor": "Would anyone ever be held responsible", "show": "A motion graphic over the question.", "label": "", "care": ""},
    {"id": "C04", "anchor": "On November 3, 2023", "show": "Courtroom B-roll.", "label": "Court | 2023", "care": ""},
]


def _guided():
    p = N.project(EX.TRUECRIME, subject="Lena Marsh")
    p["episode"] = {"guide": {"cues": [dict(c) for c in GUIDE]}}
    return p


def test_the_guide_is_off_unless_ticked():
    p = _guided()
    plain = N.project(EX.TRUECRIME, subject="Lena Marsh")
    assert cinematic.suggest(p, []) == cinematic.suggest(plain, [])
    assert motion.normalise({"items": []}) == {"enabled": False, "items": []}
    assert motion.normalise({"items": [], "use_guide": True})["use_guide"] is True
    assert "use_guide" not in motion.normalise({"items": [], "use_guide": "yes"})


def test_the_guide_says_where_and_which_type_the_words_stay_the_narrations():
    p = _guided()
    rep = {}
    got = cinematic.suggest(p, [], use_guide=True, report=rep)
    by = {x["category"]: x for x in got}
    plain = {x["category"]: x for x in cinematic.suggest(p, [])}
    # C01 asks for the findings at its sentence: the findings graphic starts there (the plan alone starts a sentence later)
    assert plain["findings"]["window"] == [8, 12] and by["findings"]["window"][0] == 7
    assert by["findings"]["reason"].startswith("Your editing guide (C01)")
    # C02 rules the evidence list / phone records out there: no digital evidence graphic
    assert "digital" in plain and "digital" not in by
    # C03 asks for a graphic without a type: the best one the passage has
    assert by["turning"]["reason"].startswith("Your editing guide (C03)")
    # C04 is footage: nothing changes there
    assert by["legal"] == plain["legal"]
    assert rep == {"guided": 2, "guide_cues": 2, "guide_avoid": 1, "guide_note": ""}
    # every word is the narration's: a guided graphic is the same graphic its sentences make without the guide
    st, _, _ = cinematic.story_for(p)
    narration = " ".join(s["narration"] for s in p["scenes"])
    for x in got:
        assert x["text"] in narration
        b = next(b for b in core.candidates(st, cinematic.registry()["truecrime"], categories={x["category"]})
                 if [b.a, b.b] == x["window"])
        assert cinematic.make_item(p, b)["payload"] == x["payload"]
    for c in GUIDE:
        assert not any(c["show"].lower() in x["text"].lower() for x in got)


def test_no_guide_or_no_graphic_in_it_says_so():
    p = N.project(EX.TRUECRIME, subject="Lena Marsh")
    rep = {}
    assert cinematic.suggest(p, [], use_guide=True, report=rep) == cinematic.suggest(p, [])
    assert rep["guided"] == 0 and "No editing guide" in rep["guide_note"]


def test_the_real_example_guide_asks_for_no_graphic_and_rules_out_fake_screens():
    script = (HERE / "examples" / "the-last-timeline" / "narration-script.md").read_text()
    script = re.sub(r"\*\*(OPENING HOOK)\*\*", "## Chapter 0 — HOOK", script)
    script = re.sub(r"\*\*CHAPTER (\d+) — ([^*]+)\*\*", r"## Chapter \1 — \2", script)
    p = N.project(script, subject="Jevario Buie")
    p["episode"] = {"guide": episode.parse_guide((HERE / "examples" / "the-last-timeline" / "editing-guide.md").read_text())}
    st, _, _ = cinematic.story_for(p)
    hs = cineguide.hints(p, st, cinematic.registry()["truecrime"])
    assert hs and not any(h["want"] or h["any"] for h in hs)
    assert {h["cue"] for h in hs if "messages" in h["avoid"]} == {"C09", "C23"}
    rep = {}
    got = cinematic.suggest(p, [], use_guide=True, report=rep)
    assert rep["guided"] == 0 and "does not ask for a graphic" in rep["guide_note"]
    assert all(not cineguide.vetoed(core.Beat("truecrime", x["category"], *x["window"], 0, {}, []), hs) for x in got)


@pytest.mark.parametrize("text,want,avoid,anyg", [
    ("A timeline graphic of the three clock times.", {"timeline"}, set(), False),
    ("Hold the briefing while the narrator explains the timeline.", set(), set(), False),
    ("Location exterior of the motel.", set(), set(), False),
    ("Show a location card for the motel.", {"location"}, set(), False),
    ("Use the map.", {"location"}, set(), False),
    ("There is no need to make a fake message screen.", set(), {"messages"}, False),
    ("Do not map a route.", set(), {"location"}, False),
    ("No graphic material, distress audio or images.", set(), set(), False),
    ("Put the messages on screen.", {"messages"}, set(), False),
    ("A text card with the key fact.", {"keyfact"}, set(), True),
])
def test_what_a_cue_asks_for(text, want, avoid, anyg):
    cats = {k: c.label for k, c in cinematic.registry()["truecrime"].categories.items()}
    assert cineguide.kinds(text, "truecrime", cats) == (want, avoid, anyg)


def test_api_the_box_is_kept_and_the_suggestions_read_the_guide(isolated):
    import app as server
    client, root = isolated
    src = _guided()
    pid = client.post("/api/projects", json={"title": "Lena", "topic": "Lena Marsh"}).json()["id"]
    client.patch(f"/api/projects/{pid}", json={"scenes": src["scenes"]})
    with server.LOCK:
        p = server.project_or_404(pid)
        p["episode"] = dict(p.get("episode") or {}, guide={"cues": GUIDE})
        server.save_project(p)
    r = client.post(f"/api/projects/{pid}/motion/suggest", json={"engine": "cinematic"}).json()
    assert r["guided"] == 0 and "use_guide" not in r["project"]["motion"]
    r = client.post(f"/api/projects/{pid}/motion/suggest", json={"engine": "cinematic", "use_guide": True}).json()
    assert r["guided"] == 2 and r["project"]["motion"]["use_guide"] is True
    cats = {x["category"]: x for x in r["project"]["motion"]["items"]}
    assert cats["findings"]["window"][0] == 7 and "digital" not in cats
    # the box stays ticked (and the presentation box with it) when suggesting again without saying
    m = dict(r["project"]["motion"], present=True)
    client.patch(f"/api/projects/{pid}", json={"motion": m})
    r = client.post(f"/api/projects/{pid}/motion/suggest", json={"engine": "cinematic"}).json()
    assert r["guided"] == 2 and r["project"]["motion"]["use_guide"] is True and r["project"]["motion"]["present"] is True
    # a moved line is saved and read back to the millisecond
    st = cats["steps"] if "steps" in cats else next(x for x in r["project"]["motion"]["items"] if x["lines"])
    ln = st["lines"][-1]
    items = [dict(x, line_at={ln["key"]: ln["at"] + 0.4567}) if x["id"] == st["id"] else x for x in r["project"]["motion"]["items"]]
    saved = client.patch(f"/api/projects/{pid}", json={"motion": dict(r["project"]["motion"], items=items)}).json()
    got = next(x for x in saved["motion"]["items"] if x["id"] == st["id"])
    assert got["line_at"] == {ln["key"]: round(ln["at"] + 0.4567, 3)}
    assert client.get(f"/api/projects/{pid}").json()["motion"]["items"] == saved["motion"]["items"]
