import React from "react";
import { Plus, Trash2, Upload, ChevronUp, ChevronDown, Copy } from "lucide-react";
import { Step, clock } from "./Effects.jsx";

// v0.6.2 Your own photos on any cinematic graphic (cinephotos.py draws them, the same for the preview and the
// export). Pick photos from the project (or upload one), then direct each: drag it on the frame, size, shape and
// border, when it comes in and goes, how it moves, in front of the words or behind them, and its credit.
const FALLBACK = {
  max: 8,
  aspects: [["auto", "The photo's own shape"], ["1:1", "Square"], ["4:3", "4:3 landscape"], ["3:4", "3:4 portrait"], ["16:9", "16:9 wide"], ["9:16", "9:16 tall"]],
  fits: [["cover", "Fill the box (crop the edges)"], ["contain", "Whole photo (no crop)"]],
  shapes: [["rect", "Square corners"], ["rounded", "Rounded corners"], ["circle", "Circle / oval"]],
  borders: [["none", "No border"], ["thin", "Thin white line"], ["accent", "The graphic's accent colour"], ["print", "Print (white border)"], ["shadow", "Soft shadow only"]],
  enters: [["fade", "Fade in"], ["pop", "Pop in"], ["rise", "Slide up"], ["left", "Slide in from the left"], ["right", "Slide in from the right"], ["zoom", "Zoom in"], ["none", "Cut in"]],
  exits: [["fade", "Fade out"], ["sink", "Slide down"], ["zoom", "Shrink away"], ["none", "Cut out"]],
  motions: [["none", "Still"], ["push", "Slow push in"], ["pull", "Slow pull out"], ["pan-left", "Pan to the left"], ["pan-right", "Pan to the right"]],
  layers: [["front", "In front of the words"], ["back", "Behind the words (over the background)"]],
  spots: { left: [0.25, 0.5], right: [0.75, 0.5], centre: [0.5, 0.5], "top-left": [0.2, 0.25], "top-right": [0.8, 0.25], "bottom-left": [0.2, 0.75], "bottom-right": [0.8, 0.75] },
  modes: [["auto", "Auto: the graphic places it"], ["manual", "Manual: where you put it"]],
  default: { mode: "auto", x: 0.75, y: 0.5, w: 0.3, aspect: "auto", fit: "cover", shape: "rect", border: "thin", rotation: 0, opacity: 1, layer: "front", enter: "fade", exit: "fade", motion: "none", at: 0, out: null, credit: "" },
};
const SPOT_NAMES = { left: "Left", right: "Right", centre: "Centre", "top-left": "Top left", "top-right": "Top right", "bottom-left": "Bottom left", "bottom-right": "Bottom right" };
const r4 = (v) => Math.round(v * 10000) / 10000;
const r3 = (v) => Math.round(v * 1000) / 1000;
const round3 = r3;

function Pick({ label, value, options, onChange, disabled }) {
  return (
    <label className="field mg-field">
      {label}
      <select aria-label={label} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        {options.map(([id, text]) => <option key={id} value={id}>{text}</option>)}
      </select>
    </label>
  );
}

const ratioOf = (aspect, natural) => {
  if (aspect === "auto") return natural || 0.75;
  const [a, b] = aspect.split(":").map(Number);
  return b / a;
};

// next free id: ph1, ph2 ...
export function nextPhotoId(list) {
  const used = new Set((list || []).map((p) => p.id));
  let i = 1;
  while (used.has(`ph${i}`)) i += 1;
  return `ph${i}`;
}

// a manual spot where the graphic has room (the right, then the left, then the corners)
function freeSpot(list, catalog) {
  const order = ["right", "left", "top-right", "bottom-left", "top-left", "bottom-right", "centre"];
  const taken = (list || []).filter((p) => p.mode !== "auto").map((p) => [p.x, p.y]);
  const free = order.find((k) => !taken.some(([x, y]) => Math.abs(x - catalog.spots[k][0]) < 0.08 && Math.abs(y - catalog.spots[k][1]) < 0.08)) || "centre";
  return catalog.spots[free];
}

