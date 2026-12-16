"""v0.6.0 Free edit: its own kind of project with a multitrack timeline and its own export."""
import shutil
import subprocess
import time
from pathlib import Path

import pytest

import freeedit
import storage


def _ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


@pytest.fixture
def media(tmp_path):
    folder = storage.ROOT / "qa" / ("free60-" + tmp_path.name)
    folder.mkdir(parents=True, exist_ok=True)
    _ff("-f", "lavfi", "-i", "color=c=red:s=640x360", "-frames:v", "1", str(folder / "red.png"))
    _ff("-f", "lavfi", "-i", "color=c=lime:s=320x320", "-frames:v", "1", str(folder / "green.png"))
    _ff("-f", "lavfi", "-i", "color=c=blue:s=640x360:r=30:d=6", "-f", "lavfi", "-i", "sine=f=440:d=6",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(folder / "blue.mp4"))
    _ff("-f", "lavfi", "-i", "sine=f=220:d=10", str(folder / "music.mp3"))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


def assets_of(folder):
    return [
        {"id": "red", "kind": "image", "path": str(folder / "red.png"), "name": "red.png", "width": 640, "height": 360},
        {"id": "green", "kind": "image", "path": str(folder / "green.png"), "name": "green.png", "width": 320, "height": 320},
        {"id": "blue", "kind": "video", "path": str(folder / "blue.mp4"), "name": "blue.mp4", "duration": 6.0,
         "width": 640, "height": 360, "has_audio": True, "has_video": True},
        {"id": "music", "kind": "audio", "path": str(folder / "music.mp3"), "name": "music.mp3", "duration": 10.0, "has_audio": True},
    ]


TRACKS = [{"id": "T", "kind": "video", "name": "Text"}, {"id": "P", "kind": "video", "name": "PiP"},
          {"id": "V", "kind": "video", "name": "Main"}, {"id": "A", "kind": "audio", "name": "Music"}]


def project_of(folder, clips, tracks=TRACKS, background="#202020", **extra):
    assets = assets_of(folder)
    p = {"id": "free60", "title": "Free", "mode": "free", "assets": assets, "look": "natural", "aspect": "16:9"}
    p["timeline"] = freeedit.normalise({"tracks": tracks, "clips": clips, "background": background}, assets)
    p.update(extra)
    return p


def render(p, tmp_path, **options):
    out = tmp_path / "free.mp4"
    opts = {"resolution": "480p", "draft": False, "fps": 24}
    opts.update(options)
    info = freeedit.render(p, opts, out, lambda *a, **k: None, lambda: False)
    return out, info


