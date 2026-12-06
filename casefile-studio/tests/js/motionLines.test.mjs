import test from "node:test";
import assert from "node:assert/strict";
import { normaliseCinematic, retimeCinematic, cleanLineAt, cinematicDur, normaliseMotion } from "../../web/src/motion.js";

// v0.4.97 each line of a cinematic graphic on its own time — the client mirror of cinelines.py
const words = [["First,", 0.4, 0.7, 0, 6], ["the", 0.8, 0.9, 7, 10], ["light.", 1.0, 1.4, 11, 17], ["Then", 2.0, 2.2, 18, 22],
  ["a", 2.3, 2.4, 23, 24], ["car.", 2.5, 2.9, 25, 29], ["Finally,", 4.0, 4.4, 30, 38], ["quiet.", 4.5, 5.0, 39, 45]];
const lines = [
  { key: "step1", label: "Step 1", text: "First, the light.", at: 10.4, hold: 1.25, fixed: false },
  { key: "step2", label: "Step 2", text: "Then a car.", at: 12.0, hold: 1.15, fixed: false },
  { key: "step3", label: "Step 3", text: "Finally, quiet.", at: 14.0, hold: 1.25, fixed: false },
];
const cine = (over = {}) => ({
  id: "cg1", template: "cinematic", status: "approved", start: 10, end: 0, collection: "truecrime", category: "steps",
  text: "First, the light. Then a car. Finally, quiet.", words, payload: {}, dur: 5.25, photos: {}, pauses: [], lines, ...over,
});

test("nothing moved: no line_at and the same end as before", () => {
  const a = normaliseCinematic(cine());
  assert.equal("line_at" in a, false);
  assert.equal(a.end, Math.round((10 + Math.round((5.25 + 0.6) * 24) / 24) * 1000) / 1000);
  const { lines: _, ...saved } = cine();
  const old = normaliseCinematic(saved);
  assert.equal("lines" in old, false); // an item saved before v0.4.97 is not given an empty list
});

test("only moved lines are kept, to the millisecond, between their neighbours", () => {
  assert.deepEqual(cleanLineAt({ step2: 12.4567 }, lines, 10), { step2: 12.457 });
  assert.deepEqual(cleanLineAt({ step2: 20 }, lines, 10), { step2: 14 });
  assert.deepEqual(cleanLineAt({ step2: 1 }, lines, 10), { step2: 10.4 });
  assert.deepEqual(cleanLineAt({ step1: 3 }, lines, 10), { step1: 10 });
  assert.deepEqual(cleanLineAt({ step2: 12.0 }, lines, 10), {}); // back on its narration time: dropped
  assert.deepEqual(cleanLineAt({ nope: 3, step3: "x", step1: null }, lines, 10), {});
  const fixed = lines.map((l, i) => (i ? l : { ...l, fixed: true }));
  assert.deepEqual(cleanLineAt({ step1: 10.9 }, fixed, 10), {});
});

test("a late line keeps the graphic up long enough to read it (the server's dur_of)", () => {
  const a = normaliseCinematic(cine({ line_at: { step3: 17 } }));
  assert.deepEqual(a.line_at, { step3: 17 });
  assert.equal(cinematicDur(a), Math.round((17 - 10 + 1.25) * 1000) / 1000);
  assert.ok(a.end > normaliseCinematic(cine()).end + 2.9);
  assert.equal(cinematicDur(normaliseCinematic(cine({ line_at: { step2: 11 } }))), 5.25); // never shorter
});

test("a new start keeps the moved line where you put it; a new end brings a late line back in", () => {
  const a = normaliseCinematic(cine({ line_at: { step2: 12.5 } }));
  const b = retimeCinematic(a, { start: 10.25 });
  assert.deepEqual(b.line_at, { step2: 12.5 });
  const late = normaliseCinematic(cine({ line_at: { step3: 17 } }));
  const c = retimeCinematic(late, { end: 16 });
  const at = (c.line_at || {}).step3 ?? 14;
  assert.ok(at < 17 && at >= 14);
});

test("the guide box is kept only when ticked", () => {
  assert.equal("use_guide" in normaliseMotion({ items: [] }), false);
  assert.equal(normaliseMotion({ items: [], use_guide: true }).use_guide, true);
  assert.equal("use_guide" in normaliseMotion({ items: [], use_guide: "yes" }), false);
});
