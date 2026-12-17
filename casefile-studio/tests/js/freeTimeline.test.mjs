// v0.6.0 Free edit: the multitrack timeline's rules.
import test from "node:test";
import assert from "node:assert/strict";
import {
  addMedia, addText, split, trim, move, place, setSpeed, snap, snapPoints, picturesAt, soundsAt, boxFor,
  opacityAt, volumeAt, sourceTime, tidyTracks, removeTrack, duplicate, totalDuration, collides, mainTrack, ticks,
  transitionOf, setTransition, addLoopedAudio, MAX_CLIPS,
} from "../../web/src/freeTimeline.js";

const A = {
  photo: { id: "photo", kind: "image", width: 640, height: 360 },
  clip: { id: "clip", kind: "video", duration: 10, has_audio: true, width: 1920, height: 1080 },
  mute: { id: "mute", kind: "video", duration: 5, has_audio: false },
  song: { id: "song", kind: "audio", duration: 30 },
};
const base = () => ({ tracks: [{ id: "V1", kind: "video", name: "Video 1" }, { id: "A1", kind: "audio", name: "Audio 1" }], clips: [], background: "#000000" });

test("a photo or video goes on the main track; a busy spot gets a new layer above it", () => {
  let r = addMedia(base(), A.clip, 0);
  assert.equal(r.clip.track, "V1");
  assert.equal(r.clip.dur, 10);
  assert.equal(r.clip.volume, 1);
  r = addMedia(r.tl, A.photo, 2);
  assert.notEqual(r.clip.track, "V1", "overlaps the video: a layer above");
  assert.equal(r.tl.tracks.length, 3);
  assert.equal(r.tl.tracks[0].id, r.clip.track, "the new layer is on top");
  assert.equal(r.clip.dur, 3);
  assert.equal(mainTrack(r.tl).id, "V1");
  const s = addMedia(r.tl, A.song, 0);
  assert.equal(s.clip.track, "A1");
  assert.equal(s.clip.transform, undefined);
});

test("clips on one track never overlap; on different tracks they may", () => {
  let tl = addMedia(base(), A.clip, 0).tl;
  tl = addMedia(tl, A.clip, 12).tl; // a gap is fine
  assert.equal(tl.clips.filter((c) => c.track === "V1").length, 2);
  const late = tl.clips.find((c) => c.start === 12);
  const moved = move(tl, late.id, 5, "V1", A.clip); // onto the first clip: goes to another track
  const m = moved.clips.find((c) => c.id === late.id);
  assert.equal(m.start, 5);
  assert.notEqual(m.track, "V1");
  for (const t of moved.tracks) {
    const cs = moved.clips.filter((c) => c.track === t.id);
    for (const c of cs) assert.equal(collides(moved, t.id, c.start, c.start + c.dur, c.id), false);
  }
});

test("sound cannot go on a video track, nor a photo on an audio track", () => {
  let tl = addMedia(base(), A.song, 0).tl;
  const song = tl.clips[0];
  tl = move(tl, song.id, 1, "V1", A.song);
  assert.equal(tl.clips[0].track, "A1");
  let t2 = addMedia(base(), A.photo, 0).tl;
  t2 = move(t2, t2.clips[0].id, 0, "A1", A.photo);
  assert.equal(t2.clips[0].track, "V1");
  // a video's sound may go on an audio track
  const v = place(base(), { id: "x", type: "media", asset_id: "clip", start: 0, dur: 2 }, A.clip, "A1");
  assert.equal(v.clips[0].track, "A1");
  const silent = place(base(), { id: "y", type: "media", asset_id: "mute", start: 0, dur: 2 }, A.mute, "A1");
  assert.equal(silent.clips[0].track, "V1", "a silent video cannot be sound");
});

