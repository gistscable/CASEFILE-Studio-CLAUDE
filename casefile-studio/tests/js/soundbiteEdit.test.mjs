import { test } from "node:test";
import assert from "node:assert/strict";
import { dragged, unchanged, dragNote, gapNote, MIN_CLIP } from "../../web/src/soundbiteEdit.js";

const bite = { id: "a", in: 4, out: 18.5, narr_at: 8, narr_resume: 11 };

test("dragging the clip's edges changes where it starts and ends, to the millisecond", () => {
  assert.equal(dragged(bite, "in", 0.25, 30).in, 4.25);
  assert.equal(dragged(bite, "out", -1.125, 30).out, 17.375);
  assert.equal(dragged(bite, "in", 0.1 + 0.2, 30).in, 4.3); // no float dust
  // the narration points are untouched
  const b = dragged(bite, "out", 2, 30);
  assert.deepEqual([b.narr_at, b.narr_resume], [8, 11]);
});

test("the clip stays inside the video, at least 0.5 s, with no maximum (v0.4.95)", () => {
  assert.equal(dragged(bite, "in", -10, 30).in, 0);
  assert.equal(dragged(bite, "in", 100, 30).in, 18.5 - MIN_CLIP);
  assert.equal(dragged(bite, "out", 100, 30).out, 30);
  assert.equal(dragged(bite, "out", -100, 30).out, 4 + MIN_CLIP);
  assert.equal(dragged({ ...bite, out: 50 }, "out", 500, 1000).out, 550); // an 8-minute proceeding is fine
  assert.equal(dragged({ ...bite, out: 50 }, "out", 5000, 1000).out, 1000); // only the video's end stops it
  assert.equal(dragged({ ...bite, in: 300, out: 900 }, "in", -290, 1000).in, 10);
});

test("where the narration stops and continues", () => {
  assert.equal(dragged(bite, "resume", 1.5, 30).narr_resume, 12.5);
  assert.equal(dragged(bite, "resume", -10, 30).narr_resume, 8); // never before "stops at"
  assert.equal(dragged(bite, "resume", 500, 30).narr_resume, 511); // any amount of narration may be replaced
  const earlier = dragged(bite, "stop", -2, 30);
  assert.deepEqual([earlier.narr_at, earlier.narr_resume], [6, 11]);
  const past = dragged(bite, "stop", 5, 30); // dragged past "continues from": it moves along
  assert.deepEqual([past.narr_at, past.narr_resume], [13, 13]);
  assert.equal(dragged(bite, "stop", -100, 30).narr_at, 0);
  assert.equal(dragged({ ...bite, narr_at: 200, narr_resume: 200 }, "stop", -150, 30).narr_at, 50);
});

test("a drag that changes nothing is not saved, and the notes say what changed", () => {
  assert.ok(unchanged(bite, dragged(bite, "in", 0, 30)));
  assert.ok(!unchanged(bite, dragged(bite, "in", 0.01, 30)));
  assert.equal(dragNote(dragged(bite, "out", -0.5, 30), "out"), "Clip ends at 0:18 · 0:14 long");
  assert.equal(dragNote(bite, "resume"), "Narration continues from 0:11 · skips 0:03");
  assert.equal(dragNote({ ...bite, narr_resume: 8 }, "resume"), "Narration continues from 0:08 · nothing skipped");
  assert.equal(dragNote({ ...bite, in: 4.75 }, "in"), "Clip starts at 0:04.75 · 0:13.75 long");
  assert.equal(gapNote(bite, "Dana Rivers"), "Narration paused · Dana Rivers’s own sound · 0:03 of narration skipped");
  assert.equal(gapNote(null, ""), "Narration paused · the clip’s own sound");
});
