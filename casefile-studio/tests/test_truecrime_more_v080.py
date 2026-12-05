"""v0.4.80 Five more true-crime graphics (cinegfx/collections/truecrime_more.py): person file, call / recording,
messages and calls, distance and time window, financial trail.

* Each is found on a fictional narrator-style script (tests/niche_scripts.py TRUECRIME_MORE) with what it reads.
* None of them fires on the approved Javits script or the sheriff script (their graphics are unchanged).
* What a detector cannot confirm it leaves out (bail is not a money trail, a quote is not a call without one ...).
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
from cinegfx.collections import truecrime_more as M
from cinegfx_layout import check
import niche_scripts as N

R = core.load_collections()
TCC = R["truecrime"]
SIX = ["findings", "timeline", "contradiction", "legal", "digital", "turning"]
NEW = ["dossier", "transcript", "messages", "distance", "money"]
CLEAN = ["keyfact", "steps", "listing", "quote", "relations", "location", "evidence"]  # v0.4.96 (truecrime_clean.py)
PHOTO = str(Path(__file__).resolve().parents[1] / "qa" / "cinegfx-demos" / "photos" / "kenny.jpg")


def styled(it, **item_look):
    x = dict(it, look=item_look) if item_look else dict(it)
    return motion.normalise({"enabled": True, "items": [x], "look": {}})["items"][0]


def photos_for(it):
    return {sl["key"]: {"file": PHOTO, "credit": "Photo: test", "month": ""} for sl in cinematic.slots(it)}


@pytest.fixture(scope="module")
def placed():
    p = N.project(N.TRUECRIME_MORE, subject="Lena Marsh")
    return p, {x["category"]: x for x in cinematic.suggest(p, [])}


def story(text):
    return S.parse_script(f"# The Case — Ann Reed\n**Recording date:** November 24, 2026\n## Chapter 1 — The case\n{text}\n")


def found(cat, text):
    st = story(text)
    best = None
    for a in range(len(st.sentences)):
        for b in range(a + 1, min(len(st.sentences), a + TCC.categories[cat].max_window) + 1):
            r = TCC.categories[cat].detect(st, a, b)
            if r and (best is None or r[0] > best[0]):
                best = r
    return best


# ------------------------------------------------------------------ registration and placement

def test_eleven_categories_the_first_six_unchanged():
    assert list(TCC.categories) == SIX + NEW + CLEAN
    for k in NEW:
        c = TCC.categories[k]
        assert c.label and c.about and c.looks and c.theme.name == k
    by = {c["key"]: c for c in cinematic.catalog()["collections"]}["truecrime"]
    assert [c["key"] for c in by["categories"]] == SIX + NEW + CLEAN


def test_each_is_placed_on_the_sample_script(placed):
    p, items = placed
    assert set(NEW) <= set(items), sorted(items)
    order = sorted(NEW, key=lambda k: items[k]["start"])
    assert order == ["transcript", "dossier", "messages", "distance", "money"]  # in the script's order, one per chapter


def test_what_they_read(placed):
    _, it = placed
    tr = it["transcript"]["payload"]
    assert tr["source"] == "911 CALL" and tr["quote"] == "He is in the house and he will not stop banging on the door"
    assert (tr["who"], tr["to"], tr["time"], tr["date"]) == ("a woman", "the dispatcher", "2:14 AM", "March 3, 2023")
    do = it["dossier"]["payload"]
    assert do["name"] == "Daniel Marsh" and do["status"] == "PERSON OF INTEREST"
    assert [(r["label"], r["value"]) for r in do["rows"]] == [
        ("AGE", "41"), ("RELATIONSHIP", "Lena Marsh’s husband of twelve years"), ("OCCUPATION", "Long-haul truck driver"), ("LIVED", "On the property")]
    ms = it["messages"]["payload"]
    assert (ms["me"], ms["other"]) == ("Lena", "her sister")
    assert [(e["kind"], e["side"], e["time"], e.get("text") or e.get("length")) for e in ms["entries"]] == [
        ("text", "right", "9:12 PM", "Dan is back early and something is wrong."), ("text", "left", "9:20 PM", "Call me right now."),
        ("call", "right", "9:31 PM", "four minutes")]
    di = it["distance"]["payload"]
    assert (di["a"], di["b"], di["num"], di["unit"], di["travel"]) == ("the truck stop in Corwin", "the farmhouse", "38", "MILES", "about a 45-minute drive")
    assert di["window"] == ["1:05 AM", "2:14 AM"] and di["gap"] == "1 HR 9 MIN"
    mo = it["money"]["payload"]
    assert [(i["label"], i["amount"], i["date"]) for i in mo["items"]] == [
        ("LIFE INSURANCE POLICY", "$750,000", "January 2023"), ("TRANSFERRED", "$18,000", "Two weeks before her death"), ("LOANS", "$64,000", "")]
    assert mo["items"][0]["beneficiary"] == "DANIEL MARSH"  # "named himself": the sentence's own subject
    assert mo["items"][1]["detail"] == "THE COUPLE’S JOINT ACCOUNT → AN ACCOUNT IN HIS NAME"
    assert mo["items"][2]["detail"] == "BEHIND ON LOANS FOR HIS TRUCK"


def test_labels_for_the_editor(placed):
    _, it = placed
    for k in NEW:
        assert it[k]["label"] == TCC.categories[k].label and it[k]["collection"] == "truecrime"


def test_the_approved_scripts_get_none_of_them():
    from test_cinematic import javits_project
    from test_truecrime_wider import sheriff_project
    for p in (javits_project(), sheriff_project()):
        st, _, _ = cinematic.story_for(p)
        assert core.candidates(st, TCC, NEW) == []


# ------------------------------------------------------------------ what they leave out

def test_what_is_not_confirmed_is_left_out():
    # bail, a bond or a reward is not a money trail; one sum is not a trail
    assert found("money", "He was held on $500,000 bail. A $10,000 reward was offered by the family.") is None
    assert found("money", "Ann Reed took out a $100,000 life insurance policy.") is None
    # a quote with no call, recording or testimony is not a transcript
    assert found("transcript", "“We will find who did this,” the sheriff said at the briefing.") is None
    # a text message quoted is the thread's, not a recording
    assert found("transcript", "Ann texted her brother: “I am scared of what he will do next.” The recording was never found.") is None
    # one text is not a thread; a call to 911 is not a call between people
    assert found("messages", "At 9:12 p.m., Ann texted her brother: “Come over now please.”") is None
    assert found("messages", "At 1:10 a.m., Ann called 911. At 1:12 a.m., she called 911 again.") is None
    # a distance with only one place, or the same place twice, is not a route
    assert found("distance", "The body was found 12 miles away.") is None
    # a name and an age alone are not a person file
    assert found("dossier", "Officers spoke to Mark Hale, 52, on the porch that night.") is None


def test_other_ways_of_saying_it():
    r = found("dossier", "Police arrested 29-year-old mechanic Tom Grady, the victim’s former boyfriend, two days later.")
    assert r and r[1]["name"] == "Tom Grady" and r[1]["status"] == "ARRESTED"
    assert ("OCCUPATION", "Mechanic") in [(x["label"], x["value"]) for x in r[1]["rows"]]
    assert ("RELATIONSHIP", "The victim’s former boyfriend") in [(x["label"], x["value"]) for x in r[1]["rows"]]
    r = found("transcript", "In a voicemail left that night, Ann said: “Please call me back as soon as you get this.”")
    assert r and r[1]["source"] == "VOICEMAIL" and r[1]["quote"] == "Please call me back as soon as you get this."
    r = found("distance", "The motel was 6 miles from the river, and the drive between them took about 15 minutes.")
    assert r and (r[1]["a"], r[1]["b"], r[1]["num"]) == ("The motel", "the river", "6")
    r = found("money", "In May 2021, $40,000 was withdrawn. She also withdrew $9,500 in cash from the joint account.")
    assert r and [i["amount"] for i in r[1]["items"]] == ["$40,000", "$9,500"]


def test_month_and_year_is_not_a_day():
    st = story("In January 2023, he left. On March 3, 2023, he came back.")
    assert [[d.text for d in s.dates] for s in st.sentences] == [[], ["March 3, 2023"]]


def test_the_only_arithmetic_is_a_gap_between_two_clock_times():
    assert M.gap_text("1:05 AM", "2:14 AM") == "1 HR 9 MIN"
    assert M.gap_text("11:50 PM", "12:20 AM") == "30 MIN"
    assert M.gap_text("9:00 PM", "9:00 PM") is None and M.gap_text("1:00 AM", "2:00 PM") is None
    assert M.gap_text("2:00 PM", "4:00 PM") == "2 HR"


def test_detectors_never_raise():
    st = story("$ . 911 “ ” . At 9:99 p.m., she texted: “”. 0 miles from to . Ann Reed, 0, . $0 transferred.")
    for k in NEW:
        cat = TCC.categories[k]
        for a in range(len(st.sentences)):
            for b in range(a + 1, min(len(st.sentences), a + 3) + 1):
                cat.detect(st, a, b)


# ------------------------------------------------------------------ on screen

def _narration_words(script):
    text = script.lower().replace("’", "'")
    words = set(re.findall(r"[a-z0-9']+", text)) | set(re.findall(r"[a-z0-9]+", text))
    return words | {w.rstrip("s") for w in words}


FIXED = {"person", "file", "chapter", "age", "relationship", "occupation", "lived", "call", "messages", "calls", "and", "missed",
         "distance", "schematic", "not", "to", "scale", "point", "a", "b", "miles", "km", "blocks", "hr", "min", "financial", "trail",
         "date", "entry", "amount", "beneficiary", "am", "pm", "interview", "recording", "voicemail", "testimony", "body", "camera",
         "jail", "1", "9"}


def test_every_word_on_screen_comes_from_the_narration(placed):
    _, items = placed
    words = _narration_words(N.TRUECRIME_MORE) | FIXED
    bad = []
    for k in NEW:
        g = cinematic.build(items[k])
        D.RECORD = []
        try:
            g.frame(g.out - 0.05)
            drawn = [e[0] for e in D.RECORD]
        finally:
            D.RECORD = None
        for s in drawn:
            for tok in re.findall(r"[a-z0-9']+", s.lower().replace("’", "'")):
                if tok not in words and tok.rstrip("s") not in words:
                    bad.append((k, s, tok))
    assert not bad, bad


def test_layouts_fit_at_every_font_size_and_mirror_with_and_without_photos(placed):
    _, items = placed
    bad = []
    for k in NEW:
        it, c = items[k], TCC.categories[k]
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
        cat = TCC.categories[k]
        pals = L.palettes(cat)
        assert len([p for p in pals if L.is_light(p[2]) == L.is_light(pals[0][2])]) >= 3, k
        assert pals[0][2] == {r: getattr(cat.theme, r).upper() for r in L.ROLES}
        for key, _, c in pals:
            assert L.contrast(c["ink"], c["bg"]) >= L.TEXT_MIN, (k, key)
            assert L.contrast(c["muted"], c["bg"]) >= 3.0, (k, key)
            assert L.contrast(c["accent"], c["bg"]) >= L.ACCENT_MIN and L.contrast(c["accent2"], c["bg"]) >= L.ACCENT_MIN, (k, key)
            for on in (cat.looks or {}).get("on_accent") or ():
                assert L.contrast(c["accent"], on) >= L.ACCENT_MIN, (k, key)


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
    assert [s["kind"] for s in cinematic.slots(items["dossier"])] == ["person"]
    assert [s["value"] for s in cinematic.slots(items["distance"])] == ["the truck stop in Corwin", "the farmhouse"]
    for k in NEW:
        g = cinematic.build(items[k])  # no photos given: none drawn
        assert not any(getattr(g, a, None) for a in ("photo_key", "ka", "kb")), k


def test_the_transcript_lights_the_line_as_it_is_read(placed):
    _, items = placed
    g = cinematic.build(items["transcript"])

    def lit(t):
        D.RECORD = []
        try:
            g.frame(t)
            return [e for e in D.RECORD if e[1] == g.th.body]
        finally:
            D.RECORD = None
    before, after = lit(max(0.4, g.q0 - 0.05)), lit(g.q1 + 0.3)
    assert all(e[2] and D.col(g.th.ink)[:3] != e[5].getchannel("A") for e in before)  # drawn
    assert len(before) == len(g._lines(before[0][2])[:4]) if before else True  # before: every line is one unlit run
    text = "".join(e[0] for e in after).replace(" ", "")
    assert text == ("“" + g.p["quote"] + "”").replace(" ", "")
    assert len(after) == len(g._lines(after[0][2])[:4])  # after: each line lit as one run, no unlit tail
