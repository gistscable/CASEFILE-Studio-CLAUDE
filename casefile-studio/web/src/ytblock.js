// v0.4.91 YouTube's bot check, preview side (same words as fetcher.BOT_MESSAGE / NOT_TRIED).
export const BLOCKED_START = "YouTube blocked this download";
export const NOT_TRIED_START = "Not tried: YouTube is blocking";

// "blocked" (YouTube refused it), "skipped" (not tried because YouTube was blocking), or null
export function blockedKind(f) {
  const e = String(f?.error || "");
  if (e.startsWith(BLOCKED_START) || /confirm you['’]?re not a bot/i.test(e)) return "blocked";
  if (e.startsWith(NOT_TRIED_START)) return "skipped";
  return null;
}

export function blockedCount(files) {
  return files.filter((f) => blockedKind(f)).length;
}

// The short line a row shows instead of the long explanation (which shows once, above the list)
export function blockedText(f) {
  const k = blockedKind(f);
  return k === "blocked" ? "Blocked by YouTube (bot check)" : k === "skipped" ? "Not tried · YouTube was blocking" : null;
}

// Is this text a cookies.txt? (same rule as fetcher.cookies_check; the server checks again)
export function looksLikeCookies(text) {
  const rows = String(text || "")
    .split(/\r?\n/)
    .filter((l) => l.trim() && (!l.startsWith("#") || l.startsWith("#HttpOnly_")))
    .map((l) => l.split("\t"));
  return rows.some((r) => r.length === 7 && /youtube\.com|google\.com/.test(r[0]));
}
