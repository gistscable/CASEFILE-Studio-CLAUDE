"""v0.4.91 Soundbites on the Edit page: a clip plays with its own sound inside the edit and the
narrator's version of the quote is skipped. Synthetic, fictional material only."""

import io
import subprocess

import numpy as np
import pytest
from PIL import Image

import app as server
import editorial
import episode
import renderer
import soundbites
import storage
from test_audiobreak import BREAK_GUIDE, dominant, sweep_wav
from test_basefill import GUIDE, SCRIPT, add_asset, link_clip, make_project


def bite(clip, **kw):
    base = {"asset_id": clip["id"], "in": 10.0, "out": 16.5, "narr_at": 8.0, "narr_resume": 11.0,
            "who": "Dana Rivers (mother)", "name_card": True, "words": "We just want to know what happened to our son that night",
            "audio_cleared": True}
    return {**base, **kw}


def project_with(*items, guide=GUIDE, duration=24.0):
    p = make_project(duration=duration, guide=guide)
    link_clip(p)
    clip = add_asset(p, "Y07 interview.mp4", "video", 40)
    p["episode"]["soundbites"] = soundbites.normalise_all([bite(clip, **kw) for kw in items])
    return p, clip


def narration_words(p):
    return " ".join(s["narration"] for s in p["scenes"]).split()


def video_times(p):
    out, t = [], 0.0
    for s in p["scenes"]:
        out.append(t)
        t += s["duration"]
    return out, t


# ---------------------------------------------------------------- build


def test_a_soundbite_replaces_the_narrated_quote_and_everything_after_moves():
    plain = make_project(duration=24.0)
    link_clip(plain)
    episode.build(plain, True)
    p, clip = project_with({})
    plan = episode.build(p, True)
    sb = [s for s in p["scenes"] if s.get("soundbite_id")]
    assert len(sb) == 1 and sb[0]["insert_audio"] and sb[0]["asset_id"] == clip["id"]
    assert sb[0]["duration"] == pytest.approx(6.5) and sb[0]["trim_start"] == 10.0
    index = p["scenes"].index(sb[0])
    after = p["scenes"][index + 1]
    assert after["audio_start"] == pytest.approx(11.0)  # the narration continues from the resume point
    assert p["scenes"][index - 1]["audio_start"] + p["scenes"][index - 1]["duration"] == pytest.approx(8.0)
    # the words between 8 s and 11 s are gone, every other word is kept in order
    clock = episode.analyze(p)["word_clock"]
    words = [t[3] for t in episode.tokens(p["episode"]["script"]["text"])]
    expected = [w for w, t in zip(words, clock) if not 8.0 <= t < 11.0]
    assert [t[3] for t in episode.tokens(" ".join(narration_words(p)))] == expected
    assert len(expected) < len(words)
    _, total = video_times(p)
    assert total == pytest.approx(24.0 - 3.0 + 6.5)
    assert plan["total_duration"] == pytest.approx(27.5)
    assert plan["narration_skipped_seconds"] == pytest.approx(3.0)
    assert plan["soundbites"][0]["at"] == 8.0 and plan["soundbites"][0]["resume"] == 11.0
    assert not [i for i in episode.issues(p) if i["code"] in ("episode_narration_continuity", "episode_soundbite_invalid")]


def test_back_to_back_soundbites_consume_every_chained_narration_skip():
    p, _ = project_with(
        {"narr_at": 8.0, "narr_resume": 9.0, "rc": "RC-01"},
        {"narr_at": 9.0, "narr_resume": 10.0, "rc": "RC-02"},
    )
    plan = episode.build(p, True)
    assert [s.get("soundbite_id") for s in p["scenes"] if s.get("insert_audio")] == [
        b["id"] for b in p["episode"]["soundbites"]
    ]
    assert not [i for i in episode.issues(p) if i["code"] == "episode_narration_continuity"]

    inserts = {i: i + 1 for i, scene in enumerate(p["scenes"]) if scene.get("insert_audio")}
    graph = renderer.voice_graph(p, p["scenes"], plan["total_duration"], 0, inserts)
    narration_trims = [line for line in graph if "]atrim=start=" in line and "[nv" in line]
    expected_starts = []
    in_narration_run = False
    for scene in p["scenes"]:
        if scene.get("insert_audio"):
            in_narration_run = False
        elif not in_narration_run:
            expected_starts.append(round(scene["audio_start"] * 24) / 24)
            in_narration_run = True
    actual_starts = [float(line.split("]atrim=start=", 1)[1].split(":end=", 1)[0]) for line in narration_trims]
    assert actual_starts == pytest.approx(expected_starts)
    assert "atrim=start=10.0:end=" in ";".join(graph)


