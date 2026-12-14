"""v0.5.3 source clips: long duration, source audio in the final mix, and local caption UX."""
import subprocess
from pathlib import Path

import pytest

import app as server
import renderer
import storage
import autotiming


def test_direct_clip_duration_uses_the_six_hour_limit():
    long = server.sanitize_scene({"id": "1" * 16, "direct_clip": True, "duration": 1200, "asset_id": "a" * 16}, {"a" * 16})
    scene = server.sanitize_scene({"id": "2" * 16, "duration": 1200, "asset_id": "a" * 16}, {"a" * 16})
    assert long["duration"] == 1200
    assert scene["duration"] == 600
    assert long["direct_clip"] is True and long["clip_volume"] == 1


def test_direct_clip_volume_is_clamped_and_invalid_values_rejected():
    asset_id = "a" * 16
    scene = server.sanitize_scene({"id": "3" * 16, "direct_clip": True, "duration": 4, "asset_id": asset_id, "clip_volume": 9}, {asset_id})
    assert scene["clip_volume"] == 2
    with pytest.raises(server.HTTPException):
        server.sanitize_scene({"direct_clip": True, "duration": 4, "asset_id": asset_id, "clip_volume": "loud"}, {asset_id})


def test_full_quality_export_contains_direct_clip_audio(isolated, tmp_path):
    _, root = isolated
    data = root / "data"
    project_id = storage.uid()
    media_dir = data / "media" / project_id
    media_dir.mkdir(parents=True, exist_ok=True)
    source = media_dir / "synthetic-source.mp4"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=teal:s=320x180:r=24:d=2",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(source),
    ], check=True)
    info = renderer.probe(source)
    asset_id = storage.uid()
    project = {
        "id": project_id,
        "title": "Synthetic direct clip test",
        "assets": [{"id": asset_id, "name": "Synthetic clip", "kind": "video", "path": storage.asset_reference(source),
                    "duration": info["duration"], "has_audio": True, "codec": info["codec"], "width": info["width"], "height": info["height"]}],
        "scenes": [{"id": storage.uid(), "title": "Synthetic clip", "duration": 2, "asset_id": asset_id,
                    "direct_clip": True, "clip_volume": 1, "trim_start": 0, "source_crop_end": 2,
                    "motion": "none", "transition": "none", "transition_duration": 0, "captions": []}],
        "narration_id": None, "music_id": None, "music_volume": 0.12, "captions": False,
        "look": "noir", "aspect": "16:9", "sound": {},
    }
    out = tmp_path / "direct-clip.mp4"
    result = renderer.render(project, {"resolution": "480p", "draft": True, "captions": False}, out, lambda *a: None, lambda: False)
    finished = renderer.probe(out)
    assert result["audio"] is True
    assert finished["has_audio"] is True
    assert finished["audio_duration"] >= 1.9


def test_preview_proxy_preserves_an_audio_track(tmp_path):
    source = tmp_path / "source.mp4"
    proxy = tmp_path / "proxy.mp4"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=navy:s=1920x1080:r=24:d=1",
        "-f", "lavfi", "-i", "sine=frequency=250:sample_rate=48000:duration=1",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(source),
    ], check=True)
    renderer.make_preview_proxy(source, proxy)
    info = renderer.probe(proxy)
    assert info["has_audio"]
    assert info["width"] <= 1280 and info["height"] <= 720


def test_local_caption_endpoint_groups_model_word_timings(isolated, monkeypatch):
    client, root = isolated
    project = storage.new_project("Synthetic clip", "footage", 25)
    media_dir = root / "data" / "media" / project["id"]
    media_dir.mkdir(parents=True, exist_ok=True)
    source = media_dir / "synthetic.mp4"
    source.write_bytes(b"synthetic test file; transcription is stubbed")
    asset = {"id": storage.uid(), "name": "synthetic.mp4", "kind": "video", "has_audio": True,
             "path": storage.asset_reference(source), "duration": 8}
    project["assets"].append(asset)
    storage.save_project(project)
    monkeypatch.setattr(autotiming, "available", lambda: True)
    monkeypatch.setattr(autotiming, "transcribe", lambda *args: [
        {"word": "A", "start": 0.0, "end": 0.2}, {"word": "synthetic", "start": 0.21, "end": 0.7},
        {"word": "caption.", "start": 0.75, "end": 1.1},
    ])
    response = client.post(f"/api/projects/{project['id']}/assets/{asset['id']}/local-captions", json={"model": "base"})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["local"] and payload["model"] == "base"
    assert payload["captions"] == [{"start": 0.0, "end": pytest.approx(1.1), "text": "A synthetic caption."}]
