"""Timed captions and narration-script wording on raw-footage Edit clips."""
import pytest

import app as server
import autotiming
import storage
import motion


def _project_with_clip(root):
    project = storage.new_project("Caption integration", "footage", 25)
    media = root / "data" / "media" / project["id"]
    media.mkdir(parents=True, exist_ok=True)
    source = media / "clip.mp4"
    source.write_bytes(b"stub media")
    asset = {"id": storage.uid(), "name": "clip.mp4", "kind": "video", "has_audio": True,
             "path": storage.asset_reference(source), "duration": 8}
    scene = {"id": storage.uid(), "title": "Clip", "duration": 4, "asset_id": asset["id"],
             "direct_clip": True, "trim_start": 2, "captions": []}
    project["assets"].append(asset)
    project["scenes"] = [scene]
    project["script"] = "The witness arrived."
    storage.save_project(project)
    return project, asset, scene


def test_local_transcription_can_align_script_and_clip_window(isolated, monkeypatch):
    client, root = isolated
    project, asset, scene = _project_with_clip(root)
    monkeypatch.setattr(autotiming, "available", lambda: True)
    monkeypatch.setattr(autotiming, "transcribe", lambda *args: [
        {"word": "The", "start": 1.0, "end": 1.2},
        {"word": "witness", "start": 2.2, "end": 2.8},
        {"word": "arrived.", "start": 3.0, "end": 3.6},
        {"word": "later", "start": 6.5, "end": 7.0},
    ])
    response = client.post(f"/api/projects/{project['id']}/assets/{asset['id']}/local-captions",
                           json={"model": "base", "scene_id": scene["id"], "use_script": True})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["script_aligned"] is True
    assert payload["script_text"] == "witness arrived."
    assert payload["captions"][0]["start"] == pytest.approx(0.2)
    assert payload["captions"][0]["end"] == pytest.approx(1.6)
    assert payload["captions"][0]["text"] == "witness arrived."
    assert "00:00:00,200 -->" in payload["srt"]


def test_narration_audio_is_a_supported_whisper_source_and_uses_scene_offset(isolated, monkeypatch):
    client, root = isolated
    project, _asset, scene = _project_with_clip(root)
    narration_path = root / "data" / "media" / project["id"] / "narration.wav"
    narration_path.write_bytes(b"stub narration")
    narration = {"id": storage.uid(), "name": "narration.wav", "kind": "audio", "has_audio": True,
                 "path": storage.asset_reference(narration_path), "duration": 12}
    project["assets"].append(narration)
    project["narration_id"] = narration["id"]
    project["scenes"].append({**scene, "id": storage.uid(), "duration": 4, "trim_start": 0})
    storage.save_project(project)
    target = project["scenes"][1]
    monkeypatch.setattr(autotiming, "available", lambda: True)
    monkeypatch.setattr(autotiming, "transcribe", lambda *args: [
        {"word": "The", "start": 4.2, "end": 4.4}, {"word": "witness", "start": 4.5, "end": 5.0},
    ])
    response = client.post(f"/api/projects/{project['id']}/assets/{narration['id']}/local-captions",
                           json={"model": "base", "scene_id": target["id"]})
    assert response.status_code == 200, response.text
    assert response.json()["captions"] == [{"start": 0.2, "end": 1.0, "text": "The witness"}]


def test_import_srt_into_direct_clip_and_apply_script_wording(isolated, monkeypatch):
    client, root = isolated
    project, _asset, scene = _project_with_clip(root)
    srt = "1\n00:00:02,000 --> 00:00:03,500\nThe witness arrived.\n"
    response = client.post(f"/api/projects/{project['id']}/scenes/{scene['id']}/captions/import-srt",
                           json={"srt": srt, "use_script": True})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["script_aligned"] is True
    assert payload["captions"] == [{"start": 0.0, "end": 1.5, "text": "The witness arrived."}]
    assert payload["direct_script"] == "The witness arrived."
    assert "00:00:00,000 -->" in payload["srt"]


def test_script_aligned_clip_captions_are_used_as_edit_word_clock():
    project = {"scenes": [{"direct_clip": True, "duration": 4, "direct_script": "original long script",
                           "captions": [{"start": 1, "end": 2, "text": "Corrected caption."}]}]}
    words = motion.timeline_words(project)
    assert [word["w"] for word in words] == ["Corrected", "caption."]
    assert words[0]["t"] == 1
    assert words[-1]["e"] == 2


def test_direct_script_is_preserved_by_scene_sanitizer():
    scene = server.sanitize_scene({"id": "a" * 16, "direct_clip": True, "duration": 4,
                                   "asset_id": "b" * 16, "direct_script": "The witness arrived."}, {"b" * 16})
    assert scene["direct_script"] == "The witness arrived."
