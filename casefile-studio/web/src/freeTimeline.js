// v0.6.0 Free edit: the multitrack timeline's rules (freeedit.py on the server checks the same).
// Pure functions on a timeline {tracks, clips, background}; nothing here touches the page.
//
// Tracks are listed top to bottom. A video track higher up is a layer above the ones below it; the
// bottom video track is the main picture. Clips on different tracks may overlap; on one track they
// do not (a clip dropped onto a busy spot goes to a free track, a new one if needed, as in CapCut).

export const FPS = 24;
export const MIN_DUR = 1 / FPS;
export const STILL_SECONDS = 3; // a photo or a text clip starts 3 s long
export const MAX_TRACKS = 24;
export const MAX_CLIPS = 2000; // keep in sync with freeedit.py
export const MAX_AUDIO_SEGMENTS = 200; // a safety cap for very short loops on long pictures
export const TEXT_STYLE = { font: "inter", size: 0.08, color: "#ffffff", bg: "", bg_opacity: 0.6, stroke: "", align: "center" };
export const TRANSFORM = { x: 0, y: 0, scale: 1, rotation: 0, opacity: 1, fit: "contain", flip_h: false, flip_v: false };
export const CANVAS = { "16:9": [1920, 1080], "9:16": [1080, 1920] };

export function newId(n = 12) {
  const bytes = new Uint8Array(n / 2);
  (globalThis.crypto || { getRandomValues: (b) => b.map(() => Math.floor(Math.random() * 256)) }).getRandomValues(bytes);
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export const frame = (t) => Math.round(Math.max(0, t) * FPS) / FPS;
export const clipEnd = (c) => c.start + c.dur;
export const totalDuration = (tl) => (tl?.clips || []).reduce((m, c) => Math.max(m, clipEnd(c)), 0);

export function mediaLength(asset) {
  if (!asset || asset.kind === "image") return 0;
  return Math.max(0, Number(asset.duration) || 0);
}
export const hasPicture = (a) => !!a && (a.kind === "image" || a.kind === "video");
export const hasSound = (a) => !!a && (a.kind === "audio" || (a.kind === "video" && !!a.has_audio));

/** Can this clip sit on this track? */
export function fits(track, clip, asset) {
  if (!track) return false;
  if (clip.type === "text") return track.kind === "video";
  return track.kind === "video" ? hasPicture(asset) : hasSound(asset);
}

export function trackOf(tl, id) {
  return tl.tracks.find((t) => t.id === id);
}

/** Does [start, end) collide with another clip on the track? */
export function collides(tl, trackId, start, end, ignoreId) {
  const eps = 1e-4;
  return tl.clips.some((c) => c.track === trackId && c.id !== ignoreId && start < clipEnd(c) - eps && end > c.start + eps);
}

export function newTrack(kind, tl) {
  const n = tl.tracks.filter((t) => t.kind === kind).length + 1;
  return { id: newId(), kind, name: `${kind === "audio" ? "Audio" : "Video"} ${n}` };
}

/** A new track: a video layer goes on top of the video tracks (or just above `above`), audio at the bottom. */
export function addTrack(tl, kind, above = null) {
  if (tl.tracks.length >= MAX_TRACKS) return [tl, null];
  const t = newTrack(kind, tl);
  const tracks = [...tl.tracks];
  if (kind === "audio") tracks.push(t);
  else {
    const at = above ? tracks.findIndex((x) => x.id === above) : tracks.findIndex((x) => x.kind === "video");
    tracks.splice(Math.max(0, at), 0, t);
  }
  return [{ ...tl, tracks }, t];
}

/** Put `clip` on `preferred` if it fits there, else on another track of its kind where it fits
 * (the nearest above for a picture, the nearest below for sound), else on a new track. */
export function place(tl, clip, asset, preferred) {
  const pref = trackOf(tl, preferred);
  // the kind of track it goes on: the one asked for, else a picture's video track or sound's audio track
  const kind = pref && fits(pref, clip, asset) ? pref.kind : clip.type === "text" || hasPicture(asset) ? "video" : "audio";
  const ok = (t) => t.kind === kind && fits(t, clip, asset) && !t.locked && !collides(tl, t.id, clip.start, clipEnd(clip), clip.id);
  let target = pref && ok(pref) ? pref : null;
  if (!target) {
    const i = pref ? tl.tracks.indexOf(pref) : kind === "video" ? tl.tracks.length : -1;
    const above = tl.tracks.slice(0, Math.max(0, i)).reverse(), below = tl.tracks.slice(i + 1);
    // a picture looks upwards first (a new layer over the main picture), sound downwards
    target = (kind === "video" ? [...above, ...below] : [...below, ...above]).find(ok) || null;
  }
  let next = tl;
  if (!target) {
    [next, target] = addTrack(tl, kind, kind === "video" && pref?.kind === "video" ? pref.id : null);
    if (!target) return null;
  }
  const placed = { ...clip, track: target.id };
  return { ...next, clips: [...next.clips.filter((c) => c.id !== clip.id), placed] };
}

export function mainTrack(tl) {
  const v = tl.tracks.filter((t) => t.kind === "video");
  return v[v.length - 1];
}

export function firstAudio(tl) {
  return tl.tracks.find((t) => t.kind === "audio");
}

/** The transition into a free-edit clip (the backend validates the kind and incoming footage). */
export function transitionOf(clip) {
  const transition = clip?.transition && typeof clip.transition === "object" ? clip.transition : {};
  return { kind: transition.kind || "none", length: Number(transition.length) || 0.5 };
}

export function setTransition(clip, kind, length = 0.5) {
  if (!clip) return clip;
  if (clip.type !== "media" || kind === "none") {
    const { transition, ...rest } = clip;
    return rest;
  }
  const seconds = Number(length);
  return {
    ...clip,
    transition: {
      kind: String(kind),
      length: Math.round(Math.min(2, Math.max(2 / FPS, Number.isFinite(seconds) ? seconds : 0.5)) * 1000) / 1000,
    },
  };
}

/** A clip of a file at `at` seconds: a photo or video goes on the main track (a layer above when the
 * spot is taken), an audio file on the first audio track. */
export function mediaClip(asset, at = 0) {
  const len = mediaLength(asset);
  const clip = { id: newId(), type: "media", asset_id: asset.id, start: frame(at), dur: len ? len : STILL_SECONDS, in: 0, speed: 1 };
  if (hasSound(asset)) Object.assign(clip, { volume: 1, fade_in: 0, fade_out: 0 });
  if (hasPicture(asset)) Object.assign(clip, { transform: { ...TRANSFORM }, pic_in: 0, pic_out: 0 });
  return clip;
}

export function addMedia(tl, asset, at = 0, trackId = null) {
  const clip = mediaClip(asset, at);
  const pref = trackId || (hasPicture(asset) ? mainTrack(tl)?.id : firstAudio(tl)?.id);
  if (!pref) {
    const [t2, track] = addTrack(tl, hasPicture(asset) ? "video" : "audio");
    return track ? { tl: place(t2, clip, asset, track.id), clip } : null;
  }
  const out = place(tl, clip, asset, pref);
  return out && { tl: out, clip: out.clips.find((c) => c.id === clip.id) };
}

/** Place a music file from the start of the edit, repeating it and trimming the final copy to `target`.
 * Returns the first placed clip so the editor can select it, and whether the whole picture was covered. */
export function addLoopedAudio(tl, asset, target, volume = 0.12) {
  target = Number(target);
  const sourceLength = mediaLength(asset);
  if (!tl || !asset || !hasSound(asset) || !Number.isFinite(target) || target <= 0 || sourceLength < MIN_DUR) {
    return { tl, firstClip: null, count: 0, complete: false };
  }
  const room = Math.max(0, MAX_CLIPS - (tl.clips || []).length);
  const maxLoops = Math.min(MAX_AUDIO_SEGMENTS, room);
  const level = Number(volume);
  const round4 = (value) => Math.round(value * 10000) / 10000;
  let next = tl, at = 0, count = 0, firstClip = null, preferred = firstAudio(tl)?.id;
  while (at < target - 1e-3 && count < maxLoops) {
    const start = round4(at);
    const remaining = Math.max(0, target - start);
    const dur = round4(Math.min(sourceLength, remaining));
    if (dur < MIN_DUR) break;
    const clip = mediaClip(asset, start);
    // Audio loop lengths need not be whole video frames. Preserve the exact boundary so a
    // fractional-frame source duration does not overlap its next copy and spill onto a new lane.
    clip.start = start;
    clip.dur = dur;
    clip.volume = Math.max(0, Math.min(2, Number.isFinite(level) ? level : 0.12));
    if (count > 0) clip.fade_in = 0.05;
    if (dur < sourceLength) clip.fade_out = 0.05;
    const placedTimeline = place(next, clip, asset, preferred);
    if (!placedTimeline) break;
    next = placedTimeline;
    const placed = next.clips.find((item) => item.id === clip.id);
    firstClip ||= placed || null;
    preferred = placed?.track || preferred;
    at = round4(start + dur);
    count += 1;
  }
  return { tl: next, firstClip, count, complete: at >= target - 1 / FPS };
}

export function addText(tl, at = 0, text = "Your text", style = {}, transform = {}, duration = STILL_SECONDS) {
  const length = Number(duration);
  const clip = {
    id: newId(), type: "text", text, start: frame(at),
    dur: frame(Number.isFinite(length) ? Math.max(MIN_DUR, length) : STILL_SECONDS),
    style: { ...TEXT_STYLE, ...style }, transform: { ...TRANSFORM, y: 0.3, ...transform }, pic_in: 0, pic_out: 0,
  };
  const top = tl.tracks.find((t) => t.kind === "video");
  const out = place(tl, clip, null, top?.id);
  return out && { tl: out, clip: out.clips.find((c) => c.id === clip.id) };
}

/** Split a clip at timeline time `t` (between its ends): returns [timeline, id of the second part]. */
export function split(tl, id, t) {
  const c = tl.clips.find((x) => x.id === id);
  if (!c) return [tl, null];
  t = frame(t);
  if (t <= c.start + MIN_DUR / 2 || t >= clipEnd(c) - MIN_DUR / 2) return [tl, null];
  const first = { ...c, dur: t - c.start };
  const second = { ...c, id: newId(), start: t, dur: clipEnd(c) - t };
  if (c.type !== "text") second.in = (c.in || 0) + (t - c.start) * (c.speed || 1);
  for (const k of ["fade_out", "pic_out"]) if (k in first) first[k] = 0;
  for (const k of ["fade_in", "pic_in"]) if (k in second) second[k] = 0;
  return [{ ...tl, clips: tl.clips.flatMap((x) => (x.id === id ? [first, second] : [x])) }, second.id];
}

/** Drag a clip's edge by `delta` seconds: "start" trims its head (it plays from later in the file),
 * "end" its tail. A video or sound cannot go past either end of its file. */
export function trim(c, edge, delta, asset) {
  const speed = c.speed || 1;
  const len = c.type === "text" ? 0 : mediaLength(asset);
  if (edge === "start") {
    let d = delta;
    d = Math.max(d, -c.start); // not before 0
    if (len) d = Math.max(d, -(c.in || 0) / speed); // not before the file's start
    d = Math.min(d, c.dur - MIN_DUR);
    const start = frame(c.start + d);
    d = start - c.start;
    const out = { ...c, start, dur: c.dur - d };
    if (c.type !== "text") out.in = Math.max(0, (c.in || 0) + d * speed);
    return out;
  }
  let dur = c.dur + delta;
  if (len) dur = Math.min(dur, (len - (c.in || 0)) / speed);
  dur = Math.max(MIN_DUR, frame(c.start + dur) - c.start);
  if (len) dur = Math.min(dur, (len - (c.in || 0)) / speed);
  return { ...c, dur };
}

/** Change a clip's speed keeping its start and the part of the file it plays. */
export function setSpeed(c, speed, asset) {
  speed = Math.min(4, Math.max(0.25, Number(speed) || 1));
  const source = c.dur * (c.speed || 1);
  let dur = source / speed;
  const len = mediaLength(asset);
  if (len) dur = Math.min(dur, (len - (c.in || 0)) / speed);
  return { ...c, speed, dur: Math.max(MIN_DUR, dur) };
}

/** The times a dragged edge or clip snaps to: 0, the playhead, every other clip's ends. */
export function snapPoints(tl, ignoreId, playhead) {
  const pts = [0, playhead];
  for (const c of tl.clips) if (c.id !== ignoreId) pts.push(c.start, clipEnd(c));
  return pts;
}

export function snap(t, points, tolerance) {
  let best = t, dist = tolerance;
  for (const p of points) {
    const d = Math.abs(p - t);
    if (d <= dist) {
      best = p;
      dist = d;
    }
  }
  return best;
}

/** Move a clip to `start` on `trackId` (when it fits there; else the nearest free track). */
export function move(tl, id, start, trackId, asset) {
  const c = tl.clips.find((x) => x.id === id);
  if (!c) return tl;
  const target = trackOf(tl, trackId);
  const pref = target && fits(target, c, asset) ? trackId : c.track;
  return place(tl, { ...c, start: frame(start) }, asset, pref) || tl;
}

export function removeClips(tl, ids) {
  const gone = new Set(ids);
  return { ...tl, clips: tl.clips.filter((c) => !gone.has(c.id)) };
}

export function duplicate(tl, id, asset) {
  const c = tl.clips.find((x) => x.id === id);
  if (!c) return [tl, null];
  const copy = { ...c, id: newId(), start: clipEnd(c) };
  const out = place(tl, copy, asset, c.track);
  return out ? [out, copy.id] : [tl, null];
}

/** Remove a track and its clips (the last video track stays: something must hold the picture). */
export function removeTrack(tl, id) {
  const t = trackOf(tl, id);
  if (!t || tl.tracks.length <= 1) return tl;
  return { ...tl, tracks: tl.tracks.filter((x) => x.id !== id), clips: tl.clips.filter((c) => c.track !== id) };
}

/** Remove tracks with no clips, keeping at least one video and one audio track. */
export function tidyTracks(tl) {
  const used = new Set(tl.clips.map((c) => c.track));
  let keptV = false, keptA = false;
  const keep = [...tl.tracks].reverse().filter((t) => {
    const need = t.kind === "video" ? !keptV : !keptA;
    if (used.has(t.id) || need) {
      if (t.kind === "video") keptV = true;
      else keptA = true;
      return true;
    }
    return false;
  });
  return { ...tl, tracks: keep.reverse() };
}

/** Clips seen at `t`, bottom layer first. */
export function picturesAt(tl, t) {
  const order = new Map(tl.tracks.map((x, i) => [x.id, i]));
  const shown = new Set(tl.tracks.filter((x) => x.kind === "video" && !x.hidden).map((x) => x.id));
  return tl.clips
    .filter((c) => shown.has(c.track) && t >= c.start - 1e-6 && t < clipEnd(c) - 1e-6)
    .sort((a, b) => order.get(b.track) - order.get(a.track) || a.start - b.start);
}

/** Clips heard at `t` (a video on a video track plays its sound too). */
export function soundsAt(tl, t, assets) {
  const muted = new Set(tl.tracks.filter((x) => x.muted).map((x) => x.id));
  return tl.clips.filter((c) => c.type !== "text" && !c.muted && !muted.has(c.track) && hasSound(assets[c.asset_id]) && t >= c.start && t < clipEnd(c));
}

/** Where a picture sits in the frame, as fractions of the frame: {left, top, width, height}
 * (its centre and size before rotation). `src`: the file's [width, height]. */
export function boxFor(clip, src, canvas) {
  const tr = { ...TRANSFORM, ...(clip.transform || {}) };
  const [W, H] = canvas;
  const [iw, ih] = src && src[0] && src[1] ? src : [W, H];
  const s0 = (tr.fit === "cover" ? Math.max : Math.min)(W / iw, H / ih) * tr.scale;
  const w = (iw * s0) / W, h = (ih * s0) / H;
  return { cx: 0.5 + tr.x, cy: 0.5 + tr.y, width: w, height: h };
}

/** The opacity of a picture at timeline time `t` (its opacity and its fades in and out). */
export function opacityAt(clip, t) {
  const op = clip.transform?.opacity ?? 1;
  const local = t - clip.start;
  let f = 1;
  if (clip.pic_in > 0 && local < clip.pic_in) f = Math.min(f, Math.max(0, local / clip.pic_in));
  if (clip.pic_out > 0 && local > clip.dur - clip.pic_out) f = Math.min(f, Math.max(0, (clip.dur - local) / clip.pic_out));
  return op * f;
}

/** The volume of a sound at `t` (its volume and its fades). */
export function volumeAt(clip, t) {
  const v = clip.volume ?? 1;
  const local = t - clip.start;
  let f = 1;
  if (clip.fade_in > 0 && local < clip.fade_in) f = Math.min(f, Math.max(0, local / clip.fade_in));
  if (clip.fade_out > 0 && local > clip.dur - clip.fade_out) f = Math.min(f, Math.max(0, (clip.dur - local) / clip.fade_out));
  return v * f;
}

/** Where in its file a clip is at timeline time `t`. */
export function sourceTime(clip, t) {
  return (clip.in || 0) + Math.max(0, t - clip.start) * (clip.speed || 1);
}

export function clock(t, frames = false) {
  t = Math.max(0, t || 0);
  const m = Math.floor(t / 60), s = Math.floor(t % 60);
  const base = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  return frames ? `${base}:${String(Math.floor((t % 1) * FPS + 1e-6)).padStart(2, "0")}` : base;
}

/** Ruler ticks for `pps` pixels a second: [{t, major}] between `from` and `to`. */
export function ticks(pps, from, to) {
  const steps = [1 / FPS, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];
  const minor = steps.find((s) => s * pps >= 12) || 600;
  const major = steps.find((s) => s >= minor * 4 && s * pps >= 70) || minor * 5;
  const out = [];
  const startT = Math.max(0, Math.floor(from / minor) * minor);
  for (let t = startT; t <= to + 1e-9 && out.length < 2000; t += minor) {
    const r = Math.round(t / minor) * minor;
    out.push({ t: r, major: Math.abs(r / major - Math.round(r / major)) < 1e-6 });
  }
  return out;
}
