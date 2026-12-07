"""v0.4.98 Set the narration's speed in words a minute (Colab card): Colab paces the MP3, adding it checks
again, and the narration already in a project can be set too. Pauses keep their length; off = as before."""
import hashlib
import io
import json
import subprocess
import zipfile

import pytest

import app as server
import autotiming
import colabvoice
import voicegen
import voicepace
from test_episode import SCRIPT
from test_recut_delete import wait
from test_recut_fetch_colab import run_notebook_step2, wav_bytes


def talk(path, seconds=70, on=5, off=2, codec=("-c:a", "libmp3lame", "-b:a", "192k")):
    """A stand-in narration: `on` seconds of 'speaking' (a tone), then `off` seconds of pause, repeated."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=220:d={seconds}:r=48000", "-af",
                    f"volume='if(lt(mod(t,{on + off}),{on}),0.4,0)':eval=frame", "-ac", "1", *codec, str(path)], check=True)
    return path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ------------------------------------------------------------ settings


def test_off_by_default_and_the_settings_stay_as_before():
    assert colabvoice.settings() == {"emotion": 0.5, "pace": 0.5, "seed": 7}
    for off in (None, 0, "", "abc", False, float("nan")):
        assert "wpm" not in colabvoice.settings(wpm=off)
    assert colabvoice.settings(wpm=150)["wpm"] == 150
    assert colabvoice.settings(wpm=40)["wpm"] == voicepace.WPM_MIN and colabvoice.settings(wpm=999)["wpm"] == voicepace.WPM_MAX
    assert colabvoice.settings(wpm="152.6")["wpm"] == 153
    assert colabvoice.plan("One two three four five six.", 150)["minutes"] == round(6 / 150, 1)


# ------------------------------------------------------------ measure and pace


def test_measure_counts_the_whole_file_and_while_speaking(tmp_path):
    f = talk(tmp_path / "n.mp3")
    m = voicepace.measure(f, 200)
    assert m["seconds"] == pytest.approx(70, abs=0.1)
    assert m["pause_count"] == 10 and m["pauses"] == pytest.approx(20, abs=0.3)
    assert m["wpm"] == pytest.approx(200 * 60 / m["seconds"], abs=0.1)
    assert m["speaking_wpm"] == pytest.approx(200 * 60 / m["speech"], abs=0.1) and m["speaking_wpm"] > m["wpm"]
    assert voicepace.tag_of(f) is None


@pytest.mark.parametrize("target", [150, 200])
def test_pacing_reaches_the_target_and_keeps_every_pause(tmp_path, target):
    f = talk(tmp_path / "n.mp3")
    before = voicepace.pauses(f)[1]
    r = voicepace.retime(f, tmp_path / "out.mp3", 200, target)
    assert r["changed"] and r["target"] == target and r["before"] == pytest.approx(171.4, abs=0.5)
    assert r["after"] == pytest.approx(target, rel=0.01)
    assert (r["factor"] < 1) == (target < r["before"])  # slower speaking for a lower target
    after = voicepace.pauses(tmp_path / "out.mp3")[1]
    assert len(after) == len(before)
    assert [round(b - a, 1) for a, b in after] == [round(b - a, 1) for a, b in before]  # each pause keeps its length
    assert voicepace.tag_of(tmp_path / "out.mp3") == target
    assert not (tmp_path / "out.mp3.pace").exists()  # working files cleaned up


def test_already_at_the_target_is_left_as_it_is_and_limits_are_reported(tmp_path):
    f = talk(tmp_path / "n.mp3")
    m = voicepace.measure(f, 200)
    r = voicepace.retime(f, tmp_path / "same.mp3", 200, round(m["wpm"]))
    assert not r["changed"] and r["after"] == pytest.approx(m["wpm"], abs=0.5)
    factor, limited = voicepace.plan(m, voicepace.WPM_MAX)
    assert factor == pytest.approx(m["speech"] / (200 * 60 / voicepace.WPM_MAX - m["pauses"])) and not limited
    assert voicepace.plan({**m, "pauses": 200}, 150) == (voicepace.FACTOR_MAX, True)  # pauses alone longer than the target
    with pytest.raises(ValueError):
        voicepace.retime(f, tmp_path / "x.mp3", 200, None)
    assert voicepace.clean_wpm(None) is None and voicepace.clean_wpm(10) == voicepace.WPM_MIN


def test_the_notebook_carries_the_same_code():
    step2 = "".join(colabvoice.notebook()["cells"][2]["source"])
    body = open(voicepace.__file__).read().split('"""', 2)[2]
    assert body.strip() in step2 and step2.index("def retime") < step2.index('paced = retime(')
    compile(step2, "step2", "exec")


