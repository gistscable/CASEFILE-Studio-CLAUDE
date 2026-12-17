"""v0.6.3 NyRA AutoCut sub-app: its /api/autocut routes, the scene planner (the desktop's own
scenePlannerCore.js run by Node), and create_render_options against the desktop's JavaScript."""

import json
import re
import shutil
import subprocess

import pytest

import autocut

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="AutoCut's planner runs on Node")

SRT = """1
00:00:00,000 --> 00:00:01,200
The house had been empty

2
00:00:01,200 --> 00:00:02,000
for years.

3
00:00:02,000 --> 00:00:03,500
Then one night in March,

4
00:00:03,500 --> 00:00:04,100
a light came on.

5
00:00:04,100 --> 00:00:06,000
Nobody has explained it since.

6
00:00:06,000 --> 00:00:08,400
Police searched every room twice and found nothing at all.
"""

SCRIPT = (
    "The house had been empty for years. Then one night in March, a light came on. "
    "Nobody has explained it since. Police searched every room twice and found nothing at all.\n"
)


def upload(client, kind, files, **fields):
    return client.post(
        "/api/autocut/upload",
        data={"kind": kind, **fields},
        files=[("files", (name, data)) for name, data in files],
    )


def times(srt_text):
    return re.findall(r"(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)", srt_text)


def test_info_and_settings_round_trip(isolated):
    client, root = isolated
    info = client.get("/api/autocut/info").json()
    assert info["name"] == "NyRA AutoCut" and info["host"].startswith("Casefile Studio v")
    assert client.get("/api/autocut/settings").json() == autocut.DEFAULT_SETTINGS
    r = client.post(
        "/api/autocut/settings",
        json={"startupWorkspace": "prepare", "appearanceTheme": ["light"], "interfaceSize": "huge", "x": 1},
    ).json()
    # the desktop's writeSettings: unknown or malformed values become the defaults, unknown keys are dropped
    assert r["success"] is True
    assert r["settings"] == {**autocut.DEFAULT_SETTINGS, "startupWorkspace": "prepare"}
    assert client.get("/api/autocut/settings").json() == r["settings"]
    assert (root / "data" / "autocut" / "settings.json").exists()  # inside the (isolated) Casefile data folder


def test_uploads_stay_inside_autocut_storage(isolated):
    client, root = isolated
    r = upload(client, "images", [("a.jpg", b"1"), ("b.png", b"2"), ("notes.txt", b"x")], folder="Case images")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["count"] == 2 and body["path"].endswith("Case images")
    assert sorted(p.name for p in autocut.inside(body["path"], kind="folder").iterdir()) == ["a.jpg", "b.png"]
    assert upload(client, "audio", [("voice.wav", b"x")]).status_code == 422  # the desktop's MP3 filter
    assert upload(client, "srt", [("../../evil.srt", SRT.encode())]).json()["path"].endswith("evil.srt")
    # downloads only come from AutoCut's own storage
    assert client.get("/api/autocut/file", params={"path": "/etc/passwd"}).status_code == 422
    assert client.get("/api/autocut/file", params={"path": str(root / "data" / "projects")}).status_code == 422
    folder = client.post("/api/autocut/folder?kind=exports").json()["path"]
    assert folder.startswith(str(root / "data" / "autocut" / "exports"))


def test_captions_say_when_the_engine_is_missing(isolated, monkeypatch):
    client, _ = isolated
    monkeypatch.setattr(autocut, "caption_engine_available", lambda: False)
    audio = upload(client, "audio", [("voice.mp3", b"ID3")]).json()["path"]
    script = upload(client, "script", [("script.txt", SCRIPT.encode())]).json()["path"]
    out = client.post("/api/autocut/folder?kind=captions").json()["path"]
    r = client.post("/api/autocut/captions", json={"audioFile": audio, "scriptFile": script, "outputFolder": out}).json()
    assert r == {
        "success": False,
        "message": "The local caption engine is not installed. CapCut SRT and the original NyRA workflow are still available.",
    }
    assert client.post("/api/autocut/captions", json={}).json()["success"] is False


