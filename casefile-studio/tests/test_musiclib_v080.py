"""v0.4.80 The music library: original studio scores (musicgen) and free CC0 tracks (musicbank). No network:
every download here goes through a fake fetch or a mock HTTP transport."""
from __future__ import annotations

import hashlib
import io
import json
import time
import wave
import zipfile

import httpx
import numpy as np
import pytest

import musicbank
import musicgen


def _wav(path):
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(np.float32) / 32767
        return x, w.getframerate()


def tone_ogg_bytes(seed=1, n=4000):
    """Stand-in audio bytes (the library only checks the checksum; the format is the source's)."""
    return np.random.default_rng(seed).integers(0, 255, n, dtype=np.uint8).tobytes()


# ---------------------------------------------------------------- studio scores
def test_chords_parse_and_voice_in_range():
    low, tones = musicgen.chord("Dm")
    assert len(tones) == 4 and tones[0] == low
    assert all(55 <= m <= 79 for m in tones[1:])
    assert musicgen.chord("C/E")[0] % 12 == 4          # the bass note of a slash chord
    assert musicgen.chord("Bb")[1][1:] != musicgen.chord("Bbm")[1][1:]
    with pytest.raises(ValueError):
        musicgen.chord("Cxyz")


def test_every_style_is_valid_and_tagged():
    keys = [s.key for s in musicgen.STYLES]
    assert len(keys) == len(set(keys)) >= 25
    assert musicgen.STYLES[0].key == "legend" and musicgen.STYLES[0].sports      # the sports score, kept, first
    niches = {n for s in musicgen.STYLES for n in s.niches}
    assert {"truecrime", "football", "boxing", "wrestling", "entertainment", "history", "business", "psychology",
            "faith", "general"} <= niches
    moods = {m for s in musicgen.STYLES for m in s.moods}
    assert {"sad", "emotional", "triumphant", "tense", "calm", "upbeat"} <= moods
    for s in musicgen.STYLES:
        if s.sports:
            continue
        for _, name in s.arc:
            assert name in s.sections, (s.key, name)
        for c in s.prog + s.lift:
            musicgen.chord(c)
        assert s.drums in musicgen._DRUMS
        assert s.piano in ("arp8", "arp16", "sparse", "chords", "melody")


@pytest.mark.parametrize("key", [s.key for s in musicgen.STYLES])
def test_every_style_renders_clean_audio(tmp_path, key):
    path = musicgen.render(key, tmp_path / f"{key}.wav", 8.0)
    x, sr = _wav(path)
    assert sr == musicgen.SR and abs(len(x) / sr - 8.0) < 0.05
    assert np.isfinite(x).all()
    peak = np.abs(x).max()
    assert 0.6 < peak <= 0.95                              # normalised to -1 dBFS, never clipped
    rms = float(np.sqrt((x ** 2).mean()))
    assert rms > 0.03                                      # it plays (no silent sections)
    assert np.abs(x[-200:]).max() < 0.05                   # faded out at the end


