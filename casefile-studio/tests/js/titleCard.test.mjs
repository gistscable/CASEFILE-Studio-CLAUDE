import test from "node:test";
import assert from "node:assert/strict";
import { titleHidden } from "../../web/src/motion.js";

// v0.4.81 the scene's title card steps aside while a graphic is on screen (it ran into the sports numbered points)
const sports = (over = {}) => ({ id: "sp1", template: "sports", family: "numbered", status: "approved", start: 10, dur: 4,
  data: { points: [] }, text: "Three goals", ...over });

test("the title card is hidden only while a graphic is on screen", () => {
  const motion = { enabled: true, items: [sports()] };
  assert.equal(titleHidden(motion, 9.9, null), false);
  assert.equal(titleHidden(motion, 10, null), true);
  assert.equal(titleHidden(motion, 14.2, null), true);
  assert.equal(titleHidden(motion, 15, null), false); // after the graphic (4 s + exit)
});

test("a suggested graphic or switched-off graphics do not hide it; the one you edit does", () => {
  assert.equal(titleHidden({ enabled: true, items: [sports({ status: "suggested" })] }, 11, null), false);
  assert.equal(titleHidden({ enabled: false, items: [sports()] }, 11, null), false);
  assert.equal(titleHidden({ enabled: true, items: [sports({ status: "draft" })] }, 11, "sp1"), true);
  assert.equal(titleHidden({ enabled: true, items: [] }, 11, null), false);
  assert.equal(titleHidden(undefined, 11, null), false);
});
