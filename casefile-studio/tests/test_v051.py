"""v0.5.1 Your own words stay inside their boxes, in every design of every set.

* Text typed into (or forced onto) a cinematic graphic wraps and scales inside its box, card, row or column,
  never past the frame and never over the next item; a typed `*_phrase` is never drawn as an anchor marker.
* A list cannot grow past the number of items its design has room for.
* A graphic you leave alone is drawn exactly as before (the layouts change only for typed words that would overrun).
"""
import re

import pytest

import cinematic
import cinetyped as CT
from cinegfx import draw as D

import cinegfx_layout as LY

DESIGNS = CT.designs()
WORDS = ["Detectives searched the farmhouse lane twice", "His sister saw the truck after midnight",
         "Prosecutors called it deliberate", "Investigators recovered the phone at last"]


def _val(f, i):
    k, name = f["kind"], f["k"].split(".")[-1]
    if k == "int":
        return 2001 + i if "year" in name else (12 + i if f.get("hi") is None or f["hi"] > 20 else 3)
    if k == "stat":
        return "$1.25 billion"
    if k == "date":
        return "2021-03-0%d" % (i + 1)
    if k == "choice":
        opts = f.get("opts") or [[None]]
        return opts[min(i, len(opts) - 1)][0]
    if k == "check":
        return i == 0
    if k == "names":
        return ["Ann", "Bo"]
    if k == "long":
        return "A short quote here."
    return WORDS[i % len(WORDS)]


def _long(c, k, n=4):
    """Every word field of the design filled with a whole sentence (as a forced passage pre-fills it)."""
    p = CT.blank(c, k, n=n)
    for ln in CT.spec(c, k):
        if ln["t"] in ("s", "g"):
            for f in ln["fields"]:
                if f["kind"] != "clock":
                    CT._set(p, f["k"], _val(f, 0))
        elif ln["t"] == "ls":
            p[ln["id"]] = [["Ann", "Bo", "Cy", "Di"] if (c, k) == ("football", "lineup") else _val(ln["fields"][0], i) for i in range(n)]
        else:
            for i, el in enumerate(p[ln["id"]]):
                for f in ln["fields"]:
                    if f["kind"] == "clock":
                        el["clock"], el["ampm"] = "11:4%d" % i, "PM"
                    else:
                        CT._set(el, f["k"], _val(f, i))
    return p


def _drawn(g, t):
    D.RECORD = []
    try:
        g.frame(t)
        return list(D.RECORD)
    finally:
        D.RECORD = None


@pytest.mark.parametrize("coll,key", DESIGNS)
def test_long_typed_words_stay_in_the_frame(coll, key):
    it = cinematic.typed_item(coll, key, 0.0, _long(coll, key), {})
    g = cinematic.build(it)
    if type(g).__name__ == "Untyped":  # a number field holds words: the editor asks for a number instead
        return
    t = LY.settled_times(g)[-1]
    for e in _drawn(g, t):
        assert "⟦" not in e[0] and "⟧" not in e[0], (coll, key, e[0])
        if e[7] < 0.9:
            continue
        box, shown = LY._ink(e)
        if not box or LY._area(shown) <= 0:
            continue
        assert shown[0] >= -2 and shown[2] <= 1922 and shown[1] >= -2 and shown[3] <= 1082, (coll, key, e[0], shown)


@pytest.mark.parametrize("coll,key", [("truecrime", "listing"), ("truecrime", "digital"), ("truecrime", "findings"),
                                      ("football", "transfer"), ("documentary", "deal"), ("entertainment", "chart"),
                                      ("combat", "scorecard"), ("documentary", "funding"), ("football", "bracket")])
def test_every_typed_word_is_drawn_inside_its_box(coll, key):
    """The designs that spilled (the listing and digital graphics first): every word shown, none cut to '…'."""
    it = cinematic.typed_item(coll, key, 0.0, _long(coll, key), {})
    g = cinematic.build(it)
    t = LY.settled_times(g)[-1]
    rec = _drawn(g, t)
    drawn = set(re.findall(r"[a-z0-9]+", " ".join(e[0] for e in rec).lower()))
    for s in WORDS:
        if s.lower().split()[0] in drawn:  # the sentence is used by this design
            lost = [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in drawn]
            assert not lost, (coll, key, s, lost)
    assert not [e[0] for e in rec if e[0].endswith("…") and e[7] > 0.9], (coll, key)
    boxes = LY.check_frame(g, t)
    assert not [p for p in boxes if p[0] in ("outside", "spill")], (coll, key, boxes)


def test_a_list_cannot_outgrow_its_design():
    for (c, k, lid), n in CT.FITS.items():
        ln = next(x for x in CT.spec(c, k) if x["id"] == lid)
        assert ln["max"] == n
        p = _long(c, k, n=2)
        p[lid] = [dict(p[lid][0]) for _ in range(n + 3)]
        it = cinematic.typed_item(c, k, 0.0, p, {})
        assert len(it["payload"][lid]) <= n, (c, k)


def test_a_typed_outcome_is_drawn_as_words_not_a_marker():
    p = _long("football", "bracket")
    p["outcome_phrase"] = "They lifted the trophy in the rain"
    it = cinematic.typed_item("football", "bracket", 0.0, p, {})
    g = cinematic.build(it)
    texts = [e[0] for e in _drawn(g, LY.settled_times(g)[-1])]
    assert not any("⟦" in s for s in texts)
