"""v0.4.86 faster final render (the same picture):

* a still photo (or gap card) is graded once, before its zoom or pan, instead of on every frame
  (the crime / cold / warm looks' colorbalance was ~30 ms a 1080p frame: 2-3x the whole scene);
  a picture that does not move also gets its vignette before the frame is repeated;
* every layer (title card, CTA, stickers, motion graphics, logo) is blended in YUV 4:2:0 like the
  clip: format=auto turned each whole frame into RGBA and back for the title card alone;
* the title-card / logo PNGs are cut down to the part that shows (the same blend, to the bit);
* a scene's filters use its share of the cores (it was 1 thread);
* a looped video crop's working file is encoded ultrafast (CRF 14) instead of veryfast;
* the progress line says about how long is left.
"""
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image, ImageDraw

import effects
import motion as motiongfx
import renderer
import stickers
import storage

FPS = renderer.FPS
CRIME = effects.LOOKS["crime"]["ffmpeg"]


def graph_of(cmd):
    return cmd[cmd.index("-filter_complex") + 1]


@pytest.fixture
def media(tmp_path):
    folder = storage.ROOT / "qa" / ("speed86-" + tmp_path.name)
    folder.mkdir(parents=True, exist_ok=True)
    photo = folder / "photo.jpg"
    Image.effect_mandelbrot((1600, 1000), (-2, -1.2, 1, 1.2), 60).convert("RGB").save(photo, quality=90)
    clip = folder / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=4", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(clip)], check=True)
    yield [
        {"id": "photo", "kind": "image", "path": str(photo), "name": "photo.jpg", "width": 1600, "height": 1000},
        {"id": "clip", "kind": "video", "path": str(clip), "name": "clip.mp4", "duration": 4.0, "width": 640, "height": 360},
    ]
    shutil.rmtree(folder, ignore_errors=True)


def render(assets, tmp_path, monkeypatch, look="crime", fx=None, scenes=None, jobs="1"):
    monkeypatch.setenv("CASEFILE_RENDER_JOBS", jobs)
    seen = {}
    real = renderer.run_scenes

    def spy(steps, chain_of, workers, progress, cancelled, lengths=None):
        seen["steps"], seen["lengths"] = steps, lengths
        work = renderer.Path(steps[0][-1][-1]).parent
        seen["layers"] = {p.name: Image.open(p).size for p in work.glob("*.png")}
        return real(steps, chain_of, workers, progress, cancelled, lengths)

    monkeypatch.setattr(renderer, "run_scenes", spy)
    scenes = scenes or [
        {"id": "a", "title": "Zoom", "asset_id": "photo", "motion": "slow-zoom", "duration": 1.0},
        {"id": "b", "title": "Still", "asset_id": "photo", "motion": "none", "duration": 1.0},
        {"id": "c", "title": "Clip", "asset_id": "clip", "motion": "none", "duration": 1.0, "trim_start": 0.5},
        {"id": "d", "title": "Loop", "asset_id": "clip", "motion": "none", "duration": 1.5, "trim_start": 1.0,
         "source_crop_end": 1.5},
    ]
    project = {"id": "speed86", "title": "Speed", "look": look, "assets": assets, "scenes": scenes, "music_volume": 0,
               "effects": fx if fx is not None else {"grain": 0.3, "vignette": 0.4}}
    out = tmp_path / "out.mp4"
    renderer.render(project, {"resolution": "480p", "draft": False, "captions": False}, out, lambda *a: None, lambda: False)
    return out, seen


# ------------------------------------------------------------------ the look's place in the chain

def test_picture_stages_keep_the_old_order():
    fx = {"grain": 0.5, "vignette": 0.5, "letterbox": True}
    st = effects.picture_stages("crime", fx, 1920, 1080)
    assert st["grade"] == [CRIME]
    assert st["vignette"][0].startswith("vignette=") and st["grain"][0].startswith("noise=")
    assert st["letterbox"][0].startswith("drawbox=")
    assert effects.picture_filters("crime", fx, 1920, 1080) == st["grade"] + st["vignette"] + st["grain"] + st["letterbox"]
    assert effects.picture_stages("natural", {}, 1920, 1080)["grade"] == []


def test_still_photos_are_graded_once_and_video_on_every_frame(media, tmp_path, monkeypatch):
    out, seen = render(media, tmp_path, monkeypatch)
    zoom, still, clip, loop = (graph_of(s[-1]) for s in seen["steps"])
    # zooming photo: graded before zoompan; vignette and grain stay on the moving frames
    assert zoom.index(CRIME) < zoom.index("zoompan=") < zoom.index("vignette=") < zoom.index("noise=")
    # still photo: graded and vignetted before the frame is repeated; the grain moves on every frame
    assert still.index(CRIME) < still.index("vignette=") < still.index("loop=loop=-1:size=1") < still.index("noise=")
    # video: unchanged, the look follows the frame-rate conversion (every frame of the clip)
    for g in (clip, loop):
        assert g.index("fps=") < g.index(CRIME) < g.index("vignette=") < g.index("noise=")
    # every scene still has its exact length
    n = int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                            "stream=nb_read_frames", "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout)
    assert n == round(1.0 * FPS) * 3 + round(1.5 * FPS)