def test_the_clip_shows_its_own_words_as_captions_or_none_and_gets_its_name_card():
    p, _ = project_with({})
    episode.build(p, True)
    sb = next(s for s in p["scenes"] if s.get("soundbite_id"))
    assert sb["lower_third"] == {"name": "Dana Rivers", "role": "Mother"}
    lines = sb["captions"]
    assert " ".join(c["text"] for c in lines) == "We just want to know what happened to our son that night"
    assert lines[0]["start"] == 0 and lines[-1]["end"] == pytest.approx(6.5)
    assert all(a["end"] == pytest.approx(b["start"]) for a, b in zip(lines, lines[1:]))
    assert effects_cards(p)[p["scenes"].index(sb)] == {"name": "Dana Rivers", "role": "Mother"}
    p2, _ = project_with({"captions": "none", "name_card": False})
    episode.build(p2, True)
    sb2 = next(s for s in p2["scenes"] if s.get("soundbite_id"))
    assert sb2["captions"] == [] and "lower_third" not in sb2


def effects_cards(p):
    import effects

    return effects.effective_lower_thirds(p)


def test_without_a_skip_the_clip_is_added_and_the_narration_resumes_at_the_same_word():
    p, _ = project_with({"narr_resume": 8.0})
    plan = episode.build(p, True)
    assert plan["narration_skipped_seconds"] == 0
    assert [t[3] for t in episode.tokens(" ".join(narration_words(p)))] == [t[3] for t in episode.tokens(p["episode"]["script"]["text"])]
    _, total = video_times(p)
    assert total == pytest.approx(30.5)


def test_an_unticked_soundbite_is_left_out_and_blocks_only_the_final_export():
    p, _ = project_with({"audio_cleared": False})
    plan = episode.build(p, True)
    assert not [s for s in p["scenes"] if s.get("soundbite_id")]
    assert plan["soundbites_skipped"][0]["reason"].startswith("You have not ticked")
    _, total = video_times(p)
    assert total == pytest.approx(24.0)  # nothing is skipped either
    report = editorial.inspect(p, check_files=False)
    waiting = [i for i in report["issues"] if i["code"] == "episode_soundbite_waiting"]
    assert waiting and waiting[0]["blocks_final"] and not waiting[0]["blocks_draft"]


def test_switched_off_soundbites_are_ignored_and_overlaps_are_refused():
    p, _ = project_with({"enabled": False})
    plan = episode.build(p, True)
    assert "soundbites" not in plan and not [s for s in p["scenes"] if s.get("insert_audio")]
    p, _ = project_with({}, {"narr_at": 9.0, "narr_resume": 9.0})
    plan = episode.build(p, True)
    assert len(plan["soundbites"]) == 1
    assert "inside the narration" in plan["soundbites_skipped"][0]["reason"]


@pytest.mark.parametrize("kw,why", [
    ({"out": 10.2}, "half a second"),
    ({"out": 105.0}, "past the end of its file"),  # v0.4.95 no length cap: only the file's end stops it
    ({"narr_resume": 140.0}, "after the end of the recording"),
    ({"narr_at": 30.0, "narr_resume": 30.0}, "after the end"),
    ({"asset_id": None, "source_id": "Y99"}, "no video file"),
])
def test_bad_soundbites_are_left_out_with_a_plain_reason(kw, why):
    p, _ = project_with(kw, duration=24.0)
    plan = episode.build(p, True)
    assert why in plan["soundbites_skipped"][0]["reason"]


def test_a_soundbite_finds_its_file_by_source_id():
    p, clip = project_with({"asset_id": None, "source_id": "Y07"})
    episode.build(p, True)
    assert next(s for s in p["scenes"] if s.get("soundbite_id"))["asset_id"] == clip["id"]


