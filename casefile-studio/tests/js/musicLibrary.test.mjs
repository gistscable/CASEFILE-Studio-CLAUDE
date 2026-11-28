import test from "node:test";
import assert from "node:assert/strict";
import { libraryFilter } from "../../web/src/musicLibrary.js";

const tracks = [
  { id: "studio:legend", kind: "studio", title: "Legend", moods: ["sports", "epic"], about: "The sports score" },
  { id: "studio:empty-chair", kind: "studio", title: "Empty Chair", moods: ["sad", "emotional"] },
  { id: "oga:music-snowfall", kind: "cc0", title: "Snowfall", artist: "Someone", moods: ["calm", "sad"] },
  { id: "ccmixter:miles-ahead", kind: "cc0", title: "Miles Ahead", category: "Jazz", moods: ["upbeat"] },
];

test("tabs: studio and CC0 split, picks keep the niche order", () => {
  assert.deepEqual(libraryFilter(tracks, { tab: "studio" }).map((t) => t.id), ["studio:legend", "studio:empty-chair"]);
  assert.deepEqual(libraryFilter(tracks, { tab: "cc0" }).map((t) => t.id), ["oga:music-snowfall", "ccmixter:miles-ahead"]);
  const picks = ["ccmixter:miles-ahead", "missing", "studio:legend"];
  assert.deepEqual(libraryFilter(tracks, { tab: "picks", picks }).map((t) => t.id), ["ccmixter:miles-ahead", "studio:legend"]);
  assert.equal(libraryFilter(tracks, { tab: "all" }).length, 4);
});

test("mood chip and search narrow within the tab", () => {
  assert.deepEqual(libraryFilter(tracks, { tab: "all", mood: "sad" }).map((t) => t.id), ["studio:empty-chair", "oga:music-snowfall"]);
  assert.deepEqual(libraryFilter(tracks, { tab: "cc0", mood: "sad" }).map((t) => t.id), ["oga:music-snowfall"]);
  assert.deepEqual(libraryFilter(tracks, { tab: "all", q: "  SPORTS score " }).map((t) => t.id), ["studio:legend"]);
  assert.deepEqual(libraryFilter(tracks, { tab: "all", q: "jazz" }).map((t) => t.id), ["ccmixter:miles-ahead"]);
  assert.deepEqual(libraryFilter(tracks, { tab: "all", q: "someone snow" }).map((t) => t.id), ["oga:music-snowfall"]);
  assert.equal(libraryFilter(tracks, { tab: "all", q: "nothing-matches" }).length, 0);
  assert.equal(libraryFilter([{ id: "x", kind: "cc0" }], { tab: "all", mood: "sad" }).length, 0); // no moods field
});
