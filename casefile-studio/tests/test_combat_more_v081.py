"""v0.4.81 Nine more combat-sports graphics (cinegfx/collections/combat_more.py): judges' scorecards, fight record,
weigh-in, fight result, punch stats (boxing / MMA); title reigns, match card, feud, championship count (wrestling).

* Each is found on a fictional narrator-style script (tests/niche_scripts.py BOXING_MORE, WRESTLING_MORE).
* The approved combat script still gets exactly its tale of the tape, journey and legacy (none of the nine is even a
  candidate there), and none fires on true crime.
* What a detector cannot confirm it leaves out; every word on screen is the narration's or a fixed label; layouts
  fit at every font and size, with and without photos; colour sets are readable; frames are deterministic."""
import re
from pathlib import Path

import numpy as np
import pytest

import cinematic
import motion
import sfxlib
from cinegfx import core, draw as D, look as L
from cinegfx import story as S
from cinegfx_layout import check
import niche_scripts as N

R = core.load_collections()
CB = R["combat"]
THREE = ["tape", "journey", "legacy"]
BOX = ["scorecard", "record", "weighin", "result", "punches"]
WRE = ["reign", "matchcard", "feud", "counter"]
NEW = BOX + WRE
PHOTO = str(Path(__file__).resolve().parents[1] / "qa" / "cinegfx-demos" / "photos" / "kenny.jpg")


def styled(it, **item_look):
    x = dict(it, look=item_look) if item_look else dict(it)
    return motion.normalise({"enabled": True, "items": [x], "look": {}})["items"][0]


def photos_for(it):
    return {sl["key"]: {"file": PHOTO, "credit": "Photo: test", "month": ""} for sl in cinematic.slots(it)}


@pytest.fixture(scope="module")
def placed():
    out = {}
    for script, niche, subject in ((N.BOXING_MORE, "boxing", "Andre Cole"), (N.WRESTLING_MORE, "wrestling", "Rex Dalton")):
        p = N.project(script, niche, subject=subject)
        out[niche] = [x for x in cinematic.suggest(p, [], collection="combat")]
    items = {x["category"]: x for lst in out.values() for x in lst}
    return out, items


def story(text, title="The Fighter — Sam Cole"):
    return S.parse_script(f"# {title}\n**Recording date:** November 24, 2026\n## Chapter 1 — The story\n{text}\n")


def found(cat, text, **kw):
    st = story(text, **kw)
    c = CB.categories[cat]
    best = None
    for a in range(len(st.sentences)):
        for b in range(a + c.min_window, min(len(st.sentences), a + c.max_window) + 1):
            r = c.detect(st, a, b)
            if r and (best is None or r[0] > best[0]):
                best = r
    return best


# ------------------------------------------------------------------ registration and placement

def test_twelve_categories_the_first_three_unchanged():
    assert list(CB.categories) == THREE + NEW
    for k in NEW:
        c = CB.categories[k]
        assert c.label and c.about and c.looks and c.theme.name == "cb-" + k
    by = {c["key"]: c for c in cinematic.catalog()["collections"]}["combat"]
    assert [c["key"] for c in by["categories"]] == THREE + NEW


def test_each_is_placed_on_its_sample_script(placed):
    out, items = placed
    assert [x["category"] for x in out["boxing"]] == BOX
    assert [x["category"] for x in out["wrestling"]] == WRE
    for k in NEW:
        assert items[k]["label"] == CB.categories[k].label and items[k]["collection"] == "combat"


def test_what_they_read(placed):
    _, it = placed
    sc = it["scorecard"]["payload"]
    assert [(c["judge"], c["a"], c["b"], c["for"]) for c in sc["cards"]] == [
        ("Lisa Ortega", 115, 113, "Cole"), ("Ray Mendes", 114, 114, ""), ("Paul Akers", 116, 112, "Cole")]
    assert (sc["decision"], sc["winner"]) == ("majority decision", "Andre Cole")
    rc = it["record"]["payload"]
    assert rc["name"] == "Andre Cole" and [(r["label"], r["value"]) for r in rc["rows"]] == [
        ("WINS", 41), ("LOSSES", 2), ("DRAWS", 1), ("KNOCKOUTS", 29)]
    wi = it["weighin"]["payload"]
    assert [(f["name"], f["value"], f["unit"]) for f in wi["fighters"]] == [("Andre Cole", "224", "LBS"), ("Tomasz Lenko", "241", "LBS")]
    rs = it["result"]["payload"]
    assert (rs["winner"], rs["verb"], rs["loser"], rs["round"], rs["time"]) == ("Andre Cole", "knocked out", "Tomasz Lenko", 9, "2:12")
    pu = it["punches"]["payload"]
    assert [(f["name"], f["landed"], f["thrown"]) for f in pu["fighters"]] == [("Andre Cole", 211, 540), ("Tomasz Lenko", 132, 498)]
    re_ = it["reign"]["payload"]
    assert (re_["subject"], re_["title"]) == ("Rex Dalton", "Continental Championship")
    assert [(r["value"], r["unit"], r["ord"], r["span"]) for r in re_["reigns"]] == [
        ("412", "DAYS", "", "2011–2012"), ("287", "DAYS", "second", ""), ("530", "DAYS", "third", "")]
    mc = it["matchcard"]["payload"]
    assert mc["event"] == "Iron Summit 12"
    assert [(x["a"], x["b"], x["main"]) for x in mc["bouts"]] == [
        ("Rex Dalton", "Kade Mercer", True), ("Nina Voss", "Carla Reyes", False), ("Jax Rourke", "Eli Stone", False)]
    fd = it["feud"]["payload"]
    assert (fd["left"], fd["right"]) == ("Rex Dalton", "Kade Mercer")
    assert [(m["year"], m["verb"], m["side"], m["detail"]) for m in fd["meetings"]] == [
        (2013, "beat", 0, "At Iron Summit 9"), (2014, "beat", 1, "In a steel cage"), (2016, "pinned", 0, "At Iron Summit 12 to end their feud")]
    co = it["counter"]["payload"]
    assert co["subject"] == "Rex Dalton" and [(r["num"], r["label"]) for r in co["rows"]] == [(9, "WORLD CHAMPION"), (3, "TAG TEAM CHAMPION")]


