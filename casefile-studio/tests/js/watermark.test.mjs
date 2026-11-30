import test from "node:test";
import assert from "node:assert/strict";
import { normaliseWatermark, watermarkBox, watermarkSpots, toggleSpot } from "../../web/src/watermark.js";

test("defaults are YouTube's: bottom right, 150 px at 1080p", () => {
  const w = normaliseWatermark({ enabled: true });
  assert.equal(w.position, "bottom-right");
  const b = watermarkBox(1920, 1080, 500, 500, w.position, w.size);
  assert.deepEqual([Math.round(b.x), Math.round(b.y), Math.round(b.w), Math.round(b.h)], [1731, 891, 151, 151]);
});

test("positions and limits match watermark.py", () => {
  assert.equal(normaliseWatermark({ position: "nope", size: 9, opacity: 0 }).position, "bottom-right");
  assert.equal(normaliseWatermark({ size: 9 }).size, 0.4);
  assert.equal(normaliseWatermark({ opacity: 0 }).opacity, 0.2);
  const t = watermarkBox(1080, 1920, 500, 500, "top-center", 0.14);
  assert.deepEqual([Math.round(t.x), Math.round(t.y)], [464, 38]);
  const c = watermarkBox(1920, 1080, 600, 200, "center", 0.14);
  assert.deepEqual([Math.round(c.x), Math.round(c.y), Math.round(c.w), Math.round(c.h)], [884, 515, 151, 50]);
  const ml = watermarkBox(1920, 1080, 100, 100, "middle-left", 0.14);
  assert.equal(Math.round(ml.x), 38);
});

// v0.4.90 the logo in several places, the centre bigger

test("an older project (one position) keeps it; several spots come in the frame's own order, each once", () => {
  assert.deepEqual(normaliseWatermark({ position: "top-left" }).positions, ["top-left"]);
  const w = normaliseWatermark({ positions: ["center", "bottom-right", "nope", "center", "top-left"] });
  assert.deepEqual(w.positions, ["top-left", "center", "bottom-right"]);
  assert.equal(w.position, "top-left");
  assert.deepEqual(normaliseWatermark({ positions: [] }).positions, ["bottom-right"]);
});

test("the centre has its own size (up to 0.9, the corners up to 0.4) and opacity", () => {
  const w = normaliseWatermark({ positions: ["center", "top-right"], size: 0.9, center_size: 5, center_opacity: 0, opacity: 0.6 });
  assert.equal(w.size, 0.4);
  assert.equal(w.center_size, 0.9);
  assert.equal(w.center_opacity, 0.1);
  assert.deepEqual(watermarkSpots(w), [{ position: "top-right", size: 0.4, opacity: 0.6 }, { position: "center", size: 0.9, opacity: 0.1 }]);
  const big = watermarkBox(1920, 1080, 500, 500, "center", 0.9), corner = watermarkBox(1920, 1080, 500, 500, "top-right", 0.4);
  assert.ok(big.w > corner.w * 2);
});

test("tap a spot to add it, tap again to take it away; the last one stays", () => {
  assert.deepEqual(toggleSpot(["bottom-right"], "top-left"), ["top-left", "bottom-right"]);
  assert.deepEqual(toggleSpot(["top-left", "bottom-right"], "top-left"), ["bottom-right"]);
  assert.deepEqual(toggleSpot(["bottom-right"], "bottom-right"), ["bottom-right"]);
});

test("each spot you picked has its own opacity; a new spot starts at the default", () => {
  const w = normaliseWatermark({ positions: ["center", "top-left"], opacity: 0.7, opacities: { "top-left": 0.05, center: 0.3, "top-right": 1 } });
  assert.deepEqual(w.opacities, { "top-left": 0.2, center: 0.3 });
  assert.deepEqual(watermarkSpots(w).map((s) => s.opacity), [0.2, 0.3]);
  const more = normaliseWatermark({ ...w, positions: toggleSpot(w.positions, "bottom-right") });
  assert.equal(more.opacities["bottom-right"], 0.7);
});
