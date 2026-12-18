"""v0.6.4 The finished videos library.

- Every finished video shows up by itself: guided Edit and Free edit exports, Re-cuts, NyRA AutoCut
  builds, plus the videos you upload. Each entry has its page, project, length, shape and date.
- "Use this video" gives a project its own copy (a hard link when the disk allows: no extra space);
  removing one copy never breaks another project.
- "Remove from library" only hides an entry; "Delete permanently" deletes the video and every copy.
- Deleting a project (or freeing up space) takes its videos out of the library.
"""
import json
import os
import subprocess
from pathlib import Path

import pytest

import app as server
import casedesk
import library
import renderer
import storage


def make_video(path, w=320, h=180, seconds=1.2, audio=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size={w}x{h}:rate=25:duration={seconds}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True, capture_output=True)
    return path


def make_project(c, title, mode="narration"):
    r = c.post("/api/projects", json={"title": title, "mode": mode})
    assert r.status_code == 200, r.text
    return r.json()


def add_export(data, pid, eid="1111111111111111", **kw):
    make_video(data / "exports" / eid / "documentary.mp4", **kw)
    p = storage.get_project(pid)
    p.setdefault("exports", []).insert(0, {"id": eid, "title": p["title"], "created_at": "2026-12-01T10:00:00+00:00",
                                           "url": f"/exports/{eid}/documentary.mp4"})
    storage.save_project(p)
    return f"export:{eid}"


def add_recut(data, pid, rid="rc1"):
    make_video(data / "media" / pid / "recut" / f"{rid}.mp4", w=180, h=320)
    state = casedesk.load(data, pid)
    state["recuts"] = [{"id": rid, "at": "2026-12-02T10:00:00+00:00"}]
    casedesk.save(data, pid, state)
    return f"recut:{pid}:{rid}"


def add_autocut(data, name="2026-12-03 10.00.00 abcd"):
    folder = data / "autocut" / "exports" / name
    make_video(folder / "final-video.mp4", w=180, h=320)
    (folder / "build.json").write_text(json.dumps({"title": "my story", "created_at": "2026-12-03T10:00:00+00:00"}))
    return f"autocut:{name}"


def listing(c, removed=False):
    r = c.get("/api/library" + ("?removed=1" if removed else ""))
    assert r.status_code == 200, r.text
    return r.json()


def by_key(c, removed=False):
    return {v["key"]: v for v in listing(c, removed)["videos"]}


def test_every_page_feeds_the_library(isolated):
    c, root = isolated
    data = root / "data"
    guided = make_project(c, "Guided case")
    free = make_project(c, "Free cut", mode="free")
    e1 = add_export(data, guided["id"])
    e2 = add_export(data, free["id"], eid="2222222222222222", w=180, h=320)
    rc = add_recut(data, guided["id"])
    ac = add_autocut(data)
    up = c.post("/api/library/upload", files=[("files", ("holiday reel.mp4", make_video(root / "u.mp4").read_bytes(), "video/mp4"))])
    assert up.status_code == 200, up.text
    uk = up.json()["added"][0]
    videos = by_key(c)
    assert set(videos) == {e1, e2, rc, ac, uk}
    assert videos[e1]["source"] == "edit" and videos[e1]["project_title"] == "Guided case" and videos[e1]["aspect"] == "16:9"
    assert videos[e2]["source"] == "free" and videos[e2]["aspect"] == "9:16"
    assert videos[rc]["source"] == "recut" and videos[rc]["title"] == "Guided case (re-cut)"
    assert videos[ac]["source"] == "autocut" and videos[ac]["title"] == "my story" and videos[ac]["project_id"] is None
    assert videos[uk]["source"] == "upload" and videos[uk]["title"] == "holiday reel"
    for v in videos.values():
        assert v["duration"] == pytest.approx(1.2, abs=0.15) and v["has_audio"] and v["size"] > 0
    # newest first
    order = [v["key"] for v in listing(c)["videos"]]
    assert order.index(ac) < order.index(rc) < order.index(e1)
    # the picture and the file come from the library, nowhere else
    t = c.get(videos[e1]["thumb"])
    assert t.status_code == 200 and t.headers["content-type"] == "image/jpeg" and t.content[:2] == b"\xff\xd8"
    f = c.get(videos[rc]["url"])
    assert f.status_code == 200 and f.content == (data / "media" / guided["id"] / "recut" / "rc1.mp4").read_bytes()


def test_keys_are_checked(isolated):
    c, root = isolated
    for bad in ["../../etc/passwd", "export:../x", "file:/etc/passwd", "upload:", "export:1111111111111111/../../x"]:
        r = c.get("/api/library/file", params={"key": bad})
        assert r.status_code in (404, 422), bad
    assert c.get("/api/library/file", params={"key": "export:9999999999999999"}).status_code == 404


