"""v0.4.82 Graphics of their own for the four niches the documentary collection serves
(cinegfx/collections/doc_history.py, doc_business.py, doc_psychology.py, doc_faith.py):

  history     era stamp, route, archival document, family
  business    revenue line, stock move, funding rounds, deal
  psychology  concept definition, study citation, statistic ring, brain region
  faith       verse card, place card, ages timeline

* Each is found on a fictional narrator-style script (tests/niche_scripts.py *_MORE).
* The approved documentary script still gets exactly its figures and arc graphics (none of the fifteen is even a
  candidate there), and none fires on true crime.
* What a detector cannot confirm it leaves out; every word on screen is the narration's or a fixed label; layouts fit at
  every font and size, with and without photos; colour sets are readable; frames are deterministic.
"""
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
DOC = R["documentary"]
OLD = ["timeline", "figures", "arc"]
HISTORY = ["era", "route", "document", "family"]
BUSINESS = ["revenue", "stock", "funding", "deal"]
PSYCHOLOGY = ["concept", "study", "ring", "brain"]
FAITH = ["verse", "sacred", "ages"]
NEW = HISTORY + BUSINESS + PSYCHOLOGY + FAITH
SCRIPTS = {"history": (N.HISTORY_MORE, "Elias Varga", HISTORY), "business": (N.BUSINESS_MORE, "Orbit Foods", BUSINESS),
           "psychology": (N.PSYCHOLOGY_MORE, "Mara Quill", PSYCHOLOGY), "faith": (N.FAITH_MORE, "Tomas Hale", FAITH)}
PHOTO = str(Path(__file__).resolve().parents[1] / "qa" / "cinegfx-demos" / "photos" / "kenny.jpg")


def styled(it, **item_look):
    x = dict(it, look=item_look) if item_look else dict(it)
    return motion.normalise({"enabled": True, "items": [x], "look": {}})["items"][0]


def photos_for(it):
    return {sl["key"]: {"file": PHOTO, "credit": "Photo: test", "month": ""} for sl in cinematic.slots(it)}


@pytest.fixture(scope="module")
def placed():
    out, items = {}, {}
    for niche, (script, subject, _) in SCRIPTS.items():
        out[niche] = cinematic.suggest(N.project(script, niche, subject=subject), [], collection="documentary")
        for x in out[niche]:
            items[x["category"]] = x
    return out, items


def story(text, title="The Story — Sam Vale"):
    return S.parse_script(f"# {title}\n**Recording date:** November 24, 2026\n## Chapter 1 — The story\n{text}\n")


def found(cat, text, **kw):
    st = story(text, **kw)
    c = DOC.categories[cat]
    best = None
    for a in range(len(st.sentences)):
        for b in range(a + c.min_window, min(len(st.sentences), a + c.max_window) + 1):
            r = c.detect(st, a, b)
            if r and (best is None or r[0] > best[0]):
                best = r
    return best


# ------------------------------------------------------------------ registration and placement

def test_eighteen_categories_the_first_three_unchanged():
    assert list(DOC.categories) == OLD + HISTORY + BUSINESS + PSYCHOLOGY + FAITH
    for k in NEW:
        c = DOC.categories[k]
        assert c.label and c.about and c.looks and c.theme.name == "doc-" + k
    by = {c["key"]: c for c in cinematic.catalog()["collections"]}["documentary"]
    assert [c["key"] for c in by["categories"]] == OLD + NEW


def test_each_is_placed_on_its_sample_script(placed):
    out, _ = placed
    for niche, (_, _, keys) in SCRIPTS.items():
        assert sorted(x["category"] for x in out[niche]) == sorted(keys), niche
        for x in out[niche]:
            assert x["label"] == DOC.categories[x["category"]].label and x["collection"] == "documentary"


def test_what_the_history_graphics_read(placed):
    _, it = placed
    er = it["era"]["payload"]
    assert (er["big"], er["small"], er["place"]) == ("1848", "14 MARCH", "Brennholt")
    dc = it["document"]["payload"]
    assert dc["doc"] == "telegram" and dc["quote"] == "Hold the bridge at all costs. No reinforcements are coming."
    ro = it["route"]["payload"]
    assert ro["stops"] == ["Brennholt", "Kassow", "Telin", "Marrow"] and ro["length"] == "FORTY-ONE DAYS"
    fa = it["family"]["payload"]
    assert (fa["a"], fa["b"], fa["year"], fa["kids"]) == ("Elias Varga", "Anna Roth", "1852", ["Karl", "Mina", "Josef"])


