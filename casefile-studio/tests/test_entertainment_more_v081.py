"""v0.4.81 Five more entertainment graphics (cinegfx/collections/entertainment_more.py): release timeline, chart run,
awards and nominations, social post, box office.

* Each is found on a fictional narrator-style script (tests/niche_scripts.py ENTERTAINMENT_MORE).
* The approved entertainment script still gets exactly its career and impact graphics (none of the five is even a
  candidate there), and none fires on true crime.
* What a detector cannot confirm it leaves out; every word on screen is the narration's or a fixed label; the post has no
  platform logo, handle or counts; bars start at zero; layouts fit at every font and size, with and without photos; colour
  sets are readable; frames are deterministic."""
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
EN = R["entertainment"]
TWO = ["career", "impact"]
NEW = ["releases", "chart", "awards", "post", "boxoffice"]
PHOTO = str(Path(__file__).resolve().parents[1] / "qa" / "cinegfx-demos" / "photos" / "kenny.jpg")


def styled(it, **item_look):
    x = dict(it, look=item_look) if item_look else dict(it)
    return motion.normalise({"enabled": True, "items": [x], "look": {}})["items"][0]


def photos_for(it):
    return {sl["key"]: {"file": PHOTO, "credit": "Photo: test", "month": ""} for sl in cinematic.slots(it)}


@pytest.fixture(scope="module")
def placed():
    out = cinematic.suggest(N.project(N.ENTERTAINMENT_MORE, "entertainment", subject="Lena Marsh"), [], collection="entertainment")
    return out, {x["category"]: x for x in out}


def story(text, title="The Star — Sam Vale"):
    return S.parse_script(f"# {title}\n**Recording date:** November 24, 2026\n## Chapter 1 — The story\n{text}\n")


def found(cat, text, **kw):
    st = story(text, **kw)
    c = EN.categories[cat]
    best = None
    for a in range(len(st.sentences)):
        for b in range(a + c.min_window, min(len(st.sentences), a + c.max_window) + 1):
            r = c.detect(st, a, b)
            if r and (best is None or r[0] > best[0]):
                best = r
    return best


# ------------------------------------------------------------------ registration and placement

def test_seven_categories_the_first_two_unchanged():
    assert list(EN.categories) == TWO + NEW
    for k in NEW:
        c = EN.categories[k]
        assert c.label and c.about and c.looks and c.theme.name == "en-" + k
    by = {c["key"]: c for c in cinematic.catalog()["collections"]}["entertainment"]
    assert [c["key"] for c in by["categories"]] == TWO + NEW


def test_each_is_placed_on_its_sample_script(placed):
    out, items = placed
    assert [x["category"] for x in out] == NEW
    for k in NEW:
        assert items[k]["label"] == EN.categories[k].label and items[k]["collection"] == "entertainment"


def test_what_they_read(placed):
    _, it = placed
    rl = it["releases"]["payload"]
    assert rl["subject"] == "Lena Marsh" and [(w["title"], w["year"]) for w in rl["works"]] == [
        ("Paper Moons", 2009), ("Velvet Hour", 2012), ("Northern Lights", 2016)]
    ch = it["chart"]["payload"]
    assert (ch["work"], ch["chart"]) == ("Glass Heart", "Hot 100")
    assert [(q["pos"], q["verb"]) for q in ch["points"]] == [(40, "DEBUTED"), (7, "CLIMBED"), (1, "PEAKED")]
    aw = it["awards"]["payload"]
    assert (aw["subject"], aw["award"], aw["noms"], aw["wins"]) == ("Lena Marsh", "Grammy", 14, 6)
    po = it["post"]["payload"]
    assert (po["who"], po["date"], po["head"]) == ("Lena Marsh", "March 3, 2019", "POSTED ON SOCIAL MEDIA")
    assert po["quote"] == "I wrote this album in a hospital waiting room. Thank you for listening."
    bo = it["boxoffice"]["payload"]
    assert bo["film"] == "Velvet Hour Live"
    assert [(r["label"], r["stat"]["value"], r["amount"]) for r in bo["rows"]] == [
        ("BUDGET", "$18M", 18e6), ("FIRST WEEKEND", "$42M", 42e6), ("WORLDWIDE", "$310M", 310e6)]


def test_the_approved_scripts_are_unchanged():
    p = N.project(N.ENTERTAINMENT, "entertainment")
    assert [x["category"] for x in cinematic.suggest(p, [], collection="entertainment")] == TWO
    st, _, _ = cinematic.story_for(p)
    assert core.candidates(st, EN, NEW) == []
    from test_cinematic import javits_project
    from test_truecrime_wider import sheriff_project
    for p in (javits_project(), sheriff_project()):
        st, _, _ = cinematic.story_for(p)
        assert core.candidates(st, EN, NEW) == []


# ------------------------------------------------------------------ what they leave out

