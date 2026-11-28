"""v0.4.81 Six more football graphics (cinegfx/collections/football_more.py): match score card, two players,
transfers, honours, line-up, club career.

* Each is found on a fictional narrator-style script (tests/niche_scripts.py FOOTBALL_MORE) with what it reads.
* The approved football script still gets exactly its four graphics, and none of the six fire on true crime.
* What a detector cannot confirm it leaves out (a two-leg tie is not one match, one player's numbers are not a
  comparison, moves without fees are a club road, not transfers, a formation without the names is the tactics board).
* Every word on screen is the narration's or a fixed label; layouts fit at every font, size and mirror, with and
  without photos; colour sets are readable; frames are deterministic and every cue is a library sound."""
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
FB = R["football"]
FOUR = ["stats", "bracket", "tactics", "risefall"]
NEW = ["score", "compare", "transfer", "trophies", "lineup", "road"]
PHOTO = str(Path(__file__).resolve().parents[1] / "qa" / "cinegfx-demos" / "photos" / "kenny.jpg")


def styled(it, **item_look):
    x = dict(it, look=item_look) if item_look else dict(it)
    return motion.normalise({"enabled": True, "items": [x], "look": {}})["items"][0]


def photos_for(it):
    return {sl["key"]: {"file": PHOTO, "credit": "Photo: test", "month": ""} for sl in cinematic.slots(it)}


@pytest.fixture(scope="module")
def placed():
    p = N.project(N.FOOTBALL_MORE, "football", subject="Dario Velez")
    return p, {x["category"]: x for x in cinematic.suggest(p, [], collection="football")}


def story(text, title="The Player — Sam Cole"):
    return S.parse_script(f"# {title}\n**Recording date:** November 24, 2026\n## Chapter 1 — The story\n{text}\n")


def found(cat, text, **kw):
    st = story(text, **kw)
    c = FB.categories[cat]
    best = None
    for a in range(len(st.sentences)):
        for b in range(a + c.min_window, min(len(st.sentences), a + c.max_window) + 1):
            r = c.detect(st, a, b)
            if r and (best is None or r[0] > best[0]):
                best = r
    return best


# ------------------------------------------------------------------ registration and placement

def test_ten_categories_the_first_four_unchanged():
    assert list(FB.categories) == FOUR + NEW
    for k in NEW:
        c = FB.categories[k]
        assert c.label and c.about and c.looks and c.theme.name == "fb-" + k
    by = {c["key"]: c for c in cinematic.catalog()["collections"]}["football"]
    assert [c["key"] for c in by["categories"]] == FOUR + NEW


def test_each_is_placed_on_the_sample_script(placed):
    p, items = placed
    assert list(items) == ["score", "compare", "transfer", "trophies", "road", "lineup"], list(items)  # script order, one per chapter, nothing else
    for k in NEW:
        assert items[k]["label"] == FB.categories[k].label and items[k]["collection"] == "football"


def test_what_they_read(placed):
    _, it = placed
    sc = it["score"]["payload"]
    assert (sc["home"], sc["left"], sc["right"], sc["away"], sc["result"]) == ("Kingsport United", 4, 1, "Ashford City", "W")
    assert (sc["date"], sc["venue"], sc["competition"]) == ("April 6, 2010", "Harbour Park", "Champions League")
    assert [(g["name"], g["minute"]) for g in sc["goals"]] == [("Dario Velez", 21), ("Dario Velez", 37), ("Dario Velez", 42), ("Tomas Brandt", 88)]
    cp = it["compare"]["payload"]
    assert (cp["left"], cp["right"]) == ("Dario Velez", "Marco Reyes")
    assert [(r["label"], r["left"]["value"], r["right"]["value"], r["edge"]) for r in cp["rows"]] == [
        ("GOALS", "412", "389", 0), ("GAMES", "520", "498", 0), ("LEAGUE TITLES", "6", "4", 0)]
    tr = it["transfer"]["payload"]
    assert tr["subject"] == "Dario Velez"
    assert [(m["year"], m["from"], m["to"], m["fee"]["value"] if m["fee"] else "", m["note"]) for m in tr["moves"]] == [
        (2014, "Kingsport United", "Valemont FC", "£85M", "club-record fee"), (2019, "", "Sporting Lagoa", "£20M", "")]
    ho = it["trophies"]["payload"]
    assert ho["subject"] == "Dario Velez"
    assert [(r["value"], r["label"], r["icon"]) for r in ho["rows"]] == [
        ("6", "LEAGUE TITLES", "trophy"), ("3", "CHAMPIONS LEAGUE TROPHIES", "trophy"), ("4", "DOMESTIC CUPS", "trophy"), ("2", "BALLONS D'OR", "star")]
    lu = it["lineup"]["payload"]
    assert (lu["team"], lu["formation"], lu["occasion"], lu["gk"]) == ("Kingsport United", "4-3-3", "2012 final", ["Okafor"])
    assert lu["lines"] == [["Lindqvist", "Duarte", "Mensah", "Petrov"], ["Brandt", "Haller", "Sousa"], ["Velez", "Moreau", "Adeyemi"]]
    rd = it["road"]["payload"]
    assert [(s["year"], s["to"]) for s in rd["stops"]] == [(2006, "Sporting Lagoa"), (2008, "Kingsport United"), (2014, "Valemont FC"),
                                                           (2019, "Sporting Lagoa")]


