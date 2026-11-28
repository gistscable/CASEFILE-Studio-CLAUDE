import test from "node:test";
import assert from "node:assert/strict";
import { nicheFirst, packSounds, timelineLength, stingerStart, thumbDesign, thumbUrl, thumbPictures, nicheCaptions } from "../../web/src/nicheKit.js";
import presets from "../../web/src/captionPresets.json" with { type: "json" };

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

// v0.4.85 more items per niche: every caption preset of the niche first, its default leading
test("the niche's caption presets come first, then the general ones, then other niches'", () => {
  const list = [{ id: "documentary" }, { id: "clean" }, { id: "matchday", niche: "football" }, { id: "archive", niche: "history" },
    { id: "pitchside", niche: "football" }, { id: "commentary", niche: "football" }];
  const football = { key: "football", caption: "matchday", captions: ["matchday", "pitchside", "commentary"] };
  assert.deepEqual(nicheCaptions(list, football).map((p) => p.id), ["matchday", "pitchside", "commentary", "documentary", "clean", "archive"]);
  const crime = { key: "truecrime", caption: "documentary" };  // an older catalog without the list still works
  assert.deepEqual(nicheCaptions(list, crime).map((p) => p.id)[0], "documentary");
  assert.equal(nicheCaptions(list, null).length, list.length);
  assert.equal(nicheCaptions(list, football).length, list.length);  // nothing dropped
});

test("every niche has three caption presets of its own in the shipped presets", () => {
  const counts = {};
  for (const p of presets.presets) if (p.niche) counts[p.niche] = (counts[p.niche] || 0) + 1;
  for (const k of ["football", "boxing", "wrestling", "entertainment", "history", "business", "psychology", "faith"]) assert.equal(counts[k], 3, k);
  for (const k of ["truecrime", "general"]) assert.equal(counts[k], 2, k);  // plus the shared Documentary default
});
