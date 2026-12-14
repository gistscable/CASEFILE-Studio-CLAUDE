"""v0.5.2 The per-file upload limit is one setting (MAX_UPLOAD_MB in app.py, or CASEFILE_MAX_UPLOAD_MB), 10 GB by
default. The browser reads it from /api/bootstrap. A big file that takes long to read for its waveform keeps uploading
(no waveform) instead of failing."""
import io
import subprocess

from PIL import Image

import app as server
import renderer


def test_default_is_10_gb_and_the_browser_gets_it(isolated):
    c, _ = isolated
    if not __import__("os").environ.get("CASEFILE_MAX_UPLOAD_MB"):
        assert server.MAX_UPLOAD_MB == 10240
    cfg = c.get("/api/bootstrap").json()["config"]
    assert cfg["max_upload_mb"] == server.MAX_UPLOAD_MB
    assert c.get("/api/config").json()["max_upload_mb"] == server.MAX_UPLOAD_MB


def test_limit_text():
    assert server.upload_limit_text(10240) == "10 GB"
    assert server.upload_limit_text(512) == "512 MB"
    assert server.upload_limit_text(1536) == "1.5 GB"


def test_a_file_over_the_limit_is_refused_and_one_under_it_is_kept(isolated, monkeypatch):
    c, _ = isolated
    monkeypatch.setattr(server, "MAX_UPLOAD_MB", 1)
    p = c.post("/api/projects", json={"title": "Upload limit"}).json()
    big = io.BytesIO(b"\0" * (2 * 1024 * 1024))
    r = c.post(f"/api/projects/{p['id']}/upload", files=[("files", ("big.mp3", big, "audio/mpeg"))])
    assert r.status_code == 422 and "1 MB" in r.json()["detail"] and "MAX_UPLOAD_MB" in r.json()["detail"]
    buf = io.BytesIO()
    Image.new("RGB", (64, 36), (20, 30, 40)).save(buf, "PNG")
    buf.seek(0)
    r = c.post(f"/api/projects/{p['id']}/upload", files=[("files", ("still.png", buf, "image/png"))])
    assert r.status_code == 200, r.text
    assert any(a["name"] == "still.png" for a in r.json()["assets"])


def test_a_slow_waveform_does_not_fail_the_upload(tmp_path, monkeypatch):
    f = tmp_path / "long.wav"
    f.write_bytes(b"\0" * 1024)
    seen = {}

    def slow(cmd, **kw):
        seen["timeout"] = kw.get("timeout")
        raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))

    monkeypatch.setattr(renderer.subprocess, "run", slow)
    assert renderer.waveform(f) == []
    assert seen["timeout"] >= 120