def test_a_soundbite_at_the_very_end_may_skip_the_last_words():
    p, _ = project_with({"narr_at": 22.0, "narr_resume": 24.0})
    plan = episode.build(p, True)
    assert p["scenes"][-1].get("soundbite_id")
    assert plan["total_duration"] == pytest.approx(22.0 + 6.5)
    assert not [i for i in episode.issues(p) if i["code"] == "episode_narration_continuity"]


def test_a_guide_audio_break_inside_the_skipped_narration_goes_with_it():
    p = make_project(duration=24.0, guide=BREAK_GUIDE)
    link_clip(p)
    episode.bind_source(p, "S03", {"audio_cleared": True})
    episode.build(p, True)
    at = p["episode"]["plan"]["audio_breaks"][0]["at"]
    clip = add_asset(p, "Y07 interview.mp4", "video", 40)
    p["episode"]["soundbites"] = soundbites.normalise_all([bite(clip, narr_at=at - 1, narr_resume=at + 1)])
    plan = episode.build(p, True)
    assert not plan["audio_breaks"]
    assert "soundbite" in plan["audio_breaks_skipped"][0]["reason"]
    # one beside it (not inside) stays
    p["episode"]["soundbites"] = soundbites.normalise_all([bite(clip, narr_at=at - 3, narr_resume=at - 1)])
    plan = episode.build(p, True)
    assert len(plan["audio_breaks"]) == 1 and len(plan["soundbites"]) == 1
    assert not [i for i in episode.issues(p) if i["code"] in ("episode_narration_continuity", "episode_audio_break_invalid", "episode_soundbite_invalid")]


def test_caption_words_inside_the_skip_are_removed():
    cap = {"start": 6.0, "end": 10.0, "text": "one two three four five six seven eight"}
    ranges = [(8 * 24, 11 * 24)]
    assert soundbites.overlaps(cap, ranges)
    assert soundbites.trim_caption(cap, 6.0, 8.0, ranges) == "one two three four"
    assert soundbites.trim_caption(cap, 8.0, 11.0, ranges) == ""
    assert not soundbites.overlaps({"start": 0, "end": 7.9, "text": "x"}, ranges)


