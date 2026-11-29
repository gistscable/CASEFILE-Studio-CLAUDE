"""Case Desk v0.4.87: runtime plan (finished minutes + soundbite share), the
measured split at gates 4, 7 and 8, the recut_plan / recut_list readers, the
captions correction (doc 6, both routes) and Send to Re-cut page.

Synthetic case only. The plan and list tables copy the layouts of the
producer's real files (a "RC / source" column with source seconds; a cut table
followed by a clip table) without their content.
"""
import json
import re
import sys
import textwrap
from pathlib import Path

import pytest

import captionfix as cf
import casedesk as cd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "prompts"))
import extract  # noqa: E402

# --------------------------------------------------------------------------
# Prompts: the split files are cut from the full documents, word for word.
# --------------------------------------------------------------------------


def test_split_prompt_files_match_the_full_documents():
    for name, body in extract.extracted().items():
        assert (extract.HERE / name).read_text(encoding="utf-8") == body, f"run python prompts/extract.py ({name})"
    a = (extract.HERE / "script_prompt_a.md").read_text(encoding="utf-8")
    assert re.search(r"40\s*[–-]\s*60\s*%", a), "Prompt A states the 40-60% soundbite share"
    assert "Prompt 1" in (extract.HERE / "srt_json_fix.md").read_text(encoding="utf-8") or "SRT" in (
        extract.HERE / "srt_json_fix.md"
    ).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# The plan
# --------------------------------------------------------------------------


def test_plan_from_finished_minutes_and_share():
    p = cd.plan({"minutes": 26, "share": 50, "wpm": 145})
    assert not p["legacy"] and p["finished"] == 1560 and p["clip_seconds"] == 780
    assert p["words"] == 1885 and cd.clock(p["clip_seconds"]) == "13:00"
    assert cd.plan({"minutes": 26, "share": 60})["words"] == 1508
    legacy = cd.plan({"target_words": 2200, "wpm": 145})
    assert legacy["legacy"] and legacy["clip_seconds"] == 0 and legacy["words"] == 2200
    assert cd.SHARES == (40, 50, 60)


def test_a_new_case_plans_by_minutes_and_an_old_one_keeps_its_word_target():
    assert cd.blank()["case"]["minutes"] == 26 and cd.blank()["case"]["share"] == 50
    old = cd.normalise({"case": {"name": "Old", "target_words": 2400}})
    assert cd.plan(old["case"])["legacy"]


# --------------------------------------------------------------------------
# Re-cut tables in the two real layouts
# --------------------------------------------------------------------------

PLAN = textwrap.dedent("""\
    # Phase 7 — Re-cut plan

    ## 4. Proposed final clip list

    |# /section|RC /source|Exact source IN–OUT (seconds)|Length|Conditional global IN–OUT|Scope|
    |---|---|---|---:|---|---|
    |1 /HOOK|RC-01 /S05|211.56–227.70|16.14|00:14.90–00:31.04|approved|
    |2 /1|RC-02 /S06|38.13–52.99|14.86|02:28.62–02:43.48|approved|
    |3 /2|RC-03 /S08|66.71–75.98|9.27|07:16.57–07:25.84|approved|
    """)

LIST = textwrap.dedent("""\
    # recut_list.md — Synthetic case

    ## Table 1 — Cut rows

    | RC | Chapter | Cut from | Cut to | Length | Captions |
    |---|---|---|---|---|---|
    | RC-01 | HOOK | 0.000 s (00:00.000) | 0.000 s (00:00.000) | 16.14 s | none |
    | RC-02 | 1 | 61.700 s (01:01.700) | 61.700 s (01:01.700) | 14.86 s | none |
    | RC-03 | 2 | 99.833 s (01:39.833) | 99.833 s (01:39.833) | 9.27 s | none |

    ## Table 2 — Clip rows

    | RC | Chapter | Who | Clip | Window | Words |
    |---|---|---|---|---|---|
    | RC-01 | HOOK | A mother | [S05](https://www.youtube.com/watch?v=AAAAAAAAAAA) `S05` | 03:31.56–03:47.70 | My son was kind to everyone he met. |
    | RC-02 | 1 | A neighbour | [S06](https://www.youtube.com/watch?v=BBBBBBBBBBB) `S06` | 00:38.13–00:52.99 | We heard it from the kitchen. |
    | RC-03 | 2 | A detective | [S08](https://www.youtube.com/watch?v=CCCCCCCCCCC) `S08` | 01:06.71–01:15.98 | We followed every lead we had. |
    """)


