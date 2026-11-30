// v0.4.89 Fast playback: watch a video (or the edit preview) at 2×, 3×, 4×, 6× or 8× to review it
// quicker. Pure helpers, so they can be tested without a browser (tests/js/speed.test.mjs).
//
// What you hear at each speed (browsers stop playing sound above 4× anyway):
//   1×        everything, as it will be exported
//   2×–4×     the narration (and a clip's own sound), sped up with the pitch kept; music and sound
//             effects pause until you go back to 1× (they follow their own clocks, made for 1×)
//   6×, 8×    picture only

export const SPEEDS = [1, 2, 3, 4, 6, 8];
export const MAX_AUDIBLE = 4;

/** A speed from anything (a saved string, a menu value): one of SPEEDS, else 1. */
export function cleanSpeed(v) {
  const n = Number(v);
  return SPEEDS.includes(n) ? n : 1;
}

/** One step faster (dir 1) or slower (dir -1), stopping at the ends. */
export function stepSpeed(cur, dir) {
  const i = SPEEDS.indexOf(cleanSpeed(cur));
  return SPEEDS[Math.max(0, Math.min(SPEEDS.length - 1, i + (dir > 0 ? 1 : -1)))];
}

export const speedLabel = (v) => `${cleanSpeed(v)}×`;

/** What plays at this speed in the edit preview. */
export function speedSound(rate) {
  const r = cleanSpeed(rate);
  return { narration: r <= MAX_AUDIBLE, music: r === 1, sfx: r === 1 };
}

/** The note under the speed menu, or "" at 1×. */
export function speedNote(rate) {
  const r = cleanSpeed(rate);
  if (r === 1) return "";
  return r <= MAX_AUDIBLE ? `${r}×: narration only, music and sound effects come back at 1×` : `${r}×: picture only (no sound this fast)`;
}

/** How far the picture may drift from the clock before it is re-seeked: more room when it runs fast,
 *  so a fast clip is not yanked back on every frame (a seek costs more than a small drift). */
export function pictureSlack(base, rate) {
  return base * Math.max(1, cleanSpeed(rate) / 2);
}

const KEYS = { review: "casefile-review-speed", edit: "casefile-edit-speed" };

export function savedSpeed(which) {
  try {
    return cleanSpeed(localStorage.getItem(KEYS[which]));
  } catch {
    return 1;
  }
}

export function saveSpeed(which, v) {
  try {
    localStorage.setItem(KEYS[which], String(cleanSpeed(v)));
  } catch {}
}
