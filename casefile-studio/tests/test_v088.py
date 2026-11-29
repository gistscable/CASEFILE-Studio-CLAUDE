"""v0.4.88: decimal Preview times kept exactly, gate 1 reads list-style source
packs, one wording for the chapter limit, and the workflow zip equal to its sources."""
import sys
import textwrap
import zipfile
from pathlib import Path

import pytest

import casedesk as cd
import episode
import guide_rules

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP / "prompts"))
import build_zip  # noqa: E402

EXAMPLE = (APP / "examples/base-fill/editing-guide-example.md").read_text(encoding="utf-8")
FIRST_PREVIEW = "~0:10–0:14"


def window_of(raw, source="S01"):
    guide = episode.parse_guide(raw)
    cue = next(c for c in guide["cues"] if c["source_id"] == source)
    return [(w["start"], w["end"]) for w in cue["suggested_windows"]]


# --------------------------------------------------------------------------
# 1. Decimal Preview times: read to the millisecond, never rounded.
# --------------------------------------------------------------------------


def test_example_guide_still_reads_whole_seconds():
    assert FIRST_PREVIEW in EXAMPLE
    assert window_of(EXAMPLE) == [(10.0, 14.0)]


@pytest.mark.parametrize(
    "written, expected",
    [
        ("~1:24.75–1:30.50", (84.75, 90.5)),
        ("~1:24,75–1:30,50", (84.75, 90.5)),          # comma decimals
        ("~0:10.125–0:14.875", (10.125, 14.875)),     # milliseconds
        ("~1:02:03.250–1:02:07.5", (3723.25, 3727.5)),  # hour form
        ("~1:24–1:30.5", (84.0, 90.5)),                # one end whole, one decimal
    ],
)
def test_decimal_preview_is_kept_exactly(written, expected):
    raw = EXAMPLE.replace(FIRST_PREVIEW, written, 1)
    assert window_of(raw) == [expected]


def test_reference_rules_keep_the_decimal_window():
    # The bug: guide_rules' own pattern found no range in "1:24.75–1:30.50" and
    # replaced the window parse_guide had read with none.
    assert guide_rules.RANGE.findall("~1:24.75–1:30.50") == [("1:24.75", "1:30.50")]
    assert guide_rules._windows("[x, ~1:24.75–1:30.50](https://youtu.be/a)", episode.stamp) == [
        {"start": 84.75, "end": 90.5}
    ]


# --------------------------------------------------------------------------
# 2. Gate 1: list-style source packs.
# --------------------------------------------------------------------------


def g1(text):
    return cd.check_g1(textwrap.dedent(text), {})


def lv(findings, level):
    return [f["detail"] for f in findings if f["level"] == level]


NUMBERED = """
## Official and primary sources
1. Sheriff's office release, https://example.gov/release-1 — 2024-04-18. Confidence: high.
2. Court docket, https://example.gov/docket — Confidence: high.

## News
3. News 9 report https://news9.example/story, April 19, 2024. Confidence: medium.

## Excluded
- Forum thread https://forum.example/t/1 (rumour, no date).

Transcript treated as a lead only. No conflicts found.
"""


def test_numbered_pack_is_counted_and_undated_item_named():
    out = g1(NUMBERED)
    ok = " ".join(lv(out, "ok"))
    assert "3 sources with links" in ok and "3 in lists" in ok and "1 listed as excluded" in ok
    assert lv(out, "fail") == ["1 source has no date: Court docket."]
    assert not any("no source rows" in d for d in lv(out, "warn"))


def test_excluded_items_need_no_date_or_confidence():
    out = g1(NUMBERED)
    assert not any("Forum" in d for d in lv(out, "fail") + lv(out, "warn"))


def test_nested_details_and_a_date_only_inside_the_link():
    out = g1(
        """
        ## Primary sources
        - **Police release**
          - Link: https://example.gov/2024/04/18/release
          - Date: 18 April 2024
          - Confidence: high
        - **News 9: arrest**
          - Link: https://news9.example/2024/04/19/arrest
          - Confidence: medium

        Transcript: lead only. Excluded: none. No conflicts.
        """
    )
    assert "2 sources with links" in " ".join(lv(out, "ok"))
    assert lv(out, "fail") == ["1 source has no date: News 9: arrest."]


def test_links_without_rows_or_items_warn():
    out = g1("Official sources: see https://example.gov/a and https://example.gov/b. Transcript lead only. Excluded none.")
    assert any("no source rows" in d for d in lv(out, "warn"))


def test_table_packs_still_work():
    out = g1(
        """
        ## Official sources
        | Source | Link | Date | Confidence |
        |---|---|---|---|
        | Release | https://example.gov/r | 2024-04-18 | high |
        | Docket | https://example.gov/d | | high |
        Transcript lead only. Excluded: none. No conflicts.
        """
    )
    assert "2 sources with links (2 in 1 table)" in " ".join(lv(out, "ok"))
    assert lv(out, "fail") == ["1 source has no date: Docket."]


# --------------------------------------------------------------------------
# 3. One wording for the chapter limit.
# --------------------------------------------------------------------------


def test_chapter_limit_has_one_wording_everywhere():
    files = [
        "prompts/0_Gate_Reviewer_Prompt.md", "prompts/gate_reviewer.md",
        "prompts/1_Script_Workflow_Prompts_A_B_and_C.md", "prompts/script_prompt_b.md",
        "prompts/WORKFLOW-MAP.md", "CASE-DESK.md", "casedesk.py",
    ]
    for f in files:
        text = (APP / f).read_text(encoding="utf-8")
        for old in ("±5%", "within 5%", "limit +5%", "+5% limit"):
            assert old not in text, (f, old)
        assert "no more than 5% over" in text.lower(), f


# --------------------------------------------------------------------------
# 4. The workflow zip is a byte-for-byte copy of its sources.
# --------------------------------------------------------------------------


def test_zip_matches_its_sources():
    with zipfile.ZipFile(build_zip.ZIP) as z:
        names = z.namelist()
        assert names == [build_zip.FOLDER + n for n in build_zip.ZIP_FILES], "run python prompts/build_zip.py"
        for name, src in build_zip.ZIP_FILES.items():
            assert z.read(build_zip.FOLDER + name) == (APP / src).read_bytes(), (
                f"{name} differs from {src}: run python prompts/build_zip.py"
            )


def test_zip_build_is_deterministic(tmp_path):
    a = build_zip.build(tmp_path / "a.zip").read_bytes()
    b = build_zip.build(tmp_path / "b.zip").read_bytes()
    assert a == b == build_zip.ZIP.read_bytes()


def test_add_on_is_versioned_inside_not_in_its_name():
    add_on = (APP / "prompts/3_Editor_Add-on_for_Casefile_Studio.md").read_text(encoding="utf-8")
    version = __import__("json").loads((APP / "package.json").read_text())["version"]
    assert add_on.startswith(f"# Editor Add-on for Casefile Studio (v{version})")
    assert "drops decimals" not in add_on and "whole seconds only" not in add_on
    for doc in ("prompts/WORKFLOW-MAP.md", "prompts/2_Guide-Writer_Prompt_for_Casefile_Studio.md",
                "prompts/0_Gate_Reviewer_Prompt.md"):
        text = (APP / doc).read_text(encoding="utf-8")
        assert "3_Editor_Add-on_for_Casefile_Studio.md" in text, doc
        assert "Add-on for Casefile Studio (v0.4.18)" not in text, doc
