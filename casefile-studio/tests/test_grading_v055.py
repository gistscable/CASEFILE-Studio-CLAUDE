"""v0.5.5 Quality and colour grading.

* colour grading: sliders and an imported .cube LUT, for the whole video and for one clip; the
  export applies them as one baked LUT (photos once, before their movement; video every frame,
  with a 1-D table + saturation when that is exact, which is ~3x faster than a 3-D cube);
* HDR footage (PQ / HLG, e.g. iPhone HDR) is tone-mapped to normal colour; it was flat and grey;
* an optional export frame rate (25/30/50/60; the timeline keeps its 24 fps grid) and an optional
  high-quality encode;
* new projects start with the Natural look (the Documentary look took 28% of the colour away);
* narration + direct-clip sound kept its last ~3 s (amix ended with the loudnorm input);
* a project that uses none of this renders exactly as before (the same FFmpeg commands).
"""
import io
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app as server
import grading
import niches
import renderer
import storage

FPS = renderer.FPS
GRADE = {"exposure": 25, "contrast": 35, "highlights": -30, "shadows": 25, "temperature": 30, "tint": -15, "saturation": 20}


# ---------------------------------------------------------------- maths and data


def test_a_neutral_grade_is_nothing():
    assert grading.normalise(None) is None
    assert grading.normalise({"exposure": 0, "lut_strength": 100}) is None
    assert grading.normalise({"lut": "abcdefabcdef", "lut_strength": 0}) is None
    g = grading.normalise({"exposure": "500", "saturation": -12.6, "sharpness": -5, "lut": "nope"})
    assert g["exposure"] == 100 and g["saturation"] == -13 and g["sharpness"] == 0 and g["lut"] is None


def test_a_lut_must_belong_to_the_project():
    assert grading.normalise({"lut": "abcdefabcdef"}, {"123412341234"}) is None
    assert grading.normalise({"lut": "abcdefabcdef"}, {"abcdefabcdef"})["lut"] == "abcdefabcdef"


def test_identity_bakes_to_identity_and_cube_round_trips():
    table = grading.grid(9)
    assert np.abs(grading.bake([], {}, 9) - table).max() == 0
    back = grading.parse_cube(grading.cube_text(table))
    assert np.abs(back - table).max() < 1e-6
    # an asymmetric cube survives (red-fastest order in the file)
    skew = table.copy()
    skew[..., 0] = table[..., 0] ** 2
    skew[..., 2] = 1 - table[..., 2]
    assert np.abs(grading.parse_cube(grading.cube_text(skew)) - skew).max() < 1e-6


def test_cube_parser_accepts_1d_and_domains_and_explains_bad_files():
    one = "LUT_1D_SIZE 3\n0 0 0\n0.25 0.5 0.75\n1 1 1\n"
    t = grading.parse_cube(one)
    assert t.shape == (grading.LUT_SIZE,) * 3 + (3,)
    mid = grading.sample_lut(t, np.array([[0.5, 0.5, 0.5]]))[0]
    assert np.allclose(mid, [0.25, 0.5, 0.75], atol=1e-3)
    scaled = "DOMAIN_MIN 0 0 0\nDOMAIN_MAX 2 2 2\nLUT_3D_SIZE 2\n" + "\n".join(
        f"{r * 2} {g * 2} {b * 2}" for b in (0, 1) for g in (0, 1) for r in (0, 1))
    assert np.allclose(grading.parse_cube(scaled), grading.grid(2))
    with pytest.raises(ValueError, match="LUT_3D_SIZE 3"):
        grading.parse_cube("LUT_3D_SIZE 3\n0 0 0\n")
    with pytest.raises(ValueError, match="does not look like a .cube"):
        grading.parse_cube("hello world\n")
    with pytest.raises(ValueError, match="no LUT_3D_SIZE"):
        grading.parse_cube("0 0 0\n1 1 1\n")


def test_saturation_minus_100_is_black_and_white_and_temperature_warms():
    grey = grading.apply_sliders(np.array([[0.9, 0.2, 0.1]]), {"saturation": -100})[0]
    assert np.ptp(grey) < 1e-9
    warm = grading.apply_sliders(np.array([[0.5, 0.5, 0.5]]), {"temperature": 60})[0]
    assert warm[0] > 0.5 > warm[2]


