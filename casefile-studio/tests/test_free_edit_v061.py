"""v0.6.1 whole-timeline captions for free-edit projects."""
import pytest

import autotiming
import freeedit
import motion
import sfxlib
import storage


def test_caption_normalisation_is_sorted_bounded_and_safe():
    cues = freeedit.normalise_captions([
        {"start": 4, "end": 5, "text": " Later   cue "},
        {"start": -4, "end": 2, "text": "First\\ {word}"},
        {"start": 7, "end": 6, "text": "Backwards"},
        {"start": float("nan"), "end": 8, "text": "Not timed"},
    ])
    assert cues == [
        {"start": 0.0, "end": 2.0, "text": "First word"},
        {"start": 4.0, "end": 5.0, "text": "Later cue"},
    ]
    clamped = freeedit.normalise_captions([{"start": 21600, "end": 50000, "text": "End"}])
    assert clamped == []


def test_local_transcription_returns_whole_file_cues_then_patch_persists_them(isolated, monkeypatch):
    client, root = isolated
    project = client.post("/api/projects", json={"mode": "free", "title": "Captions"}).json()
    media_dir = root / "data" / "media" / project["id"]
    media_dir.mkdir(parents=True, exist_ok=True)
    source = media_dir / "voice.wav"
    source.write_bytes(b"stub audio; transcription is mocked")
    asset = {
        "id": "voiceasset",
        "name": "voice.wav",
        "kind": "audio",
        "has_audio": True,
        "duration": 12,
        "path": storage.asset_reference(source),
    }
    stored = storage.get_project(project["id"])
    stored["assets"].append(asset)
    storage.save_project(stored)

    monkeypatch.setattr(autotiming, "available", lambda: True)
    monkeypatch.setattr(autotiming, "transcribe", lambda *args: [
        {"word": "A", "start": 1.0, "end": 1.2},
        {"word": "voice", "start": 1.25, "end": 1.7},
    ])
    response = client.post(f"/api/projects/{project['id']}/assets/{asset['id']}/local-captions",
                           json={"model": "base", "use_script": False})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["captions"] == [{"start": 1.0, "end": 1.7, "text": "A voice"}]
    assert payload["srt"].startswith("1\n00:00:01,000 --> 00:00:01,700")

    patched = client.patch(f"/api/projects/{project['id']}", json={
        "captions": True,
        "free_captions": [
            {"start": 3, "end": 4, "text": "Later"},
            {"start": 1, "end": 2, "text": "First\\ {word}"},
        ],
    })
    assert patched.status_code == 200, patched.text
    saved = patched.json()
    assert saved["captions"] is True
    assert saved["free_captions"] == [
        {"start": 1.0, "end": 2.0, "text": "First word"},
        {"start": 3.0, "end": 4.0, "text": "Later"},
    ]
    assert storage.get_project(project["id"])["free_captions"] == saved["free_captions"]
    selection = client.get(f"/api/projects/{project['id']}/motion/narration").json()
    assert selection["source"] == "captions"
    assert [(cue["text"], cue["start"], cue["end"]) for cue in selection["sentences"]] == [
        ("First word", 1.0, 2.0), ("Later", 3.0, 4.0),
    ]
    assert [cue["cue"] for cue in selection["sentences"]] == [0, 1]

    undone = client.post(f"/api/projects/{project['id']}/undo").json()
    assert undone["free_captions"] == [] and undone["captions"] is False
    empty_selection = client.get(f"/api/projects/{project['id']}/motion/narration").json()
    assert empty_selection["source"] == "none" and empty_selection["sentences"] == []
    redone = client.post(f"/api/projects/{project['id']}/redo").json()
    assert redone["free_captions"] == saved["free_captions"] and redone["captions"] is True


def test_whole_timeline_captions_are_rejected_for_guided_projects(isolated):
    client, _ = isolated
    project = client.post("/api/projects", json={"mode": "script", "title": "Guided"}).json()
    response = client.patch(f"/api/projects/{project['id']}", json={"free_captions": []})
    assert response.status_code == 422


