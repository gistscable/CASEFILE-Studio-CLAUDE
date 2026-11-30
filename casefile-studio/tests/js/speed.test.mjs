// Run from casefile-studio/: node --test tests/js/speed.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { SPEEDS, cleanSpeed, stepSpeed, speedSound, speedNote, pictureSlack, speedLabel } from "../../web/src/speed.js";
import { nextTime } from "../../web/src/previewClock.js";

test("the speeds asked for: 1× (normal), 2×, 3×, 4×, 6×, 8×", () => {
  assert.deepEqual(SPEEDS, [1, 2, 3, 4, 6, 8]);
  assert.equal(speedLabel(6), "6×");
});

test("anything else read back is normal speed", () => {
  for (const v of [null, "", "5", "abc", 0, -2, 16, 1.5]) assert.equal(cleanSpeed(v), 1);
  assert.equal(cleanSpeed("8"), 8);
});

test("faster and slower step through the list and stop at the ends", () => {
  assert.equal(stepSpeed(1, 1), 2);
  assert.equal(stepSpeed(4, 1), 6);
  assert.equal(stepSpeed(8, 1), 8);
  assert.equal(stepSpeed(6, -1), 4);
  assert.equal(stepSpeed(1, -1), 1);
});

test("what is heard: everything at 1×, narration up to 4×, picture only at 6× and 8×", () => {
  assert.deepEqual(speedSound(1), { narration: true, music: true, sfx: true });
  for (const r of [2, 3, 4]) assert.deepEqual(speedSound(r), { narration: true, music: false, sfx: false });
  for (const r of [6, 8]) assert.deepEqual(speedSound(r), { narration: false, music: false, sfx: false });
  assert.equal(speedNote(1), "");
  assert.match(speedNote(2), /narration only/);
  assert.match(speedNote(8), /picture only/);
});

test("a fast picture gets more room before it is re-seeked; 1× and 2× keep the old room", () => {
  assert.equal(pictureSlack(0.45, 1), 0.45);
  assert.equal(pictureSlack(0.45, 2), 0.45);
  assert.equal(pictureSlack(0.45, 8), 1.8);
});

test("with no narration the clock moves dt × speed (8× covers 8 s in 1 s of frames)", () => {
  const sc = [{ duration: 60, insert_audio: true }];
  let t = 0;
  for (let i = 0; i < 60; i++) t = nextTime(sc, [0], t, (1 / 60) * 8, null);
  assert.ok(Math.abs(t - 8) < 1e-9);
});

test("at 2× the clock still follows the narration, which runs ahead faster", () => {
  const sc = [{ duration: 10, audio_start: 0, audio_duration: 10 }];
  const t = nextTime(sc, [0], 2.0, 0.033 * 2, { paused: false, seeking: false, ready: true, currentTime: 2.6 }, 1);
  assert.equal(t, 2.6);
});