def test_fast_plan_only_when_exact():
    assert grading.fast_plan([GRADE]) is not None
    assert grading.fast_plan([{"vibrance": 30}]) is None
    assert grading.fast_plan([{"lut": "abcdefabcdef", "lut_strength": 50}]) is None
    # a curve after a saturation change cannot be one curve then one saturation
    assert grading.fast_plan([{"saturation": 20}, {"exposure": 10}]) is None
    curves, k = grading.fast_plan([{"exposure": 10}, {"saturation": 20}])
    assert k == pytest.approx(1.2) and curves.shape == (grading.LUT1D_SIZE, 3)


# ---------------------------------------------------------------- export filters


@pytest.fixture
def media(tmp_path, monkeypatch):
    folder = storage.DATA / "media" / ("grade55-" + tmp_path.name)
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "gradients=s=640x360:c0=orange:c1=navy:c2=green:c3=pink:nb_colors=4:speed=0.00001",
                    "-frames:v", "1", str(folder / "colour.png")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=4", "-f", "lavfi",
                    "-i", "sine=d=4", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-shortest", str(folder / "clip.mp4")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=9", "-c:a", "libmp3lame",
                    str(folder / "voice.mp3")], check=True)
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


def make_project(folder, **extra):
    assets = [
        {"id": "photo", "kind": "image", "path": str(folder / "colour.png"), "name": "colour.png", "width": 640, "height": 360},
        {"id": "clip", "kind": "video", "path": str(folder / "clip.mp4"), "name": "clip.mp4", "duration": 4.0,
         "width": 640, "height": 360, "has_audio": True, "has_video": True, "codec": "h264"},
        {"id": "voice", "kind": "audio", "path": str(folder / "voice.mp3"), "name": "voice.mp3", "duration": 9.0, "has_audio": True},
    ]
    scenes = [
        {"id": "a" * 16, "title": "", "narration": "One.", "duration": 2.53, "asset_id": "photo", "motion": "slow-zoom", "show_title": False},
        {"id": "b" * 16, "title": "", "narration": "Two.", "duration": 3.1, "asset_id": "clip", "trim_start": 0.5,
         "transition": "fade", "transition_duration": 0.5, "show_title": False},
        {"id": "c" * 16, "title": "", "narration": "Three.", "duration": 2.27, "asset_id": "clip", "trim_start": 0.2, "show_title": False},
    ]
    p = {"id": "grade55", "title": "Grade", "scenes": scenes, "assets": assets, "narration_id": "voice",
         "look": "natural", "captions": False, "aspect": "16:9"}
    p.update(extra)
    return p


def capture(monkeypatch):
    """Run render() and keep every FFmpeg command."""
    seen = []
    real = subprocess.run

    def spy(cmd, *a, **k):
        if isinstance(cmd, list) and cmd and cmd[0] == "ffmpeg":
            seen.append([str(x) for x in cmd])
        return real(cmd, *a, **k)

    monkeypatch.setattr(subprocess, "run", spy)
    monkeypatch.setenv("CASEFILE_RENDER_JOBS", "1")
    real_scenes = renderer.run_scenes

    def scenes_spy(steps, *a, **k):
        for step in steps:
            for cmd in step:
                seen.append([str(x) for x in cmd])
        return real_scenes(steps, *a, **k)

    monkeypatch.setattr(renderer, "run_scenes", scenes_spy)
    return seen


def scene_cmds(seen):
    found = [c for c in seen if "-video_track_timescale" in c]
    assert found, "no scene commands captured"
    return found


def graph(cmd):
    return cmd[cmd.index("-filter_complex") + 1]


def do_render(project, tmp_path, **options):
    out = tmp_path / "out.mp4"
    opts = {"resolution": "480p", "draft": False, "captions": False}
    opts.update(options)
    info = renderer.render(project, opts, out, lambda *a, **k: None, lambda: False)
    return out, info


