"""v0.4.98 Sign off the base images: the findings you signed stop blocking the final export (they stay
listed as warnings). The plan and every base-fill rule (the suspect-image safety rule included) are
unchanged; when the findings change, the sign-off no longer covers them and you are asked again."""
import copy
import io

from PIL import Image

import app as server
import editorial
import episode
from test_basefill import GUIDE, SCRIPT, add_asset, link_clip, make_project


def small_pool():
    p = make_project(duration=600)
    link_clip(p)
    add_asset(p, "BASE-V--portrait--01.jpg")
    add_asset(p, "BASE-C--location--01.jpg")
    episode.build(p, True)
    return p


def blocking(p):
    return {i["code"] for i in editorial.inspect(p)["issues"] if i["blocks_final"]}


def sign(p):
    p["episode"]["base_signoff"] = {"at": "now", "digest": episode.base_signoff(p)["digest"], "findings": []}


def test_signed_findings_warn_instead_of_block_and_nothing_else_changes():
    p = small_pool()
    st = episode.base_signoff(p)
    base = {f["code"] for f in st["findings"]}
    assert base and all(c.startswith("episode_base_") for c in base) and not st["valid"]
    before = blocking(p)
    assert base <= before  # unsigned: base findings block the final export, as before
    scenes = copy.deepcopy(p["scenes"])
    sign(p)
    assert episode.base_signoff(p)["valid"]
    report = editorial.inspect(p)
    after = {i["code"] for i in report["issues"] if i["blocks_final"]}
    assert after == before - base  # only the base findings stop blocking; every other block stays
    shown = [i for i in report["issues"] if i["code"] in base]
    assert {i["code"] for i in shown} == base  # still listed
    assert all(i["severity"] == "warning" and i["title"].endswith("(signed off)") for i in shown)
    assert p["scenes"] == scenes  # signing changes nothing in the plan
    episode.build(p, True)
    assert p["scenes"] == scenes  # nor in how the engine plans: same rules, same picks


def test_changed_findings_ask_again():
    p = small_pool()
    sign(p)
    assert episode.base_signoff(p)["valid"]
    add_asset(p, "BASE-V--memorial--01.jpg")  # a new upload and a rebuild change the findings
    episode.build(p, True)
    st = episode.base_signoff(p)
    assert st["signed"] and not st["valid"]  # the record stays (never removed silently) but no longer covers them
    assert {f["code"] for f in st["findings"]} <= blocking(p)


def test_no_findings_nothing_to_sign_and_a_sign_off_never_covers_other_issues():
    p = small_pool()
    sign(p)
    issues = episode.issues(p)
    assert all(i.get("signed_off") is None for i in issues if not i["code"].startswith("episode_base_"))


def test_the_suspect_image_rule_still_applies_when_signed_off():
    p = small_pool()
    add_asset(p, "BASE-S--court--01.jpg")
    episode.build(p, True)
    sign(p)
    episode.build(p, True)
    for entry in p["episode"]["plan"]["base_fill"]["log"]:
        if entry.get("unfilled"):
            continue
        assert not (entry["bucket"] == "S" and entry["want"] == "V")  # never a suspect image where a victim one is wanted


def test_sign_off_endpoint(isolated):
    c, _ = isolated
    p = c.post("/api/projects", json={"title": "Base sign-off", "mode": "narration"}).json()
    url = "/api/projects/" + p["id"]
    for role, text in (("script", SCRIPT), ("guide", GUIDE)):
        assert c.post(url + "/episode/import", json={"role": role, "text": text, "filename": role + ".md"}).status_code == 200
    buf = io.BytesIO()
    Image.new("RGB", (320, 180), "#334455").save(buf, format="JPEG")
    assert c.post(url + "/upload", data={"episode_role": "sources"},
                  files=[("files", ("BASE-V--portrait--01.jpg", buf.getvalue(), "image/jpeg"))]).status_code == 200
    assert c.post(url + "/episode/build", json={"allow_placeholders": True}).status_code == 200
    so = c.get(url + "/episode/base-report").json()["signoff"]
    assert so["count"] > 0 and not so["valid"] and not so["signed_at"] and not so["changed"]
    assert c.post(url + "/episode/base-signoff", json={}).status_code == 422
    assert c.post(url + "/episode/base-signoff", json={"sign": True, "digest": "old"}).status_code == 409  # not what you saw
    r = c.post(url + "/episode/base-signoff", json={"sign": True, "digest": so["digest"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["signoff"]["valid"] and body["signoff"]["signed_findings"] == so["findings"]
    assert body["project"]["episode"]["base_signoff"]["digest"] == so["digest"]
    stored = server.project_or_404(p["id"])
    assert not [i for i in editorial.inspect(stored)["issues"] if i["blocks_final"] and i["code"].startswith("episode_base_")]
    # A reshuffle rebuilds the plan; when that changes the findings, the page asks again.
    c.patch(url + "/episode/options", json={"reshuffle": True})
    after = c.get(url + "/episode/base-report").json()["signoff"]
    assert after["valid"] == (after["digest"] == so["digest"]) and after["changed"] == (not after["valid"])
    # A new upload and a rebuild change the findings: the sign-off no longer covers them, so they block again.
    if after["valid"]:
        buf2 = io.BytesIO()
        Image.new("RGB", (320, 180), "#556677").save(buf2, format="JPEG")
        c.post(url + "/upload", data={"episode_role": "sources"},
               files=[("files", ("BASE-C--location--01.jpg", buf2.getvalue(), "image/jpeg"))])
        c.post(url + "/episode/build", json={"allow_placeholders": True})
        after = c.get(url + "/episode/base-report").json()["signoff"]
    assert after["changed"] and not after["valid"] and after["signed_at"]
    stored = server.project_or_404(p["id"])
    assert [i for i in editorial.inspect(stored)["issues"] if i["blocks_final"] and i["code"].startswith("episode_base_")]
    # Take it back.
    r = c.post(url + "/episode/base-signoff", json={"sign": False}).json()
    assert not r["signoff"]["valid"] and r["signoff"]["signed_at"] is None and "base_signoff" not in r["project"]["episode"]