def test_the_approved_scripts_are_unchanged():
    p = N.project(N.COMBAT, "combat")
    assert [x["category"] for x in cinematic.suggest(p, [], collection="combat")] == THREE
    st, _, _ = cinematic.story_for(p)
    assert core.candidates(st, CB, NEW) == []
    from test_cinematic import javits_project
    from test_truecrime_wider import sheriff_project
    for p in (javits_project(), sheriff_project()):
        st, _, _ = cinematic.story_for(p)
        assert core.candidates(st, CB, NEW) == []


# ------------------------------------------------------------------ what they leave out

def test_what_is_not_confirmed_is_left_out():
    # a score with no judge or card is not a scorecard; one card is not the cards
    assert found("scorecard", "The final score was 115-113 in the second half.") is None
    assert found("scorecard", "Judge Ray Mendes scored it 115-113 for Cole.") is None
    # two fighters' records together are the tale of the tape
    assert found("record", "Cole had a record of 30 wins and 1 loss. Lenko had a record of 25 wins and 3 losses.") is None
    # a weight with no weigh-in, or only one fighter, is not a weigh-in
    assert found("weighin", "Cole weighed 224 pounds and Lenko weighed 241 pounds when they met.") is None
    assert found("weighin", "At the weigh-in, Cole came in at 224 pounds.") is None
    # a win with no round is not a fight result
    assert found("result", "In 1986, Cole defeated Trevor Berbick to win the WBC heavyweight title.") is None
    # one fighter's punches, or punches against strikes, are not a comparison
    assert found("punches", "Cole landed 211 of 540 punches.") is None
    assert found("punches", "Cole landed 211 of 540 punches. Lenko landed 40 of 90 significant strikes.") is None
    # one reign, or reigns in different units, are not the reign chart
    assert found("reign", "Dalton held the Continental Championship for 412 days.") is None
    assert found("reign", "Dalton held the title for 412 days. His second reign lasted 2 years.") is None
    # pairings with no event card are not a match card
    assert found("matchcard", "It was Dalton against Mercer, and Voss against Reyes, every week on television.") is None
    # meetings with a third person are not one feud; two meetings are not enough
    assert found("feud", "In 2013, Dalton beat Kade Mercer. In 2014, Mercer beat Eli Stone. In 2016, Dalton pinned Mercer.") is None
    assert found("feud", "In 2013, Dalton beat Kade Mercer. In 2014, Mercer beat Dalton.") is None
    # once is not a count
    assert found("counter", "Dalton became world champion in 2011.") is None


def test_other_ways_of_saying_it():
    r = found("scorecard", "The judges had it 29-28 on all three cards for Cole. Cole won by unanimous decision.")
    assert r and [(c["a"], c["b"]) for c in r[1]["cards"]] == [(29, 28)] * 3 and r[1]["decision"] == "unanimous decision"
    r = found("result", "Sam Cole submitted Eli Stone by rear-naked choke in the second round.")
    assert r and (r[1]["round"], r[1]["method"]) == (2, "rear-naked choke")
    r = found("result", "Cole stopped Lenko in round 6.")
    assert r and r[1]["round"] == 6 and r[1]["time"] == ""
    r = found("weighin", "At the weigh-in, Cole weighed 70 kg, while Lenko missed weight at 74 kg.")
    assert r and [f["unit"] for f in r[1]["fighters"]] == ["KG", "KG"] and r[1]["fighters"][1]["missed"]
    r = found("record", "Cole retired undefeated with a record of 50 wins, 0 losses and 27 knockouts.")
    assert r and r[1]["tag"] == "undefeated" and [x["label"] for x in r[1]["rows"]] == ["WINS", "LOSSES", "KNOCKOUTS"]
    r = found("counter", "Dalton won the Continental Championship five times.")
    assert r and r[1]["rows"][0]["num"] == 5 and not r[1]["rows"][0]["time"]