def test_without_a_grade_nothing_is_added(media, tmp_path, monkeypatch):
    seen = capture(monkeypatch)
    do_render(make_project(media), tmp_path)
    for cmd in scene_cmds(seen):
        g = graph(cmd)
        assert "lut3d" not in g and "lut1d" not in g and "unsharp" not in g and "zscale" not in g
        assert cmd[cmd.index("-video_track_timescale") + 1] == "12288"
        assert cmd[cmd.index("-r") + 1] == "24"
        assert cmd[cmd.index("-c:v") + 1:cmd.index("-c:v") + 7] == ["libx264", "-preset", "veryfast", "-crf", "20", "-threads"]
        assert "-color_primaries" not in cmd


def test_grade_runs_once_on_a_photo_and_on_every_frame_of_a_video(media, tmp_path, monkeypatch):
    seen = capture(monkeypatch)
    p = make_project(media, grade=dict(GRADE, sharpness=30))
    do_render(p, tmp_path)
    photo, clip, clip2 = (graph(c) for c in scene_cmds(seen))
    # photo: the 3-D cube before its zoom (graded once)
    assert photo.index("lut3d") < photo.index("zoompan")
    # video: 1-D table + saturation (exact for these sliders), after fps= (every frame)
    assert "lut1d" in clip and "eq=saturation=1.2000" in clip and clip.index("fps=24") < clip.index("lut1d")
    assert "unsharp=" in clip and "unsharp=" in photo
    # scenes with the same grade share one baked file
    cube = lambda g: g.split("lut1d=file='")[1].split("'")[0]
    assert cube(clip) == cube(clip2)


def test_clip_grade_on_top_of_project_grade(media, tmp_path, monkeypatch):
    seen = capture(monkeypatch)
    p = make_project(media, grade={"exposure": 10})
    p["scenes"][2]["grade"] = {"vibrance": 40}
    do_render(p, tmp_path)
    _, clip, clip2 = (graph(c) for c in scene_cmds(seen))
    assert "lut1d" in clip and "lut3d" in clip2  # vibrance needs the cube


def test_graded_export_matches_the_model(media):
    """The export's colours are the grading maths (what the preview also uses)."""
    for aid in ("photo", "clip"):
        sc = {"id": "s" * 16, "asset_id": aid, "duration": 3, "trim_start": 1.0}
        p = make_project(media, scenes=[sc])
        img = lambda proj: np.asarray(Image.open(io.BytesIO(renderer.graded_still(proj, sc, 0.5, 640))).convert("RGB"), float) / 255
        before, after = img(p), img({**p, "grade": GRADE})
        err = np.abs(after - grading.apply_sliders(before, GRADE)) * 255
        assert np.abs(after - before).mean() * 255 > 5  # it did something
        assert err.mean() < 3, (aid, err.mean())


def test_lut_strength_and_missing_lut(media, tmp_path):
    lut_file = media / "lut-abcdefabcdef.cube"
    inv = grading.grid(17)
    inv = 1 - inv  # a negative
    lut_file.write_text(grading.cube_text(inv))
    p = make_project(media, luts=[{"id": "abcdefabcdef", "name": "Neg", "path": str(lut_file)}])
    sc = {"id": "s" * 16, "asset_id": "photo", "duration": 3}
    p["scenes"] = [sc]
    img = lambda proj: np.asarray(Image.open(io.BytesIO(renderer.graded_still(proj, sc, 0, 320))).convert("RGB"), float) / 255
    base = img(p)
    full = img({**p, "grade": {"lut": "abcdefabcdef", "lut_strength": 100}})
    half = img({**p, "grade": {"lut": "abcdefabcdef", "lut_strength": 50}})
    assert np.abs(full - (1 - base)).mean() < 0.02
    assert np.abs(half - 0.5).mean() < 0.02  # halfway to the negative is mid-grey
    lut_file.unlink()
    with pytest.raises(ValueError, match="LUT used in the colour grade is missing"):
        renderer.graded_still({**p, "grade": {"lut": "abcdefabcdef"}}, sc, 0, 320)


# ---------------------------------------------------------------- frame rate and quality