test("split keeps the picture continuous and the fades at the outer ends", () => {
  let tl = addMedia(base(), A.clip, 1).tl;
  const c = { ...tl.clips[0], in: 2, speed: 2, dur: 4, fade_in: 1, fade_out: 1, pic_in: 0.5, pic_out: 0.5 };
  tl = { ...tl, clips: [c] };
  const [out, second] = split(tl, c.id, 2.5);
  const [a, b] = out.clips;
  assert.equal(b.id, second);
  assert.equal(a.start, 1);
  assert.equal(a.dur, 1.5);
  assert.equal(b.start, 2.5);
  assert.equal(b.dur, 2.5);
  assert.equal(b.in, 2 + 1.5 * 2);
  assert.equal(a.fade_out, 0);
  assert.equal(a.fade_in, 1);
  assert.equal(b.fade_in, 0);
  assert.equal(b.pic_in, 0);
  assert.equal(b.fade_out, 1);
  assert.deepEqual(split(tl, c.id, 1)[1], null, "not at an end");
});

test("trimming stops at the file's ends and at 0", () => {
  const c = { id: "c", type: "media", asset_id: "clip", start: 2, dur: 4, in: 1, speed: 1 };
  assert.deepEqual([trim(c, "start", -5, A.clip).start, trim(c, "start", -5, A.clip).in], [1, 0]);
  assert.equal(trim(c, "start", -5, A.clip).dur, 5);
  assert.equal(trim(c, "end", 20, A.clip).dur, 9);
  const head = trim(c, "start", 1, A.clip);
  assert.deepEqual([head.start, head.in, head.dur], [3, 2, 3]);
  assert.ok(trim(c, "end", -10, A.clip).dur > 0);
  const photo = { id: "p", type: "media", asset_id: "photo", start: 5, dur: 3, in: 0, speed: 1 };
  assert.equal(trim(photo, "end", 100, A.photo).dur, 103, "a photo can be any length");
  assert.equal(trim(photo, "start", -100, A.photo).start, 0);
});

test("speed keeps the part of the file played", () => {
  const c = { id: "c", type: "media", asset_id: "clip", start: 0, dur: 4, in: 0, speed: 1 };
  assert.equal(setSpeed(c, 2, A.clip).dur, 2);
  assert.equal(setSpeed(c, 0.5, A.clip).dur, 8);
  assert.equal(setSpeed({ ...c, in: 8, dur: 2 }, 0.25, A.clip).dur, 8);
  assert.equal(setSpeed(c, 99, A.clip).speed, 4);
});

test("text duration is accounted for before placing the overlay layer", () => {
  const picture = addMedia(base(), A.clip, 0).tl;
  const title = addText(picture, 0, "Scene\nTitle", {}, {}, 10);
  assert.ok(title);
  assert.equal(title.clip.dur, 10);
  assert.notEqual(title.clip.track, "V1", "the title spans the picture on a separate layer");
  assert.equal(title.tl.tracks.length, 3);
});

test("snapping, layers, sounds, boxes and fades", () => {
  let tl = addMedia(base(), A.clip, 0).tl;
  tl = addMedia(tl, A.photo, 1).tl;
  tl = addText(tl, 1.5).tl;
  assert.equal(snap(9.93, snapPoints(tl, null, 4), 0.1), 10);
  assert.equal(snap(7, snapPoints(tl, null, 4), 0.1), 7);
  const shown = picturesAt(tl, 2);
  assert.equal(shown.length, 3);
  assert.equal(shown[0].track, "V1", "the main picture first (bottom)");
  assert.equal(shown[2].type, "text", "text on top");
  const hidden = { ...tl, tracks: tl.tracks.map((t) => (t.id === "V1" ? { ...t, hidden: true } : t)) };
  assert.equal(picturesAt(hidden, 2).length, 2);
  const assets = Object.fromEntries(Object.values(A).map((a) => [a.id, a]));
  assert.equal(soundsAt(tl, 2, assets).length, 1);
  const muted = { ...tl, tracks: tl.tracks.map((t) => (t.id === "V1" ? { ...t, muted: true } : t)) };
  assert.equal(soundsAt(muted, 2, assets).length, 0);
  // a 4:3 photo in 16:9: full height, 75% x 9/16 of the width
  const b = boxFor({ transform: { scale: 1, fit: "contain", x: 0.1, y: 0 } }, [800, 600], [1920, 1080]);
  assert.ok(Math.abs(b.height - 1) < 1e-9 && Math.abs(b.width - 0.75) < 1e-9 && Math.abs(b.cx - 0.6) < 1e-9);
  const cover = boxFor({ transform: { scale: 1, fit: "cover" } }, [800, 600], [1920, 1080]);
  assert.ok(Math.abs(cover.width - 1) < 1e-9 && cover.height > 1);
  const f = { start: 10, dur: 4, pic_in: 1, pic_out: 2, transform: { opacity: 0.5 }, volume: 2, fade_in: 2, fade_out: 0 };
  assert.equal(opacityAt(f, 10.5), 0.25);
  assert.equal(opacityAt(f, 12), 0.5);
  assert.equal(opacityAt(f, 13), 0.25);
  assert.equal(volumeAt(f, 11), 1);
  assert.equal(sourceTime({ start: 10, in: 3, speed: 2 }, 11), 5);
});

