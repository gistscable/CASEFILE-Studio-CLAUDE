"""v0.4.93 base clips first.

- Prompts: the guide writer, editor add-on and gate reviewer ask for base clips wherever the
  real footage moves, with an 8–20 s window, and a clip/frame count per bucket.
- Fetch: a base clip or frame whose source video is already in the project (fetched or uploaded
  by hand) is "local" and "Cut from my footage" makes it from that file: no YouTube needed.
- Base pool: a clip shorter than a full-length shot is flagged.
"""
import subprocess
from pathlib import Path

import basefill
import episode
import fetcher
from test_fetcher import GUIDE, project_with_guide, wait

APP = Path(__file__).resolve().parents[1]


def mp4(path, seconds):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r=24:d={seconds}",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def upload(c, url, path):
    r = c.post(url + "/upload", files={"files": (path.name, path.read_bytes(), "video/mp4")})
    assert r.status_code == 200, r.text


def items_of(c, url):
    return {i["save_as"]: i for i in c.get(url + "/fetch").json()["items"]}


# ------------------------------------------------------------------ plan


def test_base_items_from_a_source_already_here_are_local(isolated, tmp_path):
    c, _ = isolated
    url = project_with_guide(c)
    before = items_of(c, url)
    assert before["BASE-S--court--01.jpg"]["status"] == "todo"
    upload(c, url, mp4(tmp_path / "S03.mp4", 30))
    items = items_of(c, url)
    # "from S03, 0:05" and the S03 YouTube link at 0:12 both point at the uploaded S03.mp4
    for name in ("BASE-S--court--01.jpg", "BASE-V--portrait--01.jpg"):
        assert items[name]["status"] == "local", items[name]
        assert items[name]["local_name"] == "S03.mp4" and "already here" in items[name]["note"]
    # another video (SYNTHbase01) is not here: still a download; no link at all: by hand
    assert items["BASE-C--location--01.mp4"]["status"] == "todo"
    assert items["BASE-V--memorial--01.jpg"]["status"] == "manual"
    assert c.get(url + "/fetch").json()["counts"]["local"] == 2


def test_a_source_too_short_for_the_moment_is_not_local(isolated, tmp_path):
    c, _ = isolated
    url = project_with_guide(c)
    upload(c, url, mp4(tmp_path / "S03.mp4", 8))  # a partial download: stops before 0:12
    items = items_of(c, url)
    assert items["BASE-S--court--01.jpg"]["status"] == "local"  # 0:05 is inside
    assert items["BASE-V--portrait--01.jpg"]["status"] == "todo"  # 0:12 is not


def test_base_clip_needs_a_window_and_a_video_source(isolated, tmp_path):
    guide = GUIDE.replace(
        "| `BASE-V--memorial--01.jpg` | vigil | police release (no link) | frame | memorial |",
        "| `BASE-V--memorial--01.jpg` | vigil | police release (no link) | frame | memorial |\n"
        "| `BASE-V--family--01.mp4` | family walking | `S03` 0:14–0:26 | clip | family |\n"
        "| `BASE-C--day--01.mp4` | street by day | `S03`, no window given | clip | day |",
    )
    c, _ = isolated
    url = project_with_guide(c, guide)
    upload(c, url, mp4(tmp_path / "S03.mp4", 30))
    items = items_of(c, url)
    assert items["BASE-V--family--01.mp4"]["status"] == "local"
    assert items["BASE-V--family--01.mp4"]["window"] == [14, 26]
    assert items["BASE-C--day--01.mp4"]["status"] != "local"  # never "the whole long video"


def test_plan_without_project_assets_has_no_local():
    g = episode.parse_guide((APP / "examples/base-fill/editing-guide-example.md").read_text())
    plan = fetcher.plan({"episode": {"guide": g}, "assets": []})
    assert "local" not in plan["counts"]


# --------------------------------------------------------------- cutting


def test_cut_from_my_footage_makes_clip_and_frames(isolated, tmp_path):
    guide = GUIDE.replace(
        "| `BASE-V--memorial--01.jpg` | vigil | police release (no link) | frame | memorial |",
        "| `BASE-V--memorial--01.jpg` | vigil | police release (no link) | frame | memorial |\n"
        "| `BASE-V--family--01.mp4` | family walking | `S03` 0:14–0:26 | clip | family |",
    )
    c, _ = isolated
    url = project_with_guide(c, guide)
    upload(c, url, mp4(tmp_path / "S03.mp4", 30))
    r = c.post(url + "/fetch/local", json={})
    assert r.status_code == 200, r.text
    job = wait(r.json()["job_id"])
    assert job["status"] == "done", job
    res = job["result"]
    assert res["fetched"] == 3 and res["failed"] == 0, res
    assert "from your footage" in res["summary"]
    assets = {a["name"]: a for a in c.get(url).json()["assets"]}
    clip = assets["BASE-V--family--01.mp4"]
    assert clip["kind"] == "video" and abs(clip["duration"] - 12) < 0.3  # cut to its window
    assert clip["fetched"]["from_file"] == "S03.mp4" and clip["fetched"]["window"] == [14, 26]
    assert assets["BASE-S--court--01.jpg"]["kind"] == "image"
    assert assets["BASE-V--portrait--01.jpg"]["fetched"]["at"] == 12
    # nothing left to cut; the base files are "have" now
    items = items_of(c, url)
    assert items["BASE-V--family--01.mp4"]["status"] == "have"
    assert c.post(url + "/fetch/local", json={}).status_code == 422