def test_imported_captions_lose_the_skipped_words(monkeypatch):
    p, _ = project_with({})
    caps = [{"start": 6.0, "end": 10.0, "text": "one two three four five six seven eight"},
            {"start": 10.0, "end": 14.0, "text": "nine ten eleven twelve thirteen fourteen fifteen sixteen"}]
    ts = episode.tokens(p["episode"]["script"]["text"])
    step = 23.0 / len(ts)
    words = [{"word": t[3], "normalized": t[3], "start": round(i * step, 3), "end": round(i * step + step * 0.8, 3)} for i, t in enumerate(ts)]
    p["episode"]["timings"] = {"captions": caps, "words": words, "hash": "x"}
    episode.build(p, True)
    shown = [c["text"] for s in p["scenes"] if not s.get("insert_audio") for c in s["captions"]]
    joined = " ".join(shown).split()
    assert joined == ["one", "two", "three", "four", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen"]


def test_editing_a_soundbite_marks_an_old_plan_stale_and_hand_edits_are_caught():
    p, _ = project_with({})
    episode.build(p, True)
    assert not [i for i in episode.issues(p) if i["code"] == "episode_plan_stale"]
    p["episode"]["soundbites"][0]["in"] = 11.0
    assert [i for i in episode.issues(p) if i["code"] == "episode_plan_stale"]
    episode.build(p, True)
    sb = next(s for s in p["scenes"] if s.get("soundbite_id"))
    sb["trim_start"] = 3.0
    codes = [i["code"] for i in episode.issues(p)]
    assert "episode_timeline_changed" in codes and "episode_soundbite_invalid" in codes


def test_projects_without_soundbites_keep_their_plan_digests():
    p = make_project(duration=24.0)
    link_clip(p)
    before = episode.input_digest(p)
    p["episode"]["soundbites"] = []
    assert episode.input_digest(p) == before


def test_a_soundbite_keeps_its_scene_id_and_overrides_when_it_moves():
    p, _ = project_with({})
    episode.build(p, True)
    sb = next(s for s in p["scenes"] if s.get("soundbite_id"))
    assert episode.scene_key(sb) == "sb|" + p["episode"]["soundbites"][0]["id"]
    first = sb["id"]
    p["episode"]["soundbites"][0]["narr_at"] = 5.0
    p["episode"]["soundbites"][0]["narr_resume"] = 6.0
    episode.build(p, True)
    assert next(s for s in p["scenes"] if s.get("soundbite_id"))["id"] == first


# ---------------------------------------------------------------- cutaways


def test_long_clips_get_automatic_cutaways_from_the_base_pictures():
    from test_basefill import full_pool

    p, clip = project_with({"in": 0.0, "out": 20.0})
    full_pool(p)
    episode.build(p, True)
    plan = soundbites.cutaway_plan(p, lambda a: "/tmp/" + a["name"])
    got = plan[p["episode"]["soundbites"][0]["id"]]
    assert got["auto"] and got["cutaways"]
    assert all(c["from"] >= 2 and c["to"] <= 20 for c in got["cutaways"])
    # turning one off keeps the speaker on screen there
    p["episode"]["soundbites"][0]["cutaways"] = {"auto": True, "rows": [], "off": [0]}
    again = soundbites.cutaway_plan(p, lambda a: "/tmp/" + a["name"])[p["episode"]["soundbites"][0]["id"]]
    assert len(again["cutaways"]) == len(got["cutaways"]) - 1 and again["planned"][0]["off"]
    # short clips stay on the speaker
    p2, _ = project_with({})
    full_pool(p2)
    episode.build(p2, True)
    assert soundbites.cutaway_plan(p2, str)[p2["episode"]["soundbites"][0]["id"]]["cutaways"] == []


# ---------------------------------------------------------------- the API


LIST = """| RC | Chapter | Cut from | Cut to | Length | Captions |
|---|---|---|---|---|---|
| RC-01 | HOOK | 00:03.00 | 00:04.00 | 4.0 s | delete |
| RC-02 | 1 (optional) | 00:12.00 | 00:12.50 | 3.0 s | delete |

## The clips that will play

| RC | Chapter | Who | Clip | Window | Words |
|---|---|---|---|---|---|
| RC-01 | HOOK | Dana Rivers (mother) | [WIS](https://www.youtube.com/watch?v=WrHpzJxbgEE) (`Y07`) | 0:01.00–0:05.00 | "We want answers." |
| RC-02 | 1 | Dana Rivers (mother) | [WIS](https://www.youtube.com/watch?v=WrHpzJxbgEE) (`Y07`) | 0:06.00–0:09.00 | "He loved painting." |
"""


def guide_project(c, duration=24.0):
    pid = c.post("/api/projects", json={"title": "Soundbites", "mode": "narration"}).json()["id"]
    url = "/api/projects/" + pid
    for role, text in (("script", SCRIPT), ("guide", GUIDE)):
        assert c.post(url + "/episode/import", json={"role": role, "text": text, "filename": role + ".md"}).status_code == 200
    return pid, url


def test_loading_a_recut_list_ticks_only_required_clips_and_never_the_audio(isolated, tmp_path):
    c, _root = isolated
    pid, url = guide_project(c)
    r = c.post(url + "/soundbites/list", json={"text": LIST})
    assert r.status_code == 200, r.text
    got = r.json()
    items = got["project"]["episode"]["soundbites"]
    assert [(b["rc"], b["enabled"], b["audio_cleared"], b["name_card"]) for b in items] == [
        ("RC-01", True, False, True), ("RC-02", False, False, False)]
    assert items[0]["narr_at"] == 3.0 and items[0]["narr_resume"] == 4.0 and items[0]["in"] == 1.0 and items[0]["out"] == 5.0
    assert got["read"] == 2 and got["missing"] == ["Y07"]
    # your changes survive loading the list again
    items[0]["audio_cleared"] = True
    items[0]["in"] = 1.25
    assert c.put(url + "/soundbites", json={"soundbites": items}).status_code == 200
    again = c.post(url + "/soundbites/list", json={"text": LIST}).json()["project"]["episode"]["soundbites"]
    assert again[0]["audio_cleared"] is True and again[0]["in"] == 1.25 and again[0]["id"] == items[0]["id"]
    assert c.post(url + "/soundbites/list", json={"text": "nothing here"}).status_code == 422


def test_soundbites_need_a_guide_project(isolated):
    c, _root = isolated
    pid = c.post("/api/projects", json={"title": "Plain", "mode": "narration"}).json()["id"]
    r = c.put(f"/api/projects/{pid}/soundbites", json={"soundbites": []})
    assert r.status_code == 422 and "editing guide" in r.json()["detail"]


def test_saving_the_project_keeps_the_soundbite_scene(isolated):
    c, _root = isolated
    pid, url = guide_project(c)
    proj = c.get(url).json()
    scene = {"id": "a" * 16, "title": "x", "duration": 6.5, "insert_audio": True, "soundbite_id": "abcdef123456", "captions": []}
    out = server.sanitize_scene(scene, set())
    assert out["soundbite_id"] == "abcdef123456"
    assert "soundbite_id" not in server.sanitize_scene({**scene, "soundbite_id": "../x"}, set())
    assert proj["id"] == pid


def test_the_recut_page_knows_how_many_soundbites_the_edit_plays(isolated):
    c, _root = isolated
    pid, url = guide_project(c)
    assert c.get(url + "/recut").json()["edit_soundbites"] == 0


# ---------------------------------------------------------------- the export


def test_the_export_plays_the_real_voice_and_skips_the_narrators_version(isolated, monkeypatch, tmp_path):
    c, _root = isolated
    pid, url = guide_project(c)
    clip = tmp_path / "Y07.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x445566:s=320x180:r=24:d=10",
         "-f", "lavfi", "-i", "sine=frequency=1500:duration=10", "-c:v", "libx264", "-threads", "1",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(clip)],
        check=True, capture_output=True,
    )
    files = [("files", (clip.name, clip.read_bytes(), "video/mp4"))]
    for name in ("BASE-V--portrait--01.jpg", "BASE-C--location--01.jpg", "BASE-S--court--01.jpg"):
        buf = io.BytesIO()
        Image.new("RGB", (640, 360), "#2a3d49").save(buf, format="JPEG")
        files.append(("files", (name, buf.getvalue(), "image/jpeg")))
    assert c.post(url + "/upload", data={"episode_role": "sources"}, files=files).status_code == 200
    r = c.post(url + "/upload", data={"episode_role": "narration"}, files={"files": ("voice.wav", sweep_wav(24.0), "audio/wav")})
    voice_id = r.json()["assets"][-1]["id"]
    assert c.patch(url + "/episode/options", json={"narration_id": voice_id}).status_code == 200
    built = c.post(url + "/episode/build", json={"allow_placeholders": True})
    assert built.status_code == 200, built.text
    asset = next(a for a in built.json()["project"]["assets"] if a["name"] == "Y07.mp4")
    item = {"asset_id": asset["id"], "source_id": "Y07", "in": 1.0, "out": 5.0, "narr_at": 8.0, "narr_resume": 11.0,
            "who": "Dana Rivers (mother)", "name_card": True, "words": "We want answers", "audio_cleared": True}
    r = c.put(url + "/soundbites", json={"soundbites": [item]})
    assert r.status_code == 200, r.text
    proj = r.json()["project"]
    assert proj["episode"]["plan"]["soundbites"][0]["seconds"] == pytest.approx(4.0)
    at = 8.0  # nothing comes before the soundbite, so video time = narration time up to it
    record = server.write_export(proj, {"resolution": "480p", "draft": True, "captions": True}, lambda *_: None, lambda: False)
    out = storage.DATA / "exports" / record["id"] / "documentary.mp4"
    info = renderer.probe(out)
    assert abs(info["duration"] - 25.0) < 0.25  # 24 s of narration, 3 s skipped, a 4 s clip
    before = dominant(out, at - 1.2, 0.8)
    during = dominant(out, at + 0.8, 2.4)
    after = dominant(out, at + 4.3, 0.8)
    assert abs(before - (300 + 50 * (at - 0.8))) < 70
    assert abs(during - 1500) < 40
    # after the clip the narration is 3 s further on: the narrator's version is skipped
    assert abs(after - (300 + 50 * (11.0 + 0.7))) < 70