def test_what_is_not_confirmed_is_left_out():
    # two works are not a timeline; works out of order are not one
    assert found("releases", 'Vale released "One" in 2001 and "Two" in 2004.') is None
    assert found("releases", 'Vale released "One" in 2009, "Two" in 2004 and "Three" in 2011.') is None
    # one position is not a run; a ranking is not a chart
    assert found("chart", 'Her single "Glow" debuted at number 12 on the Hot 100.') is None
    assert found("chart", "She entered the rankings at number 40 and climbed to number 7 in the world.") is None
    # wins above nominations, or no nominations, are not an awards count
    assert found("awards", "Vale received 4 Grammy nominations and won 6 of them.") is None
    assert found("awards", "Vale won 6 Grammy Awards.") is None
    # a diary is not a post; words with no quote are not a post
    assert found("post", 'That night, Vale wrote in her diary: "I cannot do this any more."') is None
    assert found("post", "Vale posted a long apology on social media the next morning.") is None
    # one figure, budgets only, two currencies, or two worldwide figures are not one film's takings
    assert found("boxoffice", "The film grossed $310 million worldwide.") is None
    assert found("boxoffice", "The film cost $18 million. Its sequel had a $40 million budget.") is None
    assert found("boxoffice", "The film cost £18 million and grossed $310 million worldwide.") is None
    assert found("boxoffice", "The film made $90 million worldwide. The sequel made $310 million worldwide.") is None
    assert found("boxoffice", "The company cost $18 million and grossed $310 million worldwide.") is None  # no film


def test_other_ways_of_saying_it():
    r = found("releases", 'In 1994, Vale released "Dawn". "Dusk" (1997) and "Night" (2001) followed, each a darker album.')
    assert r and [w["year"] for w in r[1]["works"]] == [1994, 1997, 2001] and r[1]["kind"] == "ALBUMS"
    r = found("awards", "Vale won 3 Oscars from 9 nominations.")
    assert r and (r[1]["award"], r[1]["noms"], r[1]["wins"]) == ("Oscar", 9, 3)
    r = found("awards", "Vale was nominated 11 times before finally winning 2 of them.")
    assert r and (r[1]["noms"], r[1]["wins"]) == (11, 2)
    r = found("post", 'Sam Vale tweeted, "We did it."')
    assert r and r[1]["who"] == "Sam Vale" and r[1]["head"] == "TWEETED" and r[1]["date"] == ""
    r = found("boxoffice", "The movie had a $60 million budget and an opening weekend of $95 million.")
    assert r and [x["label"] for x in r[1]["rows"]] == ["BUDGET", "OPENING WEEKEND"]
    r = found("chart", 'The album "Gold" entered the Billboard 200 at number 3 and fell to number 19.')
    assert r and [(q["pos"], q["verb"]) for q in r[1]["points"]] == [(3, "ENTERED"), (19, "FELL")]


# ------------------------------------------------------------------ on screen

def _narration_words(script):
    text = script.lower().replace("’", "'")
    words = set(re.findall(r"[a-z0-9']+", text)) | set(re.findall(r"\d+", text))
    words |= {m.group(1) + {"million": "m", "billion": "b"}[m.group(2)] for m in re.finditer(r"(\d+)\s+(million|billion)", text)}
    words |= {"1" for w in words if w == "one"}
    words |= {"".join(x[0] for x in n.split()).lower() for n in re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", script)}  # initials
    return words | {w.rstrip("s") for w in words}


FIXED = {"releases", "chart", "no", "1", "wins", "win", "nominations", "box", "office", "budget", "gross", "albums", "films"}


def test_every_word_on_screen_comes_from_the_narration(placed):
    _, items = placed
    words = _narration_words(N.ENTERTAINMENT_MORE) | FIXED
    bad = []
    for k in NEW:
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


def test_the_post_card_shows_no_platform_handle_or_counts(placed):
    _, items = placed
    g = cinematic.build(items["post"])
    D.RECORD = []
    try:
        g.frame(g.out - 0.05)
        drawn = " ".join(e[0] for e in D.RECORD)
    finally:
        D.RECORD = None
    assert "@" not in drawn
    assert not re.search(r"\b(?:likes?|retweets?|reposts?|shares|views|followers|comments)\b", drawn, re.I)
    assert "LM" in drawn  # with no photo: the poster's initials, not an invented avatar


def test_the_box_office_bars_start_at_zero(placed):
    _, items = placed
    g = cinematic.build(items["boxoffice"])
    assert g.top == 310e6 and [r["amount"] / g.top for r in g.rows] == [18 / 310, 42 / 310, 1.0]


def test_layouts_fit_at_every_font_size_with_and_without_photos(placed):
    _, items = placed
    bad = []
    for k in NEW:
        it, c = items[k], EN.categories[k]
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
        cat = EN.categories[k]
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
    for k in ("releases", "awards", "post"):
        assert [s["value"] for s in cinematic.slots(items[k])] == ["Lena Marsh"], k
    for k in ("chart", "boxoffice"):
        assert cinematic.slots(items[k]) == [], k
    for k in NEW:  # with no project photo, no photo is drawn
        assert not getattr(cinematic.build(items[k]), "photo_key", None), k


def test_detectors_never_raise():
    st = story('"". posted: "". number . $ million worldwide. nominations won . In 2001, released "".')
    for k in NEW:
        cat = EN.categories[k]
        for a in range(len(st.sentences)):
            for b in range(a + 1, min(len(st.sentences), a + 3) + 1):
                cat.detect(st, a, b)