def test_codec_args_and_timescale():
    assert renderer.video_codec_args("libx264", 1920, 1080, "2") == ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2"]
    hq = renderer.video_codec_args("libx264", 1920, 1080, "2", 30, "high")
    assert hq[:6] == ["-c:v", "libx264", "-preset", "medium", "-crf", "17"] and "bt709" in hq
    assert renderer.track_timescale(24) == "12288" and int(renderer.track_timescale(60)) % 60 == 0
    assert renderer.export_fps({"fps": 60}) == 60 and renderer.export_fps({"fps": 23}) == 24 and renderer.export_fps({}) == 24


@pytest.mark.parametrize("fps", [30, 60])
def test_higher_frame_rate_keeps_the_timeline(media, tmp_path, monkeypatch, fps):
    seen = capture(monkeypatch)
    p = make_project(media)
    out, _ = do_render(p, tmp_path, fps=fps, quality="high")
    total24 = sum(round(s["duration"] * FPS) / FPS for s in p["scenes"])
    frames = [int(c[c.index("-frames:v") + 1]) for c in scene_cmds(seen)]
    # each scene covers the export frames from round(start*fps) to round(end*fps): no drift
    starts, t = [], 0.0
    for s in p["scenes"]:
        starts.append(t)
        t += round(s["duration"] * FPS) / FPS
    want = [round((a + round(s["duration"] * FPS) / FPS) * fps) - round(a * fps) for a, s in zip(starts, p["scenes"])]
    assert frames == want and sum(frames) == round(total24 * fps)
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)],
                                     capture_output=True, text=True, check=True).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert v["r_frame_rate"] == f"{fps}/1" and int(v["nb_frames"]) == sum(frames)
    assert abs(float(v["duration"]) - total24) <= 0.5 / fps + 1e-6
    assert abs(float(a["duration"]) - total24) < 0.03
    assert v.get("color_primaries") == "bt709"  # high quality says what colours it holds
    for c in scene_cmds(seen):
        assert c[c.index("-r") + 1] == str(fps) and f"fps={fps}" in graph(c)


# ---------------------------------------------------------------- HDR


@pytest.fixture(scope="module")
def hdr_clip():
    if not renderer.filter_available("zscale"):
        pytest.skip("this FFmpeg has no zscale")
    folder = storage.DATA / "media" / "hdr55"
    folder.mkdir(parents=True, exist_ok=True)
    clip = folder / "hlg.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2", "-vf",
                    "format=yuv444p,setparams=color_trc=bt709:color_primaries=bt709:colorspace=bt709:range=tv,"
                    "zscale=t=linear:npl=203,format=gbrpf32le,zscale=t=arib-std-b67:p=bt2020:m=bt2020nc:r=tv:npl=203,"
                    "format=yuv420p10le", "-c:v", "libx265", "-preset", "ultrafast", "-x265-params",
                    "log-level=0:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc", str(clip)], check=True)
    yield clip
    shutil.rmtree(folder, ignore_errors=True)


def test_hdr_is_detected_and_tone_mapped(hdr_clip, tmp_path, monkeypatch):
    info = renderer.probe(hdr_clip)
    assert info["hdr"] is True and info["fps"] == 30
    asset = {"id": "h", "kind": "video", "path": str(hdr_clip), "duration": 2.0, "width": 640, "height": 360}
    sc = {"id": "s" * 16, "asset_id": "h", "duration": 1.5}
    p = {"assets": [asset], "scenes": [sc], "look": "natural", "aspect": "16:9"}
    frame = np.asarray(Image.open(io.BytesIO(renderer.graded_still(p, sc, 0.5, 320))).convert("RGB"), float)
    # the colour bars keep their colour (untreated HLG came out grey: low saturation)
    sat = (frame.max(axis=2) - frame.min(axis=2)).mean()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(hdr_clip), "-vf", "scale=320:180,format=rgb24",
                          "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    raw_sat = np.ptp(np.frombuffer(raw, np.uint8).reshape(180, 320, 3).astype(float), axis=2).mean()
    assert sat > raw_sat * 1.3
    # the edit preview copy is tone-mapped too, in 8 bits a browser plays
    proxy = tmp_path / "proxy.mp4"
    renderer.make_preview_proxy(hdr_clip, proxy)
    pinfo = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(proxy)],
                                      capture_output=True, text=True, check=True).stdout)["streams"][0]
    assert pinfo["pix_fmt"] == "yuv420p"


