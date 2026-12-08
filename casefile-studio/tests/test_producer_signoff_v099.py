"""v0.4.99 "Producer sign-off — skip the itemized review" accepts everything still blocking an export that a
sign-off can accept: pictures you replaced, rights notes, a soundbite's overrun… They stay listed as warnings
"(signed off)". A check that is new or changed later blocks again until you sign off again. What a sign-off
cannot make work (no picture, no narration, a missing file…) keeps blocking."""
import copy
import io
import subprocess

from PIL import Image

import editorial
import episode
import storage
from test_episode import api_project, tone_bytes


def jpeg(colour):
    out = io.BytesIO()
    Image.new("RGB", (640, 360), colour).save(out, format="JPEG")
    return out.getvalue()


def guided(c, root):
    p, url = api_project(c)
    source = root / "S03-synthetic-pattern.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x304552:s=320x180:r=24:d=4",
         "-f", "lavfi", "-i", "sine=frequency=1600:sample_rate=48000:duration=4",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(source)],
        check=True, capture_output=True,
    )
    files = [("files", ("S01-synthetic.jpg", jpeg("#283c47"), "image/jpeg")),
             ("files", (source.name, source.read_bytes(), "video/mp4"))]
    assert c.post(url + "/upload", data={"episode_role": "sources"}, files=files).status_code == 200
    r = c.post(url + "/upload", data={"episode_role": "narration"},
               files=[("files", ("synthetic-voice.wav", tone_bytes(), "audio/wav"))])
    voice = r.json()["assets"][-1]
    assert c.patch(url + "/episode/options", json={"narration_id": voice["id"]}).status_code == 200
    assert c.post(url + "/episode/autolink", json={}).status_code == 200
    assert c.post(url + "/episode/build", json={"allow_placeholders": True, "inspection": True}).status_code == 200
    return url


def replace_picture(c, url, index, name, colour):
    r = c.post(url + "/upload", files=[("files", (name, jpeg(colour), "image/jpeg"))])
    assert r.status_code == 200, r.text
    asset = next(a for a in r.json()["assets"] if a["name"] == name)
    p = c.get(url).json()
    scenes = copy.deepcopy(p["scenes"])
    target = [k for k, s in enumerate(scenes) if s.get("guide_cue_id") and not s.get("insert_audio")][index]
    scenes[target].update(asset_id=asset["id"], trim_start=0, replaced=True, source_label="")
    assert c.patch(url, json={"scenes": scenes}).status_code == 200
    return asset, target


def blocking(pre):
    return [i for i in pre["issues"] if i["blocks_final"]]


