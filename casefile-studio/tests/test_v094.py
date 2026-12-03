"""v0.4.94 Free up space, the version label, and the Mac double-click files.

- The start page's "Free up space": cache, leftover work folders, old job records, old safety copies
  and unused files (ticked by default), and the finished videos you tick. Projects, footage, guides,
  timings, voice files and settings are never touched, nor any file the undo history still names.
- The version shown in the app comes from package.json (it was typed in by hand: stuck at 0.4.85).
- "Start Casefile.command" builds from its own folder; "Clean Docker.command" never deletes volumes.
"""
import json
import os
import re
import stat
import subprocess
import time
from pathlib import Path

import app as server
import casedesk
import cleanup
import storage

APP = Path(__file__).resolve().parents[1]
OLD = time.time() - 30 * 86400


def write(path, data=b"x" * 1000, mtime=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())
    if mtime:
        os.utime(path, (mtime, mtime))
    return path


def make_project(c, title="Cleanup QA"):
    return c.post("/api/projects", json={"title": title, "mode": "narration"}).json()


def seed(data, pid):
    """A project with one used upload, one removed upload, one removed upload that undo still needs,
    a render, a re-cut, and every kind of leftover."""
    media = data / "media" / pid
    used = write(media / "aaaaaaaaaaaaaaaa.mp4", mtime=OLD)
    write(media / "aaaaaaaaaaaaaaaa-thumb.jpg", mtime=OLD)
    gone = write(media / "bbbbbbbbbbbbbbbb.mp4", b"y" * 5000, mtime=OLD)
    undo = write(media / "cccccccccccccccc.mp4", mtime=OLD)
    fresh = write(media / "dddddddddddddddd.mp4")  # an upload in progress
    named = write(media / "S01.mp4", mtime=OLD)  # not an id-shaped name: never judged
    voice = write(media / "voice" / "sample.wav", mtime=OLD)
    timing = write(media / "timing" / "eeeeeeeeeeeeeeee.json", mtime=OLD)
    p = storage.get_project(pid)
    p["assets"].append({"id": storage.uid(), "name": "clip.mp4", "kind": "video",
                        "path": f"media/{pid}/aaaaaaaaaaaaaaaa.mp4", "url": f"/media/{pid}/aaaaaaaaaaaaaaaa.mp4",
                        "thumbnail": f"/media/{pid}/aaaaaaaaaaaaaaaa-thumb.jpg"})
    p["exports"] = [{"id": "1111111111111111", "title": p["title"], "created_at": "2026-11-01T10:00:00+00:00",
                     "url": "/exports/1111111111111111/documentary.mp4", "duration": 61.0},
                    {"id": "2222222222222222", "title": p["title"], "created_at": "2026-11-02T10:00:00+00:00",
                     "url": "/exports/2222222222222222/documentary.mp4", "duration": 62.0}]
    storage.save_project(p)
    write(data / "history" / f"{pid}.json", json.dumps({"undo": [{"assets": [{"path": f"media/{pid}/cccccccccccccccc.mp4"}]}]}))
    write(data / "exports" / "1111111111111111" / "documentary.mp4", b"r" * 20000)
    write(data / "exports" / "2222222222222222" / "documentary.mp4", b"r" * 30000)
    write(data / "exports" / "3333333333333333" / "documentary.mp4", b"o" * 7000)  # no project lists it
    state = casedesk.load(data, pid)
    state["recuts"] = [{"id": "rc1", "at": "2026-11-03T10:00:00+00:00", "duration": 70.0}]
    casedesk.save(data, pid, state)
    write(media / "recut" / "rc1.mp4", b"c" * 40000)
    write(media / "recut" / "rc1-check" / "1.jpg")
    # leftovers
    write(data / "cache" / "motion" / "abc" / "00001.webp", b"m" * 3000)
    write(data / "cache" / "sfx" / "lib-9" / "whoosh.wav", b"s" * 2000)
    write(data / "fetch-work" / f"{pid}-local" / "part.mp4", b"w" * 4000)
    write(data / "jobs" / "j1.json", json.dumps({"id": "j1", "project_id": pid, "kind": "export", "status": "done", "updated_at": "2026-11-01"}))
    write(data / "jobs" / "j2.json", json.dumps({"id": "j2", "project_id": pid, "kind": "export", "status": "done", "updated_at": "2026-11-02"}))
    write(data / "recovery-backups" / f"{pid}-old.json", "{}", mtime=OLD)
    write(data / "recovery-backups" / f"{pid}-older.json", "{}", mtime=OLD - 100)
    orphan = write(data / "media" / "ffffffffffffffff" / "x.mp4", b"z" * 6000, mtime=OLD)  # a deleted project's folder
    return dict(used=used, gone=gone, undo=undo, fresh=fresh, named=named, voice=voice, timing=timing, orphan=orphan)


