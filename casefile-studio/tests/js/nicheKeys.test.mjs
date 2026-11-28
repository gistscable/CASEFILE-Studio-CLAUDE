import test from "node:test";
import assert from "node:assert/strict";
import { nicheStep, nicheMove } from "../../web/src/nicheKeys.js";

// v0.4.83 the niche cards are two columns: the arrow keys move along and up and down, inside the list
test("the arrow keys move the choice in two columns", () => {
  assert.equal(nicheMove("ArrowRight", 0, 10), 1);
  assert.equal(nicheMove("ArrowDown", 0, 10), 2);
  assert.equal(nicheMove("ArrowLeft", 3, 10), 2);
  assert.equal(nicheMove("ArrowUp", 3, 10), 1);
  assert.equal(nicheMove("Home", 7, 10), 0);
  assert.equal(nicheMove("End", 2, 10), 9);
});

test("a move never leaves the list, and other keys are not moves", () => {
  assert.equal(nicheMove("ArrowUp", 1, 10), 1);
  assert.equal(nicheMove("ArrowLeft", 0, 10), 0);
  assert.equal(nicheMove("ArrowDown", 9, 10), 9);
  assert.equal(nicheMove("ArrowRight", 9, 10), 9);
  assert.equal(nicheMove("Enter", 4, 10), null);
  assert.equal(nicheMove("a", 4, 10), null);
  assert.equal(nicheMove("ArrowDown", 0, 0), null);
  assert.equal(nicheStep("ArrowDown", 3), 3);
});
