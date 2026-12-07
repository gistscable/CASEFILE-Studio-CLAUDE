// v0.4.98 Set speed in words a minute: what the Colab card shows (the server, voicepace.py, does the work).

export const WPM_MIN = 90;
export const WPM_MAX = 240;
// v0.4.98 how much faster (+) or slower (−) the speaking has to be for the whole file to reach `wpm`
// (pauses keep their length), as a fraction; null when it cannot be reached.
export function speakingChange(m, wpm) {
  if (!m || !m.words || !m.speech || !wpm) return null;
  const need = (m.words * 60) / wpm - m.pauses;
  return need > 0 ? m.speech / need - 1 : null;
}
export function paceNote(p) {
  if (!p) return "";
  if (!p.changed) return ` Speed: ${Math.round(p.after)} words a minute (already set${p.by === "colab" ? " on Colab" : ""}).`;
  return ` Speed: ${Math.round(p.before)} → ${Math.round(p.after)} words a minute; pauses kept.`;
}
