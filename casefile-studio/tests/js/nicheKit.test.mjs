import test from "node:test";
import assert from "node:assert/strict";
import { nicheFirst, packSounds, timelineLength, stingerStart, thumbDesign, thumbUrl, thumbPictures } from "../../web/src/nicheKit.js";

// v0.4.84 Step 2, items for every niche
test("the niche's own item comes first, nothing is dropped", () => {
  const list = [{ id: "a" }, { id: "b", niche: "football" }, { id: "c" }];
  assert.deepEqual(nicheFirst(list, (x) => x.niche === "football").map((x) => x.id), ["b", "a", "c"]);
  assert.deepEqual(nicheFirst(list, () => false).map((x) => x.id), ["a", "b", "c"]);
});

test("the sound pack follows the pack's order and skips unknown sounds", () => {
  const sounds = [{ id: "x" }, { id: "stinger-football-in" }, { id: "crowd-swell-1" }];
  const niche = { sound: { pack: ["stinger-football-in", "nope", "crowd-swell-1"] } };
  assert.deepEqual(packSounds(sounds, niche).map((x) => x.id), ["stinger-football-in", "crowd-swell-1"]);
  assert.deepEqual(packSounds(sounds, null), []);
});

test("the intro stinger starts at 0:00, the outro ends with the video", () => {
  const scenes = [{ duration: 10 }, { duration: 5.02 }];
  assert.equal(timelineLength(scenes, 24), 10 + Math.round(5.02 * 24) / 24);
  assert.equal(stingerStart("intro", scenes, 24, 4), 0);
  assert.ok(Math.abs(stingerStart("outro", scenes, 24, 4) - (timelineLength(scenes, 24) - 4)) < 1e-9);
  assert.equal(stingerStart("outro", [{ duration: 2 }], 24, 4), 0); // never before the start
});

test("the thumbnail design starts from the niche's template and the project title", () => {
  const d = thumbDesign({ title: "My film" }, { thumbnail: "matchday" });
  assert.deepEqual(d, { template: "matchday", asset_id: "", t: 0, headline: "My film", kicker: "" });
  const saved = thumbDesign({ title: "My film", thumbnail_design: { template: "case", asset_id: "a1", t: 3, lines: ["", "K"] } }, { thumbnail: "matchday" });
  assert.equal(saved.template, "case");
  assert.equal(saved.headline, ""); // an emptied headline stays empty
  assert.equal(saved.kicker, "K");
});

test("the thumbnail URL carries only the template, your picture and your words", () => {
  const u = thumbUrl("p1", { template: "case", asset_id: "a1", t: 2.5, headline: "A & B", kicker: "" });
  assert.ok(u.startsWith("/api/projects/p1/thumbnail.png?"));
  const q = new URLSearchParams(u.split("?")[1]);
  assert.equal(q.get("template"), "case");
  assert.equal(q.get("asset"), "a1");
  assert.equal(q.get("t"), "2.5");
  assert.deepEqual(q.getAll("l"), ["A & B", ""]);
  assert.equal(q.get("w"), "640");
  const dl = new URLSearchParams(thumbUrl("p1", { template: "clean", asset_id: "", t: 0, headline: "x", kicker: "" }, { download: true }).split("?")[1]);
  assert.equal(dl.get("download"), "1");
  assert.equal(dl.get("asset"), null);
});

test("only the project's own photos and clips can be a thumbnail picture", () => {
  const assets = [{ id: "1", kind: "image" }, { id: "2", kind: "audio" }, { id: "3", kind: "video" }, null];
  assert.deepEqual(thumbPictures(assets).map((a) => a.id), ["1", "3"]);
});