def test_long_score_is_written_in_pieces_and_matches(tmp_path):
    """A score longer than one piece (a minute) has no seam where the pieces join."""
    path = musicgen.render("cold-case", tmp_path / "long.wav", 130.0)
    x, sr = _wav(path)
    assert abs(len(x) / sr - 130) < 0.05
    m = x.mean(1)
    seg = m[: len(m) // sr * sr].reshape(-1, sr)
    level = np.sqrt((seg ** 2).mean(1))
    assert level[2:-4].min() > 0.25 * np.median(level)     # no dropouts at the piece boundaries


def test_studio_catalog_lists_every_style_without_credit():
    cat = musicgen.catalog()
    assert [c["id"] for c in cat] == [f"studio:{s.key}" for s in musicgen.STYLES]
    assert all("no credit" in c["license"].lower() for c in cat)


# ---------------------------------------------------------------- CC0 sources: only CC0 is ever listed
def test_freepd_index_keeps_only_category_tracks():
    files = {"result": [
        {"name": "epic/Night Vigil.mp3", "source": "original", "sha1": "a" * 40, "size": "100", "length": "288.3",
         "artist": "Kevin MacLeod"},
        {"name": "horror/Something Dark.mp3", "source": "original", "sha1": "b" * 40, "size": "50", "length": "60"},
        {"name": "epic/Night Vigil.png", "source": "derivative", "sha1": "c" * 40},
        {"name": "Animals Of The ABC Islands _ Wild Caribbean _ BBC Earth.mp3", "source": "original", "sha1": "d" * 40},
        {"name": "Page2/2006-June-26.mp3", "source": "original", "sha1": "e" * 40},
    ]}
    out = musicbank._freepd(json.dumps(files).encode())
    assert [t["title"] for t in out] == ["Night Vigil", "Something Dark"]
    vigil = out[0]
    assert vigil["license"] == "CC0-1.0" and vigil["sha1"] == "a" * 40 and vigil["artist"] == "Kevin MacLeod"
    assert "epic" in vigil["moods"] and "sad" in vigil["moods"]          # FreePD's category + the title
    assert vigil["url"] == "https://archive.org/download/freepd/epic/Night%20Vigil.mp3"
    assert "dark" in out[1]["moods"]


def test_github_indexes_drop_everything_but_cc0():
    oga = {"sounds": [
        {"id": "music-snowfall", "name": "Snowfall", "category": "Music", "file": "music-snowfall.ogg", "duration": 60.7,
         "bytes": 10, "license": "CC0-1.0", "sha256": "f" * 64, "source": "https://opengameart.org/content/snowfall"},
        {"id": "music-jingle-hit-1", "name": "Orchestra hit jingle 1", "category": "Music", "file": "j.ogg",
         "duration": 1.2, "bytes": 5, "license": "CC0-1.0", "sha256": "e" * 64, "author": "Kenney"},
        {"id": "music-anime-j-rock-intro", "name": "Anime J Rock Intro", "category": "Music", "file": "x.mp3",
         "duration": 45, "license": "Free", "sha256": "d" * 64},
        {"id": "ambience-forest", "name": "Forest", "category": "Ambience", "file": "f.ogg", "license": "CC0-1.0",
         "sha256": "c" * 64},
    ]}
    out = musicbank._oga(json.dumps(oga).encode())
    assert [t["id"] for t in out] == ["oga:music-snowfall", "oga:music-jingle-hit-1"]
    assert out[1]["moods"][0] == "stinger" and out[1]["category"] == "Jingle"
    assert out[0]["url"][0].startswith("https://raw.githubusercontent.com/AlienOmen/ufo-cut-assets/main/audio/")

    gbm = {"tracks": [
        {"id": "a", "title": "Miles Ahead", "artist": "AW", "license": "CC0-1.0", "sha256": "1" * 64, "file": "m/a.mp3",
         "moods": ["piano", "film"], "vocals": False},
        {"id": "b", "title": "By Track", "artist": "X", "license": "CC-BY-4.0", "sha256": "2" * 64, "file": "m/b.mp3"},
        {"id": "c", "title": "Sung", "artist": "Y", "license": "CC0-1.0", "sha256": "3" * 64, "file": "m/c.mp3",
         "vocals": True},
    ]}
    out = musicbank._ccmixter(json.dumps(gbm).encode())
    assert [t["title"] for t in out] == ["Miles Ahead"]                   # no CC-BY, no vocals
    assert {"calm", "dramatic"} <= set(out[0]["moods"])

    lib = {"tracks": [
        {"id": "unsolved-investigation", "title": "Unsolved Investigation", "mood": "Suspense", "style": "Ambient",
         "path": "music/suspense/ambient/unsolved-investigation.ogg", "author": "isaiah658", "license": "CC0-1.0",
         "sha256": "4" * 64, "bytes": 9, "durationMs": 48000, "source": "https://opengameart.org/x"},
        {"id": "abstraction-1", "title": "Ludum Dare 28 05", "mood": "Unspecified", "style": "Spooky", "path": "music/a.ogg",
         "author": "Abstraction / Tallbeard Studios (Ben Burnes)", "license": "CC0-1.0", "sha256": "5" * 64},
        {"id": "nope", "title": "No", "license": "CC-BY-4.0", "sha256": "6" * 64, "path": "x.ogg"},
    ]}
    out = musicbank._cc0lib(json.dumps(lib).encode())
    assert [t["id"] for t in out] == ["cc0lib:unsolved-investigation", "cc0lib:abstraction-1"]
    assert {"tense", "mysterious"} <= set(out[0]["moods"]) and out[0]["zip"]["member"].endswith(".ogg")
    assert "not a licence condition" in out[1]["note"]


def test_picks_follow_the_niche():
    tracks = musicgen.catalog() + [
        {"id": "cc0:fun", "kind": "cc0", "moods": ["playful", "upbeat"], "downloaded": False},
        {"id": "cc0:dark", "kind": "cc0", "moods": ["dark", "tense"], "downloaded": False},
        {"id": "cc0:jingle", "kind": "cc0", "moods": ["stinger"], "downloaded": True},
    ]
    tc = musicbank.picks(tracks, "truecrime", 40)
    assert tc[0].startswith("studio:") and "cc0:dark" in tc and "cc0:fun" not in tc and "cc0:jingle" not in tc
    assert musicbank.picks(tracks, "entertainment", 40).index("cc0:fun") >= 0
    assert musicbank.picks(tracks, "football", 3)[0] in ("studio:final-whistle", "studio:legend", "studio:golden-boot")


# ---------------------------------------------------------------- downloading: verified or not kept
def _catalog(data, key, tracks):
    (data / "music" / "catalog").mkdir(parents=True, exist_ok=True)
    (data / "music" / "catalog" / f"{key}.json").write_text(json.dumps({"source": key, "tracks": tracks}))


def test_download_keeps_only_verified_files(tmp_path, monkeypatch):
    good, bad = tone_ogg_bytes(1), tone_ogg_bytes(2)
    _catalog(tmp_path, "oga", [
        {"id": "oga:good", "title": "Good", "artist": "A", "moods": ["calm"], "bytes": len(good), "ext": "ogg",
         "sha256": hashlib.sha256(good).hexdigest(), "url": ["https://example.invalid/good.ogg"], "license": "CC0-1.0",
         "page": "https://opengameart.org/content/good"},
        {"id": "oga:bad", "title": "Bad", "moods": ["calm"], "bytes": len(bad), "ext": "ogg",
         "sha256": hashlib.sha256(good).hexdigest(), "url": ["https://example.invalid/bad.ogg"], "license": "CC0-1.0"},
        {"id": "oga:nosum", "title": "No sum", "moods": ["calm"], "ext": "ogg", "url": ["https://example.invalid/n.ogg"],
         "license": "CC0-1.0"},
    ])
    served = {"good.ogg": good, "bad.ogg": bad, "n.ogg": good}
    monkeypatch.setattr(musicbank, "fetch_from", lambda urls, *a, **k: (served[urls[0].rsplit("/", 1)[1]], urls[0]))
    r = musicbank.download(tmp_path, ["oga:good", "oga:bad", "oga:nosum", "oga:unknown"])
    assert r["added"] == ["oga:good"]
    why = dict(r["failed"])
    assert "checksum" in why["oga:bad"] and "no published checksum" in why["oga:nosum"] and "oga:unknown" in why
    lib = musicbank.library(tmp_path)
    assert set(lib) == {"oga:good"}
    rec = lib["oga:good"]
    assert rec["sha256_file"] == hashlib.sha256(good).hexdigest() and rec["license"] == "CC0-1.0"
    assert rec["origin"] == "https://example.invalid/good.ogg"
    assert musicbank.file_for(tmp_path, "oga:good").read_bytes() == good
    assert not list((tmp_path / "music" / "files" / "oga").glob("bad*"))
    assert musicbank.download(tmp_path, ["oga:good"])["skipped"] == ["oga:good"]
    assert "CC0 1.0" in musicbank.licence_text(rec) and "No credit required" in musicbank.licence_text(rec)
    assert musicbank.remove(tmp_path, "oga:good") and not musicbank.library(tmp_path)


def test_one_track_is_read_out_of_a_zip_pack_with_range_requests(tmp_path, monkeypatch):
    """The 252 MB pack is never downloaded whole: only the central directory and the one member."""
    members = {f"music/x/{i}.ogg": tone_ogg_bytes(i, 30000) for i in range(6)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for k, v in members.items():
            z.writestr(k, v)
    pack = buf.getvalue()
    sent = {"bytes": 0}

    def handler(req):
        if req.url.host == "github.com":
            return httpx.Response(302, headers={"location": "https://storage.example/pack.zip?sig=1"})
        a, b = req.headers["range"].split("=")[1].split("-")
        a, b = int(a), min(int(b), len(pack) - 1)
        sent["bytes"] += b - a + 1
        return httpx.Response(206, content=pack[a:b + 1], headers={"content-range": f"bytes {a}-{b}/{len(pack)}"})

    monkeypatch.setattr(musicbank, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler),
                                                                    follow_redirects=True))
    want = "music/x/3.ogg"
    _catalog(tmp_path, "cc0lib", [{"id": "cc0lib:three", "title": "Three", "moods": ["ambient"], "ext": "ogg",
                                   "bytes": len(members[want]), "sha256": hashlib.sha256(members[want]).hexdigest(),
                                   "zip": {"url": musicbank.JFPX_PACK, "member": want}, "url": None,
                                   "license": "CC0-1.0"}])
    r = musicbank.download(tmp_path, ["cc0lib:three"])
    assert r["added"] == ["cc0lib:three"], r
    assert musicbank.file_for(tmp_path, "cc0lib:three").read_bytes() == members[want]
    assert musicbank.library(tmp_path)["cc0lib:three"]["origin"] == musicbank.JFPX_PACK


