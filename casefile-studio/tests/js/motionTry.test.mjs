// Run from casefile-studio/: node --test tests/js/motionTry.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { tryClock, tryRequest, addFromTry, TRY_PAUSE } from "../../web/src/motion.js";

const classic = { template: "timeline", start: 10, end: 16, lines: [{ text: "x", at: 11 }] };

test("the preview plays the whole graphic from its start, pauses, then plays again", () => {
  assert.equal(tryClock(classic, 0), 10);
  assert.equal(tryClock(classic, 2.5), 12.5);
  assert.equal(tryClock(classic, 6 + TRY_PAUSE / 2), 16); // the pause holds the end
  assert.ok(Math.abs(tryClock(classic, 6 + TRY_PAUSE + 1) - 11) < 1e-9); // and round again
  assert.equal(tryClock(null, 3), 0);
});

const sentences = [{ start: 1, end: 3 }, { start: 3, end: 6 }, { start: 6, end: 9 }];

test("the request: the type, the playhead, and the sentences you clicked (one sentence is just that one)", () => {
  assert.deepEqual(tryRequest({ template: "findings", from: null, to: null }, "truecrime", sentences, 12.3456),
    { template: "findings", near: 12.346 });
  assert.deepEqual(tryRequest({ template: "cinematic", category: "money", from: 2, to: 0 }, "truecrime", sentences, 0),
    { template: "cinematic", near: 0, collection: "truecrime", category: "money", start: 1, end: 9 });
  assert.deepEqual(tryRequest({ template: "sports", from: 1, to: null }, "football", sentences, 4),
    { template: "sports", near: 4, family: "auto", start: 3, end: 6 });
});

test("only a graphic from your own narration can be added, exactly as previewed; never an example", () => {
  const item = { template: "cinematic", category: "money" };
  const yours = { origin: "yours", item, passage: { start: 5, end: 9, window: [3, 5], category: "money" } };
  assert.deepEqual(addFromTry(yours, "truecrime"), { template: "cinematic", collection: "truecrime", category: "money", start: 5, end: 9, window: [3, 5] });
  assert.equal(addFromTry({ ...yours, origin: "example", passage: null }, "truecrime"), null);
  assert.equal(addFromTry(null, "truecrime"), null);
  assert.deepEqual(addFromTry({ origin: "chosen", item: { template: "sports", family: "impact" }, passage: { start: 2, end: 2.01, family: "impact" } }),
    { template: "sports", family: "impact", start: 2, end: 2.01 });
  assert.deepEqual(addFromTry({ origin: "yours", item: { template: "legal" }, passage: { start: 1, end: 4 } }), { template: "legal", start: 1, end: 4 });
});