def test_recut_plan_with_a_combined_rc_source_column_and_source_seconds():
    rows = cd.recut_rows(PLAN, {})
    assert [r["id"] for r in rows] == ["RC-01", "RC-02", "RC-03"]
    assert rows[0]["window"] == (211.56, 227.7) and rows[0]["source"] == "S05"
    assert round(sum(r["seconds"] for r in rows), 2) == 40.27  # never the film's own timeline column


def test_recut_list_clip_table_fills_what_the_cut_table_leaves_out():
    rows = cd.recut_rows(LIST, {})
    assert len(rows) == 3 and all(r["source"] for r in rows)
    assert rows[1]["window"] == (38.13, 52.99) and rows[1]["words"].startswith("We heard")
    assert round(sum(r["seconds"] for r in rows), 2) == 40.27  # counted once


# --------------------------------------------------------------------------
# Gate checks
# --------------------------------------------------------------------------


def ctx(minutes=26, share=50, **gates):
    s = cd.blank()
    s["case"].update(name="Ada Vale, Springfield, 2026", minutes=minutes, share=share)
    for g, t in gates.items():
        s["gates"][g]["text"] = t
    return cd.context(s)


def levels(findings, level):
    return [f["detail"] for f in findings if f["level"] == level]


def test_gate4_measures_the_share_research_achieved_before_writing():
    f = cd.check_g4(PLAN, ctx())
    assert any("3 Re-cut candidates" in x for x in levels(f, "ok"))
    short = [x for x in levels(f, "warn") if "Send the writer back" in x]
    assert short and "you set 50%" in short[0] and "accept a lower split" in short[0]
    # A short film that the clips do fill: no shortfall warning.
    assert not [x for x in levels(cd.check_g4(PLAN, ctx(minutes=1.5, share=40)), "warn") if "Send the writer back" in x]


def test_gate4_and_gate8_refuse_word_counts_in_words():
    counted = LIST.replace("My son was kind to everyone he met.", "39")
    assert any("never a word count" in x for x in levels(cd.check_g4(counted, ctx()), "fail"))
    assert any("never a count" in x for x in levels(cd.check_g8(counted, ctx()), "fail"))


def test_gate8_compares_the_plan_windows_with_gate4():
    moved = LIST.replace("00:38.13–00:52.99", "00:40.00–00:52.99")
    f = cd.check_g8(moved, ctx(G4=LIST))
    assert any("windows differ" in x and "RC-02" in x for x in levels(f, "warn"))
    assert not [x for x in levels(cd.check_g8(LIST, ctx(G4=LIST)), "warn") if "windows differ" in x]


# --------------------------------------------------------------------------
# Send to Re-cut page: recut_list.md against the locked plan
# --------------------------------------------------------------------------


def test_recut_list_is_compared_with_the_locked_plan():
    import recut

    good = cd.compare_recut_list(recut.parse(LIST), PLAN)
    assert any("Same 3 inserts" in x for x in levels(good, "ok")) and not levels(good, "warn")
    dropped = LIST.replace("| RC-03 | 2 | 99.833", "| RC-04 | 2 | 99.833").replace("| RC-03 | 2 | A detective", "| RC-04 | 2 | A detective")
    f = cd.compare_recut_list(recut.parse(dropped), PLAN)
    assert any("not in the list: RC-03" in x for x in levels(f, "warn"))
    assert any("not in the locked plan: RC-04" in x for x in levels(f, "warn"))
    f = cd.compare_recut_list(recut.parse(LIST.replace("`S06` | 00:38.13", "`S06` | 00:41.00")), PLAN)
    assert any("windows differ" in x and "RC-02" in x for x in levels(f, "warn"))
    assert any("no recut_plan.md" in x for x in levels(cd.compare_recut_list(recut.parse(LIST), ""), "warn"))


