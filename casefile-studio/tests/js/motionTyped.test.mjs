import test from "node:test";
import assert from "node:assert/strict";
import { getPath, setPath, typedLines, editList, retimeCinematic } from "../../web/src/motion.js";

// v0.5.0 cinematic graphics with your own words (the server's cinetyped.py draws them)
const typed = (over = {}) => ({
  id: "cg1", template: "cinematic", status: "draft", start: 10, end: 0, collection: "truecrime", category: "steps",
  text: "a", words: [["a", 0.4, 0.6, 0, 1]], payload: { kicker: "K", items: ["one", "two", "three"] }, dur: 6, photos: {},
  typed: { at: { "items.0": 10.5, "items.1": 12, "items.2": 13.5 } }, ...over,
});

test("paths into a payload: nested fields and list items, copies only", () => {
  const p = { fee: { value: "£85M" }, rows: [{ a: 1 }] };
  assert.equal(getPath(p, "fee.value"), "£85M");
  assert.equal(getPath(p, "rows.0.a"), 1);
  assert.equal(getPath(p, "nope.x"), undefined);
  const q = setPath(p, "rows.0.a", 2);
  assert.equal(q.rows[0].a, 2);
  assert.equal(p.rows[0].a, 1);
  assert.deepEqual(setPath({}, "window.1", "9 PM").window[1], "9 PM");
});

test("the lines of a design in reading order", () => {
  const fields = [{ t: "s", id: "kicker" }, { t: "ls", id: "items" }];
  assert.deepEqual(typedLines(fields, { items: ["a", "b"] }).map((x) => x.key), ["kicker", "items.0", "items.1"]);
});

test("adding and removing a list item moves the later items' times with them", () => {
  const add = editList(typed(), "items", "add", 0, "");
  assert.deepEqual(add.payload.items, ["one", "", "two", "three"]);
  assert.deepEqual(add.typed.at, { "items.0": 10.5, "items.2": 12, "items.3": 13.5 });
  const rm = editList(typed(), "items", "remove", 1);
  assert.deepEqual(rm.payload.items, ["one", "three"]);
  assert.deepEqual(rm.typed.at, { "items.0": 10.5, "items.1": 13.5 });
  // a graphic still on the narration starts typing: its lines get their times from the narration (the server)
  const first = editList(typed({ typed: undefined }), "items", "add", null, "");
  assert.deepEqual(first.typed, { from: "narration", at: {} });
});

test("a typed graphic moves without its lines; an earlier end brings a late line in", () => {
  const moved = retimeCinematic(typed(), { start: 4.01 });
  assert.equal(moved.start, 4);
  assert.deepEqual(moved.typed.at, typed().typed.at);
  const short = retimeCinematic(typed(), { end: 13 });
  assert.equal(short.typed.at["items.2"], 11.4);
  assert.equal(short.typed.at["items.0"], 10.5);
});