def test_what_the_business_graphics_read(placed):
    _, it = placed
    fu = it["funding"]["payload"]
    assert [(r["round"], r["value"], r["year"]) for r in fu["rounds"]] == [("Seed", "$2M", "2012"), ("Series A", "$15M", "2014"),
                                                                            ("Series C", "$120M", "2017")]
    rv = it["revenue"]["payload"]
    assert rv["who"] == "Orbit Foods" and [(q["value"], q["year"]) for q in rv["points"]] == [("$40M", 2016), ("$310M", 2019), ("$1.2B", 2022)]
    st = it["stock"]["payload"]
    assert (st["co"], st["pct"], st["down"], st["from"], st["to"], st["date"], st["when"]) == (
        "Orbit Foods", "38", True, "$64", "$39.70", "9 May 2023", "in a single day")
    de = it["deal"]["payload"]
    assert (de["buyer"], de["target"], de["price"]["value"], de["date"]) == ("Halvorsen Group", "Orbit Foods", "$2.3B", "2024")


def test_what_the_psychology_graphics_read(placed):
    _, it = placed
    co = it["concept"]["payload"]
    assert co["term"] == "Cognitive dissonance" and co["def"] == "Cognitive dissonance is the discomfort we feel when our actions contradict our beliefs."
    sd = it["study"]["payload"]
    assert (sd["year"], sd["inst"], sd["who"], sd["part"]["n"], sd["part"]["who"], sd["dur"]) == (
        "1974", "Halden University", "Mara Quill", "240", "volunteers", "six months")
    assert sd["finding"] == "most of them rewrote their memories to match their choices"
    rg = it["ring"]["payload"]
    assert (rg["mode"], rg["n"], rg["who"]) == ("pct", "68", "the volunteers") and rg["rest"] == "defended a decision they had once called wrong"
    br = it["brain"]["payload"]
    assert (br["region"], br["app"]) == ("amygdala", "the brain's alarm system")


def test_what_the_faith_graphics_read(placed):
    _, it = placed
    vs = it["verse"]["payload"]
    assert vs["ref"] == "John 3:16" and vs["quote"] == "For God so loved the world, that he gave his only begotten Son."
    assert vs["trans"] == ""  # no translation is named because none is said
    sa = it["sacred"]["payload"]
    assert sa["name"] == "Monastery of Saint Aurel" and sa["built"]["date"] == "1126" and sa["where"] == "on a cliff above the Varna valley"
    ag = it["ages"]["payload"]["items"]
    assert [(x["date"], x["hedge"], x["label"]) for x in ag] == [("400 AD", "around", "The first chapel there was raised"),
                                                                  ("12th century", "", "The monastery walls"), ("1650", "", "The great library")]


def test_the_approved_scripts_are_unchanged():
    p = N.project(N.DOCUMENTARY, "documentary")
    assert [x["category"] for x in cinematic.suggest(p, [], collection="documentary")] == ["figures", "arc"]
    st, _, _ = cinematic.story_for(p)
    assert core.candidates(st, DOC, NEW) == []
    from test_cinematic import javits_project
    from test_truecrime_wider import sheriff_project
    for p in (javits_project(), sheriff_project()):
        st, _, _ = cinematic.story_for(p)
        assert core.candidates(st, DOC, NEW) == []


def test_each_niche_script_gets_only_its_own(placed):
    for niche, (script, subject, keys) in SCRIPTS.items():
        st, _, _ = cinematic.story_for(N.project(script, niche, subject=subject))
        others = [k for k in NEW if k not in keys]
        assert core.candidates(st, DOC, others) == [], niche


# ------------------------------------------------------------------ what they leave out

def test_what_is_not_confirmed_is_left_out():
    # psychology: a person "is a" something is not a concept; a study with one detail, or no finding, is not a citation
    assert found("concept", "Sam Vale is the tendency of the town to forgive.") is None
    assert found("study", "A study found that people forget.") is None
    assert found("study", "In a 1974 study at Halden University, Vale followed 240 volunteers for six months.") is None
    # a share over 100%, or "N in M" the wrong way round, is not a ring
    assert found("ring", "Turnout rose to 140 per cent of the voters registered.") is None
    assert found("ring", "Five in two adults said so.") is None
    # a brain region named in passing, with nothing said about it, is not a label
    assert found("brain", "Doctors scanned her hippocampus last year.") is None
    # faith: a reference with no words quoted is not a verse card; a church with no year or setting is not a place card
    assert found("verse", "He preached on John 3:16 every Sunday.") is None
    assert found("sacred", "They married at Saint Mary Church.") is None
    assert found("sacred", "The Church was quiet that night.") is None
    # plain years alone belong to the documentary timeline, and two ages are not a timeline
    assert found("ages", "The school opened in 1901, the hall in 1920, and the library in 1950.") is None
    assert found("ages", "The chapel was raised around 400 AD and the walls in the 12th century.") is None
    # business: a fall past 100% is not a stock move
    assert found("stock", "Orbit Foods shares fell 140 per cent in a single day.") is None