def test_prepare_keeps_every_boundary_on_an_original_caption_boundary(isolated):
    client, _ = isolated
    srt = upload(client, "srt", [("captions.srt", SRT.encode())]).json()["path"]
    script = upload(client, "script", [("script.txt", SCRIPT.encode())]).json()["path"]
    plan = client.post("/api/autocut/prepare", json={"srtFile": srt, "scriptFile": script}).json()
    assert plan["success"] and plan["originalCaptionCount"] == 6
    scenes = plan["scenes"]
    assert 1 <= len(scenes) <= 6
    # contiguous ranges over the original captions, in order
    assert scenes[0]["sourceStart"] == 1 and scenes[-1]["sourceEnd"] == 6
    for a, b in zip(scenes, scenes[1:]):
        assert b["sourceStart"] == a["sourceEnd"] + 1

    ranges = [{"sourceStart": s["sourceStart"], "sourceEnd": s["sourceEnd"]} for s in scenes]
    exported = client.post("/api/autocut/export-plan", json={"planId": plan["planId"], "ranges": ranges}).json()
    assert exported["success"] and exported["sceneCount"] == len(scenes)
    text = client.get("/api/autocut/file", params={"path": exported["srtPath"]}).text
    original = times(SRT)
    starts = {start for start, _ in original}
    ends = {end for _, end in original}
    for start, end in times(text):
        assert start in starts and end in ends  # timestamp safe: never a new time
    manifest = json.loads(client.get("/api/autocut/file", params={"path": exported["manifestPath"]}).text)
    assert len(manifest["scenes"]) == len(scenes)

    # a merge chosen in review: one scene for everything, still the original first start and last end
    merged = client.post("/api/autocut/export-plan", json={"planId": plan["planId"], "ranges": [{"sourceStart": 1, "sourceEnd": 6}]}).json()
    assert merged["sceneCount"] == 1
    only = times(client.get("/api/autocut/file", params={"path": merged["srtPath"]}).text)
    assert only == [(original[0][0], original[-1][1])]
    # gaps or overlaps are refused, and an unknown plan says it expired
    bad = client.post("/api/autocut/export-plan", json={"planId": plan["planId"], "ranges": [{"sourceStart": 2, "sourceEnd": 6}]}).json()
    assert bad["success"] is False
    gone = client.post("/api/autocut/export-plan", json={"planId": "nope", "ranges": ranges}).json()
    assert gone["message"] == "This scene review session expired. Analyse the source files again."


def test_build_refuses_files_outside_autocut_storage(isolated):
    client, root = isolated
    images = upload(client, "images", [("a.jpg", b"1")], folder="imgs").json()["path"]
    r = client.post(
        "/api/autocut/build",
        json={"imagesFolder": images, "srtFile": "/etc/hosts", "outputFolder": str(root / "data" / "autocut" / "exports" / "x")},
    ).json()
    assert r["success"] is False


# -- create_render_options: the desktop's own JavaScript is the reference ------------------------

def desktop_create_render_options(data):
    source = (autocut.AUTOCUT_ROOT / "src" / "main.js").read_text(encoding="utf-8")
    start = source.index("const clampNumber = (")
    body_start = source.index("const createRenderOptions = (")
    end = source.index("\n};\n", body_start) + 4
    program = source[start:end] + "\nprocess.stdout.write(JSON.stringify(createRenderOptions(JSON.parse(process.argv[1]))));\n"
    run = subprocess.run(["node", "-e", program, json.dumps(data)], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


CASES = [
    {},
    {"displaySubtitleFile": "/x/subs.srt"},
    {
        "subtitleStyle": {"fontFamily": "Georgia", "fontSize": "71", "textColor": "#ABCDEF", "position": "top",
                          "bottomMargin": 999, "backgroundOpacity": -1, "customFontPath": "/f.ttf"},
        "visualStyle": {"motion": "alternate", "motionOrder": ["pan-left", "nope", "zoom-in", "pan-left"],
                        "effect": "noir", "transition": "alternate", "transitionOrder": [], "motionStrength": "strong",
                        "transitionDuration": 2.25, "brightness": "1e3"},
        "backgroundTracks": [{"sourcePath": "/m.mp3", "name": "Rain", "volume": 250, "loop": False},
                             {"name": "no path"}, "junk"],
    },
    {"subtitleStyle": {"fontSize": "", "textColor": "red", "position": ["top"]},
     "visualStyle": {"motion": {"a": 1}, "effect": None, "transitionDuration": "abc"}},
]


@pytest.mark.parametrize("case", CASES)
def test_render_options_match_the_desktop_app(case):
    ours = autocut.create_render_options(case)
    assert ours["visualStyle"].pop("aspectRatio") == "16:9"  # Casefile's addition; the default stays 16:9
    assert ours == desktop_create_render_options(case)


def test_render_options_aspect_ratio():
    assert autocut.create_render_options({"visualStyle": {"aspectRatio": "9:16"}})["visualStyle"]["aspectRatio"] == "9:16"
    for bad in ["4:3", ["9:16"], None, 916]:
        assert autocut.create_render_options({"visualStyle": {"aspectRatio": bad}})["visualStyle"]["aspectRatio"] == "16:9"


def test_progress_markers_are_parsed_like_the_desktop():
    assert autocut._parse_marker('REMOTION_PROGRESS:{"percent": 40}', "REMOTION_PROGRESS:") == {"percent": 40}
    assert autocut._parse_marker("REMOTION_PROGRESS:{bad", "REMOTION_PROGRESS:") is None
    assert autocut._parse_marker("other line", "REMOTION_PROGRESS:") is None
