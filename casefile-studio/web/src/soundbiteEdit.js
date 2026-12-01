// v0.4.92 Dragging a soundbite on the timeline (CapCut-style split and join).
// The four edges you can drag:
//   "in"     the clip's first moment (its left edge on the picture track)
//   "out"    the clip's last moment (its right edge on the picture track)
//   "stop"   where the narration stops (the left edge of the gap on the narration track)
//   "resume" where the narration continues (the right edge of the gap)
// The limits are the server's (soundbites.py): a clip is 0.5–90 s, at most 120 s of narration
// is skipped, and "continues from" is never before "stops at". Times are kept to the
// millisecond (1:24.75 stays 1:24.75).

export const MIN_CLIP = 0.5;
export const MAX_CLIP = 90;
export const MAX_SKIP = 120;

const ms = (v) => Math.round(v * 1000) / 1000;
const num = (v) => (Number.isFinite(Number(v)) ? Number(v) : 0);
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);

/** The soundbite after dragging one edge by `delta` seconds (`clipLength` = the video's length). */
export function dragged(bite, field, delta, clipLength) {
  const b = { ...bite };
  const d = num(delta);
  const start = num(bite.in);
  const end = num(bite.out);
  const at = num(bite.narr_at);
  const resume = Math.max(at, num(bite.narr_resume));
  const len = num(clipLength) > 0 ? num(clipLength) : Infinity;
  if (field === "in") b.in = ms(clamp(start + d, Math.max(0, end - MAX_CLIP), end - MIN_CLIP));
  else if (field === "out") b.out = ms(clamp(end + d, start + MIN_CLIP, Math.min(len, start + MAX_CLIP)));
  else if (field === "stop") {
    b.narr_at = ms(clamp(at + d, Math.max(0, resume - MAX_SKIP), Infinity));
    b.narr_resume = ms(Math.max(resume, b.narr_at)); // dragged past "continues from": it moves along
  } else if (field === "resume") b.narr_resume = ms(clamp(resume + d, at, at + MAX_SKIP));
  return b;
}

/** True when a drag changed nothing (no save needed). */
export function unchanged(a, b) {
  return ["in", "out", "narr_at", "narr_resume"].every((k) => Math.abs(num(a[k]) - num(b[k])) < 0.0005);
}

const clock = (s) => {
  const v = Math.max(0, num(s));
  const m = Math.floor(v / 60);
  const r = Math.round((v - m * 60) * 1000) / 1000;
  return `${m}:${r < 10 ? "0" : ""}${r}`;
};

/** What the edge you are dragging is set to, in words. */
export function dragNote(bite, field) {
  const length = num(bite.out) - num(bite.in);
  const skip = num(bite.narr_resume) - num(bite.narr_at);
  if (field === "in") return `Clip starts at ${clock(bite.in)} · ${clock(length)} long`;
  if (field === "out") return `Clip ends at ${clock(bite.out)} · ${clock(length)} long`;
  if (field === "stop") return `Narration stops at ${clock(bite.narr_at)}${skip > 0.0005 ? ` · skips ${clock(skip)}` : ""}`;
  return `Narration continues from ${clock(bite.narr_resume)}${skip > 0.0005 ? ` · skips ${clock(skip)}` : " · nothing skipped"}`;
}

/** The words on the narration track's gap. */
export function gapNote(bite, who) {
  const skip = bite ? num(bite.narr_resume) - num(bite.narr_at) : 0;
  return `Narration paused · ${who ? who + "’s" : "the clip’s"} own sound${skip > 0.0005 ? ` · ${clock(skip)} of narration skipped` : ""}`;
}