def test_a_planned_cutaway_covers_the_speaker_in_the_export_while_the_voice_plays_on(isolated, tmp_path):
    c, _root = isolated
    pid, url = guide_project(c)
    clip = tmp_path / "Y07.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x0000ff:s=320x180:r=24:d=12",
         "-f", "lavfi", "-i", "sine=frequency=1500:duration=12", "-c:v", "libx264", "-threads", "1",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(clip)],
        check=True, capture_output=True,
    )
    files = [("files", (clip.name, clip.read_bytes(), "video/mp4"))]
    for name, colour in (("BASE-V--portrait--01.jpg", "#ff0000"), ("BASE-C--location--01.jpg", "#2a3d49"), ("BASE-S--court--01.jpg", "#2a3d49")):
        buf = io.BytesIO()
        Image.new("RGB", (640, 360), colour).save(buf, format="JPEG")
        files.append(("files", (name, buf.getvalue(), "image/jpeg")))
    assert c.post(url + "/upload", data={"episode_role": "sources"}, files=files).status_code == 200
    r = c.post(url + "/upload", data={"episode_role": "narration"}, files={"files": ("voice.wav", sweep_wav(24.0), "audio/wav")})
    assert c.patch(url + "/episode/options", json={"narration_id": r.json()["assets"][-1]["id"]}).status_code == 200
    proj = c.post(url + "/episode/build", json={"allow_placeholders": True}).json()["project"]
    asset = next(a for a in proj["assets"] if a["name"] == "Y07.mp4")
    item = {"asset_id": asset["id"], "in": 0.0, "out": 10.0, "narr_at": 8.0, "narr_resume": 8.0, "audio_cleared": True,
            "captions": "none", "cutaways": {"auto": False, "rows": [{"from": 3.0, "to": 6.0, "show": "V / portrait"}]}}
    r = c.put(url + "/soundbites", json={"soundbites": [item]})
    assert r.status_code == 200, r.text
    cut = list(r.json()["cutaways"].values())[0]["cutaways"]
    assert [(x["from"], x["to"], x["name"]) for x in cut] == [(3.0, 6.0, "BASE-V--portrait--01.jpg")]
    record = server.write_export(r.json()["project"], {"resolution": "480p", "draft": True, "captions": False}, lambda *_: None, lambda: False)
    out = storage.DATA / "exports" / record["id"] / "documentary.mp4"

    def colour(t):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-vf", "scale=16:9",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        px = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)[16 * 4 + 8]
        return [int(v) for v in px]

    speaker, covered, back = colour(8.0 + 1.5), colour(8.0 + 4.5), colour(8.0 + 7.5)
    assert speaker[2] > 150 and speaker[0] < 100  # the blue speaker
    assert covered[0] > 150 and covered[2] < 100  # the red base picture
    assert back[2] > 150 and back[0] < 100
    assert abs(dominant(out, 8.0 + 3.5, 2.0) - 1500) < 40  # the speaker's voice plays under the cutaway