def test_free_edit_captions_drive_motion_and_cinematic_narration_context():
    project = {
        "mode": "free", "title": "Caption context", "topic": "A case",
        "timeline": {"tracks": [{"id": "v", "kind": "video"}], "clips": [
            {"id": "video", "track": "v", "start": 0, "dur": 50}], "background": "#000000"},
        "free_captions": [
            {"start": 10, "end": 13, "text": "Phone records showed the vehicle near the station."},
            {"start": 13.5, "end": 16.5, "text": "Investigators found fingerprints inside the car."},
            {"start": 17, "end": 20, "text": "Surveillance footage revealed its route and timestamps."},
            {"start": 20.5, "end": 24, "text": "Witnesses described the same jacket and location."},
        ],
    }
    words = motion.timeline_words(project)
    assert words[0]["w"] == "Phone" and words[0]["t"] == 10
    assert words[-1]["w"] == "location." and words[-1]["e"] == 24
    sentences = motion.sentences(words)
    assert len(sentences) == 4
    assert sentences[0]["text"].startswith("Phone records showed")
    # No guided scenes are required: the story-aware reader accepts the free timeline's timed words.
    import cinematic
    story, times, story_words = cinematic.story_for(project)
    assert story.sentences and len(times) == len(story.sentences) and story_words == words
    assert motion.suggest(project)  # the classic motion-graphic intelligence also reads these captions


def test_free_edit_motion_does_not_fall_back_to_plain_narration_context():
    project = {
        "mode": "free", "narration_context": "One two three four.",
        "timeline": {"tracks": [{"id": "v", "kind": "video"}], "clips": [
            {"id": "video", "track": "v", "start": 0, "dur": 8}], "background": "#000000"},
    }
    assert motion.timeline_words(project) == []
    assert motion.sentences(motion.timeline_words(project)) == []


def test_free_edit_motion_keeps_each_srt_cue_as_its_own_selection_unit():
    project = {
        "mode": "free",
        "free_captions": [
            {"start": 1, "end": 3, "text": "First cue has no terminal punctuation"},
            {"start": 3.2, "end": 5, "text": "Second cue also has no terminal punctuation"},
            {"start": 5.2, "end": 7, "text": "One cue can contain two sentences. It remains one cue."},
        ],
    }
    words = motion.timeline_words(project)
    cues = motion.sentences(words)
    assert [cue["text"] for cue in cues] == [item["text"] for item in project["free_captions"]]
    assert [cue["cue"] for cue in cues] == [0, 1, 2]
    assert [(cue["t"], cue["e"]) for cue in cues] == [(1, 3), (3.2, 5), (5.2, 7)]

    import cinematic
    story, times, story_words = cinematic.story_for(project)
    assert [sentence.text for sentence in story.sentences] == [cue["text"] for cue in project["free_captions"]]
    assert len(times) == len(project["free_captions"]) and story_words == words
    assert [(times[0][0], times[0][1]), (times[-1][0], times[-1][1])] == [(1, 3), (5.2, 7)]

    import sportsgfx
    from cinegfx.sports import semantics as sports_semantics
    sports_cues = sports_semantics.sentences(sportsgfx.words(project))
    assert [" ".join(word.text for word in cue) for cue in sports_cues] == [item["text"] for item in project["free_captions"]]
    assert [(cue[0].s, cue[-1].e) for cue in sports_cues] == [(1, 3), (3.2, 5), (5.2, 7)]


def test_sfx_library_import_adds_a_reusable_free_edit_audio_asset(isolated, monkeypatch):
    client, _ = isolated
    project = client.post("/api/projects", json={"mode": "free", "title": "Sound effects"}).json()
    monkeypatch.setattr("app.renderer.waveform", lambda _path: [0.1, 0.2])
    sid = sfxlib.catalog()[0]["id"]
    response = client.post(f"/api/projects/{project['id']}/sound/import", json={"sound_id": sid})
    assert response.status_code == 200, response.text
    result = response.json()
    asset = result["asset"]
    assert asset["kind"] == "audio" and asset["audio_role"] == "sfx"
    assert asset["library_sound_id"] == sid and asset["duration"] > 0
    assert storage.resolve_asset(asset["path"]).is_file()
    # Choosing the same library sound again reuses its project media instead of duplicating it.
    repeated = client.post(f"/api/projects/{project['id']}/sound/import", json={"sound_id": sid})
    assert repeated.status_code == 200
    assert repeated.json()["asset"]["id"] == asset["id"]
    assert len(repeated.json()["project"]["assets"]) == 1


def test_picture_duration_excludes_longer_audio_while_edit_duration_keeps_it():
    timeline = {
        "tracks": [{"id": "v", "kind": "video"}, {"id": "a", "kind": "audio"}],
        "clips": [{"id": "picture", "track": "v", "start": 1, "dur": 8},
                  {"id": "sound", "track": "a", "start": 0, "dur": 20}],
    }
    assert freeedit.picture_duration(timeline) == 9
    assert freeedit.duration(timeline) == 20