def test_grading_before_the_zoom_looks_the_same(media, tmp_path):
    """The look is colour only: grading the photo before the zoom gives the picture of grading every
    zoomed frame (the zoom may land a pixel apart: zoompan rounds its position)."""
    photo = media[0]["path"]
    cover = "scale=854:480:force_original_aspect_ratio=increase,crop=854:480"
    zp = "zoompan=z='1+0.075*on/23':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=24:s=854x480:fps=24"

    def mean_colour(vf):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", photo, "-vf", vf + ",format=yuv420p", "-frames:v", "24",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(24, 480, 854, 3).astype(float)

    old = mean_colour(f"{cover},{zp},{CRIME}")
    new = mean_colour(f"{cover},{CRIME},{zp}")
    assert np.abs(old[0] - new[0]).mean() < 1.5  # the first frame (no zoom yet): the same colours
    assert np.abs(old.mean(axis=(0, 1, 2)) - new.mean(axis=(0, 1, 2))).max() < 1.0  # the same grade overall


# ------------------------------------------------------------------ layers

def test_layers_blend_in_yuv_and_title_cards_are_cut_down(media, tmp_path, monkeypatch):
    _, seen = render(media, tmp_path, monkeypatch)
    for steps in seen["steps"]:
        g = graph_of(steps[-1])
        assert "format=auto" not in g
        assert f"overlay=0:0:format={renderer.OVERLAY_FORMAT}" in g or f":format={renderer.OVERLAY_FORMAT}" in g
    # the title card PNG covers only the top of the frame now (854x480 export)
    sizes = [s for name, s in seen["layers"].items() if name.startswith("overlay")]
    assert sizes and all(w <= 854 and h < 480 for w, h in sizes)


def test_full_frame_layers_blend_in_yuv_and_placed_ones_keep_their_pixel():
    layer = {"start": 0.0, "end": 2.0, "file": "x.mov"}
    assert ":format=yuv420" in motiongfx.overlay_filters(layer, 3, 0.0, 2.0)[1]
    st = {"start": 0.0, "end": 2.0, "keys": [], "x": 0.5, "y": 0.5, "w": 101, "h": 100, "dir": "/tmp/s"}
    spot = stickers.overlay_filters({**st, "region": "spot"}, 3, 0.0, 2.0, 854, 480)[1]
    assert "overlay=x='0':y='0'" in spot and spot.endswith(":format=yuv420")
    # a 4:2:0 blend rounds x and y down to even pixels: a placed sticker (here at x=376.5) keeps auto
    placed = stickers.overlay_filters(st, 3, 0.0, 2.0, 854, 480)[1]
    assert placed.endswith(":format=auto")


def test_yuv_blend_would_move_an_odd_placed_layer(tmp_path):
    """Why placed layers keep format=auto (this is what the sticker test caught)."""
    Image.new("RGBA", (40, 40), (255, 255, 255, 255)).save(tmp_path / "w.png")

    def first_white_row(fmt):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=128x128", "-i", str(tmp_path / "w.png"),
                              "-filter_complex", f"[0:v]format=yuv420p[p];[p][1:v]overlay=11:21:format={fmt},format=gray",
                              "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        col = np.frombuffer(raw, np.uint8).reshape(128, 128)[:, 30]
        return int(np.argmax(col > 128))

    assert first_white_row("auto") == 21
    assert first_white_row("yuv420") == 20


def blend_md5(main, layer, x, y):
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", main, "-i", str(layer), "-filter_complex",
                           f"[0:v]format=yuv420p[p];[p][1:v]overlay={x}:{y}:format={renderer.OVERLAY_FORMAT},format=yuv420p",
                           "-frames:v", "3", "-f", "md5", "-"], capture_output=True, text=True, check=True).stdout.strip()