# --------------------------------------------------------------------------
# Captions: a synthetic CapCut export with the usual mistakes
# --------------------------------------------------------------------------

SCRIPT = textwrap.dedent("""\
    ## HOOK

    April 17, 2024. Officers find Ada Vale near the railroad tracks. She is 14 years old.

    ## CHAPTER 1

    Detectives question Tom Reed on Rome Avenue. A reward of $20,000 is offered by the family.
    Nobody has been charged as of November 2026.
    """)

CUES = [
    (0.167, 3.0, "April 17th, 2024. Officers find Ada Vail"),
    (3.0, 5.6, "near the railroad tracks. She is fourteen years old."),
    (5.6, 8.9, "Detectives question Tom Read on Rome avenue."),
    (8.9, 12.0, "A reward of twenty thousand dollars is offered by the family."),
    (12.0, 15.0, "Nobody has been charged as of November 2026."),
]


def srt_time(s):
    ms = round(s * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def make_srt(cues=CUES):
    return "".join(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(cues, 1))


def make_json(cues=CUES):
    texts, segs = [], []
    for i, (a, b, t) in enumerate(cues):
        words = t.split(" ")
        if i == 0:  # CapCut puts a date in one timed slot
            words = ["April 17th, 2024."] + words[3:]
        n = len(words)
        span = round((b - a) * 1000)
        timing = {"text": words, "start_time": [k * span // n for k in range(n)], "end_time": [(k + 1) * span // n for k in range(n)]}
        texts.append({
            "id": f"t{i}",
            "content": json.dumps({"text": t, "styles": [{"range": [0, cf.u16(t)], "size": 8}]}),
            "words": timing,
            "current_words": json.loads(json.dumps(timing)),
            "recognize_text": t,
        })
        segs.append({"id": f"seg{i}", "material_id": f"t{i}", "target_timerange": {"start": round(a * 1e6), "duration": round((b - a) * 1e6)}})
    return json.dumps({"duration": 15000000, "tracks": [{"type": "text", "segments": segs}], "materials": {"texts": texts}})


def test_captions_names_are_corrected_and_timing_untouched():
    r = cf.correct(cd.narration(SCRIPT), make_srt(), make_json())
    was = {(f["was"], f["now"]) for f in r["fixes"]}
    assert ("Vail", "Vale") in was and ("Read", "Reed") in was and ("avenue.", "Avenue.") in was
    # Same speech written differently is not a mistake.
    assert not any(f["was"] in ("fourteen", "17th,", "twenty", "dollars") for f in r["fixes"])
    assert r["check"]["ok"], r["check"]
    assert "Ada Vale" in r["srt"] and "Tom Reed" in r["srt"] and "Vail" not in r["srt"]
    old, new = make_srt().splitlines(), r["srt"].splitlines()
    assert [l for l in old if "-->" in l] == [l for l in new if "-->" in l]
    d = json.loads(r["json"])
    m = d["materials"]["texts"]
    assert "Vale" in m[0]["words"]["text"] and m[0]["words"]["text"][0] == "April 17th, 2024."
    assert m[2]["current_words"]["text"] == m[2]["words"]["text"] and "Reed" in m[2]["recognize_text"]
    content = json.loads(m[2]["content"])
    assert "Tom Reed" in content["text"] and content["styles"][0]["range"] == [0, cf.u16(content["text"])]
    o = json.loads(make_json())
    for a, b in zip(o["materials"]["texts"], m):
        assert a["words"]["start_time"] == b["words"]["start_time"] and a["words"]["end_time"] == b["words"]["end_time"]
    assert o["tracks"] == d["tracks"]
    assert any("same words" in x for x in levels(r["check"]["findings"], "ok"))


def test_a_chats_copies_fail_when_timing_or_slots_change():
    script = cd.narration(SCRIPT)
    good = cf.correct(script, make_srt(), make_json())
    assert cf.check(script, make_srt(), good["srt"], make_json(), good["json"])["ok"]
    moved = good["srt"].replace("00:00:03,000 --> 00:00:05,600", "00:00:03,100 --> 00:00:05,600")
    assert not cf.check(script, make_srt(), moved)["ok"]
    d = json.loads(good["json"])
    d["tracks"][0]["segments"][1]["target_timerange"]["start"] += 1000
    assert not cf.check(script, json_old=make_json(), json_new=json.dumps(d))["ok"]
    d = json.loads(good["json"])
    d["materials"]["texts"][2]["words"]["start_time"][1] += 5
    assert not cf.check(script, json_old=make_json(), json_new=json.dumps(d))["ok"]
    # The originals handed back unchanged pass the timing check, and the names left are reported.
    lazy = cf.check(script, make_srt(), make_srt())
    assert lazy["ok"] and any("still differ" in x for x in levels(lazy["findings"], "warn"))


def test_captions_need_a_script_and_a_file():
    with pytest.raises(ValueError, match="Load the SRT"):
        cf.correct(SCRIPT)
    with pytest.raises(ValueError, match="script is empty"):
        cf.correct("", make_srt())
    with pytest.raises(ValueError, match="CapCut draft"):
        cf.correct(cd.narration(SCRIPT), json_text='{"a": 1}')


# --------------------------------------------------------------------------
# The app: case bar, captions endpoints, Send to Re-cut page
# --------------------------------------------------------------------------


def test_case_desk_endpoints(isolated):
    c, _ = isolated
    p = c.post("/api/projects", json={"title": "Desk v0.4.87", "mode": "narration"}).json()
    url = f"/api/projects/{p['id']}/casedesk"
    v = c.patch(url + "/case", json={"name": "Ada Vale, Springfield, 2026", "minutes": 26, "share": 60}).json()
    assert v["case"]["minutes"] == 26 and v["case"]["share"] == 60
    v = c.patch(url + "/case", json={"minutes": 999, "share": 95}).json()
    assert v["case"]["minutes"] == 180 and v["case"]["share"] == 80
    for kind, word in (("captions_prompt", "SRT"), ("guide_prompt", "recut_list")):
        assert word in c.post(url + "/packet", json={"kind": kind}).json()["text"]

    # Captions are checked against the locked script.
    assert c.post(url + "/captions/correct", json={"srt": make_srt()}).status_code == 422  # no script yet
    c.post(url + "/gate/G7", json={"text": SCRIPT, "filename": "script.md"})
    c.post(url + "/gate/G8", json={"text": SCRIPT + "\nLOCKED v1.0\n\n" + PLAN, "filename": "lock.md"})
    r = c.post(url + "/captions/correct", json={"srt": make_srt(), "json": make_json()})
    assert r.status_code == 200, r.text
    fixed = r.json()
    assert fixed["check"]["ok"] and "Ada Vale" in fixed["srt"]
    assert c.get(url).json()["captions"]["fixes"] == len(fixed["fixes"])
    ok = c.post(url + "/captions/check", json={"srt_old": make_srt(), "srt_new": fixed["srt"]}).json()
    assert ok["ok"]
    assert c.post(url + "/captions/check", json={"srt_old": make_srt()}).status_code == 422
    assert c.get(url).json()["captions"]["route"] == "chat"

    # Send to Re-cut page.
    assert c.post(url + "/recut-list", json={"text": "no tables here"}).status_code == 422
    r = c.post(url + "/recut-list", json={"text": LIST})
    assert r.status_code == 200, r.text
    assert r.json()["inserts"] == 3 and any("Same 3 inserts" in f["detail"] for f in r.json()["findings"])
    rc = c.get(f"/api/projects/{p['id']}/recut").json()
    assert len(rc["inserts"]) == 3
