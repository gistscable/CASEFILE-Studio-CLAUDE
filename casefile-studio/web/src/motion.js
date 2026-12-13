// v0.4.52 Motion graphics: the editor side (the server draws every frame; see motion.py).
import SPEC_ALL from "./effectsSpec.json" with { type: "json" };

export const MG = SPEC_ALL.motion;
export const TEMPLATES = Object.fromEntries(MG.templates.map((t) => [t.id, t]));
const ids = (opts) => opts.map((o) => (Array.isArray(o) ? o[0] : o));
const r3 = (x) => Math.round(x * 1000) / 1000;
const clamp = (v, [lo, hi], d) => (Number.isFinite(+v) && v !== null && v !== "" ? Math.min(hi, Math.max(lo, +v)) : d);

// v0.4.62 A story-aware (cinematic) graphic: its words, timing and design come from the server
// (cinematic.py); the editor changes only its place, status, captions and photos. Its length is the
// narration it covers (dur) plus the fade, at the export's 24 fps — the same rule as the server.
export const CINEMATIC_FPS = 24;

// v0.4.97 Each line on its own time — the same rules as the server's cinelines.py. `lines` (from the server) are the
// lines the design reveals: {key, label, text, at (when the narration says it, timeline seconds), hold, fixed};
// `line_at` keeps only the lines you moved, each between the lines before and after it and not before the graphic
// comes up, to the millisecond. A line set back on its narration time is dropped; a fixed line comes up with the graphic.
export function cleanLineAt(v, lines, start) {
  if (!v || typeof v !== "object" || !Array.isArray(lines) || !lines.length) return {};
  const want = {};
  for (const ln of lines) {
    const x = ln.fixed ? NaN : v[ln.key] === null || v[ln.key] === "" ? NaN : +v[ln.key];
    if (Number.isFinite(x)) want[ln.key] = x;
  }
  const eff = lines.map((ln) => (ln.key in want ? want[ln.key] : +ln.at));
  const out = {};
  lines.forEach((ln, i) => {
    if (!(ln.key in want)) return;
    const lo = Math.max(+start, i ? eff[i - 1] : +start);
    const hi = i + 1 < lines.length ? eff[i + 1] : +start + 600 - +ln.hold;
    const x = r3(lo > hi ? want[ln.key] : Math.min(Math.max(want[ln.key], lo), hi));
    eff[i] = x;
    if (Math.abs(x - +ln.at) >= 0.0005) out[ln.key] = x;
  });
  return out;
}

// The graphic's narration length, made longer when a moved line needs it to be read (never shorter): cinelines.dur_of.
export function cinematicDur(it) {
  let d = +it.dur;
  const la = it.line_at;
  if (la && Object.keys(la).length) for (const ln of it.lines || []) if (ln.key in la) d = Math.max(d, +la[ln.key] - +it.start + +ln.hold);
  return r3(Math.min(600, d));
}

export function normaliseCinematic(it) {
  if (!it || it.template !== "cinematic" || !it.category || !Array.isArray(it.words) || !it.words.length) return null;
  const start = clamp(it.start, [0, 86400], 0);
  const dur = clamp(it.dur, [0.5, 600], 8);
  const lines = Array.isArray(it.lines) ? it.lines : [];
  const lineAt = cleanLineAt(it.line_at, lines, start);
  const photos = {};
  for (const [k, v] of Object.entries(it.photos && typeof it.photos === "object" ? it.photos : {})) {
    if (v && typeof v === "object") photos[k] = { asset_id: v.asset_id || "", credit: v.credit || "", month: v.month || "", auto: v.auto === true };
  }
  const out = {
    ...it,
    status: ["suggested", "draft", "approved"].includes(it.status) ? it.status : "draft",
    start,
    dur,
    photos,
    hide_captions: it.hide_captions !== false,
  };
  delete out.line_at;
  if (Object.keys(lineAt).length) out.line_at = lineAt;
  // the server's frames_of: the whole graphic, or up to where the next one covers it (`cut`, set by the server)
  const full = Math.round((cinematicDur(out) + 0.6) * CINEMATIC_FPS);
  out.end = Math.round((start + Math.min(full, it.cut > 0 ? Math.round(it.cut) : Infinity) / CINEMATIC_FPS) * 1000) / 1000;
  return out;
}

