// v0.6.1 Free-edit caption cues: unlike guided scenes these are timed on the whole timeline.
export const MAX_CAPTION_CUES = 20_000;
export const MAX_CAPTION_SECONDS = 6 * 60 * 60;
const MAX_TEXT = 500;

export function normaliseFreeCaptions(value) {
  if (!Array.isArray(value)) return [];
  const out = [];
  for (const cue of value.slice(0, MAX_CAPTION_CUES)) {
    if (!cue || typeof cue !== "object") continue;
    const start = Number(cue.start);
    const end = Number(cue.end);
    const text = String(cue.text || "").replace(/[\\{}]/g, "").replace(/\s+/g, " ").trim().slice(0, MAX_TEXT);
    if (!Number.isFinite(start) || !Number.isFinite(end) || !text) continue;
    const a = Math.min(MAX_CAPTION_SECONDS, Math.max(0, start));
    const b = Math.min(MAX_CAPTION_SECONDS, Math.max(0, end));
    if (b <= a) continue;
    out.push({ start: Math.round(a * 1000) / 1000, end: Math.round(b * 1000) / 1000, text });
  }
  return out.sort((a, b) => a.start - b.start || a.end - b.end);
}

function stampSeconds(value) {
  const m = String(value).trim().match(/^(\d{1,3}):(\d{2}):(\d{2})[,.](\d{1,3})$/);
  if (!m) return null;
  const ms = Number((m[4] + "000").slice(0, 3));
  return Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]) + ms / 1000;
}

export function parseSrt(value) {
  const text = String(value || "").replace(/^\uFEFF/, "");
  const cues = [];
  for (const block of text.split(/\r?\n\s*\r?\n/)) {
    const lines = block.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
    const at = lines.findIndex((line) => line.includes("-->"));
    if (at < 0) continue;
    const m = lines[at].match(/^(\d{1,3}:\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d{1,3}:\d{2}:\d{2}[,.]\d{1,3})/);
    if (!m) continue;
    const start = stampSeconds(m[1]);
    const end = stampSeconds(m[2]);
    const caption = lines.slice(at + 1).join(" ").replace(/<[^>]*>/g, "").trim();
    if (start === null || end === null || end <= start || !caption) continue;
    cues.push({ start, end, text: caption });
  }
  return normaliseFreeCaptions(cues);
}
