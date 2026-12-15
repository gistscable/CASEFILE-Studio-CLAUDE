// v0.5.5 Colour grading: the same maths as grading.py, for the live preview.
//
// A grade is a set of sliders (-100..100; sharpness 0..100) plus an optional imported LUT. The
// export bakes the project grade then the clip grade into one LUT; the preview builds the same
// steps as an SVG filter: per-channel tone tables (exact), then a saturation matrix (exact), with
// vibrance as its average effect and a LUT as its grey-axis curves plus a fitted matrix.

export const GRADE_SLIDERS = [
  { key: "exposure", label: "Exposure", group: "Light", hint: "Brighter or darker, like opening the lens (±2 stops)" },
  { key: "contrast", label: "Contrast", group: "Light", hint: "More punch (an S-curve) or a flatter picture" },
  { key: "highlights", label: "Highlights", group: "Light", hint: "Recover (−) or brighten (+) the bright parts" },
  { key: "shadows", label: "Shadows", group: "Light", hint: "Lift (+) or deepen (−) the dark parts" },
  { key: "temperature", label: "Temperature", group: "Colour", hint: "Cooler (blue) or warmer (orange)" },
  { key: "tint", label: "Tint", group: "Colour", hint: "Green (−) or magenta (+)" },
  { key: "saturation", label: "Saturation", group: "Colour", hint: "All colours stronger or weaker (−100 is black and white)" },
  { key: "vibrance", label: "Vibrance", group: "Colour", hint: "Strengthens the dull colours more than the vivid ones" },
  { key: "sharpness", label: "Sharpness", group: "Detail", min: 0, hint: "Crisper edges (export: an unsharp mask on the detail)" },
];
const SLIDERS = ["exposure", "contrast", "highlights", "shadows", "temperature", "tint", "saturation", "vibrance"];
const TONES = ["exposure", "contrast", "highlights", "shadows", "temperature", "tint"];
const LUMA = [0.2126, 0.7152, 0.0722];

function num(v, lo, hi, d = 0) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.round(Math.min(hi, Math.max(lo, n))) : d;
}

export function gradeIsActive(g) {
  return !!g && (SLIDERS.some((k) => g[k]) || !!g.sharpness || (!!g.lut && (g.lut_strength ?? 100) > 0));
}

/** A clean grade (as grading.normalise), or null when it changes nothing. */
export function normaliseGrade(g, lutIds) {
  if (!g || typeof g !== "object") return null;
  const out = {};
  for (const k of SLIDERS) out[k] = num(g[k], -100, 100);
  out.sharpness = num(g.sharpness, 0, 100);
  const okLut = typeof g.lut === "string" && /^[a-f0-9]{12}$/.test(g.lut) && (!lutIds || lutIds.includes(g.lut));
  out.lut = okLut ? g.lut : null;
  out.lut_strength = num(g.lut_strength ?? 100, 0, 100, 100);
  return gradeIsActive(out) ? out : null;
}

const eotf = (x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
const oetf = (x) => {
  x = Math.min(1, Math.max(0, x));
  return x <= 0.0031308 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - 0.055;
};
const clip = (x) => Math.min(1, Math.max(0, x));

export function channelGains(g) {
  const t = (g.temperature || 0) / 100, m = (g.tint || 0) / 100;
  const ev = 2 ** ((g.exposure || 0) / 50);
  return [ev * (1 + 0.2 * t) * (1 + 0.06 * m), ev * (1 - 0.14 * m), ev * (1 - 0.2 * t) * (1 + 0.06 * m)];
}

/** One channel's tone curve at x (0..1): grading.tone. */
export function tone(x, g, channel) {
  let y = oetf(eotf(x) * channelGains(g)[channel]);
  const s = (g.shadows || 0) / 100, h = (g.highlights || 0) / 100;
  y = y + s * 0.8 * y * (1 - y) ** 2;
  y = y + h * 0.8 * y * y * (1 - y);
  y = clip(y);
  const k = (g.contrast || 0) / 100;
  if (k > 0) y = y + k * 0.9 * (y * y * (3 - 2 * y) - y);
  else if (k < 0) y = 0.5 + (y - 0.5) * (1 + 0.5 * k);
  return clip(y);
}

function satMatrix(k) {
  const [wr, wg, wb] = LUMA;
  const a = 1 - k;
  return [a * wr + k, a * wg, a * wb, a * wr, a * wg + k, a * wb, a * wr, a * wg, a * wb + k];
}

function mix3(m, s) {
  // identity + s x (m - identity)
  return m.map((v, i) => (i % 4 === 0 ? 1 + s * (v - 1) : s * v));
}

const N = 65; // table entries a channel (piecewise linear in the browser)

/** The preview's filter steps for the grades in order (project, then clip).
 *  Each step: {table: [r[], g[], b[]]} or {matrix: [9]}. */
export function gradeSteps(grades, luts = []) {
  const steps = [];
  const byId = Object.fromEntries((luts || []).map((l) => [l.id, l]));
  for (const g of grades) {
    if (!g) continue;
    const lut = g.lut && (g.lut_strength ?? 100) > 0 ? byId[g.lut]?.preview : null;
    if (lut) {
      const s = (g.lut_strength ?? 100) / 100;
      const blend = (arr) => arr.map((v, i) => { const x = i / (arr.length - 1); return x + s * (v - x); });
      steps.push({ table: [blend(lut.r), blend(lut.g), blend(lut.b)] });
      steps.push({ matrix: mix3(lut.matrix, s) });
    }
    if (TONES.some((k) => g[k])) {
      const t = [0, 1, 2].map((c) => Array.from({ length: N }, (_, i) => tone(i / (N - 1), g, c)));
      steps.push({ table: t });
    }
    const k = (1 + (g.saturation || 0) / 100) * (1 + 0.7 * ((g.vibrance || 0) / 100)); // vibrance: its effect on a typical colour
    if (Math.abs(k - 1) > 1e-6) steps.push({ matrix: satMatrix(k) });
  }
  return steps;
}

/** The grades that apply to a scene (project, then its own), normalised. */
export function gradesFor(project, scene) {
  const ids = (project?.luts || []).map((l) => l.id);
  return [normaliseGrade(project?.grade, ids), normaliseGrade(scene?.grade, ids)].filter(Boolean);
}

/** A short stable id for an SVG filter from its steps. */
export function stepsKey(steps) {
  const s = JSON.stringify(steps.map((x) => (x.table ? x.table.map((c) => c.map((v) => v.toFixed(3))) : x.matrix.map((v) => v.toFixed(4)))));
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0;
  return "cfg" + h.toString(36);
}

/** For tests: apply the preview's steps to an [r, g, b] in 0..1. */
export function applySteps(rgb, steps) {
  let c = [...rgb];
  for (const st of steps) {
    if (st.table) {
      c = c.map((v, ch) => {
        const tb = st.table[ch], p = clip(v) * (tb.length - 1), i = Math.min(tb.length - 2, Math.floor(p)), f = p - i;
        return tb[i] + f * (tb[i + 1] - tb[i]);
      });
    } else {
      const m = st.matrix;
      c = [0, 1, 2].map((r) => clip(m[r * 3] * c[0] + m[r * 3 + 1] * c[1] + m[r * 3 + 2] * c[2]));
    }
  }
  return c;
}