def test_upload_takes_videos_only(isolated):
    c, root = isolated
    r = c.post("/api/library/upload", files=[("files", ("notes.txt", b"hello", "text/plain"))])
    assert r.status_code == 422
    r = c.post("/api/library/upload", files=[("files", ("fake.mp4", b"not a video", "video/mp4"))])
    assert r.status_code == 422
    assert listing(c)["videos"] == []
    assert not any((root / "data" / "library" / "uploads").glob("*")) if (root / "data" / "library" / "uploads").exists() else True


def test_use_in_a_project_makes_its_own_copy(isolated):
    c, root = isolated
    data = root / "data"
    src = make_project(c, "Source")
    dst = make_project(c, "Target")
    key = add_export(data, src["id"])
    r = c.post(f"/api/projects/{dst['id']}/library-import", json={"key": key})
    assert r.status_code == 200, r.text
    body = r.json()
    asset = next(a for a in body["project"]["assets"] if a["id"] == body["asset_id"])
    assert asset["library"] == key and asset["kind"] == "video" and asset["has_audio"]
    assert asset["duration"] == pytest.approx(1.2, abs=0.15) and asset["waveform"] and asset["thumbnail"]
    copy = Path(renderer.asset_path(asset))
    original = data / "exports" / "1111111111111111" / "documentary.mp4"
    assert copy.is_file() and copy.parent == data / "media" / dst["id"]
    assert copy.read_bytes() == original.read_bytes()
    if asset["library_link"] == "link":
        assert os.stat(copy).st_ino == os.stat(original).st_ino  # the same bytes: no extra space
    # a second time it is not added again
    again = c.post(f"/api/projects/{dst['id']}/library-import", json={"key": key}).json()
    assert again["already"] and again["asset_id"] == body["asset_id"]
    # the library says where it is used
    assert by_key(c)[key]["used_in"] == [{"project_id": dst["id"], "project_title": "Target", "asset_id": body["asset_id"]}]
    # deleting the source project leaves the target's copy playing
    r = c.request("DELETE", f"/api/projects/{src['id']}", json={"confirm_title": "Source"})
    assert r.status_code == 200, r.text
    assert not original.exists() and copy.is_file()
    assert key not in by_key(c)


def test_use_as_raw_footage_and_in_free_edit(isolated):
    c, root = isolated
    data = root / "data"
    src = make_project(c, "Source")
    key = add_export(data, src["id"])
    guided = make_project(c, "Episode")
    r = c.post(f"/api/projects/{guided['id']}/library-import", json={"key": key, "role": "sources"})
    assert r.status_code == 200, r.text
    assert r.json()["project"].get("episode")  # it is now one of the episode's source files
    free = make_project(c, "Free", mode="free")
    r = c.post(f"/api/projects/{free['id']}/library-import", json={"key": key, "role": "sources"})
    assert r.status_code == 200 and not r.json()["project"].get("episode")
    assert c.post(f"/api/projects/{free['id']}/library-import", json={"key": key, "role": "music"}).status_code == 422


def test_remove_hides_and_put_back(isolated):
    c, root = isolated
    data = root / "data"
    p = make_project(c, "Hide me")
    key = add_export(data, p["id"])
    other = make_project(c, "User")
    c.post(f"/api/projects/{other['id']}/library-import", json={"key": key})
    r = c.post("/api/library/remove", json={"key": key})
    assert r.status_code == 200 and r.json()["videos"] == [] and r.json()["removed"] == 1
    # nothing deleted: the export and the copy are still there
    assert (data / "exports" / "1111111111111111" / "documentary.mp4").is_file()
    assert storage.get_project(p["id"])["exports"]
    assert any(a.get("library") == key for a in storage.get_project(other["id"])["assets"])
    shown = by_key(c, removed=True)
    assert shown[key]["hidden"] is True
    c.post("/api/library/restore", json={"key": key})
    assert by_key(c)[key]["hidden"] is False