// v0.4.96 A cinematic graphic shown from `start` to `end` (timeline seconds; undefined keeps that side), its words
// still on the narration — the same rule as the server's cinematic.retime: moving the start shifts the graphic's own
// clock the other way, so every word and reveal lands when it is said. The start goes on a frame, from EARLY before
// the first word up to the last word; the end gives the graphic its exit there (at least 0.5 s after the start).
export const RETIME_EARLY = 3.0;
export const TYPED_HOLD = 1.0; // the server's LAST_HOLD: a typed line stays on screen at least this long before the exit
export function retimeCinematic(it, { start, end } = {}) {
  const fps = CINEMATIC_FPS;
  const out = { ...it, words: it.words.map((w) => [...w]), pauses: (it.pauses || []).map((p) => [...p]) };
  delete out.cut;
  delete out.cut_fade;
  const s0 = +it.start;
  const oldEnd = s0 + Math.max(1, Math.round((+it.dur + 0.6) * fps)) / fps;
  if (it.typed) {
    // v0.5.0 your own words: it may come up anywhere, each line keeps its own time (the server's cinematic.retime)
    if (start !== undefined && start !== null && Number.isFinite(+start)) out.start = r3(Math.floor(Math.max(0, +start) * fps + 1e-6) / fps);
    const s = +out.start;
    const target = end === undefined || end === null || !Number.isFinite(+end) ? Math.max(oldEnd, s + 1.1) : Math.min(s + 600, Math.max(s + 1.1, +end));
    out.dur = r3(Math.max(0.5, Math.min(600, target - s - 0.6)));
    if (end !== undefined && end !== null && out.typed.at) {
      const need = r3(s + out.dur - TYPED_HOLD);
      out.typed = { ...out.typed, at: Object.fromEntries(Object.entries(out.typed.at).map(([k, v]) => [k, +v > need ? r3(Math.max(s, need)) : v])) };
    }
    return normaliseCinematic(out);
  }
  if (start !== undefined && start !== null && Number.isFinite(+start)) {
    const first = s0 + it.words[0][1], last = s0 + it.words[it.words.length - 1][1];
    let s = Math.min(Math.max(0, last), Math.max(Math.max(0, first - RETIME_EARLY), +start));
    s = Math.floor(s * fps + 1e-6) / fps;
    const d = Math.round((s - s0) * 1e6) / 1e6;
    if (Math.abs(d) > 1e-9) {
      out.words = out.words.map((w) => [w[0], r3(w[1] - d), r3(w[2] - d), w[3], w[4]]);
      out.pauses = out.pauses.filter((p) => p[1] - d > 0).map((p) => [r3(p[0] - d), r3(p[1] - d)]);
      out.start = r3(s);
      out.dur = r3(Math.max(0.5, +it.dur - d));
    }
  }
  const s = +out.start;
  const target = end === undefined || end === null || !Number.isFinite(+end) ? oldEnd : Math.min(s + 600, Math.max(s + 1.1, +end));
  if ((end !== undefined && end !== null) || (start !== undefined && start !== null)) out.dur = r3(Math.max(0.5, Math.min(600, target - s - 0.6)));
  if (end !== undefined && end !== null && out.line_at) {
    // v0.4.97 "Goes at" set: a line you moved later is brought back so it is still read before the graphic goes
    // (never earlier than its narration time) — the server's retime
    out.line_at = { ...out.line_at };
    for (const ln of out.lines || []) {
      const x = out.line_at[ln.key];
      if (x === undefined) continue;
      const need = s + out.dur - +ln.hold;
      if (x > need) out.line_at[ln.key] = r3(Math.max(+ln.at, need));
    }
  }
  return normaliseCinematic(out);
}

