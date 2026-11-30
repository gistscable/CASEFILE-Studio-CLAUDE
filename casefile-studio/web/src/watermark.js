// v0.4.36 Logo watermark, preview side. Same numbers as watermark.py.
import SPEC from "./effectsSpec.json" with { type: "json" };

const W = SPEC.watermark;
export const WM_POSITIONS = W.positions;
export const WM_DEFAULTS = W.defaults;

export function normaliseWatermark(v) {
  const o = v && typeof v === "object" ? v : {};
  const n = (x, [lo, hi], d) => (x !== null && x !== "" && Number.isFinite(Number(x)) ? Math.min(hi, Math.max(lo, Number(x))) : d);
  const out = {
    ...W.defaults,
    enabled: o.enabled === true,
    asset_id: o.asset_id || null,
    position: W.positions.includes(o.position) ? o.position : W.defaults.position,
    size: n(o.size, W.limits.size, W.defaults.size),
    opacity: n(o.opacity, W.limits.opacity, W.defaults.opacity),
    // v0.4.90 several spots at once (the nine spots' own order); the centre has its own size and opacity
    ...spotsOf(o),
    center_size: n(o.center_size, W.limits.center_size, W.defaults.center_size),
    center_opacity: n(o.center_opacity, W.limits.center_opacity, W.defaults.center_opacity),
  };
  // each picked spot's own opacity (a new spot starts at opacity, or center_opacity for the centre)
  const given = o.opacities && typeof o.opacities === "object" ? o.opacities : {};
  out.opacities = Object.fromEntries(
    out.positions.map((p) => {
      const key = p === "center" ? "center_opacity" : "opacity";
      return [p, n(given[p], W.limits[key], out[key])];
    }),
  );
  return out;
}

function spotsOf(o) {
  const one = W.positions.includes(o.position) ? o.position : W.defaults.position;
  const picked = Array.isArray(o.positions) ? W.positions.filter((p) => o.positions.includes(p)) : [];
  const positions = picked.length ? picked : [one];
  return { positions, position: positions[0] };
}

// v0.4.90 [{position, size, opacity}] for every spot the logo is in (same as watermark.spots); each spot its own opacity
export function watermarkSpots(wm) {
  const op = wm.opacities || {};
  return wm.positions.map((p) => {
    const c = p === "center";
    return { position: p, size: c ? wm.center_size : wm.size, opacity: op[p] ?? (c ? wm.center_opacity : wm.opacity) };
  });
}

// Tap a spot: add it, or take it away (one spot always stays)
export function toggleSpot(positions, p) {
  const has = positions.includes(p);
  if (has && positions.length === 1) return positions;
  const next = has ? positions.filter((x) => x !== p) : [...positions, p];
  return W.positions.filter((x) => next.includes(x));
}

export function watermarkBox(fw, fh, iw, ih, position, size) {
  const short = Math.min(fw, fh);
  let w = short * size;
  let h = (w * ih) / Math.max(1, iw);
  if (h > short * size) {
    h = short * size;
    w = (h * iw) / Math.max(1, ih);
  }
  const m = short * W.margin;
  let row = "middle",
    col = "center";
  if (position !== "center") [row, col] = position.split("-");
  const x = { left: m, center: (fw - w) / 2, right: fw - m - w }[col];
  const y = { top: m, middle: (fh - h) / 2, bottom: fh - m - h }[row];
  return { x, y, w, h };
}
