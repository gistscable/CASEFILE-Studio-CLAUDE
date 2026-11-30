// Run from casefile-studio/: node --test tests/js/favOrder.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { favouritesFirst, onlyFavourites } from "../../web/src/favOrder.js";

const list = ["fade", "wipe", "zoom", "flash", "none"].map((id) => ({ id }));
const id = (x) => x.id;

test("favourites come first, in the order they were starred; the rest keep their order", () => {
  assert.deepEqual(favouritesFirst(list, id, { ids: ["flash", "wipe"] }).map(id), ["flash", "wipe", "fade", "zoom", "none"]);
});

test("no favourites (or not loaded yet): the list is unchanged", () => {
  assert.equal(favouritesFirst(list, id, { ids: [] }), list);
  assert.equal(favouritesFirst(list, id, null), list);
});

test("a favourite that no longer exists is simply not shown", () => {
  assert.deepEqual(favouritesFirst(list, id, { ids: ["gone", "zoom"] }).map(id), ["zoom", "fade", "wipe", "flash", "none"]);
  assert.deepEqual(onlyFavourites(list, id, { ids: ["gone", "none", "fade"] }).map(id), ["none", "fade"]);
  assert.deepEqual(onlyFavourites(list, id, { ids: [] }), []);
});