// v0.4.79 A sports editorial graphic (sportsgfx.py): its words and design come from the narration on the server;
// the editor changes its place, status and captions. Its length: the narration it covers plus the exit, at 24 fps.
export const SPORTS_FAMILIES = [
  ["name", "Player name (behind the player)"],
  ["headline", "Headline"],
  ["numbered", "Numbered points"],
  ["impact", "Single big number"],
  ["cumulative", "Stacked stats (behind the player)"],
  ["label", "Date / place label"],
  ["minimal", "Flashback line"],
];
export const SPORTS_NICHES = ["football", "boxing", "wrestling"];
export function normaliseSports(it) {
  if (!it || it.template !== "sports" || !SPORTS_FAMILIES.some(([k]) => k === it.family) || !it.data || typeof it.data !== "object") return null;
  const start = clamp(it.start, [0, 86400], 0);
  const dur = clamp(it.dur, [0.3, 120], 4);
  return {
    ...it,
    status: ["suggested", "draft", "approved"].includes(it.status) ? it.status : "draft",
    start,
    end: Math.round((start + Math.ceil((dur + 0.45) * CINEMATIC_FPS - 1e-6) / CINEMATIC_FPS) * 1000) / 1000,
    dur,
    label: it.label || "",
    text: it.text || "",
    title: it.text || it.label || "Sports graphic", // the timeline clip's name
    hide_captions: it.hide_captions !== false,
  };
}

// A light copy of motion.normalise_item (the server's is the one that counts).
export function normaliseItem(it) {
  if (it && it.template === "cinematic") return normaliseCinematic(it);
  if (it && it.template === "sports") return normaliseSports(it);
  if (!it || !TEMPLATES[it.template]) return null;
  const D = MG.defaults;
  const start = clamp(it.start, [0, 86400], 0);
  const end = clamp(it.end, [start + MG.limits.length[0], start + MG.limits.length[1]], start + 8);
  return {
    ...it,
    status: ["suggested", "draft", "approved"].includes(it.status) ? it.status : "draft",
    start,
    end,
    heading: it.heading || "",
    title: it.title || "",
    lines: (it.lines || []).map((l) => ({ text: l.text || "", label: l.label || "", kind: l.kind || "", emphasis: !!l.emphasis, at: clamp(l.at, [start, end], start) })),
    layout: ids(MG.layouts[it.template]).includes(it.layout) ? it.layout : "auto",
    background: ids(MG.backgrounds).includes(it.background) ? it.background : D.background,
    photo_id: it.photo_id || "",
    dim: clamp(it.dim, MG.limits.dim, D.dim),
    font: ids(MG.fonts).includes(it.font) ? it.font : D.font,
    size: clamp(it.size, MG.limits.size, D.size),
    accent: /^#[0-9a-f]{6}$/i.test(it.accent || "") ? it.accent : D.accent,
    text_color: /^#[0-9a-f]{6}$/i.test(it.text_color || "") ? it.text_color : D.text_color,
    align: it.align === "center" ? "center" : "left",
    x: clamp(it.x, MG.limits.xy, 0),
    y: clamp(it.y, MG.limits.xy, 0),
    speed: clamp(it.speed, MG.limits.speed, D.speed),
    enter: ids(MG.enters).includes(it.enter) ? it.enter : D.enter,
    exit: ids(MG.exits).includes(it.exit) ? it.exit : D.exit,
    hide_captions: it.hide_captions !== false,
  };
}

