// v0.4.80 Which library tracks a tab, mood chip and search show (pure: tested in tests/js/musicLibrary.test.mjs).
export function libraryFilter(tracks, { tab, picks = [], mood = "", q = "" }) {
  let out = tracks;
  if (tab === "picks") {
    const order = new Map(picks.map((id, i) => [id, i]));
    out = tracks.filter((t) => order.has(t.id)).sort((a, b) => order.get(a.id) - order.get(b.id));
  } else if (tab === "studio") out = tracks.filter((t) => t.kind === "studio");
  else if (tab === "cc0") out = tracks.filter((t) => t.kind === "cc0");
  if (mood) out = out.filter((t) => (t.moods || []).includes(mood));
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length)
    out = out.filter((t) => {
      const hay = [t.title, t.artist, t.category, t.about, ...(t.moods || [])].join(" ").toLowerCase();
      return words.every((w) => hay.includes(w));
    });
  return out;
}
