import test from "node:test";
import assert from "node:assert/strict";
import { retimeCinematic, graphicsAt, RETIME_EARLY } from "../../web/src/motion.js";

// v0.4.96 each cinematic graphic's own start and end (its words stay on the narration) and layer
const words = [["He", 0.5, 0.7, 0, 2], ["was", 0.8, 1.0, 3, 6], ["held", 1.1, 1.4, 7, 11], ["without", 1.5, 1.9, 12, 19], ["bail.", 2.0, 2.4, 20, 25]];
const cine = (over = {}) => ({
  id: "cg1", template: "cinematic", status: "approved", start: 10, end: 0, collection: "truecrime", category: "legal",
  text: "He was held without bail.", words, payload: {}, dur: 3.2, photos: {}, pauses: [[1.0, 1.1]], ...over,
});
const on = (x) => x.words.map((w) => Math.round((x.start + w[1]) * 1000) / 1000);

test("a later start keeps every word where it is said and the end where it was", () => {
  const a = retimeCinematic(cine(), {});
  const b = retimeCinematic(cine(), { start: 10.5 });
  assert.equal(b.start, 10.5);
  assert.deepEqual(on(b), on(a));
  assert.ok(Math.abs(b.end - a.end) < 1 / 24 + 1e-9);
});

test("the start goes on a frame and no more than EARLY before the first word", () => {
  const b = retimeCinematic(cine(), { start: 10.31 });
  assert.ok(b.start <= 10.31 && Math.abs(b.start * 24 - Math.round(b.start * 24)) < 0.03); // a frame (stored to the ms)
  const c = retimeCinematic(cine(), { start: 0 });
  assert.ok(c.start >= 10.5 - RETIME_EARLY - 1 / 24);
  assert.deepEqual(on(c), on(cine()));
});

test("a later end holds it longer; the start does not move", () => {
  const a = retimeCinematic(cine(), {});
  const b = retimeCinematic(cine(), { end: a.end + 2 });
  assert.equal(b.start, 10);
  assert.ok(Math.abs(b.end - (a.end + 2)) < 1 / 24 + 1e-9);
});

test("graphics on screen together stack by their layer, then by start", () => {
  const m = { enabled: true, items: [cine({ id: "a", fx: { layer: 2 } }), cine({ id: "b", start: 10.5 })] };
  assert.deepEqual(graphicsAt(m, 11).map((x) => x.item.id), ["b", "a"]);
  const m2 = { enabled: true, items: [cine({ id: "a" }), cine({ id: "b", start: 10.5 })] };
  assert.deepEqual(graphicsAt(m2, 11).map((x) => x.item.id), ["a", "b"]);
});