# ------------------------------------------------------------ Colab and import


def colab_project(c, tmp_path, monkeypatch, wpm=None):
    p = c.post("/api/projects", json={"title": "Pace QA", "mode": "narration"}).json()
    url = "/api/projects/" + p["id"]
    assert c.post(url + "/episode/import", json={"role": "script", "text": SCRIPT, "filename": "script.md"}).status_code == 200
    c.post(url + "/voice/colab/sample", files={"files": ("me.wav", wav_bytes(12), "audio/wav")})
    v = c.patch(url + "/voice", json={"wpm": wpm}).json()
    heard = voicegen.spoken_text(SCRIPT).split()
    monkeypatch.setattr(autotiming, "available", lambda: True)
    monkeypatch.setattr(autotiming, "transcribe", lambda *a, **k: [{"word": w, "start": i * 0.1, "end": i * 0.1 + 0.1} for i, w in enumerate(heard)])
    return url, v


def make_mp3(c, url, tmp_path, monkeypatch, run):
    pack = c.post(url + "/voice/colab/pack", json={"source": "script"}).json()
    data = c.get(pack["colab"]["pack"]["url"]).content
    (tmp_path / run).mkdir(exist_ok=True)
    # a stand-in voice at a human speed (about 0.35 s a word), so 90-240 words a minute is in reach
    downloads, shown, said = run_notebook_step2(tmp_path / run, monkeypatch, data, "pack.zip", per_word=0.35)
    return tmp_path / run / downloads[0], pack, data


def test_voice_settings_turn_the_speed_on_and_off(isolated, tmp_path, monkeypatch):
    c, _ = isolated
    url, v = colab_project(c, tmp_path, monkeypatch)
    assert v["colab"]["settings"] == {"emotion": 0.5, "pace": 0.5, "seed": 7} and v["colab"]["plan_wpm"] == 145
    v = c.patch(url + "/voice", json={"wpm": 300}).json()
    assert v["colab"]["settings"]["wpm"] == voicepace.WPM_MAX
    v = c.patch(url + "/voice", json={"pace": 0.3}).json()
    assert v["colab"]["settings"] == {"emotion": 0.5, "pace": 0.3, "seed": 7, "wpm": voicepace.WPM_MAX}  # kept
    v = c.patch(url + "/voice", json={"wpm": None}).json()
    assert "wpm" not in v["colab"]["settings"]
    v = c.patch(url + "/voice", json={"wpm": 150}).json()
    pack = c.post(url + "/voice/colab/pack", json={"source": "script"}).json()["colab"]["pack"]
    meta = json.loads(zipfile.ZipFile(io.BytesIO(c.get(pack["url"]).content)).read("settings.json"))
    words = len(voicegen.spoken_text(SCRIPT).split())
    assert meta["wpm"] == 150 and pack["wpm"] == 150 and meta["minutes"] == round(words / 150, 1)


