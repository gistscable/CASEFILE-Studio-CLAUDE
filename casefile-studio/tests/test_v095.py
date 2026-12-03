"""v0.4.95 No maximum soundbite length.

- The 90-second clip limit and the 2-minute narration-skip limit are gone everywhere (engine,
  Edit page, Re-cut page, scene save). A long court proceeding or ceremony plays whole.
- Still enforced: at least half a second, inside its file, inside the narration recording.
- The prompts carry the soundbite selection rule: chosen for meaning, never for length.
Synthetic, fictional material only.
"""

import json
import subprocess
from pathlib import Path

import pytest

import app as server
import casedesk
import episode
import renderer
import soundbites
from test_basefill import add_asset, link_clip, make_project

APP = Path(__file__).resolve().parents[1]


def clip_asset(seconds):
    return {"id": "a1", "kind": "video", "has_audio": True, "duration": seconds}


# ------------------------------------------------------------------ the engine


@pytest.mark.parametrize("length", [90.5, 300.0, 480.0, 3600.0])
def test_a_long_clip_is_accepted(length):
    bite = {"in": 5.0, "out": 5.0 + length}
    assert soundbites.window_error(clip_asset(length + 10), bite) is None


def test_the_remaining_limits_still_hold():
    assert "half a second" in soundbites.window_error(clip_asset(60), {"in": 5.0, "out": 5.2})
    assert "past the end" in soundbites.window_error(clip_asset(60), {"in": 5.0, "out": 70.0})
    assert not hasattr(soundbites, "MAX_CLIP") and not hasattr(soundbites, "MAX_SKIP")


def test_an_eight_minute_proceeding_plays_whole_in_the_edit():
    p = make_project(duration=24.0)
    link_clip(p)
    clip = add_asset(p, "Y09 sentencing.mp4", "video", 600)
    p["episode"]["soundbites"] = soundbites.normalise_all([{
        "asset_id": clip["id"], "in": 20.0, "out": 500.0, "narr_at": 8.0, "narr_resume": 11.0,
        "who": "Judge Ana Ortega (judge)", "words": "The court will now pass sentence",
        "audio_cleared": True}])
    plan = episode.build(p, True)
    sb = [s for s in p["scenes"] if s.get("soundbite_id")]
    assert len(sb) == 1 and sb[0]["duration"] == pytest.approx(480.0)
    assert not plan.get("soundbites_skipped")
    assert plan["total_duration"] == pytest.approx(24.0 - 3.0 + 480.0)


def test_the_whole_narration_can_be_skipped_by_one_soundbite():
    p = make_project(duration=24.0)
    link_clip(p)
    clip = add_asset(p, "Y09 sentencing.mp4", "video", 600)
    p["episode"]["soundbites"] = soundbites.normalise_all([{
        "asset_id": clip["id"], "in": 20.0, "out": 200.0, "narr_at": 2.0, "narr_resume": 22.0,
        "who": "Judge Ana Ortega (judge)", "audio_cleared": True}])
    plan = episode.build(p, True)
    assert not plan.get("soundbites_skipped")
    assert plan["narration_skipped_seconds"] == pytest.approx(20.0)


def test_retiming_for_a_new_voice_does_not_cap_the_skip():
    source = Path(soundbites.__file__).read_text()
    assert "MAX_SKIP" not in source and "MAX_CLIP" not in source
    assert "longer than 90" not in source and "minutes of narration" not in source


def test_the_recut_check_has_no_length_limit():
    source = (APP / "recut.py").read_text()
    assert "90 seconds" not in source and "2 minutes of narration" not in source


# ------------------------------------------------------------------ scene save


def test_a_soundbite_scene_keeps_its_full_length_when_saved():
    long = server.sanitize_scene({"duration": 2 * 3600, "audio_duration": 2 * 3600, "insert_audio": True,
                                  "captions": [{"start": i, "end": i + 1, "text": "words"} for i in range(900)]}, set())
    assert long["duration"] == 7200 and long["audio_duration"] == 7200
    assert len(long["captions"]) == 900
    plain = server.sanitize_scene({"duration": 2 * 3600}, set())
    assert plain["duration"] == 600


def test_the_edit_page_has_no_soundbite_cap():
    edit = (APP / "web" / "src" / "soundbiteEdit.js").read_text()
    assert "MAX_CLIP" not in edit and "MAX_SKIP" not in edit
    page = (APP / "web" / "src" / "Soundbites.jsx").read_text()
    assert "90 s" not in page and "90 seconds" not in page
    main = (APP / "web" / "src" / "main.jsx").read_text()
    assert "function sceneMax(scene)" in main and "Math.min(600," not in main and 'max="600"' not in main


# ------------------------------------------------------------------ rendering


def test_a_long_soundbite_renders_its_full_length(tmp_path, monkeypatch):
    monkeypatch.setattr(renderer, "DATA", tmp_path)
    src = tmp_path / "long.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=130",
                    "-ar", "48000", str(src)], check=True)
    scene = {"insert_audio": True, "trim_start": 5.0, "duration": 120.0, "audio_duration": 120.0}
    path, cmd = renderer.soundbite_job(scene, src)
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(path) if c == "{OUT}" else c for c in cmd], check=True)
    seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(path)], capture_output=True, text=True).stdout)
    assert seconds == pytest.approx(120.0, abs=0.05)


# ------------------------------------------------------------------ the case desk


def test_the_split_is_a_target_not_a_ceiling():
    source = Path(casedesk.__file__).read_text()
    assert "drop the weakest" not in source
    assert "seconds of narration" in source


# ------------------------------------------------------------------ the prompts


RULE = "Do not select a passage merely for duration or because it sounds dramatic."


def test_the_selection_rule_is_in_the_prompts():
    script = (APP / "prompts" / "1_Script_Workflow_Prompts_A_B_and_C.md").read_text()
    assert RULE in script and "5–8 minutes or longer" in script and "never a ceiling" in script
    gate = (APP / "prompts" / "0_Gate_Reviewer_Prompt.md").read_text()
    assert "NEVER flag a soundbite for being long" in gate and "never for duration or drama alone" in gate
    guide = (APP / "prompts" / "2_Guide-Writer_Prompt_for_Casefile_Studio.md").read_text()
    assert "no maximum soundbite length" in guide
    docs = (APP / "SOUNDBITES.md").read_text()
    assert "at most 90 seconds" not in docs and "There is no maximum" in docs


def test_the_add_on_names_this_version():
    first = (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text().splitlines()[0]
    assert "(v0.4.95)" in first


def test_version_is_0_4_95():
    v = json.loads((APP / "package.json").read_text())["version"]
    assert v == "0.4.95" and server.app.version == v
    assert "?v=0.4.95" in (APP / "web" / "index.html").read_text()