def pixel(path, t, x, y):
    """(r, g, b) of the export at `t` seconds, at fractions x, y of the frame."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(path), "-frames:v", "1", "-vf", "scale=160:90",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    i = (int(y * 89) * 160 + int(x * 159)) * 3
    return tuple(raw[i:i + 3])


def near(rgb, want, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(rgb, want))


def loudness(path, start, length):
    r = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{start}", "-t", f"{length}", "-i", str(path), "-vn", "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True)
    line = next(x for x in r.stderr.splitlines() if "mean_volume" in x)
    return float(line.split("mean_volume:")[1].split("dB")[0])


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,nb_frames,width,height,duration", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    import json
    return {s["codec_type"]: s for s in json.loads(r.stdout)["streams"]}


# ------------------------------------------------------------------ the timeline's rules

def test_normalise_clamps_and_checks(media):
    assets = assets_of(media)
    tl = freeedit.normalise({"tracks": TRACKS, "clips": [
        {"id": "b", "track": "V", "asset_id": "blue", "start": -3, "dur": 99, "in": 2, "speed": 9, "volume": 7,
         "transform": {"scale": 50, "rotation": 999, "opacity": 3, "fit": "weird"}, "grade": {"exposure": 20}},
        {"id": "a", "track": "A", "asset_id": "blue", "start": 1, "dur": 2},
        {"id": "t", "track": "T", "type": "text", "text": "x" * 900, "style": {"font": "nope", "size": 9, "color": "red"}},
    ]}, assets)
    b = next(c for c in tl["clips"] if c["id"] == "b")
    assert b["start"] == 0 and b["speed"] == 4 and b["volume"] == 2
    assert b["dur"] == pytest.approx((6 - 2) / 4), "cannot play past the end of the file"
    assert b["transform"]["scale"] == 5 and b["transform"]["rotation"] == 360 and b["transform"]["opacity"] == 1
    assert b["transform"]["fit"] == "contain"
    assert b["grade"]["exposure"] == 20
    a = next(c for c in tl["clips"] if c["id"] == "a")
    assert "transform" not in a, "a video's sound on an audio track has no picture settings"
    t = next(c for c in tl["clips"] if c["id"] == "t")
    assert len(t["text"]) == 500 and t["style"]["font"] == "inter" and t["style"]["size"] == 0.4 and t["style"]["color"] == "#ffffff"
    assert [c["id"] for c in tl["clips"]] == ["b", "t", "a"], "sorted by start"
    bad = [
        {"tracks": TRACKS, "clips": [{"id": "x", "track": "nope", "asset_id": "red"}]},
        {"tracks": TRACKS, "clips": [{"id": "x", "track": "A", "asset_id": "red"}]},
        {"tracks": TRACKS, "clips": [{"id": "x", "track": "A", "type": "text", "text": "hi"}]},
        {"tracks": TRACKS, "clips": [{"id": "x", "track": "V", "asset_id": "music"}]},
        {"tracks": TRACKS, "clips": [{"id": "x", "track": "V", "asset_id": "gone"}]},
        {"tracks": TRACKS, "clips": [{"id": "x", "track": "V", "asset_id": "red"}, {"id": "x", "track": "P", "asset_id": "red"}]},
        {"tracks": [], "clips": []},
        {"tracks": [{"id": "bad id!", "kind": "video"}], "clips": []},
    ]
    for tl in bad:
        with pytest.raises(ValueError):
            freeedit.normalise(tl, assets)


# ------------------------------------------------------------------ the export

def test_layers_gaps_text_and_fades(media, tmp_path):
    p = project_of(media, [
        {"id": "c1", "track": "V", "asset_id": "red", "start": 0, "dur": 3},
        {"id": "c2", "track": "V", "asset_id": "blue", "start": 4, "dur": 6, "in": 0.5, "pic_in": 1.0},
        {"id": "c3", "track": "P", "asset_id": "green", "start": 1, "dur": 11, "pic_out": 1,
         "transform": {"x": 0.3, "y": -0.25, "scale": 0.4, "rotation": 15, "opacity": 0.8}},
        {"id": "c5", "track": "T", "type": "text", "text": "Hello", "start": 0.5, "dur": 5,
         "style": {"bg": "#000000", "bg_opacity": 1, "size": 0.2}, "transform": {"y": 0.3}},
        {"id": "c6", "track": "A", "asset_id": "music", "start": 2, "dur": 8},
    ])
    out, info = render(p, tmp_path)
    s = probe(out)
    assert s["video"]["width"] == 854 and s["video"]["height"] == 480
    assert int(s["video"]["nb_frames"]) == 12 * 24, "the last clip (the PiP, 1 + 11 s) decides the length"
    assert info["duration"] == pytest.approx(12.0)
    assert info["free_edit"] and info["audio"]
    assert near(pixel(out, 0.2, 0.2, 0.5), (255, 0, 0)), "the main picture"
    assert near(pixel(out, 3.5, 0.2, 0.5), (32, 32, 32)), "a gap shows the background colour"
    assert near(pixel(out, 2, 0.8, 0.25), (int(0.8 * 0 + 0.2 * 255), 204, 0), 45), "the PiP on top, at 80%"
    row = [pixel(out, 2, x / 40, 0.8) for x in range(12, 29)]
    assert any(near(c, (0, 0, 0), 30) for c in row) and any(near(c, (255, 255, 255), 30) for c in row), \
        "the text, white on its black box, on the top layer"
    assert near(pixel(out, 2, 0.05, 0.8), (255, 0, 0)), "the box only as wide as the words"
    assert near(pixel(out, 8, 0.2, 0.5), (0, 0, 255), 45), "the video"
    half = pixel(out, 4.5, 0.2, 0.5)
    assert 60 < half[2] < 200, f"the video fading in over the background: {half}"
    late = pixel(out, 11.5, 0.8, 0.25)
    assert late[1] < 160, f"the PiP fading out: {late}"
    assert near(pixel(out, 11.9, 0.2, 0.5), (32, 32, 32))


def test_hidden_and_muted_tracks(media, tmp_path):
    tracks = [{"id": "P", "kind": "video", "name": "PiP", "hidden": True}, {"id": "V", "kind": "video", "name": "Main"},
              {"id": "A", "kind": "audio", "name": "Music", "muted": True}]
    p = project_of(media, [
        {"id": "v", "track": "V", "asset_id": "blue", "start": 0, "dur": 3, "muted": True},
        {"id": "p", "track": "P", "asset_id": "red", "start": 0, "dur": 3},
        {"id": "m", "track": "A", "asset_id": "music", "start": 0, "dur": 3},
    ], tracks=tracks)
    out, info = render(p, tmp_path)
    assert near(pixel(out, 1, 0.5, 0.5), (0, 0, 255), 45), "the hidden red layer is not drawn"
    assert not info["audio"]
    assert loudness(out, 0, 3) < -80, "silent: the music track is muted and so is the video clip"
    # unmuted: the sound is there
    p["timeline"]["tracks"][2].pop("muted")
    out2, info2 = render(p, tmp_path)
    assert info2["audio"] and loudness(out2, 0.5, 2) > -40


def test_speed_and_parts_join_frame_exact(media, tmp_path, monkeypatch):
    monkeypatch.setattr(freeedit, "CHUNK", 1.0)  # many parts: every boundary must join cleanly
    p = project_of(media, [
        {"id": "v", "track": "V", "asset_id": "blue", "start": 0.3, "dur": 2.4, "speed": 2, "pic_in": 0.7, "pic_out": 0.7,
         "volume": 0.5, "fade_in": 0.5, "fade_out": 0.5},
        {"id": "r", "track": "P", "asset_id": "red", "start": 0.5, "dur": 2.0, "pic_in": 1.5,
         "transform": {"scale": 0.3}},
    ])
    out, info = render(p, tmp_path, fps=30)
    s = probe(out)
    assert int(s["video"]["nb_frames"]) == round(2.7 * 30)
    assert float(s["audio"]["duration"]) == pytest.approx(2.7, abs=0.03)
    assert info["fps"] == 30
    # the fade-in of the small red picture crosses part boundaries: brighter later, never jumping back
    reds = [pixel(out, t, 0.5, 0.5)[0] for t in (0.8, 1.2, 1.6, 1.9)]
    assert reds == sorted(reds) and reds[-1] > reds[0] + 60, reds


def test_empty_timeline_cannot_export(media, tmp_path):
    p = project_of(media, [])
    with pytest.raises(ValueError, match="empty"):
        render(p, tmp_path)


def test_more_sounds_than_one_mix_batch(media, tmp_path, monkeypatch):
    monkeypatch.setattr(freeedit, "MIX_BATCH", 3)
    clips = [{"id": f"m{i}", "track": "A", "asset_id": "music", "start": i * 0.4, "dur": 0.4} for i in range(8)]
    clips.append({"id": "v", "track": "V", "asset_id": "red", "start": 0, "dur": 3.2})
    p = project_of(media, clips)
    steps = freeedit.sound_steps(p, 3.2, tmp_path)
    assert len(steps) == 3 + 1, "8 sounds in batches of 3: three mixes, then the final mix of those three"
    out, info = render(p, tmp_path)
    assert loudness(out, 0, 3.2) > -40


# ------------------------------------------------------------------ the API

def wait(client, pid, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        jobs = client.get(f"/api/projects/{pid}/jobs").json()
        if jobs and jobs[0]["status"] not in ("queued", "running"):
            return jobs[0]
        time.sleep(0.3)
    raise AssertionError("job did not finish")


def upload(client, pid, folder, *names):
    files = [("files", (n, (folder / n).read_bytes())) for n in names]
    r = client.post(f"/api/projects/{pid}/upload", files=files)
    assert r.status_code == 200, r.text
    return r.json()


def test_free_project_api_end_to_end(isolated, media):
    client, root = isolated
    p = client.post("/api/projects", json={"mode": "free", "title": ""}).json()
    assert p["mode"] == "free" and p["title"] == "Untitled edit"
    assert [t["kind"] for t in p["timeline"]["tracks"]] == ["video", "audio"]
    v, a = (t["id"] for t in p["timeline"]["tracks"])
    # an empty timeline: a clear message, no job
    r = client.post(f"/api/projects/{p['id']}/render", json={"resolution": "480p"})
    assert r.status_code == 400 and "empty" in r.json()["detail"]
    # documents are not imported into a free edit
    r = client.post(f"/api/projects/{p['id']}/upload", files=[("files", ("script.md", b"# Hi"))])
    assert r.status_code == 422
    p = upload(client, p["id"], media, "red.png", "blue.mp4", "music.mp3")
    ids = {x["name"]: x["id"] for x in p["assets"]}
    tl = {"tracks": p["timeline"]["tracks"], "background": "#000000", "clips": [
        {"id": "c1", "track": v, "asset_id": ids["red.png"], "start": 0, "dur": 1.5},
        {"id": "c2", "track": v, "asset_id": ids["blue.mp4"], "start": 1.5, "dur": 1.5},
        {"id": "c3", "track": a, "asset_id": ids["music.mp3"], "start": 0, "dur": 3, "volume": 0.4},
    ]}
    r = client.patch(f"/api/projects/{p['id']}", json={"timeline": tl, "grade": {"saturation": 20}})
    assert r.status_code == 200, r.text
    assert len(r.json()["timeline"]["clips"]) == 3
    assert r.json()["history"]["undo"], "a timeline edit can be undone"
    # bad timelines are refused with a reason
    r = client.patch(f"/api/projects/{p['id']}", json={"timeline": {**tl, "clips": [{"id": "x", "track": a, "asset_id": ids["red.png"]}]}})
    assert r.status_code == 422 and "audio track" in r.json()["detail"]
    # no sign-off, narration or preflight: it renders
    r = client.post(f"/api/projects/{p['id']}/render", json={"resolution": "480p", "fps": 25, "quality": "standard"})
    assert r.status_code == 200, r.text
    job = wait(client, p["id"])
    assert job["status"] == "done", job
    rec = job["result"]
    assert rec["free_edit"] and rec["duration"] == pytest.approx(3.0) and rec["fps"] == 25
    folder = root / "data" / "exports" / rec["id"]
    assert sorted(x.name for x in folder.iterdir()) == ["documentary.mp4", "project.json", "render-report.txt"]
    d = client.get(f"/api/projects/{p['id']}/exports/{rec['id']}/download")
    assert d.status_code == 200 and d.headers["content-type"] == "video/mp4"
    # the start page lists it as a free edit, with its length and clips
    home = next(x for x in client.get("/api/home").json()["projects"] if x["id"] == p["id"])
    assert home["free"] and home["duration"] == pytest.approx(3.0) and home["scenes"] == 3
    # the colour grade's exact frame of a clip
    f = client.get(f"/api/projects/{p['id']}/clips/c2/frame.jpg?t=0.5&w=320")
    assert f.status_code == 200 and f.content[:2] == b"\xff\xd8"
    assert client.get(f"/api/projects/{p['id']}/clips/nope/frame.jpg").status_code == 422
    # undo the timeline edit, redo it
    u = client.post(f"/api/projects/{p['id']}/undo").json()
    assert u["timeline"]["clips"] == [] and "grade" not in u
    r2 = client.post(f"/api/projects/{p['id']}/redo").json()
    assert len(r2["timeline"]["clips"]) == 3 and r2["grade"]["saturation"] == 20
    # deleting a file removes its clips
    after = client.delete(f"/api/projects/{p['id']}/assets/{ids['music.mp3']}").json()
    assert [c["id"] for c in after["timeline"]["clips"]] == ["c1", "c2"]


def test_guided_projects_have_no_timeline_field(isolated):
    client, _ = isolated
    p = client.post("/api/projects", json={"title": "Case", "mode": "script"}).json()
    assert "timeline" not in p and p["mode"] == "script"
    r = client.patch(f"/api/projects/{p['id']}", json={"timeline": {"tracks": [{"id": "V", "kind": "video"}], "clips": []}})
    assert r.status_code == 422
