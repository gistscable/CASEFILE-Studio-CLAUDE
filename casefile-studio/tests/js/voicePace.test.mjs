import test from "node:test";
import assert from "node:assert/strict";
import { speakingChange, paceNote, WPM_MIN, WPM_MAX } from "../../web/src/voicepace.js";

// v0.4.98 the Colab card's set speed: the same sums as voicepace.plan
test("speaking change matches the server's plan", () => {
  const m = { words: 200, seconds: 70, speech: 50, pauses: 20 };
  // 150 wpm over the whole file = 80 s; pauses keep 20 s, so the speaking takes 60 s instead of 50: 1/6 slower
  assert.ok(Math.abs(speakingChange(m, 150) - (50 / 60 - 1)) < 1e-9);
  assert.ok(speakingChange(m, 200) > 0); // faster
  assert.equal(speakingChange({ ...m, pauses: 90 }, 150), null); // the pauses alone are longer
  assert.equal(speakingChange(null, 150), null);
  assert.equal(speakingChange(m, null), null);
  assert.equal(WPM_MIN, 90);
  assert.equal(WPM_MAX, 240);
});

test("pace note says what happened", () => {
  assert.equal(paceNote(null), "");
  assert.equal(paceNote({ changed: true, before: 167.4, after: 150.2 }), " Speed: 167 → 150 words a minute; pauses kept.");
  assert.equal(paceNote({ changed: false, after: 150, by: "colab" }), " Speed: 150 words a minute (already set on Colab).");
});
