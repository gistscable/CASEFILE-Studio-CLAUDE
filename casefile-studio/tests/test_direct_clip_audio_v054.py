"""v0.5.4 Raw-footage (direct clip) sound in the export: faster and frame-exact.

* each clip's sound input seeks to its own part of the source (-ss/-t) instead of every clip
  reading and decoding the source from 0:00 to its out point;
* the clips are one lane joined end to end at the picture's frame-rounded scene starts, so the
  sound no longer drifts behind the picture over many clips and a muted clip is silent;
* the browser preview copy of a video is made once at a time, at a lower CPU priority.
"""
import asyncio
import subprocess
import threading
import time

import numpy as np
import pytest

import app as server
import renderer
import storage

FPS = renderer.FPS
RATE = 48000
# (source in-point, scene length, clip volume); None = a photo scene between clips
SPEC = [(12.37, 3.21, 1.0), (101.9, 2.77, 0.0), (None, 1.5, 1.0), (44.444, 4.13, 1.5), (160.01, 2.29, 1.0), (3.3, 1.91, 1.0)]


def pcm(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


@pytest.fixture(scope="module")
def footage():
    folder = storage.ROOT / "qa" / "direct-audio-v054"
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "chirp.mp4"
    if not source.exists():
        # a sound that changes every moment, so any offset or wrong in-point shows
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=180",
            "-f", "lavfi", "-i", "aevalsrc=0.4*sin(2*PI*(200+3*t)*t)|0.4*sin(2*PI*(300+2*t)*t):s=48000:d=180",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-shortest", str(source)], check=True)
        from PIL import Image
        Image.new("RGB", (640, 360), (40, 60, 80)).save(folder / "photo.jpg")
    yield folder
    import shutil
    shutil.rmtree(folder, ignore_errors=True)


def project(folder):
    assets = [
        {"id": "src", "kind": "video", "path": str(folder / "chirp.mp4"), "name": "chirp.mp4", "duration": 180.0,
         "has_audio": True, "codec": "h264", "width": 320, "height": 180},
        {"id": "photo", "kind": "image", "path": str(folder / "photo.jpg"), "name": "photo.jpg", "width": 640, "height": 360},
    ]
    scenes = []
    for i, (start, length, volume) in enumerate(SPEC):
        if start is None:
            scenes.append({"id": f"s{i}", "title": "Photo", "asset_id": "photo", "motion": "none", "duration": length, "captions": []})
        else:
            scenes.append({"id": f"s{i}", "title": f"Clip {i}", "asset_id": "src", "direct_clip": True, "clip_volume": volume,
                           "motion": "none", "duration": length, "trim_start": start, "source_crop_end": start + length,
                           "transition": "none", "transition_duration": 0, "captions": []})
    return {"id": "directaudio00000", "title": "Direct audio", "look": "noir", "assets": assets, "scenes": scenes,
            "narration_id": None, "music_id": None, "music_volume": 0.12, "captions": False, "aspect": "16:9", "sound": {}}


@pytest.fixture(scope="module")
def rendered(footage, tmp_path_factory):
    commands = []
    real = renderer.run

    def spy(cmd, cancelled):
        commands.append([str(x) for x in cmd])
        real(cmd, cancelled)

    renderer.run = spy
    try:
        out = tmp_path_factory.mktemp("direct-audio") / "out.mp4"
        renderer.render(project(footage), {"resolution": "480p", "draft": False, "captions": False}, out,
                        lambda *a: None, lambda: False)
    finally:
        renderer.run = real
    return out, commands


def test_each_clip_reads_only_its_own_part_of_the_source(rendered, footage):
    _, commands = rendered
    final = commands[-1]
    source = str(footage / "chirp.mp4")
    seeks = [final[i - 4] for i, x in enumerate(final) if x == source and final[i - 1] == "-i"]
    assert [round(float(s), 3) for s in seeks] == [round(a, 3) for a, _, _ in SPEC if a is not None]
    graph = final[final.index("-filter_complex") + 1]
    assert "atrim=start=" not in graph and "adelay" not in graph  # no decode from 0:00, no full-length padding
    assert graph.count("concat=") >= 1 and "[directclips]" in graph


def test_clip_sound_matches_the_source_at_the_pictures_frames(rendered, footage):
    out, _ = rendered
    heard, src = pcm(out), pcm(footage / "chirp.mp4")
    at = 0.0
    for start, length, volume in SPEC:
        frames = round(length * FPS) / FPS  # where the picture puts the next scene
        if start is not None:
            got = heard[round(at * RATE):round((at + frames) * RATE)]
            want = src[round(start * RATE):round(start * RATE) + len(got)] * volume
            err = float(np.sqrt(np.mean((got - want) ** 2)))
            assert err < 0.01, (start, err)  # was ~0.3-0.76 (sound ~25-31 ms late) before v0.5.4
            if volume == 0:
                assert float(np.abs(got).max()) < 0.03  # muted means silent (no tail of the clip before)
        at += frames
    assert len(heard) / RATE == pytest.approx(at, abs=0.05)


def test_story_projects_do_not_get_a_clip_lane(footage, tmp_path):
    p = project(footage)
    for s in p["scenes"]:
        s.pop("direct_clip", None)
    commands = []
    real = renderer.run
    renderer.run = lambda cmd, cancelled: (commands.append([str(x) for x in cmd]), real(cmd, cancelled))
    try:
        renderer.render(p, {"resolution": "480p", "draft": True, "captions": False}, tmp_path / "story.mp4",
                        lambda *a: None, lambda: False)
    finally:
        renderer.run = real
    final = commands[-1]
    assert "-ss" not in final[:final.index("-map")]  # only the picture input, as before v0.5.3
    assert "directclips" not in " ".join(final)


def test_one_preview_copy_at_a_time_per_video(isolated, monkeypatch):
    _client, root = isolated
    p = storage.new_project("Proxy lock", "topic", 25)
    media = root / "data" / "media" / p["id"]
    media.mkdir(parents=True, exist_ok=True)
    source = media / "long.mp4"
    source.write_bytes(b"video")
    p["assets"] = [{"id": "vid", "kind": "video", "name": "long.mp4", "path": storage.asset_reference(source), "has_audio": True}]
    storage.save_project(p)
    calls, running, overlap = [], [0], [False]
    guard = threading.Lock()

    def slow_proxy(path, out):
        with guard:
            running[0] += 1
            overlap[0] |= running[0] > 1
        calls.append(out)
        time.sleep(0.3)
        out.write_bytes(b"proxy")
        with guard:
            running[0] -= 1

    monkeypatch.setattr(renderer, "make_preview_proxy", slow_proxy)

    async def both():
        return await asyncio.gather(server.asset_preview_proxy(p["id"], "vid"), server.asset_preview_proxy(p["id"], "vid"))

    first, second = asyncio.run(both())
    assert len(calls) == 1 and not overlap[0]
    assert first["preview_proxy_url"] == second["preview_proxy_url"]


def test_preview_copy_runs_at_lower_priority(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(renderer.subprocess, "run", lambda cmd, **kw: (seen.append(cmd), (tmp_path / "p.tmp.mp4").write_bytes(b"x")))
    renderer.make_preview_proxy(tmp_path / "in.mp4", tmp_path / "p.mp4")
    # v0.5.5 an ffprobe for HDR comes first; the transcode is the command that runs ffmpeg
    seen = [c for c in seen if "ffmpeg" in c]
    if renderer.shutil.which("nice"):
        assert seen[0][:3] == ["nice", "-n", "10"] and seen[0][3] == "ffmpeg"
