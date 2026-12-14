"""Raw-footage edits can ship their source audio without a narration/script workflow."""
import app as server
import editorial
import storage


def _direct_footage(isolated):
    _client, root = isolated
    # Deliberately retain the original session mode: older projects may have been
    # started as scripts before being repurposed into a source-footage timeline.
    project = storage.new_project("Raw-footage export", "script", 25)
    media = root / "data" / "media" / project["id"]
    media.mkdir(parents=True, exist_ok=True)
    source = media / "source.mp4"
    source.write_bytes(b"present for preflight")
    asset_id = storage.uid()
    project["script"] = "Imported script used to guide captions, not a voice track."
    project["script_origin"] = "ai"
    project["script_dirty"] = True
    project["assets"] = [{
        "id": asset_id,
        "name": "source.mp4",
        "kind": "video",
        "path": storage.asset_reference(source),
        "duration": 5,
        "has_audio": True,
        "license": "",
    }]
    project["scenes"] = [{
        "id": storage.uid(),
        "title": "Source footage",
        "duration": 5,
        "asset_id": asset_id,
        "direct_clip": True,
        "trim_start": 0,
        "source_crop_end": 5,
        "clip_volume": 1,
        "narration": "",
        "captions": [],
        "transition": "none",
        "transition_duration": 0,
    }]
    storage.save_project(project)
    return project


def test_raw_footage_preflight_does_not_require_story_reviews_or_narration(isolated):
    _client, _root = isolated
    project = _direct_footage(isolated)

    report = editorial.inspect(project)

    assert report["ready_for_draft"] is True
    assert report["ready_for_final"] is True, report["issues"]
    assert not {
        "no_narration", "no_sources", "review_facts", "review_rights",
        "review_disclosure", "review_picture", "script_approval", "unapplied_script",
    } & {issue["code"] for issue in report["issues"]}
    rights = next(issue for issue in report["issues"] if issue["code"] == "rights_notes")
    assert rights["severity"] == "warning" and not rights["blocks_final"]


def test_raw_footage_can_request_final_render_without_narration(isolated, monkeypatch):
    client, _root = isolated
    project = _direct_footage(isolated)
    monkeypatch.setattr(server, "spawn", lambda project_id, kind, work: {"job_id": "test-job"})

    response = client.post(f"/api/projects/{project['id']}/render", json={"draft": False, "captions": False})

    assert response.status_code == 200, response.text
    assert response.json() == {"job_id": "test-job"}


def test_mixed_story_projects_keep_final_review_requirements(isolated):
    project = _direct_footage(isolated)
    project["mode"] = "topic"
    project["scenes"][0]["direct_clip"] = False
    project["scenes"][0]["narration"] = "A narrated story scene."

    report = editorial.inspect(project)

    assert report["ready_for_final"] is False
    assert "no_narration" in {issue["code"] for issue in report["issues"]}
    assert "review_facts" in {issue["code"] for issue in report["issues"]}


def test_guide_projects_do_not_use_raw_footage_export_policy(isolated):
    project = _direct_footage(isolated)
    project["episode"] = {"guide": {"cues": []}}
    assert not editorial.is_raw_footage_project(project)