export function normaliseMotion(m) {
  const v = m && typeof m === "object" ? m : {};
  const items = (v.items || []).map(normaliseItem).filter(Boolean).sort((a, b) => a.start - b.start);
  const out = { enabled: v.enabled === true, items };
  if (v.present === true) out.present = true; // v0.4.65 automatic presentation proposals (off unless ticked)
  if (v.use_guide === true) out.use_guide = true; // v0.4.97 suggestions also read the editing guide (off unless ticked)
  const look = cleanLook(v.look);
  if (Object.keys(look).length) out.look = look; // v0.4.63 the cinematic graphics' project look (the server checks it)
  return out;
}

// v0.4.63 A look keeps only the choices made: an empty one follows the project (a graphic) or the designs (the project).
export function cleanLook(look) {
  const out = {};
  for (const [k, v] of Object.entries(look && typeof look === "object" ? look : {})) {
    if (v === undefined || v === null || v === "" || (v === false && k !== "mirror")) continue; // v0.4.64: mirror false = as designed (a graphic)
    if (k === "palettes") {
      const p = Object.fromEntries(Object.entries(v || {}).filter(([, x]) => x));
      if (Object.keys(p).length) out.palettes = p;
    } else out[k] = v;
  }
  if (!out.vary) delete out.seed;
  if (out.background !== "photo") delete out.photo_id;
  if (out.background !== "still") delete out.still_at;
  if (!out.background || out.background === "own") delete out.dim;
  if (out.place && typeof out.place !== "object") delete out.place;
  return out;
}

// What the preview shows at `time`: the graphic you are editing (even a suggestion or a draft),
// else the approved graphics that will be exported.
export function graphicAt(motion, time, selectedId) {
  const m = normaliseMotion(motion);
  const inside = (x) => time >= x.start && time < x.end;
  const sel = m.items.find((x) => x.id === selectedId);
  if (sel && inside(sel)) return { item: sel, exported: m.enabled && sel.status === "approved" };
  const ap = m.enabled && m.items.find((x) => x.status === "approved" && inside(x));
  return ap ? { item: ap, exported: true } : null;
}

// v0.4.62 Every graphic on screen at `time`, bottom first, as the export stacks them: back-to-back cinematic
// graphics overlap while the later one fades in over the earlier one. The one you are editing shows alone.
export function graphicsAt(motion, time, selectedId) {
  const m = normaliseMotion(motion);
  const inside = (x) => time >= x.start && time < x.end;
  const sel = m.items.find((x) => x.id === selectedId);
  if (sel && inside(sel)) return [{ item: sel, exported: m.enabled && sel.status === "approved" }];
  if (!m.enabled) return [];
  // v0.4.96 a graphic's layer (fx.layer, higher on top) before its start, as motion.prepare stacks the export
  const layer = (x) => (x.fx && Number.isFinite(+x.fx.layer) ? +x.fx.layer : 0);
  return m.items.filter((x) => x.status === "approved" && inside(x)).sort((a, b) => layer(a) - layer(b) || a.start - b.start).map((item) => ({ item, exported: true }));
}

// v0.4.81 The scene's title card steps aside while a graphic is on screen (as in the export: it ran into them).
export function titleHidden(motion, time, selectedId) {
  return graphicsAt(motion, time, selectedId).length > 0;
}

export const STATUS = { suggested: "Suggested", draft: "Draft", approved: "Approved" };
export const optionLabel = (opts, id) => {
  const o = opts.find((x) => (Array.isArray(x) ? x[0] : x) === id);
  return Array.isArray(o) ? o[1] : id;
};

// v0.4.90 Trying a type before adding it (motiontry.py). The preview plays on its own, over and over: the whole
// graphic, then a short pause. It never moves your playhead and is never saved.
export const TRY_PAUSE = 0.8;
export function tryClock(item, elapsed) {
  const it = normaliseItem(item);
  if (!it) return 0;
  const len = Math.max(0.5, it.end - it.start);
  const cycle = len + TRY_PAUSE;
  const e = ((elapsed % cycle) + cycle) % cycle;
  return it.start + Math.min(e, len);
}