def test_delete_permanently_removes_the_video_and_every_copy(isolated):
    c, root = isolated
    data = root / "data"
    src = make_project(c, "Source")
    key = add_export(data, src["id"])
    users = [make_project(c, f"User {i}") for i in range(2)]
    copies = []
    for u in users:
        body = c.post(f"/api/projects/{u['id']}/library-import", json={"key": key}).json()
        asset = next(a for a in body["project"]["assets"] if a["id"] == body["asset_id"])
        copies.append(Path(renderer.asset_path(asset)))
        # put it in a scene, as the editor does
        p = storage.get_project(u["id"])
        if p["scenes"]:
            p["scenes"][0]["asset_id"] = body["asset_id"]
            storage.save_project(p)
    assert c.post("/api/library/delete", json={"key": key}).status_code == 422  # needs the confirmation
    r = c.post("/api/library/delete", json={"key": key, "confirm": True})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["freed"] > 0 and set(out["projects_changed"]) == {src["id"], *(u["id"] for u in users)}
    assert not (data / "exports" / "1111111111111111").exists()
    assert storage.get_project(src["id"])["exports"] == []
    for u, f in zip(users, copies):
        p = storage.get_project(u["id"])
        assert not any(a.get("library") == key for a in p["assets"])
        assert all(s.get("asset_id") is None or any(a["id"] == s["asset_id"] for a in p["assets"]) for s in p["scenes"])
        assert not f.exists()
    assert key not in by_key(c, removed=True)


@pytest.mark.parametrize("kind", ["recut", "autocut", "upload"])
def test_delete_permanently_every_kind(isolated, kind):
    c, root = isolated
    data = root / "data"
    p = make_project(c, "Owner")
    if kind == "recut":
        key = add_recut(data, p["id"])
        gone = data / "media" / p["id"] / "recut" / "rc1.mp4"
    elif kind == "autocut":
        key = add_autocut(data)
        gone = data / "autocut" / "exports" / "2026-12-03 10.00.00 abcd"
    else:
        key = c.post("/api/library/upload", files=[("files", ("mine.mp4", make_video(root / "u.mp4").read_bytes(), "video/mp4"))]).json()["added"][0]
        gone = next((data / "library" / "uploads").glob("*.mp4"))
    r = c.post("/api/library/delete", json={"key": key, "confirm": True})
    assert r.status_code == 200, r.text
    assert not gone.exists() and key not in by_key(c, removed=True)
    if kind == "recut":
        assert casedesk.load(data, p["id"]).get("recuts") == []
    if kind == "upload":
        assert library.uploads(data) == []


def test_no_permanent_delete_while_that_project_renders(isolated):
    c, root = isolated
    data = root / "data"
    p = make_project(c, "Busy")
    key = add_export(data, p["id"])
    server.JOBS["j"] = {"id": "j", "project_id": p["id"], "kind": "export", "status": "running"}
    assert c.post("/api/library/delete", json={"key": key, "confirm": True}).status_code == 409
    server.JOBS.clear()
    assert (data / "exports" / "1111111111111111" / "documentary.mp4").is_file()


def test_free_up_space_and_project_delete_keep_the_library_in_step(isolated):
    c, root = isolated
    data = root / "data"
    p = make_project(c, "Gone soon")
    key = add_export(data, p["id"])
    rc = add_recut(data, p["id"])
    c.get(by_key(c)[key]["thumb"])
    c.post("/api/library/remove", json={"key": rc})
    # Free up space: the ticked render leaves the library
    r = c.post("/api/cleanup", json={"videos": [{"kind": "render", "project_id": p["id"], "id": "1111111111111111"}]})
    assert r.status_code == 200, r.text
    assert key not in by_key(c, removed=True)
    assert not any((data / "library" / "thumbs").glob("*"))
    # deleting the project takes its re-cut too, and forgets its removed-mark
    c.request("DELETE", f"/api/projects/{p['id']}", json={"confirm_title": "Gone soon"})
    assert by_key(c, removed=True) == {}
    assert library.hidden(data) == {}


def test_autocut_audio_from_a_finished_video(isolated):
    c, root = isolated
    data = root / "data"
    p = make_project(c, "With sound")
    key = add_export(data, p["id"])
    r = c.post("/api/library/autocut-audio", json={"key": key})
    assert r.status_code == 200, r.text
    mp3 = Path(r.json()["path"])
    assert mp3.suffix == ".mp3" and mp3.is_file() and (data / "autocut" / "uploads") in mp3.parents
    silent = make_project(c, "Silent")
    key2 = add_export(data, silent["id"], eid="2222222222222222", audio=False)
    assert c.post("/api/library/autocut-audio", json={"key": key2}).status_code == 422


def test_sample_project_takes_no_library_video(isolated):
    c, root = isolated
    data = root / "data"
    src = make_project(c, "Source")
    key = add_export(data, src["id"])
    demo = make_project(c, "Sample")
    p = storage.get_project(demo["id"])
    p["is_demo"] = True
    storage.save_project(p)
    assert c.post(f"/api/projects/{demo['id']}/library-import", json={"key": key}).status_code == 409