def test_detectors_never_raise():
    st = story("115-113. Judge . beat in the round. landed 0 of 0 punches. reign lasted days. -time champion. At , against .")
    for k in NEW:
        cat = CB.categories[k]
        for a in range(len(st.sentences)):
            for b in range(a + 1, min(len(st.sentences), a + 3) + 1):
                cat.detect(st, a, b)


# ------------------------------------------------------------------ on screen

def _narration_words(script):
    text = script.lower().replace("’", "'")
    words = set(re.findall(r"[a-z0-9']+", text)) | set(re.findall(r"[a-z0-9]+", text)) | set(re.findall(r"\d+", text))
    from cinegfx.collections.combat_more import ORD
    words |= {str(v) for k, v in ORD.items() if k in words}  # "the ninth round" -> ROUND 9
    return words | {w.rstrip("s") for w in words}


FIXED = {"scorecards", "record", "wins", "losses", "draws", "knockouts", "lbs", "kg", "round", "reign", "title", "reigns", "vs",
         "champion", "times", "weighed", "in", "of", "1", "2", "3", "4", "5", "6"}


@pytest.mark.parametrize("script,keys", [(N.BOXING_MORE, BOX), (N.WRESTLING_MORE, WRE)])
def test_every_word_on_screen_comes_from_the_narration(placed, script, keys):
    _, items = placed
    words = _narration_words(script) | FIXED
    bad = []
    for k in keys:
        g = cinematic.build(items[k])
        D.RECORD = []
        try:
            g.frame(g.out - 0.05)
            drawn = [e[0] for e in D.RECORD]
        finally:
            D.RECORD = None
        assert drawn, k
        for s in drawn:
            for tok in re.findall(r"[a-z0-9']+", s.lower().replace("’", "'")):
                tok = tok.strip("'")
                if tok not in words and tok.rstrip("s") not in words:
                    bad.append((k, s, tok))
    assert not bad, bad


def test_layouts_fit_at_every_font_size_with_and_without_photos(placed):
    _, items = placed
    bad = []
    for k in NEW:
        it, c = items[k], CB.categories[k]
        lo, hi = L.size_range(c)
        for files in ({}, photos_for(it)):
            for font, _ in L.fonts_of(c):
                for size in sorted({lo, hi}):
                    problems = check(cinematic.build(styled(it, font=font, size=size), files))
                    if problems:
                        bad.append((k, bool(files), font, size, problems[:2]))
    assert not bad, bad


def test_every_tested_colour_set_is_readable():
    for k in NEW:
        cat = CB.categories[k]
        pals = L.palettes(cat)
        assert len([p for p in pals if L.is_light(p[2]) == L.is_light(pals[0][2])]) >= 3, k
        assert pals[0][2] == {r: getattr(cat.theme, r).upper() for r in L.ROLES}
        for key, _, c in pals:
            assert L.contrast(c["ink"], c["bg"]) >= L.TEXT_MIN, (k, key)
            assert L.contrast(c["muted"], c["bg"]) >= 3.0, (k, key)
            assert L.contrast(c["accent"], c["bg"]) >= L.ACCENT_MIN and L.contrast(c["accent2"], c["bg"]) >= L.ACCENT_MIN, (k, key)


def test_frames_are_deterministic_and_every_cue_is_a_library_sound(placed):
    _, items = placed
    ids = {c[0] for c in sfxlib.CATALOG}
    for k in NEW:
        it = items[k]
        g1, g2 = cinematic.build(it, photos_for(it)), cinematic.build(it, photos_for(it))
        assert [(c.t, c.sfx) for c in g1.cues] == [(c.t, c.sfx) for c in g2.cues]
        assert all(c.sfx in ids for c in g1.cues), k
        assert all(0 <= c.t <= g1.duration for c in g1.cues), k
        n = cinematic.frames_of(it)
        for f in (n // 3, n - 3):
            a = np.asarray(cinematic.frame(g1, it, f, 320, 180))
            b = np.asarray(cinematic.frame(g2, it, f, 320, 180))
            assert np.array_equal(a, b), (k, f)
            assert a.std() > 2


def test_photos_only_from_the_project(placed):
    _, items = placed
    assert [s["value"] for s in cinematic.slots(items["weighin"])] == ["Andre Cole", "Tomasz Lenko"]
    assert [s["value"] for s in cinematic.slots(items["feud"])] == ["Rex Dalton", "Kade Mercer"]
    for k in ("scorecard", "punches", "matchcard"):
        assert cinematic.slots(items[k]) == [], k
    for k in NEW:
        g = cinematic.build(items[k])
        assert not getattr(g, "photo_key", None) and not any(getattr(g, "keys", None) or []), k


def test_the_weigh_in_scales_start_at_zero(placed):
    _, items = placed
    g = cinematic.build(items["weighin"])
    assert g.lo == 0  # 224 against 241 lbs drawn as they are, not magnified