def test_the_approved_scripts_are_unchanged():
    got = [x["category"] for x in cinematic.suggest(N.project(N.FOOTBALL, "football"), [], collection="football")]
    assert got == FOUR
    from test_cinematic import javits_project
    from test_truecrime_wider import sheriff_project
    for p in (javits_project(), sheriff_project()):
        st, _, _ = cinematic.story_for(p)
        assert core.candidates(st, FB, NEW) == []
    st, _, _ = cinematic.story_for(N.project(N.FOOTBALL, "football"))
    assert core.candidates(st, FB, NEW) == []  # not even as a lower-scored candidate


# ------------------------------------------------------------------ what they leave out

def test_what_is_not_confirmed_is_left_out():
    # a tie over two legs, a shoot-out, or a run of results is not one match; a score alone is not a card
    assert found("score", "Kingsport beat Ashford City 3-2 on aggregate. Velez scored in the 80th minute.") is None
    assert found("score", "On May 1, 2015, Kingsport drew with Ashford City 1-1 at Harbour Park, then won 5-4 on penalties.") is None
    assert found("score", "Kingsport United beat Ashford City 2-0.") is None
    assert found("score", "Kingsport beat Ashford City 2-0. Kingsport beat Leeham Town 3-1. Velez scored in the 9th minute.") is None
    # a goal timed that the score cannot hold: none shown
    r = found("score", "Kingsport United beat Ashford City 1-0 at Harbour Park on May 2, 2015. Velez scored in the 10th minute "
                       "and again in the 20th minute.")
    assert r and r[1]["goals"] == []
    # a red card is not a goal
    r = found("score", "Kingsport United beat Ashford City 1-0. Moreau was sent off in the 30th minute. Velez scored in the 75th minute.")
    assert r and [(g["name"], g["minute"]) for g in r[1]["goals"]] == [("Velez", 75)]
    # one player's numbers, or one shared number, are not a comparison
    assert found("compare", "Sam Cole scored 100 goals in 200 games. He also won 3 league titles.") is None
    assert found("compare", "Sam Cole scored 100 goals in 200 games. Tom Hale scored 90 goals and made 40 assists.") is None
    # moves without a fee are the club road; one move is neither
    assert found("transfer", "In 2010, Cole joined Leeham Town. In 2014, he moved to Ashford City.") is None
    assert found("road", "In 2010, Cole joined Leeham Town for £5 million. In 2012, he moved to Ashford City. "
                         "In 2014, he returned to Leeham Town.") is None
    assert found("road", "In 2010, Cole joined Leeham Town.") is None
    # someone else's move is not the subject's career
    assert found("road", "Cole began his career at Leeham Town in 2006. Tom Hale joined Ashford City in 2008. "
                         "Cole moved to Kingsport United in 2010.") is None
    # one kind of trophy, or two players' trophies, are not a cabinet
    assert found("trophies", "Cole won 35 trophies with the club.") is None
    assert found("trophies", "Sam Cole won 6 league titles. Tom Hale won 4 league cups.") is None
    # a formation without every player named is the tactics board's
    assert found("lineup", "Kingsport lined up in a 4-3-3 built on a high press.") is None
    assert found("lineup", "Kingsport lined up in a 4-4-2 with Okafor in goal and Velez and Moreau up front.") is None