test("library music repeats from the start, trims the last copy and respects clip limits", () => {
  const placed = addLoopedAudio(base(), A.song, 65, 0.3);
  assert.equal(placed.count, 3);
  assert.equal(placed.complete, true);
  assert.deepEqual(placed.tl.clips.map((c) => [c.start, c.dur]), [[0, 30], [30, 30], [60, 5]]);
  assert.equal(placed.firstClip.volume, 0.3);
  assert.equal(placed.tl.clips[1].fade_in, 0.05);
  assert.equal(placed.tl.clips[2].fade_out, 0.05);
  assert.equal(MAX_CLIPS, 2000);

  const nearlyFull = { ...base(), clips: Array.from({ length: MAX_CLIPS - 1 }, (_, i) => ({ id: `used-${i}`, track: "V1", start: i, dur: 0.5 })) };
  const limited = addLoopedAudio(nearlyFull, A.song, 65, 0.3);
  assert.equal(limited.count, 1);
  assert.equal(limited.complete, false);
  assert.equal(limited.tl.clips.length, MAX_CLIPS);
});

test("fractional-frame music loops stay adjacent on one audio lane", () => {
  const asset = { ...A.song, duration: 2.1 };
  const placed = addLoopedAudio(base(), asset, 6.5, 0.2);
  assert.equal(placed.complete, true);
  assert.equal(placed.count, 4);
  assert.equal(new Set(placed.tl.clips.map((clip) => clip.track)).size, 1);
  assert.deepEqual(placed.tl.clips.map((clip) => [clip.start, clip.dur]), [
    [0, 2.1], [2.1, 2.1], [4.2, 2.1], [6.3, 0.2],
  ]);
});

test("free-edit clip transitions keep their kind and a bounded duration", () => {
  const clip = { id: "incoming", type: "media", start: 3, dur: 4 };
  const chosen = setTransition(clip, "dissolve", 0.5);
  assert.deepEqual(chosen.transition, { kind: "dissolve", length: 0.5 });
  assert.deepEqual(transitionOf(chosen), { kind: "dissolve", length: 0.5 });
  assert.deepEqual(setTransition(chosen, "none"), clip);
  assert.equal(setTransition(clip, "wipe-left", 20).transition.length, 2);
  assert.equal(setTransition({ ...clip, type: "text" }, "fade").transition, undefined);
});

test("tracks: tidy, remove, duplicate, total", () => {
  let tl = addMedia(base(), A.clip, 0).tl;
  tl = addMedia(tl, A.photo, 1).tl;
  const layer = tl.clips.find((c) => c.asset_id === "photo").track;
  const [dup, id] = duplicate(tl, tl.clips.find((c) => c.asset_id === "photo").id, A.photo);
  assert.equal(dup.clips.find((c) => c.id === id).start, 4);
  assert.equal(totalDuration(dup), 10);
  const gone = removeTrack(tl, layer);
  assert.equal(gone.clips.length, 1);
  const tidy = tidyTracks({ ...tl, clips: tl.clips.filter((c) => c.asset_id !== "photo") });
  assert.deepEqual(tidy.tracks.map((t) => t.kind), ["video", "audio"]);
  assert.ok(ticks(40, 0, 30).some((t) => t.major));
});
