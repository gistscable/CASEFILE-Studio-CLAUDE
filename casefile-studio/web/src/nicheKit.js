// v0.4.84 Step 2, items for every niche: the pure logic behind the niche's sound pack and stingers, its
// suggested caption preset and chapter card, the thumbnail maker and the script starter (no JSX here, so
// node --test can check it).

/** The niche's own item first, the rest in their order (a suggestion, nothing hidden). */
export function nicheFirst(list, isNiche) {
  const mine = list.filter(isNiche);
  return [...mine, ...list.filter((x) => !isNiche(x))];
}

/** The library sounds of the niche's pack, in the pack's order (unknown ids are skipped). */
export function packSounds(sounds, niche) {
  const byId = Object.fromEntries((sounds || []).map((x) => [x.id, x]));
  return ((niche && niche.sound && niche.sound.pack) || []).map((id) => byId[id]).filter(Boolean);
}

/** The length of the timeline (seconds), each scene rounded to whole frames as the player does. */
export function timelineLength(scenes, fps) {
  let total = 0;
  for (const sc of scenes || []) total += Math.max(1, Math.round((+sc.duration || 0) * fps)) / fps;
  return total;
}

/** Where a stinger starts: the intro at 0:00, the outro so that it ends with the video (never before 0). */
export function stingerStart(which, scenes, fps, seconds) {
  if (which !== "outro") return 0;
  const end = timelineLength(scenes, fps);
  return Math.max(0, end - Math.max(0, +seconds || 0));
}

/** The saved thumbnail design with the niche's defaults filled in (headline: the project title). */
export function thumbDesign(project, niche) {
  const d = (project && project.thumbnail_design) || {};
  const lines = Array.isArray(d.lines) ? d.lines : [];
  return {
    template: d.template || (niche && niche.thumbnail) || "clean",
    asset_id: d.asset_id || "",
    t: Number.isFinite(+d.t) ? +d.t : 0,
    headline: lines[0] !== undefined ? lines[0] : (project && project.title) || "",
    kicker: lines[1] !== undefined ? lines[1] : "",
  };
}

/** The thumbnail URL for a design (preview width `w`, or the full download). */
export function thumbUrl(projectId, design, { w = 640, download = false } = {}) {
  const q = new URLSearchParams();
  q.set("template", design.template);
  if (design.asset_id) q.set("asset", design.asset_id);
  if (design.asset_id && design.t) q.set("t", String(design.t));
  q.append("l", design.headline || "");
  q.append("l", design.kicker || "");
  if (download) q.set("download", "1");
  else q.set("w", String(w));
  return `/api/projects/${encodeURIComponent(projectId)}/thumbnail.png?${q.toString()}`;
}

/** The pictures a thumbnail may use: this project's own photos and clips only. */
export function thumbPictures(assets) {
  return (assets || []).filter((a) => a && (a.kind === "image" || a.kind === "video"));
}

/** v0.4.85 Caption presets for the picker: the niche's own (its default first, in the niche's order), then the
 * general presets, then the other niches' presets (nothing is hidden; every preset stays available). */
export function nicheCaptions(presets, niche) {
  const list = presets || [];
  const mine = (niche && (niche.captions || (niche.caption ? [niche.caption] : []))) || [];
  const byId = Object.fromEntries(list.map((p) => [p.id, p]));
  const first = mine.map((id) => byId[id]).filter(Boolean);
  const taken = new Set(first.map((p) => p.id));
  const general = list.filter((p) => !taken.has(p.id) && !p.niche);
  const others = list.filter((p) => !taken.has(p.id) && p.niche);
  return [...first, ...general, ...others];
}