def test_sdr_footage_is_not_tone_mapped(media):
    assert renderer.probe(media / "clip.mp4")["hdr"] is False
    assert renderer.hdr_transfer(media / "clip.mp4", {}) == ""


# ---------------------------------------------------------------- narration + direct clip sound


def test_narration_with_direct_clip_sound_plays_to_the_end(media, tmp_path):
    p = make_project(media)
    p["scenes"][2]["direct_clip"] = True
    out, _ = do_render(p, tmp_path)
    total = sum(round(s["duration"] * FPS) / FPS for s in p["scenes"])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:a", "-f", "f32le", "-ac", "1", "-ar", "48000", "-"],
                         capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.float32)
    assert abs(len(pcm) / 48000 - total) < 0.03  # it ended ~3 s early before
    assert np.sqrt((pcm[-int(0.5 * 48000):] ** 2).mean()) > 0.05  # the narration is still speaking at the end


# ---------------------------------------------------------------- defaults and the API


def test_new_projects_start_natural_and_niche_looks_stay():
    assert niches.get("truecrime")["look"] == "natural"
    assert niches.get("general")["look"] == "natural"
    assert niches.get("football")["look"] == "punchy"
    assert niches.get("history")["look"] == "archive"


@pytest.fixture
def api_project():
    p = storage.new_project("Grade API v055")
    yield p
    (storage.DATA / "projects" / f"{p['id']}.json").unlink(missing_ok=True)
    shutil.rmtree(storage.DATA / "media" / p["id"], ignore_errors=True)


def test_api_grade_lut_upload_and_delete(api_project):
    assert api_project["look"] == "natural"
    c = TestClient(server.app)
    pid = api_project["id"]
    r = c.post(f"/api/projects/{pid}/luts", files={"file": ("Teal.cube", grading.cube_text(grading.grid(5)).encode())})
    assert r.status_code == 200, r.text
    lut = r.json()["lut"]
    assert lut["size"] == 5 and len(lut["preview"]["matrix"]) == 9
    bad = c.post(f"/api/projects/{pid}/luts", files={"file": ("x.cube", b"LUT_3D_SIZE 4\n0 0 0\n")})
    assert bad.status_code == 422 and "LUT_3D_SIZE 4" in bad.json()["detail"]
    wrong = c.post(f"/api/projects/{pid}/luts", files={"file": ("x.png", b"123")})
    assert wrong.status_code == 422
    r = c.patch(f"/api/projects/{pid}", json={"grade": {"exposure": 12, "lut": lut["id"], "lut_strength": 70}})
    assert r.status_code == 200, r.text
    assert r.json()["grade"]["lut"] == lut["id"] and r.json()["grade"]["exposure"] == 12
    r = c.delete(f"/api/projects/{pid}/luts/{lut['id']}")
    assert r.status_code == 200
    assert r.json()["luts"] == [] and r.json()["grade"]["lut"] is None and r.json()["grade"]["exposure"] == 12
    r = c.patch(f"/api/projects/{pid}", json={"grade": {"exposure": 0}})
    assert "grade" not in r.json()


def test_scene_grade_is_kept_and_export_options_validate():
    s = server.sanitize_scene({"title": "x", "narration": "", "duration": 3, "grade": {"contrast": 20}}, set())
    assert s["grade"]["contrast"] == 20
    assert "grade" not in server.sanitize_scene({"title": "x", "narration": "", "duration": 3, "grade": {"contrast": 0}}, set())
    o = server.ExportOptions(fps=60, quality="high")
    assert o.fps == 60 and o.quality == "high"
    assert server.ExportOptions().fps == 24 and server.ExportOptions().quality == "standard"
    with pytest.raises(Exception):
        server.ExportOptions(fps=23)