def test_cut_only_selected(isolated, tmp_path):
    c, _ = isolated
    url = project_with_guide(c)
    upload(c, url, mp4(tmp_path / "S03.mp4", 30))
    r = c.post(url + "/fetch/local", json={"only": ["BASE-S--court--01.jpg"]})
    job = wait(r.json()["job_id"])
    assert job["result"]["fetched"] == 1
    items = items_of(c, url)
    assert items["BASE-S--court--01.jpg"]["status"] == "have"
    assert items["BASE-V--portrait--01.jpg"]["status"] == "local"


def test_cut_needs_a_guide(isolated):
    c, _ = isolated
    p = c.post("/api/projects", json={"title": "No guide", "mode": "narration"}).json()
    assert c.post(f"/api/projects/{p['id']}/fetch/local", json={}).status_code == 422


# ------------------------------------------------------------- base pool


def test_short_base_clip_is_flagged():
    items = [
        {"name": "BASE-C--location--01.mp4", "kind": "video", "duration": 5.0, "window": None},
        {"name": "BASE-C--location--02.mp4", "kind": "video", "duration": 60.0, "window": (10.0, 14.0)},
        {"name": "BASE-C--location--03.mp4", "kind": "video", "duration": 60.0, "window": (10.0, 22.0)},
        {"name": "BASE-V--portrait--01.jpg", "kind": "image", "duration": 0, "window": None},
    ]
    found = {f["code"]: f["detail"] for f in basefill.pool_warnings(items)}
    assert set(found) == {"base_clip_short"}
    assert "location--01" in found["base_clip_short"] and "location--02" in found["base_clip_short"]
    assert "location--03" not in found["base_clip_short"] and "8–20" in found["base_clip_short"]


# --------------------------------------------------------------- prompts


def read(name):
    return (APP / "prompts" / name).read_text(encoding="utf-8")


def test_guide_writer_asks_for_clips_first():
    g = read("2_Guide-Writer_Prompt_for_Casefile_Studio.md")
    assert "BASE IMAGES (CLIPS FIRST)" in g
    assert "8–20 s" in g and "clip/frame count per bucket" in g
    assert "Cut from my footage" in g


def test_add_on_rule_26_is_clips_first():
    a = read("3_Editor_Add-on_for_Casefile_Studio.md")
    assert "26. Base clips first." in a
    assert "Deliver base items as stills" not in a
    assert "Cut from my footage" in a


def test_gate_reviewer_checks_clips():
    g = read("0_Gate_Reviewer_Prompt.md")
    assert "Clips first (v0.4.93)" in g and "clip/frame count per bucket" in g


def test_example_guide_is_clips_first():
    text = (APP / "examples/base-fill/editing-guide-example.md").read_text()
    g = episode.parse_guide(text)
    names = g["base_files"]
    clips = [n for n in names if n.endswith(".mp4")]
    assert len(names) == 7 and len(clips) == 4
    wins = basefill.parse_base_windows(text)
    for n in clips:
        w = wins.get(n.lower())
        assert w and 8 <= w[1] - w[0] <= 20, (n, w)


def test_version_is_0_4_93():
    import json
    import re

    import app as server

    v = json.loads((APP / "package.json").read_text())["version"]
    assert tuple(map(int, v.split("."))) >= (0, 4, 93) and server.app.version == v
    html = (APP / "web" / "index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
    assert re.search(rf"\(v{re.escape(v)}\)", (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text())


def test_base_row_wins_over_an_earlier_mention():
    # the example guide names BASE-V--portrait--01.jpg in a Soundbites cutaway row before its base row
    text = (APP / "examples/base-fill/editing-guide-example.md").read_text()
    assert text.index("`BASE-V--portrait--01.jpg` | \"what") < text.index("`BASE-V--portrait--01.jpg` | victim")
    g = episode.parse_guide(text)
    items = {i["save_as"]: i for i in fetcher.plan({"episode": {"guide": g}, "assets": []})["items"]}
    frame = items["BASE-V--portrait--01.jpg"]
    assert frame["at"] == 12 and "S02" in frame["title"]


def test_workflow_docs_match_clips_first_and_soundbites_in_the_guide():
    gate = read("0_Gate_Reviewer_Prompt.md")
    assert "CASEFILE STUDIO FACTS (v0.4.93)" in gate and "SB SOUNDBITES LOAD" in gate
    assert "### The clips that will play" in gate and "RC RE-CUT LOAD" not in gate
    assert "recut_list.md has two tables" not in gate
    wf = read("WORKFLOW-MAP.md")
    assert "### The base check (GV2)" in wf and "Cut from my footage" in wf
    assert "base pictures named and in one zip" not in wf and "Upload the **base pictures**" not in wf
    script = read("1_Script_Workflow_Prompts_A_B_and_C.md")
    assert "finished `recut_list.md` for Casefile's Re-cut page" not in script
    guide = read("2_Guide-Writer_Prompt_for_Casefile_Studio.md")
    assert guide.startswith("# Guide-Writer Prompt for Casefile Studio (v0.4.93)")
    assert "and upload the `BASE-…` files" not in guide
