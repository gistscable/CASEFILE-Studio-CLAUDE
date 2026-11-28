"""v0.4.85: SCRIPT-WRITING-GUIDE.md stays true to the engine.

Every example in the guide that is marked `<!-- fires: collection/category -->` is run through the real
detectors (the same story parser and candidate scoring the app uses). If the engine changes so an example
no longer fires, this fails and the guide must be updated with it.
"""
import re
from pathlib import Path

import pytest

import cinematic
import niche_scripts as N
from cinegfx import core
from cinegfx.sports import semantics as S

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "SCRIPT-WRITING-GUIDE.md"
MARK = re.compile(r"<!-- fires: (?P<coll>[a-z]+)/(?P<cat>[a-z]+) -->\s*\n```text\n(?P<body>.*?)\n```", re.S)
NICHE_FOR = {"truecrime": "truecrime", "football": "football", "combat": "boxing",
             "entertainment": "entertainment", "documentary": "general"}


def examples():
    return [(m.group("coll"), m.group("cat"), m.group("body")) for m in MARK.finditer(GUIDE.read_text(encoding="utf-8"))]


def fired(text, coll):
    paras = [p.strip() for p in text.strip().split("\n\n") if p.strip()]
    script = "# Example\n## Chapter 1 — Example\n" + "\n".join(paras) + "\n"
    proj = N.project(script, NICHE_FOR[coll])
    st, _, _ = cinematic.story_for(proj)
    best = {}
    for c in core.candidates(st, core.load_collections()[coll]):
        best[c.category] = max(best.get(c.category, 0), c.score)
    return best


def sports_families(text):
    ws, t = [], 0.0
    for p, para in enumerate([p for p in text.strip().split("\n\n") if p.strip()]):
        for w in para.split():
            ws.append(S.Word(w, t, t + 0.3, seg=p))
            t += 0.38
        t += 0.6
    sent = 0
    for w in ws:
        w.sent = sent
        if w.ends_sentence:
            sent += 1
    return {e.family for e in S.analyse(ws)}


EXAMPLES = examples()


def test_the_guide_has_examples_for_every_category():
    seen = {(c, k) for c, k, _ in EXAMPLES}
    reg = core.load_collections()
    for coll in NICHE_FOR:
        for cat in reg[coll].categories:
            assert (coll, cat) in seen, f"SCRIPT-WRITING-GUIDE.md has no verified example for {coll}/{cat}"
    for fam in ("name", "headline", "numbered", "minimal", "label", "cumulative", "impact"):
        assert ("sports", fam) in seen


@pytest.mark.parametrize("coll,cat,body", EXAMPLES, ids=[f"{c}-{k}-{i}" for i, (c, k, _) in enumerate(EXAMPLES)])
def test_each_guide_example_fires(coll, cat, body):
    if coll == "sports":
        assert cat in sports_families(body), body
        return
    got = fired(body, coll)
    assert got.get(cat, 0) >= 0.6, f"{coll}/{cat} did not fire (got {got}) for: {body}"


@pytest.mark.parametrize("coll,cat,text", [
    # the "does not fire" list in section 10 of the guide
    ("documentary", "era", "In 1848, the city of Brennholt woke to gunfire.\n\nThe garrison had expected nothing. By noon the square was full."),
    ("documentary", "timeline", "In 1931, the dam was approved. In 1933, the first concrete was poured. In 1936, the turbines turned for the first time."),
    ("documentary", "route", "Every spring, the herd moves from Amboseli to Tsavo, then to Galana, and on to Malindi."),
    ("documentary", "ring", "A week later, only 12 per cent of shoppers could remember the brand."),
    ("documentary", "concept", "A neural network is a program that learns patterns from examples instead of following written rules."),
    ("documentary", "stock", "On 12 May 2022, Lumen Coin fell 62 per cent in a single day, from $1.04 to $0.39."),
    ("entertainment", "post", 'On March 3, 2019, she posted on social media: "I wrote this album in a hospital waiting room. Thank you for listening."'),
])
def test_the_documented_limits_are_real(coll, cat, text):
    assert fired(text, coll).get(cat, 0) < 0.6


def test_a_comma_number_in_the_year_range_is_a_count():
    from cinegfx.collections import documentary as D
    from cinegfx.collections import entertainment as E
    got = [s["value"] for _, s in D.figure_stats("Marcus Dell played in 3 countries, coached 2,000 students and built 12 schools.")]
    assert got == ["3", "2,000", "12"]
    assert not D.figure_stats("In 2019 students marched.")   # a bare year is still a year
    assert any(s["value"] == "2,000" for _, s in E.impact_stats("The tour sold 2,000 tickets a night."))