def test_colab_paces_the_mp3_and_adding_it_leaves_it_alone(isolated, tmp_path, monkeypatch):
    c, _ = isolated
    url, _ = colab_project(c, tmp_path, monkeypatch, wpm=150)
    mp3, pack, _ = make_mp3(c, url, tmp_path, monkeypatch, "run")
    words = pack["colab"]["pack"]["words"]
    assert voicepace.tag_of(mp3) == 150
    assert voicepace.measure(mp3, words)["wpm"] == pytest.approx(150, rel=0.015)
    r = c.post(url + "/voice/colab/result", files={"files": (mp3.name, mp3.read_bytes(), "audio/mpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["pace"]["changed"] is False and body["pace"]["by"] == "colab" and body["timing_started"]
    p = c.get(url).json()
    a = next(a for a in p["assets"] if a["id"] == p["narration_id"])
    assert sha(server.renderer.asset_path(a)) == sha(mp3)  # the very file Colab made
    assert a["voiced"]["wpm"]["target"] == 150
    assert wait(body["job_id"])["status"] == "done"
    assert c.get(url + "/voice").json()["colab"]["last_pace"]["by"] == "colab"


def test_adding_an_unpaced_mp3_sets_the_speed(isolated, tmp_path, monkeypatch):
    c, _ = isolated
    url, _ = colab_project(c, tmp_path, monkeypatch)  # an older pack: no speed
    mp3, pack, _ = make_mp3(c, url, tmp_path, monkeypatch, "run")
    assert voicepace.tag_of(mp3) is None
    words = pack["colab"]["pack"]["words"]
    was = voicepace.measure(mp3, words)
    target = int(was["wpm"] * 0.9)
    c.patch(url + "/voice", json={"wpm": target})
    body = c.post(url + "/voice/colab/result", files={"files": (mp3.name, mp3.read_bytes(), "audio/mpeg")}).json()
    assert body["pace"]["changed"] and body["pace"]["by"] == "casefile" and body["pace"]["before"] == pytest.approx(was["wpm"], abs=0.2)
    assert body["narration"]["name"] == "narration-cloned-voice.mp3"
    now = c.get(url + "/voice/pace").json()
    assert now["wpm"] == pytest.approx(target, rel=0.015) and now["tag"] == target and now["words"] == words
    assert now["pauses"] == pytest.approx(was["pauses"], abs=0.1)
    assert wait(body["job_id"])["status"] == "done"


def test_speed_off_adds_the_mp3_exactly_as_before(isolated, tmp_path, monkeypatch):
    c, _ = isolated
    url, _ = colab_project(c, tmp_path, monkeypatch)
    mp3, _, _ = make_mp3(c, url, tmp_path, monkeypatch, "run")
    body = c.post(url + "/voice/colab/result", files={"files": (mp3.name, mp3.read_bytes(), "audio/mpeg")}).json()
    assert "pace" not in body
    p = c.get(url).json()
    a = next(a for a in p["assets"] if a["id"] == p["narration_id"])
    assert sha(server.renderer.asset_path(a)) == sha(mp3) and "wpm" not in a["voiced"]
    assert c.get(url + "/voice").json()["colab"]["last_pace"] is None
    wait(body["job_id"])


def test_set_the_narration_already_in_the_project(isolated, tmp_path, monkeypatch):
    c, _ = isolated
    url, _ = colab_project(c, tmp_path, monkeypatch)
    mp3, _, _ = make_mp3(c, url, tmp_path, monkeypatch, "run")
    wait(c.post(url + "/voice/colab/result", files={"files": (mp3.name, mp3.read_bytes(), "audio/mpeg")}).json()["job_id"])
    old = c.get(url).json()["narration_id"]
    assert c.post(url + "/voice/pace", json={}).status_code == 422  # no speed set
    was = c.get(url + "/voice/pace").json()
    target = int(was["wpm"] * 1.1)
    r = c.post(url + "/voice/pace", json={"wpm": target})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["pace"]["changed"] and body["narration"]["name"] == f"narration-cloned-voice-{target}wpm.mp3"
    assert body["narration"]["generated"]  # still your cloned voice
    p = c.get(url).json()
    assert p["narration_id"] != old and any(a["id"] == old for a in p["assets"])  # the original is kept
    assert c.get(url + "/voice/pace").json()["wpm"] == pytest.approx(target, rel=0.015)
    assert wait(body["job_id"])["status"] == "done"
    # Again at another speed: the name does not pile up.
    c.patch(url + "/voice", json={"wpm": target - 20})
    again = c.post(url + "/voice/pace", json={}).json()
    assert again["narration"]["name"] == f"narration-cloned-voice-{target - 20}wpm.mp3"
    wait(again["job_id"])


def test_own_recording_can_be_set_too(isolated, tmp_path, monkeypatch):
    c, _ = isolated
    url, _ = colab_project(c, tmp_path, monkeypatch)
    words = len(voicegen.spoken_text(SCRIPT).split())
    f = talk(tmp_path / "my-recording.mp3", seconds=round(words * 60 / 170))
    asset = server.import_audio(url.rsplit("/", 1)[1], f, "my-recording.mp3", {})
    m = c.get(url + "/voice/pace").json()
    assert m["asset_id"] == asset["id"] and m["words"] == words
    body = c.post(url + "/voice/pace", json={"wpm": int(m["wpm"] * 0.95), "model": "base.en"}).json()
    assert body["narration"]["name"] == f"my-recording-{int(m['wpm'] * 0.95)}wpm.mp3" and not body["narration"]["generated"]
    wait(body["job_id"])
