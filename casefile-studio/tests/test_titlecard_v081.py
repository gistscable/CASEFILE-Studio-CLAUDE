"""v0.4.81 The scene's title card steps aside while a motion graphic is on screen (it ran into the sports numbered
points in the Edit preview and the export). Preview: web/src/motion.js titleHidden (tests/js/titleCard.test.mjs)."""
from __future__ import annotations

import numpy as np

import renderer
from test_sports_edit_v078 import import_text, make_project
from test_sports_gfx_v079 import approve_all, export, frame_at


def changed(a, b):
    """The share of pixels that clearly differ (text, not encoder noise)."""
    return float((np.abs(a - b).sum(axis=2) > 90).mean())


def test_overlay_parts():
    sc = {"title": "The first goal", "chapter": "Intro", "show_title": True}
    full = np.asarray(renderer.overlay_image({}, sc, 0, 854, 480, True))
    title = np.asarray(renderer.overlay_image({}, sc, 0, 854, 480, True, part="title"))
    rest = np.asarray(renderer.overlay_image({}, sc, 0, 854, 480, True, part="rest"))
    top, corner = (slice(0, 150), slice(0, 500)), (slice(440, 470), slice(600, 830))
    assert title[top][..., 3].max() > 200 and rest[top][..., 3].max() == 0    # the title card is in "title" only
    assert rest[corner][..., 3].max() > 0 and title[corner][..., 3].max() == 0  # the REVIEW DRAFT mark in "rest" only
    assert np.array_equal(full[top], title[top]) and np.array_equal(full[corner], rest[corner])
    off = dict(sc, show_title=False)
    assert np.asarray(renderer.overlay_image({}, off, 0, 854, 480, True, part="title"))[..., 3].max() == 0


def test_export_hides_the_title_only_while_a_graphic_is_on_screen(isolated, monkeypatch):
    client, root = isolated
    import app as server
    monkeypatch.setenv("CASEFILE_X264_PRESET", "ultrafast")
    pid = make_project(client, root)
    import_text(client, pid)
    items = approve_all(client, pid)
    p = client.get(f"/api/projects/{pid}").json()

    def titles(on):
        sc = [dict(s, show_title=on) for s in p["scenes"]]
        assert client.patch(f"/api/projects/{pid}", json={"scenes": sc}).status_code == 200
        return export(client, server, pid)
    with_t, without = titles(True), titles(False)
    spans = [(x["start"], x["end"]) for x in items]
    total = sum(float(s["duration"]) for s in p["scenes"])
    inside = [a + (b - a) / 2 for a, b in spans]
    free = [t / 10 for t in range(2, int(total * 10) - 2) if not any(a - 0.3 <= t / 10 <= b + 0.3 for a, b in spans)]
    assert inside and free
    top = (slice(20, 120), slice(30, 420))
    for t in inside:  # under a graphic: the same picture with or without the title card
        assert changed(frame_at(with_t, t)[top], frame_at(without, t)[top]) < 0.003, t
    t = free[len(free) // 2]  # no graphic: the title card is there
    assert changed(frame_at(with_t, t)[top], frame_at(without, t)[top]) > 0.01, t
