"""v0.4.92 Soundbites shown as a real split on the Edit timeline: the clip sits on the picture
track, the narration track shows a gap with the clip's own sound, "Split and insert" adds one at
the playhead, and dragging the gold edges changes the clip's start/end or where the narration
stops and continues."""
import json
import re
from pathlib import Path

import episode
import soundbites
from test_basefill import add_asset, link_clip, make_project

APP = Path(__file__).resolve().parents[1]


def split_insert_payload(clip, at, start, end, cleared=True, who=""):
    """What the Split and insert window sends for a new soundbite (web/src/Soundbites.jsx)."""
    return {
        "id": "a1b2c3d4e5f6", "asset_id": clip["id"], "source_id": "Y07", "in": start, "out": end,
        "narr_at": at, "narr_resume": at, "who": who, "name_card": bool(who), "card_name": "", "card_role": "",
        "words": "", "captions": "own", "audio_cleared": cleared, "enabled": True, "origin": "hand",
        "cutaways": {"auto": True, "rows": [], "off": [], "pick": {}},
    }


def timeline(p):
    out, t = [], 0.0
    for s in p["scenes"]:
        out.append((t, s))
        t += s["duration"]
    return out, t


def built(items, duration=24.0):
    p = make_project(duration=duration)
    link_clip(p)
    clip = add_asset(p, "Y07 interview.mp4", "video", 40)
    p["episode"]["soundbites"] = soundbites.normalise_all([f(clip) for f in items])
    episode.build(p, True)
    return p, clip


def test_split_and_insert_opens_a_gap_of_the_clips_length_and_the_narration_joins_after():
    plain = make_project(duration=24.0)
    link_clip(plain)
    episode.build(plain, True)
    _, plain_end = timeline(plain)
    p, clip = built([lambda c: split_insert_payload(c, 8.25, 2.0, 7.5)])
    rows, end = timeline(p)
    bite = [(t, s) for t, s in rows if s.get("soundbite_id")]
    assert len(bite) == 1
    t, s = bite[0]
    assert s["insert_audio"] and s["asset_id"] == clip["id"] and s["trim_start"] == 2.0
    assert abs(s["duration"] - 5.5) < 1 / 24  # whole frames
    assert abs(t - 8.25) < 1 / 24  # the split is at the narration point
    after = rows[rows.index((t, s)) + 1][1]
    assert abs(after["audio_start"] - 8.25) < 1 / 24  # narration continues where it stopped
    assert abs(end - (plain_end + s["duration"])) < 0.05  # everything after moved later by the clip


def test_unticked_split_insert_stays_out_until_ticked():
    p, _ = built([lambda c: split_insert_payload(c, 8.25, 2.0, 7.5, cleared=False)])
    assert not any(s.get("soundbite_id") for s in p["scenes"])
    assert p["episode"]["plan"]["soundbites_skipped"]


def test_dragging_the_edges_changes_the_clip_and_the_narration_points():
    # the result of dragging: clip end 1 s earlier, narration continues 1.5 s later (skips 1.5 s)
    p, _ = built([lambda c: {**split_insert_payload(c, 8.0, 2.0, 7.5), "out": 6.5, "narr_resume": 9.5}])
    rows, _ = timeline(p)
    i = next(k for k, (_, s) in enumerate(rows) if s.get("soundbite_id"))
    assert abs(rows[i][1]["duration"] - 4.5) < 1 / 24
    assert abs(rows[i + 1][1]["audio_start"] - 9.5) < 1 / 24
    # the narration before the split ends at "stops at"
    t, before = rows[i - 1]
    assert abs(before["audio_start"] + before["duration"] - 8.0) < 1 / 24


def test_the_timeline_shows_the_split_and_the_drag_handles():
    main = (APP / "web" / "src" / "main.jsx").read_text()
    for text in ('className="voice-gap"', '"sb-seam"', "dragBite(e, s, \"in\")", "dragBite(e, s, \"out\")",
                 "dragBite(e, s, \"stop\")", "dragBite(e, s, \"resume\")", "Split here and insert a soundbite", "<SplitInsert"):
        assert text in main, text
    # state is declared before anything reads it (a TDZ error would blank the editor)
    assert main.index("[biteDrag, setBiteDrag]") < main.index("function dragBite")
    assert main.index("[splitReq, setSplitReq]") < main.index("const bitesOn")
    # the narration track no longer draws narrator sound under a soundbite
    gap = main.index('className="voice-gap"')
    assert main.rfind("if (s.insert_audio) {", 0, gap) > main.rfind("{scenes.map((s, i) => {", 0, gap)
    # the gold Soundbites lane stays (the user asked to keep it)
    assert "<SoundbiteLane" in main and "MessageSquareQuote" in (APP / "web" / "src" / "Soundbites.jsx").read_text()
    js = (APP / "web" / "assets" / "app.js").read_text()
    for text in ("Split here and insert a soundbite", "Split and insert", "Narration paused", "Drag where the narration continues", "own sound"):
        assert text in js, text


def test_docs_explain_the_split():
    doc = (APP / "SOUNDBITES.md").read_text()
    assert "Split and insert" in doc and "gap" in doc and "drag" in doc.lower()
    add_on = (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text()
    assert "v0.4.92" in add_on and "gold edges" in add_on


def test_version_is_0_4_92():
    import app as server

    v = json.loads((APP / "package.json").read_text())["version"]
    assert v == "0.4.92"
    assert server.app.version == v
    html = (APP / "web" / "index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
    assert re.search(rf"\(v{re.escape(v)}\)", (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text())