def test_unreachable_library_says_so(tmp_path, monkeypatch):
    def refuse(req):
        raise httpx.ConnectError("no network")
    monkeypatch.setattr(musicbank, "_client", lambda: httpx.Client(transport=httpx.MockTransport(refuse)))
    with pytest.raises(musicbank.FetchError, match="Check the internet connection"):
        musicbank.refresh(tmp_path, "oga")
    assert musicbank.cached_catalog(tmp_path, "oga") is None


# ---------------------------------------------------------------- the app
def wait_job(server, job_id, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        j = server.JOBS[job_id]
        if j["status"] not in ("queued", "running"):
            return j
        time.sleep(0.1)
    raise AssertionError("job did not finish")


def test_library_routes(isolated, monkeypatch):
    import app as server
    client, root = isolated
    data = server.DATA
    pid = client.post("/api/projects", json={"title": "Lib", "target_minutes": 20, "niche": "truecrime"}).json()["id"]

    d = client.get("/api/musiclib", params={"niche": "truecrime"}).json()
    assert len(d["tracks"]) == len(musicgen.STYLES) and not any(s["loaded"] for s in d["sources"])
    assert d["picks"][0] == "studio:cold-case"
    r = client.get("/api/musiclib/audio/studio:empty-chair")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav" and len(r.content) > 1_000_000
    assert client.get("/api/musiclib/audio/oga:missing").status_code == 404

    # a studio score is written for the timeline (3 minutes when there is none yet) and becomes the music
    monkeypatch.setattr(musicbank, "project_length", lambda p: 12.0)
    j = client.post(f"/api/projects/{pid}/musiclib/use", json={"track_id": "studio:empty-chair"}).json()
    assert wait_job(server, j["job_id"])["status"] == "done"
    p = client.get(f"/api/projects/{pid}").json()
    music = next(a for a in p["assets"] if a["id"] == p["music_id"])
    assert music["name"] == "Studio score - Empty Chair.wav" and music["generated"] and music["duration"] == 13.0
    # the same score at the same length again: no second file
    r = client.post(f"/api/projects/{pid}/musiclib/use", json={"track_id": "studio:empty-chair"}).json()
    assert "already in your media" in r["summary"]
    assert len(client.get(f"/api/projects/{pid}").json()["assets"]) == 1

    # a CC0 track: catalogue loaded, then "Use" downloads, verifies and copies it in
    audio = tone_ogg_bytes(7)
    index = {"sounds": [{"id": "music-snowfall", "name": "Snowfall", "category": "Music", "file": "music-snowfall.ogg",
                         "duration": 60.7, "bytes": len(audio), "license": "CC0-1.0",
                         "sha256": hashlib.sha256(audio).hexdigest(), "source": "https://opengameart.org/content/snowfall"}]}

    def fake(urls, *a, **k):
        u = urls[0] if isinstance(urls, list) else urls
        return (json.dumps(index).encode() if u.endswith("manifest.json") else audio), u
    monkeypatch.setattr(musicbank, "fetch_from", fake)
    j = client.post(f"/api/projects/{pid}/musiclib/refresh", json={"source": "oga"}).json()
    assert "1 free (CC0) tracks" in wait_job(server, j["job_id"])["result"]["summary"]
    j = client.post(f"/api/projects/{pid}/musiclib/use", json={"track_id": "oga:music-snowfall"}).json()
    assert wait_job(server, j["job_id"])["status"] == "done"
    p = client.get(f"/api/projects/{pid}").json()
    music = next(a for a in p["assets"] if a["id"] == p["music_id"])
    assert music["library_track"]["id"] == "oga:music-snowfall" and music["library_track"]["license"] == "CC0-1.0"
    assert "CC0 1.0" in music["license"]
    assert (data / "music" / "library.json").exists()
    d = client.get("/api/musiclib").json()
    snow = next(t for t in d["tracks"] if t["id"] == "oga:music-snowfall")
    assert snow["downloaded"] and snow["preview"].startswith("/api/musiclib/audio/")
    assert client.get(snow["preview"]).content == audio
    assert client.post(f"/api/projects/{pid}/musiclib/download", json={"source": "oga"}).status_code == 422
    assert client.delete("/api/musiclib/track/oga:music-snowfall").json()["ok"]
    assert client.post(f"/api/projects/{pid}/musiclib/use", json={"track_id": "studio:nope"}).status_code == 404