def test_scan_measures_each_part_and_lists_videos(isolated):
    c, root = isolated
    data = root / "data"
    pid = make_project(c)["id"]
    seed(data, pid)
    r = c.get("/api/cleanup").json()
    cats = {x["id"]: x for x in r["categories"]}
    assert list(cats) == ["cache", "work", "jobs", "backups", "unused"]
    assert cats["cache"]["bytes"] == 5000 and cats["work"]["bytes"] == 4000
    assert cats["jobs"]["count"] == 1  # the newest export record stays
    assert cats["backups"]["count"] == 1  # the newest safety copy stays
    assert cats["unused"]["bytes"] == 5000 + 6000 + 7000  # removed upload, deleted project folder, unlisted render
    vids = {(v["kind"], v["id"]): v for v in r["videos"]}
    assert set(vids) == {("render", "1111111111111111"), ("render", "2222222222222222"), ("recut", "rc1")}
    assert vids[("render", "2222222222222222")]["size"] == 30000 and vids[("recut", "rc1")]["size"] == 41000
    assert [v["id"] for v in r["videos"]] == ["rc1", "2222222222222222", "1111111111111111"]  # newest first
    assert r["busy"] == []


def test_clean_keeps_projects_and_everything_still_named(isolated):
    c, root = isolated
    data = root / "data"
    pid = make_project(c)["id"]
    f = seed(data, pid)
    r = c.post("/api/cleanup", json={"categories": list(cleanup.ORDER)})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["freed"] == 5000 + 4000 + out["freed_by"]["jobs"] + out["freed_by"]["backups"] + 18000
    for k in ("used", "undo", "fresh", "named", "voice", "timing"):
        assert f[k].exists(), k
    assert not f["gone"].exists() and not f["orphan"].parent.exists()
    assert not (data / "cache" / "motion").exists() and not (data / "fetch-work" / f"{pid}-local").exists()
    assert (data / "jobs" / "j2.json").exists() and not (data / "jobs" / "j1.json").exists()
    assert "j1" not in server.JOBS
    assert (data / "recovery-backups" / f"{pid}-old.json").exists()
    # videos are never deleted unless ticked
    assert (data / "exports" / "1111111111111111").exists() and (data / "media" / pid / "recut" / "rc1.mp4").exists()
    assert not (data / "exports" / "3333333333333333").exists()  # unlisted by any project
    assert (data / "projects" / f"{pid}.json").exists()
    assert len(c.get(f"/api/projects/{pid}").json()["exports"]) == 2
    assert all(x["bytes"] == 0 for x in out["scan"]["categories"] if x["id"] in ("cache", "work"))


def test_ticked_videos_go_with_their_records(isolated):
    c, root = isolated
    data = root / "data"
    pid = make_project(c)["id"]
    seed(data, pid)
    r = c.post("/api/cleanup", json={"videos": [
        {"kind": "render", "project_id": pid, "id": "1111111111111111"},
        {"kind": "recut", "project_id": pid, "id": "rc1"},
    ]}).json()
    assert r["removed"]["videos"] == 2 and r["freed_by"]["videos"] == 20000 + 41000
    assert r["projects_changed"] == [pid]
    assert not (data / "exports" / "1111111111111111").exists()
    assert (data / "exports" / "2222222222222222").exists()
    assert not (data / "media" / pid / "recut" / "rc1.mp4").exists()
    assert not (data / "media" / pid / "recut" / "rc1-check").exists()
    p = c.get(f"/api/projects/{pid}").json()
    assert [x["id"] for x in p["exports"]] == ["2222222222222222"]
    assert casedesk.load(data, pid)["recuts"] == []
    assert (data / "cache" / "motion").exists()  # no category ticked: cache stays


def test_only_offered_videos_can_be_deleted(isolated):
    c, root = isolated
    data = root / "data"
    pid = make_project(c)["id"]
    seed(data, pid)
    demo = next(p for p in storage.projects() if p.get("is_demo"))["id"] if any(p.get("is_demo") for p in storage.projects()) else None
    bad = [{"kind": "render", "project_id": pid, "id": "../../projects"},
           {"kind": "recut", "project_id": "../x", "id": "rc1"},
           {"kind": "render", "project_id": pid, "id": "3333333333333333"}]
    if demo:
        bad.append({"kind": "render", "project_id": demo, "id": "x"})
    r = c.post("/api/cleanup", json={"videos": bad}).json()
    assert r["removed"]["videos"] == 0 and r["freed"] == 0
    assert (data / "projects" / f"{pid}.json").exists() and (data / "exports" / "3333333333333333").exists()