def test_replaced_pictures_and_their_rights_notes_are_accepted_by_the_producer_signoff(isolated):
    c, root = isolated
    url = guided(c, root)
    assert c.post(url + "/signoff", json={"confirmed": True}).json()["ready_for_final"]

    # You replace a picture on the Edit page: a file the guide did not link, with no rights note yet.
    panel, at = replace_picture(c, url, 0, "panel-2-middle-clean.jpg", "#7a5533")
    pre = c.get(url + "/preflight").json()
    codes = {i["code"] for i in blocking(pre)}
    assert {"episode_unapproved_source", "rights_notes"} <= codes
    unapproved = next(i for i in pre["issues"] if i["code"] == "episode_unapproved_source")
    assert f"Scene {at + 1} (panel-2-middle-clean.jpg, you replaced the picture)" in unapproved["detail"]
    assert "use Producer sign-off again" not in unapproved["detail"]  # that sign-off had nothing to accept
    assert unapproved["blocks_draft"]  # unchanged rule: it blocks every export until accepted

    body = c.post(url + "/signoff", json={"confirmed": True}).json()
    assert body["ready_for_final"], body["remaining_blockers"]
    assert "A scene uses an unapproved guide file" in body["signed_blockers"]
    p = c.get(url).json()
    assert p["scenes"][at]["asset_id"] == panel["id"]  # your picture stays: nothing in the cut changed
    assert next(a for a in p["assets"] if a["id"] == panel["id"])["license"].startswith("Producer sign-off")
    pre = c.get(url + "/preflight").json()
    assert pre["ready_for_final"] and pre["ready_for_draft"]
    shown = next(i for i in pre["issues"] if i["code"] == "episode_unapproved_source")
    assert shown["severity"] == "warning" and shown["title"].endswith("(signed off)")  # still listed
    assert not shown["blocks_draft"] and "use Producer sign-off again" not in shown["detail"]
    stored = storage.get_project(p["id"])
    assert not [i for i in episode.issues(stored) if i["blocks_draft"]]  # the renderer's own check agrees

    # A second replaced picture is a change: it blocks again (named), until you sign off again.
    replace_picture(c, url, 1, "panel-3-right-clean.jpg", "#335577")
    pre = c.get(url + "/preflight").json()
    again = next(i for i in blocking(pre) if i["code"] == "episode_unapproved_source")
    assert "panel-3-right-clean.jpg" in again["detail"] and "panel-2-middle-clean.jpg" in again["detail"]
    assert "use Producer sign-off again" in again["detail"]  # changed since the sign-off that accepted it
    assert c.post(url + "/render", json={"resolution": "480p", "draft": False}).status_code == 400
    assert c.post(url + "/signoff", json={"confirmed": True}).json()["ready_for_final"]


def test_what_a_signoff_cannot_fix_keeps_blocking(isolated):
    c, root = isolated
    url = guided(c, root)
    p = c.get(url).json()
    picture = next(a for a in p["assets"] if a["name"] == "S01-synthetic.jpg")
    (storage.ROOT / picture["path"]).unlink()
    body = c.post(url + "/signoff", json={"confirmed": True}).json()
    assert not body["ready_for_final"]
    assert any(t.startswith("Media file unavailable") for t in body["remaining_blockers"])
    assert not any(t.startswith("Media file unavailable") for t in body["signed_blockers"])
    pre = c.get(url + "/preflight").json()
    missing = next(i for i in pre["issues"] if i["code"] == "missing_media_file")
    assert missing["blocks_draft"] and missing["blocks_final"] and "(signed off)" not in missing["title"]


def test_no_signoff_no_change_and_the_record_is_exact():
    p = {"id": "x", "episode": {"guide": {"cues": []}}}
    item = {"code": "rights_notes", "detail": "Document the owner."}
    assert episode.producer_covers(p, item) is None  # never signed: nothing is accepted
    p["episode"]["producer_signoff"] = {"at": "2026-12-08T01:00:00+00:00", "items": [["rights_notes", "Document the owner."]]}
    assert episode.producer_covers(p, item) is True
    assert episode.producer_covers(p, dict(item, detail="Another file.")) is False
    assert episode.producer_covers(p, {"code": "missing_media_file", "detail": "x"}) is None
    for code in ("empty_timeline", "no_narration", "missing_visuals", "episode_narration_continuity"):
        assert code in episode.PRODUCER_HARD


def test_a_soundbite_at_the_end_is_not_a_narration_overrun(isolated):
    c, root = isolated
    url = guided(c, root)
    p = storage.get_project(c.get(url).json()["id"])
    voice = next(a for a in p["assets"] if a["id"] == p["narration_id"])
    last = p["scenes"][-1]
    last["audio_start"] = float(voice["duration"]) - 0.1  # its own clip plays 1 s+ past the narration's end
    last["duration"] = last["audio_duration"] = 2.0
    flagged = lambda: any(i["code"] == "audio_out_of_bounds" for i in editorial.inspect(p)["issues"])
    assert flagged()  # a narration slice past the recording is still a real problem
    last["insert_audio"] = True  # a soundbite: the narration pauses, its own sound plays
    assert not flagged()