def test_a_cut_down_layer_blends_exactly_the_same(tmp_path):
    full = Image.new("RGBA", (854, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(full)
    d.ellipse((101, 77, 377, 255), fill=(240, 30, 30, 170))  # odd edges: the cut snaps to even pixels
    d.rectangle((601, 391, 700, 433), fill=(20, 200, 90, 255))
    d.text((133, 133), "Hello", fill=(255, 255, 255, 255))
    full.save(tmp_path / "full.png")
    x, y = renderer.save_layer(full, tmp_path / "part.png")
    part = Image.open(tmp_path / "part.png")
    assert x % 2 == 0 and y % 2 == 0 and part.size[0] % 2 == 0 and part.size[1] % 2 == 0
    assert part.size[0] < 854 and part.size[1] < 480 and (x, y) == ((101 - 16) // 2 * 2, (77 - 16) // 2 * 2)
    main = "testsrc2=s=854x480:r=24"
    assert blend_md5(main, tmp_path / "full.png", 0, 0) == blend_md5(main, tmp_path / "part.png", x, y)


def test_an_empty_layer_becomes_two_clear_pixels(tmp_path):
    at = renderer.save_layer(Image.new("RGBA", (854, 480)), tmp_path / "e.png")
    im = Image.open(tmp_path / "e.png")
    assert at == (0, 0) and im.size == (2, 2) and im.getchannel("A").getbbox() is None


def test_watermark_layer_is_cut_down_too(media, tmp_path, monkeypatch):
    logo = renderer.Path(media[0]["path"]).with_name("logo.png")
    Image.new("RGBA", (200, 100), (255, 255, 255, 255)).save(logo)
    assets = media + [{"id": "logo", "kind": "image", "path": str(logo), "name": "logo.png", "width": 200, "height": 100}]
    scenes = [{"id": "a", "title": "A", "asset_id": "photo", "motion": "none", "duration": 1.0}]
    monkeypatch.setattr(renderer.watermark, "active", lambda p: {"asset_id": "logo"})
    _, seen = render(assets, tmp_path, monkeypatch, scenes=scenes)
    g = graph_of(seen["steps"][0][-1])
    assert "watermark-part.png" in " ".join(seen["steps"][0][-1])
    w, h = seen["layers"]["watermark-part.png"]
    assert w < 854 and h < 480
    assert f":format={renderer.OVERLAY_FORMAT}" in g.split("[wmb")[-1]


# ------------------------------------------------------------------ threads, crop, time left

def test_scene_filters_use_their_share_of_the_cores(media, tmp_path, monkeypatch):
    _, seen = render(media, tmp_path, monkeypatch)
    for steps in seen["steps"]:
        cmd = steps[-1]
        threads = cmd[cmd.index("-filter_complex_threads") + 1]
        assert threads == cmd[cmd.index("-threads") + 1]  # the same share as the scene's encoder
        assert int(threads) >= 2


def test_scene_threads_round_up():
    assert renderer.scene_threads(3, 8) == "3"
    assert renderer.scene_threads(4, 8) == "2"
    assert renderer.scene_threads(1, 2) == "2"
    assert renderer.scene_threads(1, 16) == "8"
    assert renderer.scene_threads(6, 12) == "2"


def test_filter_threads_give_the_same_picture(media):
    photo = media[0]["path"]
    vf = f"scale=854:480:force_original_aspect_ratio=increase,crop=854:480,{CRIME},vignette=angle=0.37,noise=alls=11:allf=t+u"

    def md5(threads):
        return subprocess.run(["ffmpeg", "-v", "error", "-filter_complex_threads", threads, "-loop", "1", "-i", photo,
                               "-filter_complex", f"[0:v]{vf},format=yuv420p", "-frames:v", "6", "-f", "md5", "-"],
                              capture_output=True, text=True, check=True).stdout

    assert md5("1") == md5("4")


def test_looped_crop_working_file_is_ultrafast(media, tmp_path, monkeypatch):
    _, seen = render(media, tmp_path, monkeypatch)
    crop = seen["steps"][3][0]
    assert any(str(x).endswith("crop3.mp4") for x in crop)
    assert crop[crop.index("-preset") + 1] == "ultrafast" and crop[crop.index("-crf") + 1] == "14"


def test_time_left():
    assert renderer.time_left(10, 5, 100) == ""  # too early to say
    assert renderer.time_left(60, 0, 100) == ""
    assert renderer.time_left(60, 50, 100) == " · about 1 min left"
    assert renderer.time_left(360, 187, 1105) == " · about 29 min left"
    assert renderer.time_left(30, 90, 100) == " · under a minute left"
    assert renderer.time_left(600, 10, 1000).endswith(" h left")
    assert renderer.time_left(60, 100, 100) == ""


def test_progress_says_how_long_is_left(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(renderer.time, "monotonic", lambda: clock[0])

    def step(stopped):
        clock[0] += 30.0

    messages = []
    steps = [[step] for _ in range(4)]
    renderer.run_scenes(steps, [0, 1, 2, 3], 1, lambda pct, msg: messages.append(msg), lambda: False, [5.0] * 4)
    assert messages[0] == "Rendering scenes · 0 of 4 done"
    assert "left" not in messages[1]  # one scene is not enough to say
    assert messages[2] == "Rendering scenes · 2 of 4 done · about 1 min left"
    assert messages[3] == "Rendering scenes · 3 of 4 done · under a minute left"
    # without the lengths it says nothing about time (callers from before v0.4.86)
    messages.clear()
    renderer.run_scenes([[step] for _ in range(3)], [0, 1, 2], 1, lambda pct, msg: messages.append(msg), lambda: False)
    assert not any("left" in m for m in messages)