def test_nothing_is_deleted_while_a_job_runs(isolated):
    c, root = isolated
    data = root / "data"
    pid = make_project(c)["id"]
    seed(data, pid)
    server.JOBS["busy1"] = {"id": "busy1", "project_id": pid, "kind": "export", "status": "running"}
    try:
        assert c.get("/api/cleanup").json()["busy"] == ["export"]
        r = c.post("/api/cleanup", json={"categories": ["cache"]})
        assert r.status_code == 409 and "Wait" in r.text
        assert (data / "cache" / "motion").exists()
    finally:
        server.JOBS.pop("busy1", None)


def test_needs_a_choice(isolated):
    c, _ = isolated
    assert c.post("/api/cleanup", json={}).status_code == 422
    assert c.post("/api/cleanup", json={"categories": ["projects", "media"]}).status_code == 422


def test_links_out_of_the_data_folder_are_never_followed(isolated, tmp_path):
    c, root = isolated
    data = root / "data"
    outside = write(tmp_path / "precious" / "keep.mp4", b"k" * 100)
    (data / "cache").mkdir(parents=True, exist_ok=True)
    (data / "cache" / "link").symlink_to(outside.parent, target_is_directory=True)
    c.post("/api/cleanup", json={"categories": ["cache"]})
    assert outside.exists()


def test_sample_project_files_are_never_unused(isolated):
    c, root = isolated
    data = root / "data"
    demo = [p for p in storage.projects() if p.get("is_demo")]
    pid = demo[0]["id"] if demo else make_project(c, "Sample")["id"]
    if not demo:
        p = storage.get_project(pid)
        p["is_demo"] = True
        storage.save_project(p)
    f = write(data / "media" / pid / "9999999999999999.jpg", mtime=OLD)
    paths = cleanup.category_paths(data)["unused"]
    assert f not in paths


# ------------------------------------------------------------------ the version label


def test_version_label_comes_from_package_json():
    main = (APP / "web/src/main.jsx").read_text()
    assert not re.search(r'const APP_VERSION = "\d', main)
    assert 'import { version as PACKAGE_VERSION } from "../../package.json"' in main
    v = json.loads((APP / "package.json").read_text())["version"]
    built = (APP / "web/assets/app.js").read_text()
    assert f'"{v}"' in built and '"0.4.85"' not in built


def test_version_is_0_4_94():
    v = json.loads((APP / "package.json").read_text())["version"]
    assert tuple(map(int, v.split("."))) >= (0, 4, 94) and server.app.version == v
    html = (APP / "web/index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
    assert (APP / "prompts/3_Editor_Add-on_for_Casefile_Studio.md").read_text().startswith(f"# Editor Add-on for Casefile Studio (v{v})")


# ------------------------------------------------------------------ Mac double-click files


def test_mac_files_are_valid_executable_and_safe():
    for name in ("Start Casefile.command", "Clean Docker.command"):
        f = APP / name
        assert f.stat().st_mode & stat.S_IXUSR, name
        assert f.read_text().startswith("#!/bin/bash"), name
        subprocess.run(["bash", "-n", str(f)], check=True)
        text = f.read_text()
        for danger in ("--volumes", "volume rm", "volume prune", "system prune", "rm -rf"):
            assert danger not in text, (name, danger)
    start = (APP / "Start Casefile.command").read_text()
    assert 'cd "$(dirname "$0")"' in start and 'docker build -t "$IMAGE" .' in start
    assert '"${URL}/healthz"' in start and "/api/health" not in start  # the address the app really answers
    assert '-v "${VOLUME}:/app/data"' in start and "VOLUME=casefile-data" in start and "-e PORT=8000" in start
    clean = (APP / "Clean Docker.command").read_text()
    assert "docker image prune -f" in clean and "docker builder prune -f" in clean
    assert "Your projects are safe" in clean
    assert "*.command" in (APP / ".dockerignore").read_text()


def test_mac_files_are_executable_in_git():
    out = subprocess.run(["git", "ls-files", "-s", "Start Casefile.command", "Clean Docker.command"],
                         cwd=APP, capture_output=True, text=True).stdout
    if out.strip():  # once committed
        assert all(line.startswith("100755") for line in out.strip().splitlines()), out