// What to ask the server for: the type you picked, the sentences you clicked (if any), and the playhead (the passage
// of your narration nearest it is used when you have not clicked any).
export function tryRequest(pick, collection, sentences, near) {
  const body = { template: pick.template, near: Math.round((+near || 0) * 1000) / 1000 };
  if (pick.template === "cinematic") Object.assign(body, { collection, category: pick.category || "auto" });
  if (pick.template === "sports") body.family = pick.family || "auto";
  if (pick.from !== null && pick.from !== undefined) {
    const lo = Math.min(pick.from, pick.to ?? pick.from), hi = Math.max(pick.from, pick.to ?? pick.from);
    if (sentences[lo] && sentences[hi]) Object.assign(body, { start: sentences[lo].start, end: sentences[hi].end });
  }
  return body;
}

// "Add this graphic": the draft that makes exactly what the preview showed. Never an example (null): only a graphic
// made from your own narration can be added.
export function addFromTry(res, collection) {
  if (!res || !res.item || !res.passage || (res.origin !== "yours" && res.origin !== "chosen")) return null;
  const ps = res.passage, it = res.item;
  if (it.template === "cinematic") return { template: "cinematic", collection, category: ps.category || it.category, start: ps.start, end: ps.end, ...(ps.window ? { window: ps.window } : {}) };
  if (it.template === "sports") return { template: "sports", family: ps.family || it.family, start: ps.start, end: ps.end };
  return { template: it.template, start: ps.start, end: ps.end };
}

// v0.5.0 Cinematic graphics with your own words (the server's cinetyped.py draws them). A line is a field of the design
// or one item of a list; `typed.at` holds each line's time (timeline seconds, to the millisecond).
export function getPath(obj, path) {
  if (!path) return obj;
  let cur = obj;
  for (const part of path.split(".")) {
    if (cur === null || cur === undefined) return undefined;
    cur = Array.isArray(cur) ? cur[+part] : cur[part];
  }
  return cur;
}

export function setPath(obj, path, value) {
  if (!path) return value;
  const [head, ...rest] = path.split(".");
  const isIdx = /^\d+$/.test(head);
  const base = Array.isArray(obj) ? [...obj] : obj && typeof obj === "object" ? { ...obj } : isIdx ? [] : {};
  const k = isIdx && Array.isArray(base) ? +head : head;
  base[k] = rest.length ? setPath(base[k], rest.join("."), value) : value;
  return base;
}

// The line keys of a design for a payload, in reading order: "fact", "items.0", "items.1"…
export function typedLines(fields, payload) {
  const out = [];
  for (const ln of fields || []) {
    if (ln.t === "s" || ln.t === "g") out.push({ key: ln.id, line: ln, index: null });
    else (Array.isArray(payload?.[ln.id]) ? payload[ln.id] : []).forEach((_, i) => out.push({ key: `${ln.id}.${i}`, line: ln, index: i }));
  }
  return out;
}

// A list item added (after `index`, or at the end) or removed: the times of the items after it move with them.
export function editList(item, listId, op, index, fresh) {
  const pay = item.payload || {};
  const list = Array.isArray(pay[listId]) ? [...pay[listId]] : [];
  const at = { ...((item.typed && item.typed.at) || {}) };
  const keyed = list.map((_, i) => at[`${listId}.${i}`]);
  for (const k of Object.keys(at)) if (k.startsWith(listId + ".")) delete at[k];
  if (op === "add") {
    const pos = index === null || index === undefined ? list.length : index + 1;
    list.splice(pos, 0, JSON.parse(JSON.stringify(fresh ?? "")));
    keyed.splice(pos, 0, undefined);
  } else {
    list.splice(index, 1);
    keyed.splice(index, 1);
  }
  keyed.forEach((v, i) => { if (v !== undefined) at[`${listId}.${i}`] = v; });
  return { payload: { ...pay, [listId]: list }, typed: { ...(item.typed || { from: "narration" }), at } };
}