def test_other_ways_of_saying_it():
    r = found("concept", "This tendency to see patterns in noise is known as apophenia.")
    assert r and r[1]["term"] == "apophenia"
    r = found("ring", "One in four adults never told anyone.")
    assert r and (r[1]["mode"], r[1]["n"], r[1]["m"]) == ("inm", 1, 4)
    r = found("brain", "The prefrontal cortex, which handles planning, went quiet.")
    assert r and r[1]["region"] == "prefrontal cortex" and r[1]["app"] == ""
    r = found("verse", 'She read Psalm 23:1 aloud: "The Lord is my shepherd; I shall not want."')
    assert r and r[1]["ref"] == "Psalm 23:1" and r[1]["quote"].startswith("The Lord is my shepherd")
    r = found("verse", 'From the King James Bible, Romans 8:28: "All things work together for good to them that love God."')
    assert r and r[1]["trans"] == "King James"
    r = found("sacred", "Pilgrims gathered at the Great Mosque of Djenné, rebuilt in 1907 of mud brick.")
    assert r and r[1]["name"] == "Great Mosque of Djenné" and r[1]["built"]["date"] == "1907"
    r = found("ages", "The cave was first used in 300 BC, a shrine was cut in the fifth century, and pilgrims came by 1200.")
    assert r and [x["date"] for x in r[1]["items"]] == ["300 BC", "fifth century", "1200"] and r[1]["items"][2]["hedge"] == "by"


# ------------------------------------------------------------------ on screen

ORDINALS = {"first": "1st", "second": "2nd", "third": "3rd", "fourth": "4th", "fifth": "5th", "twelfth": "12th"}


def _narration_words(script):
    text = script.lower().replace("’", "'")
    words = set(re.findall(r"[a-z0-9']+", text)) | set(re.findall(r"\d+", text))
    words |= {m.group(1) + {"million": "m", "billion": "b"}[m.group(2)] for m in re.finditer(r"([\d.]+)\s+(million|billion)", text)}
    words |= {m.group(2) + {"million": "m", "billion": "b"}[m.group(3)] for m in re.finditer(r"(\d+)\.(\d+)\s+(million|billion)", text)}
    words |= {v for k, v in ORDINALS.items() if k in words}
    words |= {"".join(x[0] for x in n.split()).lower() for n in re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", script)}  # initials
    return words | {w.rstrip("s") for w in words}


FIXED = {"definition", "study", "the", "brain", "of", "for", "place", "through", "ages", "married", "children", "revenue", "funding",
         "deal", "acquired", "shares", "route", "telegram", "from", "in", "built", "1", "2", "3", "seed", "series", "a", "c", "m", "b",
         "days", "day", "per", "cent", "around"}


def test_every_word_on_screen_comes_from_the_narration(placed):
    _, items = placed
    bad = []
    for niche, (script, _, keys) in SCRIPTS.items():
        words = _narration_words(script) | FIXED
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
                    if tok and tok not in words and tok.rstrip("s") not in words:
                        bad.append((k, s, tok))
    assert not bad, bad


def test_the_ring_counts_to_the_said_share(placed):
    _, items = placed
    g = cinematic.build(items["ring"])
    D.RECORD = []
    try:
        g.frame(g.out - 0.05)
        drawn = [e[0] for e in D.RECORD]
    finally:
        D.RECORD = None
    assert "68%" in drawn


def test_layouts_fit_at_every_font_size_with_and_without_photos(placed):
    _, items = placed
    bad = []
    for k in NEW:
        it, c = items[k], DOC.categories[k]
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
        cat = DOC.categories[k]
        pals = L.palettes(cat)
        assert len([p for p in pals if L.is_light(p[2]) == L.is_light(pals[0][2])]) >= 2, k
        assert len(pals) >= 3, k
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
        assert all(c.sfx in ids for c in g1.cues), (k, [c.sfx for c in g1.cues if c.sfx not in ids])
        assert all(0 <= c.t <= g1.duration for c in g1.cues), k
        n = cinematic.frames_of(it)
        for f in (n // 3, n - 3):
            a = np.asarray(cinematic.frame(g1, it, f, 320, 180))
            b = np.asarray(cinematic.frame(g2, it, f, 320, 180))
            assert np.array_equal(a, b), (k, f)
            assert a.std() > 2


def test_photos_only_from_the_project(placed):
    _, items = placed
    assert [s["value"] for s in cinematic.slots(items["family"])] == ["Elias Varga", "Anna Roth"]
    assert [s["value"] for s in cinematic.slots(items["sacred"])] == ["Monastery of Saint Aurel"]
    for k in NEW:
        if k not in ("family", "sacred"):
            assert cinematic.slots(items[k]) == [], k
    g = cinematic.build(items["sacred"])  # no project photo: none is drawn
    assert g.key is None
    assert cinematic.build(items["sacred"], photos_for(items["sacred"])).key


def test_detectors_never_raise():
    st = story('"". John 3:16: "". Monastery of built in . per cent of . in a study found . is the . the amygdala, , . '
               "In 2001, around AD, the century, and . raised $ in a Series in . shares fell % from $ to $. married in .")
    for k in NEW:
        cat = DOC.categories[k]
        for a in range(len(st.sentences)):
            for b in range(a + 1, min(len(st.sentences), a + 3) + 1):
                cat.detect(st, a, b)