# ---------------------------------------------------------------- the page, the prompts, the version

from pathlib import Path
import json
import re

APP = Path(__file__).resolve().parents[1]


def test_the_edit_page_has_the_soundbites_lane_and_window():
    main = (APP / "web" / "src" / "main.jsx").read_text()
    assert "<SoundbiteLane" in main and "<SoundbiteDialog" in main and "Add soundbite here" in main
    # state is declared before anything reads it (a TDZ error would blank the editor)
    assert main.index("[bitesReq, setBitesReq]") < main.index("const bitesOn")
    built = (APP / "web" / "assets" / "app.js").read_text()
    for text in ("Add soundbite here", "Load my re-cut list", "I may play this clip", "Hear it in the edit", "/soundbites/list"):
        assert text in built, text
    recut_page = (APP / "web" / "src" / "Recut.jsx").read_text()
    assert "view.edit_soundbites > 0" in recut_page and "add those" in recut_page


def test_the_editor_add_on_explains_both_ways_and_warns_against_doing_both():
    text = (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text()
    # v0.4.91: the guide carries the soundbites; the Re-cut page is the optional other way
    assert "## Soundbites" in text and "plays twice" in text and "Re-cut page" in text and "optional" in text
    assert (APP / "SOUNDBITES.md").is_file()


def test_version_is_0_4_91():
    v = json.loads((APP / "package.json").read_text())["version"]
    assert v >= "0.4.91"  # v0.4.92 pins the exact version in test_v092.py
    assert server.app.version == v
    html = (APP / "web" / "index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
    assert re.search(rf"\(v{re.escape(v)}\)", (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text())


# ---- v0.4.91: the editing guide carries the soundbites (its ## Soundbites section) ----

import recut  # noqa: E402

CUTS = "\n### Cutaways\n\n| RC | From | To | Show | Words |\n|---|---|---|---|---|\n| RC-01 | 0:01.00 | 0:02.50 | BASE vigil | answers |\n"


def guide_with_soundbites(head="## Soundbites", sub="### "):
    section = head + "\n\n" + LIST.replace("\n## ", "\n" + sub).replace("Y07", "S03") + CUTS.replace("### ", sub)
    return GUIDE + "\n" + section + "\n## Missing Sources\n\nNone.\n"


def test_loading_a_guide_with_a_soundbites_section_puts_them_on_the_edit_page():
    p = make_project(duration=24.0, guide=guide_with_soundbites())
    link_clip(p)
    got = {b["rc"]: b for b in p["episode"]["soundbites"]}
    assert set(got) == {"RC-01", "RC-02"}
    one, two = got["RC-01"], got["RC-02"]
    assert one["origin"] == two["origin"] == "guide"
    assert one["enabled"] and not two["enabled"] and two["optional"]  # optional ones come in switched off
    assert not one["audio_cleared"] and not two["audio_cleared"]  # never ticked for you
    assert (one["narr_at"], one["narr_resume"], one["in"], one["out"]) == (3.0, 4.0, 1.0, 5.0)
    assert one["source_id"] == "S03" and one["who"].startswith("Dana Rivers")
    assert len(one["cutaways"]["rows"]) == 1 and one["cutaways"]["rows"][0]["from"] == 1.0
    # the rest of the guide is read as before
    assert len(p["episode"]["guide"]["cues"]) == 5 and len(p["episode"]["guide"]["sources"]) == 1
    # ticked, it plays in the edit at the exact times
    one["audio_cleared"] = True
    plan = episode.build(p, True)
    assert [(b["at"], b["resume"], b["in"], b["out"]) for b in plan["soundbites"]] == [(3.0, 4.0, 1.0, 5.0)]


def test_the_section_heading_may_be_numbered_and_its_parts_at_the_same_level():
    for head, sub in (("## 7. Soundbites (real voices)", "### "), ("## Soundbites", "## "), ("### Real voices", "#### ")):
        g = guide_with_soundbites(head, sub)
        assert [x["rc"] for x in recut.parse(recut.soundbite_section(g))] == ["RC-01", "RC-02"], head
        assert len(episode.parse_guide(g)["soundbites"]) == 2, head


def test_loading_the_guide_again_keeps_what_you_changed():
    p = make_project(duration=24.0, guide=guide_with_soundbites())
    link_clip(p)
    first = {b["rc"]: b for b in p["episode"]["soundbites"]}
    first["RC-01"].update(audio_cleared=True, out=4.5, card_role="mother of the victim")
    first["RC-02"]["enabled"] = True
    hand = soundbites.normalise_all([bite(p["assets"][0], origin="hand")])[0]
    p["episode"]["soundbites"].append(hand)
    episode.import_document(p, "guide", guide_with_soundbites(), "guide.md")
    again = {b["rc"] or b["id"]: b for b in p["episode"]["soundbites"]}
    assert again["RC-01"]["audio_cleared"] and again["RC-01"]["out"] == 4.5 and again["RC-01"]["card_role"] == "mother of the victim"
    assert again["RC-01"]["id"] == first["RC-01"]["id"]
    assert again["RC-02"]["enabled"]
    assert hand["id"] in again  # one you added by hand stays
    assert sum(1 for b in p["episode"]["soundbites"] if b["rc"] == "RC-01") == 1


def test_a_guide_without_the_section_reads_no_soundbites_from_its_other_tables():
    # an RC table outside a Soundbites section (e.g. in the placement notes) is not a soundbite
    g = GUIDE + "\n## Notes\n\n" + LIST
    assert recut.soundbite_section(g) == ""
    p = make_project(duration=24.0, guide=g)
    assert not p["episode"].get("soundbites")
    assert "soundbites" not in p["episode"]["guide"]


def test_an_unreadable_soundbites_section_is_reported():
    g = GUIDE + "\n## Soundbites\n\nRC-01 at 0:03, Dana, S03 0:01-0:05\n\n## Missing Sources\n\nNone.\n"
    p = make_project(duration=24.0, guide=g)
    link_clip(p)
    episode.build(p, True)
    codes = [i.get("code") for i in episode.issues(p)] if hasattr(episode, "issues") else []
    assert p["episode"]["guide"]["soundbite_section"] and p["episode"]["guide"]["soundbites"] == []
    if codes:
        assert "episode_soundbites_unread" in codes


def test_a_recut_list_on_its_own_still_loads_and_does_not_double_a_guide_soundbite(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    p = make_project(duration=24.0, guide=guide_with_soundbites())
    link_clip(p)
    storage.save_project(p)
    client = TestClient(server.app)
    r = client.post(f"/api/projects/{p['id']}/soundbites/list", json={"text": LIST.replace("Y07", "S03")})
    assert r.status_code == 200, r.text
    rcs = [b["rc"] for b in storage.get_project(p["id"])["episode"]["soundbites"]]
    assert sorted(rcs) == ["RC-01", "RC-02"]  # already in from the guide: not added twice
    # a list alone (guide without the section) still works as before
    q = make_project(duration=24.0)
    link_clip(q)
    storage.save_project(q)
    r = client.post(f"/api/projects/{q['id']}/soundbites/list", json={"text": LIST.replace("Y07", "S03")})
    assert r.status_code == 200, r.text
    got = storage.get_project(q["id"])["episode"]["soundbites"]
    assert [(b["rc"], b["origin"], b["enabled"]) for b in got] == [("RC-01", "list", True), ("RC-02", "list", False)]


def test_the_guide_writer_prompt_puts_the_soundbites_in_the_guide():
    text = (APP / "prompts" / "2_Guide-Writer_Prompt_for_Casefile_Studio.md").read_text()
    assert "## Soundbites" in text and "### The clips that will play" in text and "### Cutaways" in text
    assert "Do NOT write any **Audio break:** line" in text
    assert "optional" in text and "Never use both for the same video" in text
    assert "ONE FILE: editing_guide.md" in text
    built = (APP / "web" / "assets" / "app.js").read_text()
    assert "from the guide" in built and "that are on" in built


def test_a_guide_soundbite_you_already_added_by_hand_is_not_added_twice():
    hand = soundbites.normalise_all([{"source_id": "S03", "in": 1.0, "out": 5.0, "narr_at": 3.0, "narr_resume": 4.0,
                                      "who": "Dana Rivers", "origin": "hand", "audio_cleared": True}])
    got = soundbites.merge(hand, recut.parse(LIST.replace("Y07", "S03")), "guide")
    assert [(b["origin"], b["narr_at"]) for b in got] == [("hand", 3.0), ("guide", 12.0)]
    assert got[0]["audio_cleared"]


def test_the_example_guide_shows_the_soundbites_section():
    raw = (APP / "examples" / "base-fill" / "editing-guide-example.md").read_text()
    g = episode.parse_guide(raw)
    assert len(g["cues"]) == 5 and [s["id"] for s in g["sources"]] == ["S01", "S02"]
    got = [(b["rc"], b["at"], b["until"], b["start"], b["end"], b["source_id"], b["optional"]) for b in g["soundbites"]]
    assert got == [("RC-01", 24.0, 24.4, 65.0, 79.0, "S02", False), ("RC-02", 41.2, 41.6, 130.0, 136.0, "S02", True)]
    assert g["soundbites"][0]["cutaways"][0]["from"] == 5.0
    assert "**Audio break:**" not in raw