// a new photo: Auto (the graphic places it, like the photos it finds itself); its manual settings ready for "Manual"
export function newPhoto(list, assetId, catalog = FALLBACK) {
  const [x, y] = freeSpot(list, catalog);
  return { ...FALLBACK.default, ...catalog.default, mode: "auto", id: nextPhotoId(list), asset_id: assetId, x, y };
}

// "Manual": it starts exactly where Auto put it (its box, frame and timing), or at a free spot when it was in a slot
export function toManual(p, report, list, catalog = FALLBACK) {
  const base = { ...FALLBACK.default, ...catalog.default, ...p };
  if (report?.box) return { ...base, ...report.box, mode: "manual" };
  const [x, y] = freeSpot(list, catalog);
  return { ...base, x, y, mode: "manual" };
}

export default function CinePhotos({ sel, info, images, catalog, disabled, update, onUploadPhoto, time = 0, onSeek }) {
  const C = catalog?.photos || FALLBACK;
  const list = Array.isArray(sel.extra_photos) ? sel.extra_photos : [];
  const [openId, setOpenId] = React.useState(list[0]?.id || null);
  const [adding, setAdding] = React.useState(list.length === 0 ? false : false);
  const [uploading, setUploading] = React.useState(false);
  const fileRef = React.useRef(null);
  const total = Math.max(0.5, (sel.end ?? sel.start + (sel.dur || 8)) - sel.start);
  const open = list.find((p) => p.id === openId) || null;
  const byId = Object.fromEntries(images.map((a) => [a.id, a]));
  const set = (next) => update(sel.id, { extra_photos: next });
  const reports = info && info.id === sel.id && Array.isArray(info.extra) ? info.extra : null;
  const reportOf = (id) => reports?.find((x) => x.id === id) || null;
  const found = (id) => !reports || reportOf(id)?.filled !== false;
  // the player shows what you change: the playhead goes to where the photo is on screen (when it is not there)
  const peek = (ph) => {
    if (!onSeek || !ph) return;
    const at = ph.mode === "auto" ? (reportOf(ph.id)?.box?.at ?? 0.6) : ph.at ?? 0;
    const from = sel.start + at, to = sel.start + ((ph.mode === "auto" ? null : ph.out) ?? total);
    if (!(time >= from + 0.3 && time < to)) onSeek(round3(Math.min(sel.start + total - 0.05, from + Math.min(1, (to - from) / 2))));
  };
  const patch = (id, p) => {
    const next = list.map((x) => (x.id === id ? { ...x, ...p } : x));
    set(next);
    peek(next.find((x) => x.id === id));
  };
  const add = (assetId) => {
    if (!assetId || list.length >= C.max) return;
    const ph = newPhoto(list, assetId, C);
    set([...list, ph]);
    setOpenId(ph.id);
    setAdding(false);
    peek(ph);
  };
  const remove = (id) => {
    const next = list.filter((x) => x.id !== id);
    set(next);
    if (openId === id) setOpenId(next[0]?.id || null);
  };
  const duplicate = (p) => {
    if (list.length >= C.max) return;
    const ph = p.mode === "auto" ? { ...p, id: nextPhotoId(list) } : { ...p, id: nextPhotoId(list), x: Math.min(0.95, p.x + 0.05), y: Math.min(0.95, p.y + 0.05) };
    set([...list, ph]);
    setOpenId(ph.id);
  };
  const reorder = (id, d) => {
    const i = list.findIndex((x) => x.id === id), j = i + d;
    if (i < 0 || j < 0 || j >= list.length) return;
    const next = list.slice();
    [next[i], next[j]] = [next[j], next[i]];
    set(next);
  };
  const upload = async (file) => {
    if (!file || !onUploadPhoto) return;
    setUploading(true);
    try {
      const a = await onUploadPhoto(file);
      if (a?.id) add(a.id);
    } finally {
      setUploading(false);
    }
  };
  const manual = (p, extra = {}) => patch(p.id, { ...toManual(p, reportOf(p.id), list, C), ...extra });
  const where = (p) => {
    if (p.mode !== "auto") return `Manual · ${p.layer === "back" ? "behind the words" : "in front"} · ${clock(p.at)}–${p.out == null ? "end" : clock(p.out)}`;
    const r = reportOf(p.id);
    if (!r) return "Auto · placing it…";
    if (r.slot) return `Auto · in the design: ${r.slot}`;
    if (r.crowded) return "Auto · little room left: tick Manual to place it";
    return r.box ? "Auto · in the graphic's free space" : "Auto";
  };

  return (
    <div className="cp-photos">
      <div className="section-label sub"><span>YOUR PHOTOS</span><small>{list.length}/{C.max}</small></div>
      <p className="micro-note block">
        Add your own photos to this graphic. On <b>Auto</b> the graphic places each one itself, like the photos it finds: in its own photo frame when it has
        an empty one, otherwise in the space it leaves free, sized and timed to fit. Tick <b>Manual</b> (or drag it) to place and direct it yourself.
        Only photos from your project; the preview is the export.
      </p>

      {list.length > 0 && (
        <Stage sel={sel} info={info} list={list} byId={byId} openId={openId} total={total} disabled={disabled} reportOf={reportOf}
          onPick={setOpenId} onMove={(id, p) => { const ph = list.find((x) => x.id === id); if (ph?.mode === "auto") manual(ph, p); else patch(id, p); }} />
      )}

      <div className="cp-list" role="list">
        {list.map((p, i) => {
          const a = byId[p.asset_id];
          return (
            <div key={p.id} role="listitem" className={`cp-row ${p.id === openId ? "on" : ""}`}>
              <button className="cp-row-main" onClick={() => setOpenId(p.id === openId ? null : p.id)} aria-label={`Photo ${i + 1}: ${a?.name || "missing"}`}>
                <span className="cp-thumb" style={{ backgroundImage: a ? `url("${a.thumbnail || a.url}")` : undefined }} />
                <span className="cp-row-text">
                  <b>{a?.name || "Missing photo"}</b>
                  <small>{where(p)}</small>
                </span>
              </button>
              <div className="cp-row-tools">
                <button title="Draw it further back" aria-label="Move back" disabled={disabled || i === 0} onClick={() => reorder(p.id, -1)}><ChevronDown size={13} /></button>
                <button title="Draw it further forward" aria-label="Move forward" disabled={disabled || i === list.length - 1} onClick={() => reorder(p.id, 1)}><ChevronUp size={13} /></button>
                <button title="Duplicate" aria-label="Duplicate photo" disabled={disabled || list.length >= C.max} onClick={() => duplicate(p)}><Copy size={13} /></button>
                <button title="Remove" aria-label="Remove photo" disabled={disabled} onClick={() => remove(p.id)}><Trash2 size={13} /></button>
              </div>
              {!found(p.id) && <p className="micro-note mg-warn">That photo's file is missing: it is not drawn.</p>}
            </div>
          );
        })}
      </div>

      {list.length < C.max && (
        <div className="cp-add">
          <button className="btn" disabled={disabled || !images.length} onClick={() => setAdding((v) => !v)}><Plus size={12} /> Add a photo</button>
          {onUploadPhoto && (
            <>
              <button className="btn" disabled={disabled || uploading} onClick={() => fileRef.current?.click()}><Upload size={12} /> {uploading ? "Uploading…" : "Upload a photo"}</button>
              <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
            </>
          )}
        </div>
      )}
      {!images.length && <p className="micro-note block">No photos in this project yet{onUploadPhoto ? ": upload one" : " (add them in Media)"}.</p>}
      {adding && (
        <div className="cp-gallery" role="list" aria-label="Photos in your project">
          {images.map((a) => (
            <button key={a.id} role="listitem" className="cp-pick" title={a.name} disabled={disabled} onClick={() => add(a.id)}>
              <span style={{ backgroundImage: `url("${a.thumbnail || a.url}")` }} />
              <small>{a.name}</small>
            </button>
          ))}
        </div>
      )}

      {open && (
        <div className="cp-edit">
          <div className="section-label sub"><span>PHOTO · {(byId[open.asset_id]?.name || "").toUpperCase()}</span></div>
          <Pick label="Photo" value={open.asset_id} disabled={disabled} options={images.map((a) => [a.id, a.name])} onChange={(v) => patch(open.id, { asset_id: v })} />
          <label className="check-row cp-manual">
            <input type="checkbox" aria-label="Manual" checked={open.mode !== "auto"} disabled={disabled}
              onChange={(e) => (e.target.checked ? manual(open) : patch(open.id, { mode: "auto" }))} />
            <span><b>Manual</b> · place and direct it yourself{open.mode === "auto" ? " (it starts where Auto put it)" : ""}</span>
          </label>
          {open.mode === "auto" ? (
            <>
              <p className="micro-note block">
                {reportOf(open.id)?.slot ? <>Auto put it in the design's own photo frame (<b>{reportOf(open.id).slot}</b>), drawn the way the design draws the photos it finds.</>
                  : reportOf(open.id)?.crowded ? <>This graphic has little free space left, so Auto made it small where it covers the least. Tick <b>Manual</b> to put it where you want it.</>
                  : <>Auto placed it in the space the design leaves free, sized to fit, with a thin frame, a slow push, coming in just after the graphic. Change the design's words and it moves with them.</>}
              </p>
              <label className="field mg-field">
                Credit (optional)
                <input aria-label="Photo credit" placeholder="e.g. Courtesy of the family" key={open.id + open.credit} defaultValue={open.credit} maxLength={100} disabled={disabled}
                  onBlur={(e) => e.target.value.trim() !== open.credit && patch(open.id, { credit: e.target.value.trim() })}
                  onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
              </label>
            </>
          ) : (<>
          <div className="cp-spots" role="group" aria-label="Quick position">
            {Object.entries(C.spots).map(([k, [x, y]]) => (
              <button key={k} title={SPOT_NAMES[k] || k} aria-label={`Place ${SPOT_NAMES[k] || k}`} disabled={disabled}
                className={Math.abs(open.x - x) < 0.01 && Math.abs(open.y - y) < 0.01 ? "on" : ""} onClick={() => patch(open.id, { x, y })}>
                <i style={{ left: `${x * 100}%`, top: `${y * 100}%` }} />
              </button>
            ))}
          </div>
          <Step label="Size" value={open.w} display={`${Math.round(open.w * 100)}%`} step={0.02} min={0.05} max={1} disabled={disabled} onChange={(v) => patch(open.id, { w: r4(v) })} />
          <Step label="Across" value={open.x} display={`${Math.round(open.x * 100)}%`} step={0.01} min={0} max={1} disabled={disabled} onChange={(v) => patch(open.id, { x: r4(v) })} />
          <Step label="Down" value={open.y} display={`${Math.round(open.y * 100)}%`} step={0.01} min={0} max={1} disabled={disabled} onChange={(v) => patch(open.id, { y: r4(v) })} />
          <Pick label="Shape of the box" value={open.aspect} options={C.aspects} disabled={disabled} onChange={(v) => patch(open.id, { aspect: v })} />
          <Pick label="Fit" value={open.fit} options={C.fits} disabled={disabled} onChange={(v) => patch(open.id, { fit: v })} />
          <Pick label="Corners" value={open.shape} options={C.shapes} disabled={disabled} onChange={(v) => patch(open.id, { shape: v })} />
          <Pick label="Border" value={open.border} options={C.borders} disabled={disabled} onChange={(v) => patch(open.id, { border: v })} />
          <Step label="Tilt" value={open.rotation} display={`${open.rotation > 0 ? "+" : ""}${open.rotation}°`} step={1} min={-30} max={30} disabled={disabled} onChange={(v) => patch(open.id, { rotation: Math.round(v) })} />
          <Step label="Opacity" value={open.opacity} display={`${Math.round(open.opacity * 100)}%`} step={0.05} min={0.1} max={1} disabled={disabled} onChange={(v) => patch(open.id, { opacity: Math.round(v * 100) / 100 })} />
          <Pick label="Layer" value={open.layer} options={C.layers} disabled={disabled} onChange={(v) => patch(open.id, { layer: v })} />

          <div className="section-label sub"><span>WHEN AND HOW IT MOVES</span></div>
          <Step label="Comes in" value={open.at} display={`${open.at.toFixed(1)} s`} step={0.1} min={0} max={Math.max(0, total - 0.3)} disabled={disabled}
            onChange={(v) => patch(open.id, { at: r3(v), out: open.out != null && open.out < v + 0.3 ? r3(v + 0.3) : open.out })} />
          <div className="cp-inline">
            <label className="check-row"><input type="checkbox" checked={open.out == null} disabled={disabled}
              onChange={(e) => patch(open.id, { out: e.target.checked ? null : r3(Math.min(total, Math.max(open.at + 0.3, total - 1))) })} /> Stays to the end</label>
            <button className="text-link" disabled={disabled || time < sel.start || time > sel.start + total}
              title="The playhead's moment in this graphic" onClick={() => patch(open.id, { at: r3(Math.max(0, Math.min(total - 0.3, time - sel.start))) })}>comes in at the playhead</button>
          </div>
          {open.out != null && (
            <Step label="Goes" value={open.out} display={`${open.out.toFixed(1)} s`} step={0.1} min={open.at + 0.3} max={total} disabled={disabled} onChange={(v) => patch(open.id, { out: r3(v) })} />
          )}
          <Pick label="Entrance" value={open.enter} options={C.enters} disabled={disabled} onChange={(v) => patch(open.id, { enter: v })} />
          {open.out != null && <Pick label="Exit" value={open.exit} options={C.exits} disabled={disabled} onChange={(v) => patch(open.id, { exit: v })} />}
          <Pick label="Movement" value={open.motion} options={C.motions} disabled={disabled} onChange={(v) => patch(open.id, { motion: v })} />
          <label className="field mg-field">
            Credit (optional)
            <input aria-label="Photo credit" placeholder="e.g. Courtesy of the family" key={open.id + open.credit} defaultValue={open.credit} maxLength={100} disabled={disabled}
              onBlur={(e) => e.target.value.trim() !== open.credit && patch(open.id, { credit: e.target.value.trim() })}
              onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
          </label>
          <p className="micro-note block">Times are seconds from the start of the graphic ({total.toFixed(1)} s long). Without a credit nothing is written on the photo.</p>
          </>)}
        </div>
      )}
    </div>
  );
}

// The graphic's frame with your photos' boxes: drag a box to move it, its corner to size it.
function Stage({ sel, info, list, byId, openId, total, disabled, onPick, onMove, reportOf }) {
  const ref = React.useRef(null);
  const [drag, setDrag] = React.useState(null); // {id, mode, x, y, w}
  const [ratios, setRatios] = React.useState({});
  React.useEffect(() => {
    let live = true;
    for (const p of list) {
      const a = byId[p.asset_id];
      if (!a || ratios[p.asset_id]) continue;
      if (a.width > 0 && a.height > 0) { setRatios((r) => ({ ...r, [p.asset_id]: a.height / a.width })); continue; }
      const im = new Image(); // the photo itself (a thumbnail may be cropped to another shape)
      im.onload = () => live && setRatios((r) => ({ ...r, [p.asset_id]: im.naturalHeight / Math.max(1, im.naturalWidth) }));
      im.src = a.url;
    }
    return () => { live = false; };
  }, [list.map((p) => p.asset_id).join("|")]);
  // an Auto photo is shown where the graphic put it (a photo in the design's own slot has no box: the design draws it)
  const boxes = list.map((p) => (p.mode === "auto" ? (reportOf(p.id)?.box ? { ...p, ...reportOf(p.id).box, auto: true } : null) : p));
  const open = boxes.find((p) => p && p.id === openId);
  // the preview frame: when the open photo is fully in (or the middle of the graphic)
  const plan = info && info.id === sel.id && info.hash ? info : null;
  // the words have built up by then (most designs type them in over the first seconds)
  const at = Math.min(total - 0.05, Math.max(open ? open.at + 0.8 : 0, total * 0.55));
  const frames = plan && Array.isArray(plan.frames) ? plan.frames : null; // frame index -> the drawn frame's key
  const k = frames && frames.length ? frames[Math.max(0, Math.min(frames.length - 1, Math.round(at * (plan.fps || 24))))] : null;
  const frame = plan && k != null ? `/api/motion/${plan.hash}/${k}.webp` : null;
  const [shown, setShown] = React.useState(null);
  React.useEffect(() => {
    if (!frame) return;
    let live = true, tries = 0;
    const load = () => {
      const im = new Image();
      im.onload = () => live && setShown(frame);
      im.onerror = () => live && tries++ < 30 && setTimeout(load, 300);
      im.src = frame;
    };
    load();
    return () => { live = false; };
  }, [frame]);

  const begin = (e, p, mode) => {
    if (disabled) return;
    e.preventDefault();
    e.stopPropagation();
    onPick(p.id);
    const box = ref.current.getBoundingClientRect();
    const start = { cx: e.clientX, cy: e.clientY, x: p.x, y: p.y, w: p.w };
    let cur = { id: p.id, mode, x: p.x, y: p.y, w: p.w };
    setDrag(cur);
    const move = (ev) => {
      const dx = (ev.clientX - start.cx) / box.width, dy = (ev.clientY - start.cy) / box.height;
      cur = mode === "move"
        ? { ...cur, x: Math.min(1, Math.max(0, start.x + dx)), y: Math.min(1, Math.max(0, start.y + dy)) }
        : { ...cur, w: Math.min(1, Math.max(0.05, start.w + dx * 2)) };
      setDrag(cur);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      setDrag(null);
      if (cur.x !== p.x || cur.y !== p.y || cur.w !== p.w) onMove(p.id, { x: r4(cur.x), y: r4(cur.y), w: r4(cur.w) });
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  return (
    <div className="cp-stage" ref={ref} style={{ backgroundImage: shown ? `url("${shown}")` : undefined }}
      aria-label="Drag the photos on the graphic" onPointerDown={() => onPick(null)}>
      {!shown && <span className="cp-stage-wait">Drawing the preview…</span>}
      {boxes.map((p, i) => {
        if (!p) return null;
        const g = drag && drag.id === p.id ? { ...p, ...drag } : p;
        const a = byId[p.asset_id];
        const rh = ratioOf(p.aspect, ratios[p.asset_id]) * (16 / 9);
        const h = Math.min(1.2, g.w * rh);
        return (
          <div key={p.id} className={`cp-box ${p.auto ? "auto" : ""} ${p.id === openId ? "on" : ""} ${drag?.id === p.id ? "dragging" : ""} ${p.shape === "circle" ? "round" : ""}`}
            style={{ left: `${(g.x - g.w / 2) * 100}%`, top: `${(g.y - h / 2) * 100}%`, width: `${g.w * 100}%`, height: `${h * 100}%`,
              transform: p.rotation ? `rotate(${p.rotation}deg)` : undefined,
              backgroundImage: drag?.id === p.id && a ? `url("${a.thumbnail || a.url}")` : undefined }}
            onPointerDown={(e) => begin(e, p, "move")} title={`${a?.name || "Photo"}: ${p.auto ? "placed by Auto; drag it to place it yourself (Manual)" : "drag to move"}`}>
            <span className="cp-box-n">{i + 1}{p.auto ? " · Auto" : ""}</span>
            {p.id === openId && <span className="cp-box-size" onPointerDown={(e) => begin(e, p, "size")} title="Drag to size" />}
          </div>
        );
      })}
    </div>
  );
}