def test_other_ways_of_saying_it():
    r = found("score", "Ashford City lost 0-2 to Kingsport United at Harbour Park on May 2, 2015.")
    assert r and (r[1]["home"], r[1]["left"], r[1]["right"], r[1]["result"]) == ("Ashford City", 0, 2, "L")
    r = found("score", "In the 2015 FA Cup final, Leeham Town drew with Ashford City 2-2. Cole equalised in the 89th minute.")
    assert r and r[1]["result"] == "D" and r[1]["competition"] == "2015 FA Cup" and r[1]["goals"][0]["minute"] == 89
    r = found("lineup", "Kingsport lined up in a 4-4-2: Okafor; Lindqvist, Duarte, Mensah, Petrov; Brandt, Haller, Sousa, Moreau; "
                        "Velez and Adeyemi.")
    assert r and r[1]["gk"] == ["Okafor"] and [len(x) for x in r[1]["lines"]] == [4, 4, 2]
    r = found("lineup", "Kingsport set up in a 4-2-3-1 with Okafor in goal, Lindqvist, Duarte, Mensah and Petrov at the back, "
                        "Brandt, Haller, Sousa, Moreau and Kane in midfield, and Velez up front.")
    assert r and [len(x) for x in r[1]["lines"]] == [4, 2, 3, 1] and r[1]["lines"][2] == ["Sousa", "Moreau", "Kane"]
    r = found("trophies", "Cole lifted two Golden Boots and five FA Cups.")
    assert r and [(x["value"], x["icon"]) for x in r[1]["rows"]] == [("2", "star"), ("5", "trophy")]
    r = found("transfer", "In 2009, Cole joined Ashford City for a world-record fee. In 2013, he was sold to Leeham Town for €40 million.")
    assert r and r[1]["moves"][0]["note"] == "world-record fee" and r[1]["moves"][0]["fee"] is None and r[1]["moves"][1]["fee"]["value"] == "€40M"


def test_detectors_never_raise():
    st = story("4-4-2: . beat 1-0 . 0th minute. £ million. joined in . 0 titles and 0 cups. Lined up in a 9-9-9 with in goal.")
    for k in NEW:
        cat = FB.categories[k]
        for a in range(len(st.sentences)):
            for b in range(a + 1, min(len(st.sentences), a + 3) + 1):
                cat.detect(st, a, b)


# ------------------------------------------------------------------ on screen

def _narration_words(script):
    text = script.lower().replace("’", "'")
    words = set(re.findall(r"[a-z0-9']+", text)) | set(re.findall(r"[a-z0-9]+", text))
    words |= set(re.findall(r"\d+", text))  # "21st minute" -> 21', "£85 million" -> £85M
    return words | {w.rstrip("s") for w in words}


FIXED = {"result", "transfers", "honours", "line", "up", "club", "career", "0", "45", "90", "120", "m"}


def test_every_word_on_screen_comes_from_the_narration(placed):
    _, items = placed
    words = _narration_words(N.FOOTBALL_MORE) | FIXED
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
                tok = re.sub(r"(?<=\d)[mbk]$", "", tok.strip("'"))  # 21' is the 21st minute, 85M is 85 million
                if tok not in words and tok.rstrip("s") not in words:
                    bad.append((k, s, tok))
    assert not bad, bad


def test_layouts_fit_at_every_font_size_and_mirror_with_and_without_photos(placed):
    _, items = placed
    bad = []
    for k in NEW:
        it, c = items[k], FB.categories[k]
        lo, hi = L.size_range(c)
        for files in ({}, photos_for(it)):
            for font, _ in L.fonts_of(c):
                for size in sorted({lo, hi}):
                    for mirror in ([False, True] if (c.looks or {}).get("mirror") else [False]):
                        problems = check(cinematic.build(styled(it, font=font, size=size, mirror=mirror), files))
                        if problems:
                            bad.append((k, bool(files), font, size, mirror, problems[:2]))
    assert not bad, bad


def test_every_tested_colour_set_is_readable():
    for k in NEW:
        cat = FB.categories[k]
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
    assert [s["value"] for s in cinematic.slots(items["compare"])] == ["Dario Velez", "Marco Reyes"]
    assert [s["kind"] for s in cinematic.slots(items["trophies"])] == ["person"]
    for k in ("score", "transfer", "lineup", "road"):
        assert cinematic.slots(items[k]) == [], k  # no club badges or logos: nothing to ask for
    for k in NEW:
        g = cinematic.build(items[k])  # no photos given: none drawn
        assert not any(getattr(g, "photo_key", None) for _ in [0]) and not any(getattr(g, "keys", None) or []), k


def test_goals_land_as_their_minute_is_said(placed):
    _, items = placed
    g = cinematic.build(items["score"])
    assert [x["minute"] for x in g.goals] == [21, 37, 42, 88]
    assert all(g.goals[i]["t"] < g.goals[i + 1]["t"] for i in range(3)) and g.goals[0]["t"] > g.t_score
    labels = [x[0] for x in g.lab]
    assert labels == ["VELEZ 21'", "VELEZ 37'", "VELEZ 42'", "BRANDT 88'"]
    assert g.lab[1][2] != g.lab[2][2]  # 37' and 42' are close: their labels on different rows


def test_the_road_colours_a_return_like_the_first_spell(placed):
    _, items = placed
    g = cinematic.build(items["road"])
    assert g.col[0] == g.col[3] and len({g.col[0], g.col[1], g.col[2]}) == 3
    assert g.yrs == ["2006–2008", "2008–2014", "2014–2019", "2019"]
    widths = [b - a for a, b in g.xs]
    assert widths[1] > widths[0] and widths[2] > widths[0]  # six years and five years are longer than two

