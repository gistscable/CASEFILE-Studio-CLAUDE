import React from "react";
import { Plus, Trash2, Check, RotateCcw, Play, Sparkles, X, Shuffle, Film, Trophy } from "lucide-react";
import * as T from "./freeTimeline.js";
import { MG, TEMPLATES, STATUS, normaliseMotion, optionLabel, cleanLook, SPORTS_FAMILIES, SPORTS_NICHES, tryRequest, addFromTry, retimeCinematic, cleanLineAt, getPath, setPath, typedLines, editList } from "./motion.js";
import { Step, clock, parseClock } from "./Effects.jsx";
import { planFor } from "./MotionLayer.jsx";
import { useNiches, nicheOf } from "./NichePicker.jsx";
import CinePhotos from "./CinePhotos.jsx";

const pct = (v) => `${Math.round(v * 100)}%`;
const round3 = (t) => Math.round(t * 1000) / 1000;

function Choice({ label, value, options, onChange, disabled }) {
  return (
    <label className="field mg-field">
      {label}
      <select aria-label={label} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => {
          const [id, text] = Array.isArray(o) ? o : [o, o];
          return <option key={id} value={id}>{text}</option>;
        })}
      </select>
    </label>
  );
}

// v0.4.53: the presets, and any colour (the picker commits once you stop moving it).
function Swatches({ label, value, options, onChange, disabled }) {
  const [live, setLive] = React.useState(value);
  const timer = React.useRef(null);
  React.useEffect(() => setLive(value), [value]);
  React.useEffect(() => () => clearTimeout(timer.current), []);
  const custom = !options.some(([c]) => c === value);
  return (
    <div className="mg-swatches">
      <span>{label}</span>
      {options.map(([c, name]) => (
        <button key={c} title={name} aria-label={`${label}: ${name}`} className={value === c ? "on" : ""} disabled={disabled}
          style={{ background: c }} onClick={() => onChange(c)} />
      ))}
      <label className={`mg-picker ${custom ? "on" : ""}`} title="Any colour">
        <input type="color" aria-label={`${label} colour`} value={live} disabled={disabled}
          onChange={(e) => {
            const c = e.target.value.toLowerCase();
            setLive(c);
            clearTimeout(timer.current);
            timer.current = setTimeout(() => c !== value && onChange(c), 350);
          }} />
      </label>
    </div>
  );
}

// v0.4.62 The story-aware graphics' collections (niches) and categories, from the server (loaded once).
let CATALOG = null;
function useCatalog() {
  const [cat, setCat] = React.useState(CATALOG);
  React.useEffect(() => {
    if (CATALOG) return;
    let live = true;
    fetch("/api/motion/catalog", { credentials: "same-origin" })
      .then((r) => r.json())
      .then((d) => { CATALOG = d; if (live) setCat(d); })
      .catch(() => {});
    return () => { live = false; };
  }, []);
  return cat;
}
const categoryOf = (catalog, it) => {
  const c = (catalog?.collections || []).find((x) => x.key === it.collection);
  return c?.categories.find((k) => k.key === it.category) || null;
};
const familyName = (f) => SPORTS_FAMILIES.find(([k]) => k === f)?.[1] || "Sports graphic";
const itemName = (catalog, x) => (x.template === "sports" ? x.text || familyName(x.family) : x.template === "cinematic" ? x.label || categoryOf(catalog, x)?.label || "Cinematic graphic" : x.title || TEMPLATES[x.template].label);
const kindName = (catalog, x) => (x.template === "sports" ? `Sports · ${familyName(x.family)}` : x.template === "cinematic" ? `Cinematic · ${categoryOf(catalog, x)?.label || x.category}` : TEMPLATES[x.template].label);

// v0.4.79 A sports editorial graphic (sportsgfx.py): drawn from the narration's words over your own footage (the type
// goes behind the player where segmentation is available). You approve it, move it, make it again as another
// kind, or remove it; the words are the narration's.
function SportsEditor({ sel, disabled, busy, update, onPlayFrom, onRemove, onRemake, previewStatus, time, freeEdit = false }) {
  const move = (x) => update(sel.id, { start: round3(Math.max(0, x)) });
  return (
    <div className="st-edit">
      <div className="section-label sub">
        <span>{familyName(sel.family).toUpperCase()}</span>
        <small className={`mg-badge ${sel.status}`}>{STATUS[sel.status]}</small>
      </div>
      {sel.text && <p className="micro-note block mg-sports-text">“{sel.text}”</p>}
      {sel.why && <p className="micro-note block">Why here: {sel.why}</p>}
      <div className="st-actions">
        <button className="btn" disabled={disabled} onClick={() => onPlayFrom(Math.max(0, sel.start - 0.5))}>
          <Play size={12} /> Play it
        </button>
        {sel.status !== "approved" ? (
          <button className="btn primary" disabled={disabled} onClick={() => update(sel.id, { status: "approved" })}>
            <Check size={12} /> Approve
          </button>
        ) : (
          <button className="btn" disabled={disabled} onClick={() => update(sel.id, { status: "draft" })}>Unapprove</button>
        )}
        <button className="btn danger" disabled={disabled} onClick={onRemove}>
          {sel.status === "suggested" ? <><X size={12} /> Reject</> : <><Trash2 size={12} /> Remove</>}
        </button>
      </div>
      {previewStatus === "preparing" && <p className="micro-note">Preparing the preview…</p>}
      <Choice label="Kind" value={sel.family} options={SPORTS_FAMILIES} disabled={disabled || !!busy} onChange={(v) => v !== sel.family && onRemake(sel, v)} />
      <p className="micro-note block">Another kind is made from the same {freeEdit ? "caption cue passage" : "passage"} only if {freeEdit ? "the timed captions" : "the narration"} supports it there (it says what is missing if not).</p>
      <div className="section-label sub"><span>TIMING</span></div>
      <Step label="Starts at" value={sel.start} display={clock(sel.start)} typed={parseClock} step={0.1} min={0} max={86400} disabled={disabled} onChange={move} />
      <button className="text-link" disabled={disabled} onClick={() => move(time)}>Start at the playhead</button>
      <p className="micro-note block">On screen {clock(sel.start)}–{clock(sel.end)} ({(sel.end - sel.start).toFixed(1)} s): {freeEdit ? "timed to the caption cue words" : "as long as the narration it shows, so it stays in time with the words"}.</p>
      <label className="cs-check">
        <input type="checkbox" checked={sel.hide_captions} disabled={disabled} onChange={(e) => update(sel.id, { hide_captions: e.target.checked })} />
        Hide captions while it is on screen
      </label>
    </div>
  );
}

// v0.4.63 The look of the cinematic graphics: each category's tested colour sets, your own colours (checked
// for readability by the server, which draws them) and what the graphics are drawn over.
const BACKDROPS = {
  own: "Its own background",
  footage: "Your footage, darkened",
  still: "A still from your footage",
  photo: "A photo from the project",
};
const isHex = (v) => /^#[0-9a-f]{6}$/i.test(v || "");

function Sets({ label, value, palettes, onChange, disabled, follow }) {
  return (
    <div className="mg-sets" role="group" aria-label={label}>
      <span>{label}</span>
      <div className="mg-sets-row">
        {follow && (
          <button className={`mg-set follow ${!value ? "on" : ""}`} disabled={disabled} onClick={() => onChange("")} aria-pressed={!value}>
            <small>{follow}</small>
          </button>
        )}
        {palettes.map((p) => (
          <button key={p.key} className={`mg-set ${value === p.key ? "on" : ""}`} disabled={disabled} title={p.label} aria-label={`${label}: ${p.label}`}
            aria-pressed={value === p.key} onClick={() => onChange(p.key)}>
            <i style={{ background: p.colors.bg }}>
              <em style={{ color: p.colors.ink }}>Aa</em>
              <b style={{ background: p.colors.accent }} />
              {p.colors.accent2 !== p.colors.accent && <b style={{ background: p.colors.accent2 }} />}
            </i>
            <small>{p.label}</small>
          </button>
        ))}
      </div>
    </div>
  );
}

// "" follows (the project, or the designs), "own" is the design's own colour (a graphic, over the project's), or any colour
function ColourPick({ label, value, onChange, disabled, follow, own }) {
  const [live, setLive] = React.useState(isHex(value) ? value : "#ffffff");
  const timer = React.useRef(null);
  React.useEffect(() => { if (isHex(value)) setLive(value.toLowerCase()); }, [value]);
  React.useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <div className="mg-swatches mg-colour">
      <span>{label}</span>
      <button className={`mg-chip ${!value ? "on" : ""}`} disabled={disabled} aria-pressed={!value} onClick={() => onChange("")}>{follow}</button>
      {own && <button className={`mg-chip ${value === "own" ? "on" : ""}`} disabled={disabled} aria-pressed={value === "own"} onClick={() => onChange("own")}>Design's own</button>}
      <label className={`mg-picker ${isHex(value) ? "on" : ""}`} title="Your own colour (checked for readability)">
        <input type="color" aria-label={`${label}: your own colour`} value={live} disabled={disabled}
          onChange={(e) => {
            const c = e.target.value.toLowerCase();
            setLive(c);
            clearTimeout(timer.current);
            timer.current = setTimeout(() => c !== value && onChange(c), 350);
          }} />
      </label>
      {isHex(value) && <code className="mg-hex">{value.toUpperCase()}</code>}
    </div>
  );
}

// v0.4.64 Type and layout: a font style, the text size, the layout mirrored (photo and text swap sides) and the
// layout's size and place in the frame. The server checks every choice against what the category's layout holds.
const PLACES = [[-1, -1], [0, -1], [1, -1], [-1, 0], [0, 0], [1, 0], [-1, 1], [0, 1], [1, 1]];
const PLACE_NAMES = { "-1,-1": "Top left", "0,-1": "Top", "1,-1": "Top right", "-1,0": "Left", "0,0": "Centre", "1,0": "Right",
  "-1,1": "Bottom left", "0,1": "Bottom", "1,1": "Bottom right" };
const FULL = { scale: 1, x: 0, y: 0 };
const r2 = (v) => Math.round(v * 100) / 100;

function Placement({ value, onChange, disabled, range }) {
  const p = { ...FULL, ...(value || {}) };
  const [lo, hi] = range || [0.8, 1];
  const set = (patch) => onChange({ ...p, ...patch });
  return (
    <div className="mg-place-box">
      <Step label="Layout size" value={p.scale} display={pct(p.scale)} step={lo < 0.5 ? 0.1 : 0.05} min={lo} max={hi} disabled={disabled} onChange={(x) => set({ scale: r2(x) })} />
      <div className="mg-place-row">
        <span>Position</span>
        <div className="mg-place" role="group" aria-label="Position in the frame">
          {PLACES.map(([x, y]) => {
            const on = Math.round(p.x) === x && Math.round(p.y) === y && Math.abs(p.x - x) < 0.01 && Math.abs(p.y - y) < 0.01;
            return <button key={`${x},${y}`} className={on ? "on" : ""} disabled={disabled} aria-pressed={on} title={PLACE_NAMES[`${x},${y}`]}
              aria-label={PLACE_NAMES[`${x},${y}`]} onClick={() => set({ x, y })}><i /></button>;
          })}
        </div>
      </div>
      <Step label="Nudge across" value={p.x} display={p.x === 0 ? "centre" : `${p.x < 0 ? "←" : "→"} ${Math.round(Math.abs(p.x) * 100)}`} step={0.05} min={-1} max={1}
        disabled={disabled} onChange={(x) => set({ x: r2(x) })} />
      <Step label="Nudge up/down" value={p.y} display={p.y === 0 ? "centre" : `${p.y < 0 ? "↑" : "↓"} ${Math.round(Math.abs(p.y) * 100)}`} step={0.05} min={-1} max={1}
        disabled={disabled} onChange={(y) => set({ y: r2(y) })} />
    </div>
  );
}

function ProjectType({ look, set, catalog, cats, disabled }) {
  const ty = catalog?.type || { styles: [], size: [0.85, 1.15], place: [0.8, 1] };
  const mirrorable = cats.filter((k) => k.looks?.mirror);
  const placeable = cats.filter((k) => k.looks?.place);
  const fixed = cats.filter((k) => !k.looks?.place);
  return (
    <>
      <div className="mg-sets-head">Type and layout</div>
      <Choice label="Font" value={look.font || ""} disabled={disabled} options={[["", "Each design's own"], ...ty.styles.map((s) => [s.key, s.label])]}
        onChange={(v) => set({ font: v || undefined })} />
      {look.font && <p className="micro-note block">Fonts bundled with the app. A layout a font does not fit keeps its own (that graphic says so).</p>}
      <Step label="Text size" value={look.size ?? 1} display={pct(look.size ?? 1)} step={0.05} min={ty.size[0]} max={ty.size[1]} disabled={disabled}
        onChange={(x) => set({ size: Math.abs(x - 1) < 0.001 ? undefined : r2(x) })} />
      <p className="micro-note block">Headings, labels and body text. The big dates and headlines are composed for each design and fitted to their space.</p>
      {mirrorable.length > 0 && (
        <label className="cs-check">
          <input type="checkbox" checked={!!look.mirror} disabled={disabled} onChange={(e) => set({ mirror: e.target.checked || undefined })} />
          Mirror the layouts that can be ({mirrorable.map((k) => k.label.toLowerCase()).join(", ")}): photo and text swap sides
        </label>
      )}
      {placeable.length > 0 && (
        <>
          <Placement value={look.place} range={ty.place} disabled={disabled}
            onChange={(pl) => set({ place: pl.scale === 1 && pl.x === 0 && pl.y === 0 ? undefined : pl })} />
          <p className="micro-note block">
            Smaller, the layout sits where you put it and its background still fills the frame.
            {fixed.length ? ` ${fixed.map((k) => k.label).join(", ")} fill${fixed.length === 1 ? "s" : ""} the screen and keep${fixed.length === 1 ? "s" : ""} size and position.` : ""}
          </p>
        </>
      )}
    </>
  );
}

function GraphicType({ own, setLook, cat, style, catalog, disabled }) {
  const lk = cat?.looks || {};
  const ty = style?.type || {};
  const from = style?.from || {};
  const fonts = lk.fonts || [{ key: "design", label: "As designed" }];
  const fontName = (k) => fonts.find((f) => f.key === k)?.label || "as designed";
  const [lo, hi] = lk.size || [1, 1];
  const proj = (k, text) => `Project${style && from[k] !== "graphic" ? ` (${text})` : ""}`;
  const placeRange = catalog?.type?.place || [0.8, 1];
  const freeRange = catalog?.type?.free || [0.3, 1];
  return (
    <>
      <div className="mg-sets-head">Type and layout</div>
      {fonts.length > 1 && (
        <Choice label="Font" value={own.font || ""} disabled={disabled}
          options={[["", proj("font", fontName(ty.font).toLowerCase())], ...fonts.map((f) => [f.key, f.label])]}
          onChange={(v) => setLook({ font: v || undefined })} />
      )}
      {hi > lo && (
        <div className="mg-row-inline">
          <Step label="Text size" value={own.size ?? ty.size ?? 1} display={pct(own.size ?? ty.size ?? 1)} step={0.05} min={lo} max={hi} disabled={disabled}
            onChange={(x) => setLook({ size: r2(x) })} />
          {own.size !== undefined && <button className="text-link" disabled={disabled} onClick={() => setLook({ size: undefined })}>project</button>}
        </div>
      )}
      {lk.mirror && (
        <Choice label="Layout" value={own.mirror === true ? "mirror" : own.mirror === false ? "design" : ""} disabled={disabled}
          options={[["", proj("mirror", ty.mirror ? "mirrored" : "as designed")], ["design", "As designed"], ["mirror", `Mirrored: ${lk.mirror.toLowerCase()}`]]}
          onChange={(v) => setLook({ mirror: v === "" ? undefined : v === "mirror" })} />
      )}
      {/* v0.5.0 placed by you: any design (a full-screen one too), any size from 30% (catalog.type.free) */}
      <label className="cs-check">
        <input type="checkbox" aria-label="Place it freely" checked={own.place?.free === true} disabled={disabled}
          onChange={(e) => setLook({ place: e.target.checked ? { ...FULL, ...(own.place || ty.place || {}), free: true } : undefined })} />
        Place it freely (any size and position{lk.place ? "" : ", although it is designed to fill the screen"})
      </label>
      {own.place?.free === true ? (
        <Placement value={own.place} range={freeRange} disabled={disabled} onChange={(pl) => setLook({ place: { ...pl, free: true } })} />
      ) : lk.place ? (
        <>
          <Placement value={own.place || ty.place || FULL} range={placeRange} disabled={disabled} onChange={(pl) => setLook({ place: pl })} />
          {own.place && <button className="text-link" disabled={disabled} onClick={() => setLook({ place: undefined })}>Use the project's size and position</button>}
        </>
      ) : (
        <p className="micro-note block">{cat?.label || "This graphic"} fills the screen: it keeps its size and position unless you place it freely.</p>
      )}
    </>
  );
}

// The project look: every cinematic graphic follows it unless you change that graphic (select it, then LOOK).
function ProjectLook({ project, look, coll, catalog, images, disabled, onChange }) {
  const set = (patch) => onChange(cleanLook({ ...look, ...patch }));
  const dimD = catalog?.dim || { min: 0.4, max: 0.85, default: 0.62 };
  const pictures = look.background && look.background !== "own";
  const cats = coll?.categories || [];
  const noPicture = cats.filter((k) => !(k.looks?.backdrops || []).includes("footage"));
  const changed = Object.keys(look).length > 0;
  return (
    <details className="mg-look">
      <summary>Look of all cinematic graphics{changed ? " · changed" : ""}</summary>
      <p className="micro-note block">
        For every cinematic graphic in this project. One graphic can still have its own look: select it, then change it under LOOK.
      </p>
      <label className="cs-check">
        <input type="checkbox" checked={!!look.vary} disabled={disabled}
          onChange={(e) => set({ vary: e.target.checked, seed: e.target.checked ? look.seed || project.id : undefined })} />
        Vary the look automatically for this project
      </label>
      <p className="micro-note block">
        Each category gets one of its tested colour sets, picked from this project's own id: this project always looks the same, other projects look different.
        A set you choose below, or on one graphic, always wins.
      </p>
      <Choice label="Background" value={look.background || "own"} disabled={disabled}
        options={[["own", "Each design's own background"], ["footage", BACKDROPS.footage], ["still", "A still from your footage (at each graphic)"], ...(images.length ? [["photo", BACKDROPS.photo]] : [])]}
        onChange={(v) => set({ background: v === "own" ? undefined : v, photo_id: v === "photo" ? look.photo_id || images[0]?.id : undefined })} />
      {look.background === "photo" && (
        <Choice label="Photo (from your project)" value={look.photo_id || ""} options={images.map((a) => [a.id, a.name])} disabled={disabled} onChange={(v) => set({ photo_id: v })} />
      )}
      {pictures && (
        <>
          <Step label="Darken" value={look.dim ?? dimD.default} display={pct(look.dim ?? dimD.default)} step={0.05} min={dimD.min} max={dimD.max} disabled={disabled}
            onChange={(x) => set({ dim: Math.round(x * 100) / 100 })} />
          <p className="micro-note block">
            {noPicture.map((k) => k.looks.backdrop_note).join(" ")}
            {cats.some((k) => k.looks?.palettes?.[0]?.light) ? " A design on paper uses its dark version over a picture, so the text stays light." : ""}
            {look.background === "footage" ? " See-through: back to back, the earlier graphic fades out under the next one." : ""}
            {look.dim === undefined ? cats.filter((k) => k.looks?.dim && Math.abs(k.looks.dim - dimD.default) > 0.001).map((k) => ` ${k.label} is darkened ${pct(k.looks.dim)} unless you set it: its small labels need it.`).join("") : ""}
          </p>
        </>
      )}
      <ColourPick label="Accent" value={look.accent || ""} follow="Each design's own" disabled={disabled} onChange={(v) => set({ accent: v || undefined })} />
      <ColourPick label="Text" value={look.text || ""} follow="Each design's own" disabled={disabled} onChange={(v) => set({ text: v || undefined })} />
      {(look.accent || look.text) && (
        <p className="micro-note block">Checked against each design's background: a colour too faint to read there is drawn in its nearest readable shade (the graphic tells you).</p>
      )}
      <div className="mg-sets-head">Colour sets (tested for readability)</div>
      {cats.map((k) => (
        <Sets key={k.key} label={k.label} value={look.palettes?.[k.key] || (look.vary ? "" : k.looks?.palettes?.[0]?.key)} palettes={k.looks?.palettes || []}
          follow={look.vary ? "Automatic" : null} disabled={disabled}
          onChange={(v) => set({ palettes: { ...(look.palettes || {}), [k.key]: v === k.looks?.palettes?.[0]?.key && !look.vary ? undefined : v || undefined } })} />
      ))}
      <ProjectType look={look} set={set} catalog={catalog} cats={cats} disabled={disabled} />
      {changed && (
        <button className="text-link" disabled={disabled} onClick={() => onChange({})}>Back to each design's approved look</button>
      )}
    </details>
  );
}

// v0.4.62 A story-aware graphic: its words, design and timing come from the narration (it is drawn in
// sync with the words, so it is moved by choosing another passage, not by dragging). You choose its
// category, the photos of its slots (only your own, with the credit you type) and the captions.
// v0.4.97 Each line on its own time: a list item, a step, a date, an outcome, the marked words ... come in when the
// narration says them unless you move one (to the millisecond; only that line moves, the preview and export alike).
function LineTimes({ sel, disabled, time, update, freeEdit = false }) {
  const lines = Array.isArray(sel.lines) ? sel.lines : [];
  if (!lines.length) return null;
  const la = sel.line_at || {};
  const setAt = (key, x) => {
    const next = { ...la };
    if (x === null) delete next[key];
    else next[key] = round3(x);
    update(sel.id, { line_at: cleanLineAt(next, lines, sel.start) });
  };
  return (
    <div className="mg-lines">
      <div className="section-label sub"><span>LINES</span></div>
      <p className="micro-note block">
        {freeEdit ? "Each line follows the timed caption cue words." : "Each line comes in when the narration says it."} Move one to bring it in earlier or later: only that line moves, and the export matches the preview.
      </p>
      {lines.map((ln) => {
        const moved = ln.key in la;
        const at = moved ? +la[ln.key] : +ln.at;
        return (
          <div key={ln.key} className={`mg-line mg-line-time${moved ? " moved" : ""}`}>
            <div className="mg-line-head">
              <b>{ln.label}</b>
              {moved && <small>moved · {freeEdit ? "cue time" : "said"} at {clock(ln.at)}</small>}
            </div>
            <div className="mg-line-text" title={ln.text}>{ln.text}</div>
            {ln.fixed ? (
              <p className="micro-note">Comes up with the graphic (move it with “Comes up at”).</p>
            ) : (
              <div className="mg-still">
                <Step label="At" value={at} display={clock(at)} typed={parseClock} step={0.1} min={sel.start} max={sel.start + 600} disabled={disabled}
                  onChange={(x) => setAt(ln.key, x)} />
                <span className="mg-line-links">
                  <button className="text-link" disabled={disabled} onClick={() => setAt(ln.key, time)}>set to playhead</button>
                  {moved && <button className="text-link" disabled={disabled} onClick={() => setAt(ln.key, null)}>{freeEdit ? "back to cue timing" : "back to narration"}</button>}
                </span>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

// v0.5.0 The words of a cinematic graphic, like a motion graphic's: a box for each field and list item, pre-filled from
// the narration; what you type is drawn exactly as typed (an empty field is not drawn). Each line has its own time.
// The server (cinetyped.py) checks every field; the boxes commit when you leave them.
function TypedField({ f, value, onChange, disabled, id }) {
  const label = f.label;
  if (f.kind === "choice") {
    const opts = f.opts || [];
    const idx = Math.max(0, opts.findIndex((o) => o[0] === value));
    return (
      <label className="field mg-field mg-typed-field">
        {label}
        <select aria-label={label} value={String(idx)} disabled={disabled} onChange={(e) => onChange(opts[+e.target.value][0])}>
          {opts.map((o, i) => <option key={i} value={String(i)}>{o[1]}</option>)}
        </select>
      </label>
    );
  }
  if (f.kind === "check") {
    return (
      <label className="cs-check mg-typed-field">
        <input type="checkbox" aria-label={label} checked={value === true} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
        {label}
      </label>
    );
  }
  const shown = Array.isArray(value) ? value.join(", ") : value === null || value === undefined ? "" : String(value);
  const commit = (raw) => {
    if (raw === shown) return;
    if (f.kind === "int") onChange(raw.trim() === "" ? null : raw.trim());
    else if (f.kind === "names") onChange(raw.split(",").map((x) => x.trim()).filter(Boolean));
    else onChange(raw);
  };
  const common = {
    "aria-label": label, placeholder: f.hint ? `${label} (e.g. ${f.hint})` : label, key: id + "|" + shown, defaultValue: shown, disabled,
    maxLength: f.kind === "long" ? 600 : 300, onBlur: (e) => commit(e.target.value),
  };
  return (
    <label className="field mg-field mg-typed-field">
      {label}{f.req ? " *" : ""}
      {f.kind === "long" ? <textarea rows={3} {...common} />
        : <input {...common} inputMode={f.kind === "int" ? "numeric" : undefined} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />}
      {f.kind === "date" && <small className="micro-note">A date, e.g. 2021-03-04 or March 4, 2021</small>}
    </label>
  );
}

function TypedWords({ sel, cat, info, disabled, busy, time, update, onAnother, onNarration, freeEdit = false }) {
  const fields = cat?.fields;
  if (!fields) return null;
  const pay = sel.payload || {};
  const typed = sel.typed;
  const at = { ...(info && info.id === sel.id ? info.typed_at || {} : {}), ...((typed && typed.at) || {}) };
  const put = (patch) => {
    const out = { typed: typed || { from: "narration" }, ...patch };
    update(sel.id, out);
  };
  const setField = (path, v) => put({ payload: setPath(pay, path, v) });
  const setAt = (key, v) => put({ typed: { ...(typed || { from: "narration" }), at: { ...((typed && typed.at) || {}), [key]: round3(v) } } });
  const missing = info && info.id === sel.id ? info.missing || [] : [];
  const rows = typedLines(fields, pay);
  const lineTime = (key, fixed) =>
    fixed ? <small className="micro-note">comes up with the graphic</small> : typed ? (
      <div className="mg-still">
        <Step label="At" value={at[key] ?? sel.start} display={clock(at[key] ?? sel.start)} typed={parseClock} step={0.1} min={0} max={86400} disabled={disabled}
          onChange={(x) => setAt(key, x)} />
        <button className="text-link" disabled={disabled} onClick={() => setAt(key, time)}>set to playhead</button>
      </div>
    ) : null;
  return (
    <>
      <div className="section-label sub"><span>WORDS</span></div>
      <p className="micro-note block">
        {typed
          ? "Your own words: each one is drawn exactly as you type it. An empty field or line is not drawn."
          : `${freeEdit ? "From your timed caption cues" : "From your narration"}. Type in any box to change the words: they are drawn exactly as you type them, and each line keeps its time (change it below each line).`}
      </p>
      {missing.length > 0 && <p className="micro-note block mg-warn">Still to type before it is drawn: {missing.join("; ")}.</p>}
      {(cat.alts || []).length > 0 && (
        <div className="st-actions">
          {cat.alts.map((a) => (
            <button key={a.category} className="btn" disabled={disabled || !!busy} onClick={() => onAnother(a)}>
              <Shuffle size={12} /> Another layout: {a.label}
            </button>
          ))}
        </div>
      )}
      {fields.map((ln) => {
        if (ln.t === "s" || ln.t === "g") {
          return (
            <div key={ln.id} className="mg-line mg-typed">
              <div className="mg-line-head"><b>{ln.label}</b></div>
              <div className="mg-typed-row">
                {ln.fields.map((f) => (
                  <TypedField key={f.k} id={sel.id + ln.id + f.k} f={f} value={getPath(pay, f.k)} disabled={disabled} onChange={(v) => setField(f.k, v)} />
                ))}
              </div>
              {lineTime(ln.id, ln.fixed)}
            </div>
          );
        }
        const list = Array.isArray(pay[ln.id]) ? pay[ln.id] : [];
        const full = list.length >= (ln.max || 10);
        return (
          <div key={ln.id} className="mg-typed-list">
            <div className="mg-sets-head">{ln.label}</div>
            {list.map((el, i) => (
              <div key={i} className="mg-line mg-typed">
                <div className="mg-line-head">
                  <b>{ln.item} {i + 1}</b>
                  <span className="mg-line-links">
                    <button className="text-link" disabled={disabled || full} title="Add a line after this one"
                      onClick={() => put(editList(sel, ln.id, "add", i, ln.new))}>add after</button>
                    <button className="text-link" disabled={disabled} onClick={() => put(editList(sel, ln.id, "remove", i))}>remove</button>
                  </span>
                </div>
                <div className="mg-typed-row">
                  {ln.t === "ls" ? (
                    <TypedField id={sel.id + ln.id + i} f={{ ...ln.fields[0], label: ln.item, kind: ln.names ? "names" : "text" }} value={el} disabled={disabled}
                      onChange={(v) => setField(`${ln.id}.${i}`, v)} />
                  ) : ln.fields.map((f) => (
                    <TypedField key={f.k} id={sel.id + ln.id + i + f.k} f={f} value={getPath(el, f.k)} disabled={disabled}
                      onChange={(v) => setField(`${ln.id}.${i}.${f.k}`, v)} />
                  ))}
                </div>
                {lineTime(`${ln.id}.${i}`, false)}
              </div>
            ))}
            <button className="btn" disabled={disabled || full} onClick={() => put(editList(sel, ln.id, "add", null, ln.new))}>
              <Plus size={12} /> Add {ln.item.toLowerCase()}
            </button>
          </div>
        );
      })}
      {typed && !typed.at && <p className="micro-note">Timing the lines…</p>}
      {typed && onNarration && (
        <p className="micro-note block">
          <button className="text-link" disabled={disabled || !!busy} onClick={onNarration}>{freeEdit ? "Back to the caption cue words" : "Back to the narration's words"}</button> (your typing is dropped)
        </p>
      )}
    </>
  );
}

function CinematicEditor({ sel, info, images, catalog, disabled, busy, update, onPlayFrom, onRemove, onRemake, onAnother, previewStatus, time, freeEdit = false, onUploadPhoto, onSeek }) {
  const cat = categoryOf(catalog, sel);
  const own = sel.look || {};
  const setLook = (patch) => update(sel.id, { look: cleanLook({ ...own, ...patch }) });
  const style = info && info.id === sel.id ? info.style || null : null;
  const pals = cat?.looks?.palettes || [];
  const palName = (k) => pals.find((p) => p.key === k)?.label || k;
  const bds = (cat?.looks?.backdrops || ["own"]).filter((b) => b !== "photo" || images.length);
  const dimD = catalog?.dim || { min: 0.4, max: 0.85, default: 0.62 };
  const picture = style && style.background !== "own";
  const projectSet = style && style.from?.palette !== "graphic" ? ` (${palName(style.palette)})` : "";
  const coll = (catalog?.collections || []).find((x) => x.key === sel.collection);
  const slots = info && info.id === sel.id ? info.slots || [] : null;
  const setPhoto = (key, patch) => {
    const cur = sel.photos[key] || { asset_id: "", credit: "", month: "", auto: false };
    update(sel.id, { photos: { ...sel.photos, [key]: { ...cur, ...patch, auto: false } } });
  };
  // v0.4.96 its own timing (the words stay on the narration), motion, sound and layer
  const F = catalog?.fx;
  const fx = { ...(F?.default || {}), ...(sel.fx || {}) };
  const setFx = (patch) => {
    const next = { ...fx, ...patch };
    update(sel.id, { fx: Object.fromEntries(Object.entries(next).filter(([k, v]) => v !== undefined && F && v !== F.default[k])) });
  };
  const retime = (patch) => update(sel.id, retimeCinematic(sel, patch));
  const signed = (x) => `${x > 0 ? "+" : ""}${x}`;
  return (
    <div className="st-edit">
      <div className="section-label sub">
        <span>{(cat?.label || "Cinematic graphic").toUpperCase()}</span>
        <small className={`mg-badge ${sel.status}`}>{STATUS[sel.status]}</small>
      </div>
      {cat?.about && <p className="micro-note block">{cat.about}</p>}
      {sel.reason && <p className="micro-note block">Why here: {sel.reason}</p>}
      <div className="st-actions">
        <button className="btn" disabled={disabled} onClick={() => onPlayFrom(Math.max(0, sel.start - 0.5))}>
          <Play size={12} /> Play it
        </button>
        {sel.status !== "approved" ? (
          <button className="btn primary" disabled={disabled} onClick={() => update(sel.id, { status: "approved" })}>
            <Check size={12} /> Approve
          </button>
        ) : (
          <button className="btn" disabled={disabled} onClick={() => update(sel.id, { status: "draft" })}>Unapprove</button>
        )}
        <button className="btn danger" disabled={disabled} onClick={onRemove}>
          {sel.status === "suggested" ? <><X size={12} /> Reject</> : <><Trash2 size={12} /> Remove</>}
        </button>
      </div>
      {previewStatus === "preparing" && <p className="micro-note">Preparing the preview…</p>}
      {coll && (
        <Choice label="Category" value={sel.category} options={coll.categories.map((k) => [k.key, k.label])} disabled={disabled || !!busy}
          onChange={(v) => v !== sel.category && onRemake(sel, v)} />
      )}
      <p className="micro-note block">
        {sel.typed
          ? <>It covers {clock(sel.start)}–{clock(sel.end)}. Each line comes in at its own time; a line timed later makes it longer.</>
          : <>It covers {clock(sel.start)}–{clock(sel.end)} and follows {freeEdit ? "the timed caption cues word by word" : "the narration word by word"}. Type below to use your own words.</>}
      </p>
      <label className="cs-check">
        <input type="checkbox" checked={sel.hide_captions} disabled={disabled} onChange={(e) => update(sel.id, { hide_captions: e.target.checked })} />
        Hide captions while it is on screen
      </label>

      {F && (
        <>
          <div className="section-label sub"><span>TIMING, MOTION AND SOUND</span></div>
          <div className="mg-still">
            <Step label="Comes up at" value={sel.start} display={clock(sel.start)} typed={parseClock} step={0.1} min={0} max={86400} disabled={disabled}
              onChange={(x) => retime({ start: round3(x) })} />
            <button className="text-link" disabled={disabled} onClick={() => retime({ start: round3(time) })}>set to playhead</button>
          </div>
          <div className="mg-still">
            <Step label="Goes at" value={sel.end} display={clock(sel.end)} typed={parseClock} step={0.1} min={sel.start + 1.1} max={sel.start + 600} disabled={disabled}
              onChange={(x) => retime({ end: round3(x) })} />
            <button className="text-link" disabled={disabled} onClick={() => retime({ end: round3(time) })}>set to playhead</button>
          </div>
          <p className="micro-note block">
            {freeEdit
              ? <>Caption words keep their cue timing. An earlier start shows the graphic before the first cue word (up to {F.early} s); a later start shows earlier cue words at once. A later end holds the last word longer.</>
              : <>Every word still appears exactly when it is said: an earlier start shows the graphic before its first word (up to {F.early} s), a later one shows the words already said at once. A later end holds the last word longer.</>}
          </p>
          {!sel.typed && <LineTimes sel={sel} disabled={disabled} time={time} update={update} freeEdit={freeEdit} />}
          <Choice label="Entrance" value={fx.enter} options={F.enters} disabled={disabled} onChange={(v) => setFx({ enter: v })} />
          <Choice label="Exit" value={fx.exit} options={F.exits} disabled={disabled} onChange={(v) => setFx({ exit: v })} />
          <Step label="Entrance and exit speed" value={fx.speed} display={`${fx.speed}x`} step={0.25} min={F.limits.speed[0]} max={F.limits.speed[1]} disabled={disabled}
            onChange={(x) => setFx({ speed: Math.round(x * 100) / 100 })} />
          <Step label="Opacity" value={fx.opacity} display={pct(fx.opacity)} step={0.05} min={F.limits.opacity[0]} max={F.limits.opacity[1]} disabled={disabled}
            onChange={(x) => setFx({ opacity: Math.round(x * 100) / 100 })} />
          <Step label="Layer (higher is on top)" value={fx.layer} display={signed(fx.layer)} step={1} min={F.limits.layer[0]} max={F.limits.layer[1]} disabled={disabled}
            onChange={(x) => setFx({ layer: Math.round(x) })} />
          <Choice label="Sound effects" value={fx.sfx} options={F.sfx} disabled={disabled} onChange={(v) => setFx({ sfx: v })} />
          {fx.sfx !== "off" && (
            <Step label="Sound volume" value={fx.sfx_gain} display={`${signed(fx.sfx_gain)} dB`} step={1} min={F.limits.sfx_gain[0]} max={F.limits.sfx_gain[1]} disabled={disabled}
              onChange={(x) => setFx({ sfx_gain: Math.round(x) })} />
          )}
          <p className="micro-note block">The sounds stay under the voice (they are lowered while anyone speaks). The speed changes only the entrance and exit, never when the words appear.</p>
        </>
      )}

      <TypedWords sel={sel} cat={cat} info={info} disabled={disabled} busy={busy} time={time} update={update} freeEdit={freeEdit}
        onAnother={(a) => onAnother(sel, a)} onNarration={sel.typed && sel.score > 0 && sel.window?.[1] > sel.window?.[0] ? () => onRemake(sel, sel.category, true) : null} />

      {(slots === null || slots.length > 0) && <div className="section-label sub"><span>PHOTOS IN THE DESIGN</span></div>}
      {slots === null && <p className="micro-note">Reading the graphic…</p>}
      {slots && slots.length > 0 && (
        <p className="micro-note block">Only photos from your project, with the credit you give them. An empty slot is simply not drawn; nothing is searched for or made up.</p>
      )}
      {(slots || []).map((sl) => {
        const v = sel.photos[sl.key] || { asset_id: "", credit: "", month: "" };
        return (
          <div key={sl.key} className="mg-line">
            <div className="mg-line-head"><b>{sl.label}</b>{v.auto && v.asset_id ? <small> · matched by file name</small> : null}
              {sl.by && !v.asset_id ? <small> · your photo {(sel.extra_photos || []).findIndex((x) => x.id === sl.by) + 1} (Auto, below)</small> : null}</div>
            <select aria-label={sl.label} value={v.asset_id} disabled={disabled} onChange={(e) => setPhoto(sl.key, { asset_id: e.target.value })}>
              <option value="">No photo</option>
              {images.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
            {v.asset_id && (
              <div className="mg-row">
                <input aria-label={`Credit for ${sl.label}`} placeholder="Credit (e.g. Courtesy of the family)" key={sel.id + sl.key + "c" + v.credit} defaultValue={v.credit}
                  maxLength={120} disabled={disabled} onBlur={(e) => e.target.value !== v.credit && setPhoto(sl.key, { credit: e.target.value })} />
                <input aria-label={`Month for ${sl.label}`} placeholder="Month (optional)" key={sel.id + sl.key + "m" + v.month} defaultValue={v.month}
                  maxLength={30} disabled={disabled} onBlur={(e) => e.target.value !== v.month && setPhoto(sl.key, { month: e.target.value })} />
              </div>
            )}
            {v.asset_id && info?.id === sel.id && !sl.filled && <p className="micro-note mg-warn">That photo's file is missing: the slot is left empty.</p>}
          </div>
        );
      })}

      <CinePhotos sel={sel} info={info} images={images} catalog={catalog} disabled={disabled} update={update} onUploadPhoto={onUploadPhoto} time={time} onSeek={onSeek} />

      <div className="section-label sub"><span>LOOK</span></div>
      <p className="micro-note block">
        {Object.keys(own).length ? "This graphic has its own look (changed here); the rest follows the project look." : "Follows the project look (Motion › Look of all cinematic graphics)."}
        {Object.keys(own).length > 0 && (
          <> <button className="text-link" disabled={disabled} onClick={() => update(sel.id, { look: {} })}>Use the project look</button></>
        )}
      </p>
      {pals.length > 0 && (
        <Sets label="Colours" value={own.palette || ""} palettes={pals} follow={`Project${projectSet}`} disabled={disabled} onChange={(v) => setLook({ palette: v || undefined })} />
      )}
      <ColourPick label="Accent" value={own.accent || ""} follow="Project" own disabled={disabled} onChange={(v) => setLook({ accent: v || undefined })} />
      <ColourPick label="Text" value={own.text || ""} follow="Project" own disabled={disabled} onChange={(v) => setLook({ text: v || undefined })} />
      <Choice label="Background" value={own.background || ""} disabled={disabled}
        options={[["", `Project${style && style.from?.background !== "graphic" ? ` (${BACKDROPS[style.background].toLowerCase()})` : ""}`], ...bds.map((b) => [b, BACKDROPS[b]])]}
        onChange={(v) => setLook({ background: v || undefined, photo_id: v === "photo" ? own.photo_id || images[0]?.id : undefined, still_at: v === "still" ? own.still_at ?? sel.start : undefined })} />
      {bds.length === 1 && cat?.looks?.backdrop_note && <p className="micro-note block">{cat.looks.backdrop_note}</p>}
      {own.background === "photo" && (
        <Choice label="Photo (from your project)" value={own.photo_id || ""} options={images.map((a) => [a.id, a.name])} disabled={disabled} onChange={(v) => setLook({ photo_id: v })} />
      )}
      {own.background === "still" && (
        <div className="mg-still">
          <Step label="Still from" value={own.still_at ?? sel.start} display={clock(own.still_at ?? sel.start)} typed={parseClock} step={0.5} min={0} max={86400} disabled={disabled}
            onChange={(x) => setLook({ still_at: round3(x) })} />
          <button className="text-link" disabled={disabled} title="The footage on the timeline at the playhead" onClick={() => setLook({ still_at: round3(time) })}>set to playhead</button>
          <p className="micro-note">The frame of your own footage that plays on the timeline at that moment, darkened (not blurred).</p>
        </div>
      )}
      {picture && (
        <Step label="Darken" value={style.dim ?? dimD.default} display={pct(style.dim ?? dimD.default)} step={0.05} min={dimD.min} max={dimD.max} disabled={disabled}
          onChange={(x) => setLook({ dim: Math.round(x * 100) / 100 })} />
      )}
      {style && (style.background === "still" || style.background === "photo") && info.backdrop === "own" && (
        <p className="micro-note block mg-warn">
          {style.background === "still" ? "No footage plays at that moment (a gap, a card or a missing file)" : "That photo's file is missing (or none is chosen)"}: its own background is used. Nothing is made up.
        </p>
      )}
      {style && style.background === "footage" && <p className="micro-note block">See-through: your footage plays under it, darkened. Back to back, the graphic before it fades out under it.</p>}
      <GraphicType own={own} setLook={setLook} cat={cat} style={style} catalog={catalog} disabled={disabled} />
      {(style?.notes || []).map((n, i) => <p key={i} className="micro-note block mg-warn">{n}</p>)}
    </div>
  );
}

// v0.4.52 Motion tab of the inspector: suggestions from the narration, graphics you make from a
// passage you choose, and everything about the selected graphic. Only approved graphics go into
// the export, and only while "Add to the export" is on (off by default).
// v0.4.65 Automatic presentation (optional, off by default): proposes full screen, over the footage or partial for
// each cinematic graphic, from its design, the shots under it and the production script's chapter and shot notes.
// Nothing changes until you apply a proposal; it becomes that graphic's own look, so you can change it back.
const MODE = { own: "Full screen", footage: "Over the footage", partial: "Partial, beside the footage", still: "Over a still", photo: "Over a photo" };

// v0.4.96 What the frame check found under (or over) a graphic: faces, your logo, name cards, captions, stickers.
function Protection({ pr }) {
  const hits = pr.hits || [];
  const seen = [...new Set(hits.map((h) => h.label))];
  return (
    <p className="micro-note block mg-prop-check">
      {pr.note ? pr.note
        : seen.length ? `Checked: ${seen.join(", ")} on screen with it${pr.faces_checked ? "" : " (faces not checked)"}.`
        : `Checked: nothing it would cover${pr.faces_checked ? ", no faces" : " (faces not checked)"}.`}
    </p>
  );
}

function AutoPresent({ m, save, onPresent, onSeek, onSelect, disabled }) {
  const [props, setProps] = React.useState(null);
  const [picked, setPicked] = React.useState({});
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState("");
  const cine = m.items.filter((x) => x.template === "cinematic");
  const key = JSON.stringify(cine.map((x) => [x.id, x.start, x.end, x.look || {}]));
  const ask = async (apply) => {
    setBusy(true);
    setErr("");
    try {
      const r = await onPresent(apply ? { apply } : {});
      setProps(r.proposals);
      setPicked(Object.fromEntries(r.proposals.filter((p) => !p.same).map((p) => [p.id, true])));
    } catch (e) {
      setErr(e.message || String(e));
    } finally {
      setBusy(false);
    }
  };
  React.useEffect(() => { if (m.present && cine.length) ask(); else setProps(null); }, [m.present, key]);
  const changes = (props || []).filter((p) => !p.same);
  const chosen = changes.filter((p) => picked[p.id]).map((p) => p.id);
  return (
    <div className="mg-present">
      <label className="cs-check">
        <input type="checkbox" aria-label="Propose how each cinematic graphic is presented" checked={!!m.present} disabled={disabled}
          onChange={(e) => save({ present: e.target.checked || undefined })} />
        Propose how each graphic is presented
      </label>
      {m.present && (
        <>
          <p className="micro-note block">
            Full screen, over the footage, or partial beside it, read from each design, the shots under it and your production script's chapters and shot notes.
            Nothing changes until you apply; you can change any graphic afterwards in its Look.
          </p>
          {!cine.length && <p className="micro-note block">Add cinematic graphics first.</p>}
          {busy && !props && <p className="micro-note block">Reading the shots…</p>}
          {err && <p className="micro-note block mg-error">{err}</p>}
          {props && !changes.length && cine.length > 0 && <p className="micro-note block">Every graphic is already presented as proposed.</p>}
          {props && props.map((p) => (
            <div key={p.id} className={"mg-prop" + (p.same ? " same" : "")}>
              <div className="mg-prop-head">
                {!p.same && (
                  <input type="checkbox" aria-label={`Apply the proposal for ${p.label}`} checked={!!picked[p.id]} disabled={disabled || busy}
                    onChange={(e) => setPicked({ ...picked, [p.id]: e.target.checked })} />
                )}
                <button type="button" className="mg-prop-name" onClick={() => { onSelect(p.id); onSeek(p.start); }}>
                  {clock(p.start)} · {p.category}
                </button>
                <span className="mg-prop-mode">
                  {p.mode === p.current ? MODE[p.mode] : `${MODE[p.current] || p.current} → ${MODE[p.mode]}`}
                  {p.delay_to !== undefined && ` · starts ${clock(p.delay_to)}`}
                </span>
              </div>
              <ul className="mg-prop-why">{p.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
              {p.protection && <Protection pr={p.protection} />}
            </div>
          ))}
          {changes.length > 0 && (
            <div className="st-actions">
              <button className="btn" disabled={disabled || busy || !chosen.length} onClick={() => ask(chosen)}>
                <Check size={12} /> {busy ? "Applying…" : `Apply ${chosen.length} of ${changes.length}`}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function MotionPanel({ project, time, playing, selectedId, onSelect, onChange, onSuggest, onDraft, onCinematic, onPresent, onSeek, onPlayFrom, disabled, previewStatus, focus = false, listOnly = false, onTry, onPreview, tryShown = false, freeEdit = false, onUploadPhoto }) {
  const m = normaliseMotion(project.motion);
  const sel = m.items.find((x) => x.id === selectedId);
  const catalog = useCatalog();
  const [collection, setCollection] = React.useState("");
  const niches = useNiches();
  // v0.4.76 the project's niche picks the collection offered first (football -> Football ...); you can still change it
  const nicheColl = nicheOf(project, niches)?.collection;
  const firstKey = (catalog?.collections || []).some((c) => c.key === nicheColl) ? nicheColl : catalog?.default;
  const coll = (catalog?.collections || []).find((c) => c.key === (collection || firstKey)) || catalog?.collections?.[0];
  const images = (project.assets || []).filter((a) => a.kind === "image");
  const sports = SPORTS_NICHES.includes(project.niche); // v0.4.79 football, boxing & MMA, wrestling
  const [busy, setBusy] = React.useState("");
  const [narration, setNarration] = React.useState(null);
  const [pick, setPick] = React.useState(null); // {template, from, to} while choosing caption cues
  const [scratchTemplate, setScratchTemplate] = React.useState("findings");
  const [error, setError] = React.useState("");
  const hasFreeCues = (project.free_captions || []).length > 0;
  const save = (patch) => onChange({ ...m, ...patch });
  const guideCues = freeEdit ? 0 : (project.episode?.guide?.cues || []).length; // Free Edit suggestions are caption-only
  const setItems = (items) => save({ items });
  const update = (id, patch) => setItems(m.items.map((x) => (x.id === id ? { ...x, ...patch } : x)));
  const scenesKey = (project.scenes || []).map((s) => `${s.id}:${s.duration}:${(s.narration || "").length}`).join("|");
  // v0.4.53: what the selected graphic is drawn with (its layout once "Automatic" is resolved, the
  // layouts that look different for it, and whether its photo or footage still was found)
  const [info, setInfo] = React.useState(null);
  const selJson = sel ? JSON.stringify(sel) : "";
  const look = m.look || {};
  const lookJson = JSON.stringify(look);
  React.useEffect(() => {
    if (!sel) return setInfo(null);
    let live = true;
    planFor(project.id, sel, look).then((p) => live && setInfo({ id: sel.id, ...p })).catch(() => live && setInfo(null));
    return () => {
      live = false;
    };
  }, [project.id, selJson, sel?.template === "cinematic" ? lookJson : ""]);
  const layouts = sel && info && info.id === sel.id ? info.layouts || [] : [];
  const nextLayout = (it) => {
    const opts = info && info.id === it.id ? info.layouts || [] : [];
    if (opts.length < 2) return null;
    return opts[(opts.indexOf(info.layout) + 1) % opts.length];
  };

  React.useEffect(() => {
    if (!pick) return;
    let live = true;
    fetch(`/api/projects/${project.id}/motion/narration`, { credentials: "same-origin" })
      .then((r) => r.json())
      .then((d) => live && setNarration(d))
      .catch(() => live && setNarration({ sentences: [] }));
    return () => {
      live = false;
    };
  }, [!!pick, scenesKey, freeEdit ? project.free_captions : null]);

  const run = async (what, fn) => {
    setBusy(what);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setBusy("");
    }
  };

  const sentences = narration?.sentences || [];
  const nowIndex = Math.max(0, sentences.findIndex((s) => s.end > time));
  const shown = sentences.slice(Math.max(0, nowIndex - 3), nowIndex + 12);

  // v0.4.90 the type you pick plays on the screen before you add it: your chosen passage, else the passage of your
  // narration nearest the playhead it can be made from, else a labelled made-up example (motiontry.py)
  const tryBody = pick && onTry ? tryRequest(pick, coll?.key, sentences, pick.near ?? time) : null;
  const tryKey = tryBody ? JSON.stringify(tryBody) : "";
  const [tried, setTried] = React.useState(null); // {key, loading, res, error}
  const tryCache = React.useRef(new Map());
  const showing = React.useRef(false);
  const show = React.useCallback((v) => {
    showing.current = !!v;
    onPreview?.(v);
  }, [onPreview]);
  React.useEffect(() => {
    if (!tryKey) {
      setTried(null);
      if (showing.current) show(null);
      return undefined;
    }
    let live = true;
    const done = (res, error) => {
      if (!live) return;
      setTried({ key: tryKey, loading: false, res, error });
      show(res ? { item: res.item, origin: res.origin } : null);
    };
    const hit = tryCache.current.get(tryKey);
    if (hit) {
      done(hit.res, hit.error);
      return () => { live = false; };
    }
    setTried({ key: tryKey, loading: true, res: null, error: "" });
    const timer = setTimeout(() => {
      onTry(JSON.parse(tryKey))
        .then((res) => { tryCache.current.set(tryKey, { res }); done(res, ""); })
        .catch((e) => { const error = e.message || String(e); tryCache.current.set(tryKey, { error }); done(null, error); });
    }, 200);
    return () => { live = false; clearTimeout(timer); };
  }, [tryKey, scenesKey, freeEdit ? project.free_captions : null]);
  React.useEffect(() => { tryCache.current.clear(); }, [scenesKey, freeEdit ? project.free_captions : null, project.motion?.look ? JSON.stringify(project.motion.look) : ""]);
  React.useEffect(() => () => { if (showing.current) onPreview?.(null); }, []); // the panel closes: your edit is back
  const tryRes = tried && tried.key === tryKey && !tried.loading ? tried.res : null;
  const addBody = addFromTry(tryRes, coll?.key);

  const create = () =>
    run("draft", async () => {
      if (addBody) { // exactly what the screen shows
        const item = await onDraft(addBody);
        setItems([...m.items, item]);
        onSelect(item.id);
        setPick(null);
        onSeek(item.start);
        return;
      }
      const lo = Math.min(pick.from, pick.to ?? pick.from), hi = Math.max(pick.from, pick.to ?? pick.from); // v0.4.90 one sentence: just it
      const a = sentences[lo], b = sentences[hi];
      const item = pick.template === "cinematic"
        ? await onDraft({ template: "cinematic", collection: coll?.key, category: pick.category || "auto", start: a.start, end: b.end })
        : pick.template === "sports"
          ? await onDraft({ template: "sports", family: pick.family || "auto", start: a.start, end: b.end })
          : await onDraft({ template: pick.template, start: a.start, end: b.end });
      setItems([...m.items, item]);
      onSelect(item.id);
      setPick(null);
      onSeek(item.start);
    });

  // v0.4.62 the same passage made again as another category. v0.5.0 never refused: what the passage has nothing for is
  // made with the passage's sentences in it for you to edit; a graphic of your own words (no passage) keeps its place.
  const remake = (it, category, narration = false) =>
    run("regen", async () => {
      const alt = !narration && it.typed && (categoryOf(catalog, it)?.alts || []).find((a) => a.category === category);
      if (alt) return another(it, alt);
      const passage = it.window && it.window[1] > it.window[0];
      const fresh = passage || !onCinematic
        ? await onDraft({ template: "cinematic", collection: it.collection, category, start: it.start, end: it.end, window: passage ? it.window : undefined, id: it.id })
        : (await onCinematic("new", { collection: it.collection, category, at: it.start })).item;
      const keep = { id: it.id, status: "draft", source: it.source, hide_captions: it.hide_captions, look: it.look, fx: it.fx, extra_photos: it.extra_photos };
      update(it.id, { ...fresh, ...keep, reason: fresh.typed ? fresh.reason : it.reason, typed: fresh.typed, line_at: undefined });
    });

  // v0.5.0 the same words in another design that shows them (cinetyped.ALTS)
  const another = (it, alt) =>
    run("regen", async () => {
      const r = await onCinematic("retype", { item: it, collection: alt.collection, category: alt.category });
      update(it.id, { ...r.item, id: it.id, line_at: undefined, extra_photos: it.extra_photos }); // your photos stay on the new design
    });

  // v0.5.0 a new cinematic graphic from scratch at the playhead (your own words, no passage)
  const [fresh, setFresh] = React.useState(null);
  const createNew = () =>
    run("new", async () => {
      const r = await onCinematic("new", { collection: coll.key, category: fresh, at: round3(time) });
      setItems([...m.items, r.item]);
      onSelect(r.item.id);
      setFresh(null);
    });

  // v0.4.79 a sports graphic made again from its passage as another kind (only if the narration supports it there)
  const remakeSports = (it, family) =>
    run("regen", async () => {
      const fresh = await onDraft({ template: "sports", family, start: it.start - 0.3, end: it.start + it.dur + 0.3, id: it.id });
      update(it.id, { ...fresh, id: it.id, status: "draft", hide_captions: it.hide_captions });
    });

  const regenerate = (it, template = it.template) =>
    run("regen", async () => {
      const fresh = await onDraft({ template, start: it.lines[0]?.at ?? it.start, end: Math.max(it.start + 1, it.end - MG.timing.hold), id: it.id });
      const keep = Object.fromEntries(["background", "photo_id", "still_at", "dim", "font", "size", "accent", "text_color", "align", "x", "y", "speed", "enter", "exit", "hide_captions"].map((k) => [k, it[k]]));
      const same = template === it.template && fresh.title === it.title && JSON.stringify(fresh.lines) === JSON.stringify(it.lines);
      // v0.4.53: the same words again: a different layout instead of the same graphic
      const layout = template !== it.template ? "auto" : same ? nextLayout(it) || it.layout : it.layout;
      update(it.id, { ...fresh, ...keep, layout, id: it.id, status: "draft", source: it.source, reason: it.reason, template });
    });

  function addScratchMotion() {
    const template = TEMPLATES[scratchTemplate] || TEMPLATES.findings;
    const start = round3(time);
    const item = normaliseMotion({ items: [{
      id: `mg${T.newId()}`, template: template.id, status: "draft", start, end: round3(start + 5),
      heading: template.heading, title: "", layout: "auto", background: "charcoal", hide_captions: true,
      lines: [{ text: "Your text", label: template.line_label, kind: template.id === "contrast" ? "statement" : "", at: start }],
    }] }).items[0];
    if (!item) return;
    setItems([...m.items, item]);
    onSelect(item.id);
    onSeek(item.start);
  }

  return (
    <div className="inspector-content cs mg">
      {/* v0.4.70 focus: the right panel shows only the selected graphic's editor */}
      {focus && !sel && <p className="micro-note block">This graphic is gone. Pick another on the timeline.</p>}
      {!focus && (<>
      <div className="section-label">
        <span>MOTION GRAPHICS</span>
      </div>
      <label className="cs-check">
        <input type="checkbox" aria-label="Add approved motion graphics to the export" checked={m.enabled} disabled={disabled} onChange={(e) => save({ enabled: e.target.checked })} />
        Add approved graphics to the export
      </label>
      <p className="micro-note block">
        {freeEdit
          ? "Motion graphics are animated, editable layouts—separate from the story-aware cinematic graphics below. Free Edit suggestions use timed SRT/Whisper cues only, cue by cue; they do not fall back to narration or script text."
          : <>Animated findings, timelines, conflicting accounts and legal outcomes, made from your narration's own words. Each line appears when the narrator says it.
            Nothing changes your scenes, narration or soundbites; remove a graphic and the picture is back.</>}
      </p>
      {freeEdit && (
        <>
          {!hasFreeCues && <p className="micro-note block mg-warn">Import an SRT or transcribe from the Captions panel with local Whisper first. Each timed cue becomes a separate choice for graphics.</p>}
          <div className="st-actions">
            <button className="btn" disabled={disabled || !!busy || !hasFreeCues} onClick={() => run("suggest", () => onSuggest({ engine: "classic" }))}>
              <Sparkles size={12} /> {busy === "suggest" ? "Reading caption cues…" : "Suggest motion graphics"}
            </button>
            <button className="btn" disabled={disabled || !!busy || !hasFreeCues} onClick={() => setPick(pick ? null : { template: "findings", from: null, to: null, near: time })}>
              <Plus size={12} /> Motion graphic from caption cues
            </button>
          </div>
          <Choice label="Blank motion-graphic template" value={scratchTemplate} options={MG.templates.map((t) => [t.id, t.label])} disabled={disabled} onChange={setScratchTemplate} />
          <button className="btn" disabled={disabled} onClick={addScratchMotion}><Plus size={12} /> New motion graphic at the playhead</button>
        </>
      )}
      {!freeEdit && <div className="st-actions">
        <button className="btn" disabled={disabled || !!busy} onClick={() => run("suggest", onSuggest)}>
          <Sparkles size={12} /> {busy === "suggest" ? "Reading the narration…" : "Suggest from the narration"}
        </button>
        <button className="btn" disabled={disabled || !!busy} onClick={() => setPick(pick ? null : { template: "findings", from: null, to: null, near: time })}>
          <Plus size={12} /> New from a passage
        </button>
      </div>}
      {!freeEdit && <div className="section-label sub"><span>CINEMATIC (STORY-AWARE)</span></div>}
      {freeEdit && <div className="section-label sub"><span>CINEMATIC GRAPHICS · STORY-AWARE</span></div>}
      {!freeEdit && <p className="micro-note block">
        Premium graphics that read the whole story: {coll ? coll.categories.map((k) => k.label.toLowerCase()).join(", ") : "…"}. Placed only where the script supports one,
        each drawn in its own design from your script's own words, in sync with the narration.
      </p>}
      {freeEdit && <p className="micro-note block">Cinematic graphics also read the timed SRT/Whisper cues, preserving each cue's words and timing. This is a distinct story-aware design engine, not a narration-text fallback.</p>}
      {catalog && catalog.collections.length > 1 && (
          <Choice label={freeEdit ? "Cinematic collection" : "Kind of story"} value={coll?.key || ""} options={catalog.collections.map((c) => [c.key, c.label])} disabled={disabled} onChange={setCollection} />
      )}
      <div className="st-actions">
        {!freeEdit && <>
          <button className="btn" disabled={disabled || !!busy || !coll} onClick={() => run("cine", () => onSuggest({ engine: "cinematic", collection: coll.key, use_guide: m.use_guide === true }))}>
            <Film size={12} /> {busy === "cine" ? "Reading the story…" : "Suggest cinematic graphics"}
          </button>
          <button className="btn" disabled={disabled || !!busy || !coll} onClick={() => setPick(pick ? null : { template: "cinematic", category: "auto", from: null, to: null, near: time })}>
            <Plus size={12} /> Cinematic from a passage
          </button>
        </>}
        {freeEdit && <>
          <button className="btn" disabled={disabled || !!busy || !coll || !hasFreeCues} onClick={() => run("cine", () => onSuggest({ engine: "cinematic", collection: coll.key }))}>
            <Film size={12} /> {busy === "cine" ? "Reading caption cues…" : "Suggest cinematic graphics"}
          </button>
          <button className="btn" disabled={disabled || !!busy || !coll || !hasFreeCues} onClick={() => setPick(pick ? null : { template: "cinematic", category: "auto", from: null, to: null, near: time })}>
            <Plus size={12} /> Cinematic graphic from caption cues
          </button>
        </>}
        {onCinematic && (
          <button className="btn" disabled={disabled || !!busy || !coll} onClick={() => setFresh(fresh ? null : coll.categories[0].key)}>
            <Plus size={12} /> New cinematic graphic at the playhead
          </button>
        )}
      </div>
      {fresh && coll && (
        <div className="mg-pick">
          <Choice label="Type" value={fresh} options={coll.categories.map((k) => [k.key, k.label])} disabled={disabled} onChange={setFresh} />
          <p className="micro-note block">It comes up at {clock(time)} with empty boxes for your own words ({freeEdit ? "caption cue text is not inserted" : "nothing from the narration"}). An empty field is not drawn.</p>
          <div className="st-actions">
            <button className="btn primary" disabled={disabled || !!busy} onClick={createNew}>{busy === "new" ? "Making…" : "Add it"}</button>
            <button className="text-link" onClick={() => setFresh(null)}>Cancel</button>
          </div>
        </div>
      )}
      {!freeEdit && <label className="cs-check">
        <input type="checkbox" aria-label="Use my editing guide for suggestions" checked={m.use_guide === true} disabled={disabled}
          onChange={(e) => save({ use_guide: e.target.checked || undefined })} />
        Use my editing guide for suggestions
      </label>}
      {!freeEdit && m.use_guide === true && (
        <p className="micro-note block">
          {guideCues ? `Suggestions also read your editing guide (${guideCues} placement${guideCues > 1 ? "s" : ""}) for where a graphic goes and which type. ` : "No editing guide is imported for this project yet, so suggestions read the narration only. "}
          The words on screen still come only from your narration.
        </p>
      )}
      {coll && (
        <ProjectLook project={project} look={look} coll={coll} catalog={catalog} images={images} disabled={disabled}
          onChange={(l) => save({ look: Object.keys(l).length ? l : undefined })} />
      )}
      {!freeEdit && coll && onPresent && <AutoPresent m={m} save={save} onPresent={onPresent} onSeek={onSeek} onSelect={onSelect} disabled={disabled} />}
      {!freeEdit && sports && (<>
        <div className="section-label sub"><span>SPORTS (EDITORIAL)</span></div>
        <p className="micro-note block">
          {freeEdit
            ? "Sports graphics use timed caption cues: names, goals, scores, dates, venues and headlines. Cue words stay on their own timings."
            : "The sports graphics, timed to the narration's words: the name behind the player, numbered goals, the big number, stacked stats, dates and places, headlines. They go over the clips the editing guide placed; the storytelling style (Sports tab) decides how many."}
          {freeEdit && !hasFreeCues ? " Import an SRT or transcribe locally in Captions first." : ""}
        </p>
        <div className="st-actions">
          <button className="btn" disabled={disabled || !!busy || (freeEdit && !hasFreeCues)} onClick={() => run("sports", () => onSuggest({ engine: "sports" }))}>
            <Trophy size={12} /> {busy === "sports" ? (freeEdit ? "Reading caption cues…" : "Reading the narration…") : "Suggest sports graphics"}
          </button>
          <button className="btn" disabled={disabled || !!busy || (freeEdit && !hasFreeCues)} onClick={() => setPick(pick ? null : { template: "sports", family: "auto", from: null, to: null, near: time })}>
            <Plus size={12} /> {freeEdit ? "Sports graphic from caption cues" : "Sports graphic from a passage"}
          </button>
        </div>
      </>)}
      {error && <p className="micro-note block mg-error">{error}</p>}

      {pick && (
        <div className="mg-pick">
          <Choice label="Kind of graphic" value={pick.template === "cinematic" || pick.template === "sports" ? pick.template : "classic"}
            options={[["classic", "Motion graphics"], ...(coll ? [["cinematic", "Cinematic (story-aware)"]] : []), ...(sports ? [["sports", "Sports (editorial)"]] : [])]} disabled={disabled}
            onChange={(v) => setPick({ ...pick, template: v === "classic" ? "findings" : v, category: "auto", family: "auto" })} />
          {/* v0.4.90 click a type: it plays on the screen (nothing is added until you press the button below) */}
          <div className="mg-types" role="group" aria-label="Type of graphic">
            {(pick.template === "cinematic" && coll
              ? [["auto", "Automatic", "The best one the passage supports"], ...coll.categories.map((k) => [k.key, k.label, k.about])]
              : pick.template === "sports"
                ? [["auto", "Automatic", "The strongest one the passage supports"], ...SPORTS_FAMILIES.map(([k, t]) => [k, t, ""])]
                : MG.templates.map((t) => [t.id, t.label, ""])
            ).map(([k, label, about]) => {
              const on = pick.template === "cinematic" ? (pick.category || "auto") === k : pick.template === "sports" ? (pick.family || "auto") === k : pick.template === k;
              return (
                <button key={k} className={`mg-type ${on ? "on" : ""}`} title={about || label} aria-pressed={on} disabled={disabled}
                  onClick={() => setPick(pick.template === "cinematic" ? { ...pick, category: k } : pick.template === "sports" ? { ...pick, family: k } : { ...pick, template: k })}>
                  {label}
                </button>
              );
            })}
          </div>
          {onTry && (
            <div className={`mg-try ${tryRes?.origin === "example" ? "example" : ""} ${tried?.error && tried.key === tryKey ? "error" : ""}`} aria-live="polite">
              {(!tried || tried.key !== tryKey || tried.loading) && <p className="micro-note">Preparing the preview…</p>}
              {tried && tried.key === tryKey && tried.error && <p className="micro-note mg-error">{tried.error}</p>}
              {tryRes && (
                <p className="micro-note">
                  <b>{tryShown ? "On the screen: " : "Ready: "}</b>
                  {tryRes.origin === "example"
                    ? <>an example of {tryRes.label.toLowerCase()} with made-up words. {freeEdit ? "No timed caption cue fits this example" : "Your narration has no passage it reads on its own"}{pick.from !== null ? " here" : " yet"}{tryRes.about ? ` (it looks for: ${tryRes.about})` : ""}.
                      {pick.template === "cinematic" ? ` Click ${freeEdit ? "caption cues" : "sentences"} below and make it anyway: their words go in it for you to edit.` : ""}</>
                    : tryRes.origin === "chosen"
                      ? <>{freeEdit ? "the cue passage" : "the passage"} you chose ({clock(tryRes.passage.start)}).</>
                      : <>from {freeEdit ? "a caption cue" : "your narration"} at {clock(tryRes.passage.start)}, the nearest passage it fits. Click {freeEdit ? "cues" : "sentences"} below to use another.</>}
                  {!tryShown && !playing && <> <button className="text-link" onClick={() => show({ item: tryRes.item, origin: tryRes.origin })}>Show it again</button></>}
                </p>
              )}
            </div>
          )}
          <p className="micro-note">{onTry ? `To use a passage of your own, click its first and last ${freeEdit ? "caption cue" : "sentence"}` : `Click the first and last ${freeEdit ? "caption cue" : "sentence"} of the passage`}{freeEdit || narration && !narration.exact ? " (timed from captions)" : ""}.</p>
          <div className="mg-sentences">
            {!narration && <p className="micro-note">{freeEdit ? "Loading timed caption cues…" : "Reading the narration…"}</p>}
            {narration && !sentences.length && <p className="micro-note">{freeEdit ? "No timed caption cues yet. Import an SRT or transcribe locally in Captions." : "This project has no narration yet."}</p>}
            {shown.map((s) => {
              const i = sentences.indexOf(s);
              const lo = Math.min(pick.from ?? -1, pick.to ?? pick.from ?? -1), hi = Math.max(pick.from ?? -1, pick.to ?? pick.from ?? -1);
              const on = pick.from !== null && i >= lo && i <= hi;
              return (
                <button key={i} className={`mg-sentence ${on ? "on" : ""} ${time >= s.start && time < s.end ? "now" : ""}`}
                  onClick={() => setPick(pick.from === null || pick.to !== null ? { ...pick, from: i, to: null } : { ...pick, to: i })}>
                  <small>{clock(s.start)}</small> {s.text}
                </button>
              );
            })}
          </div>
          <div className="st-actions">
            <button className="btn primary" disabled={disabled || (pick.from === null && !addBody) || !!busy} onClick={create}
              title={addBody ? "Adds the graphic on the screen to your timeline (as a draft)" : undefined}>
              {busy === "draft" ? "Making…" : addBody ? "Add this graphic" : pick.template === "cinematic" ? "Make cinematic graphic" : pick.template === "sports" ? "Make sports graphic" : `Make ${TEMPLATES[pick.template].label.toLowerCase()}`}
            </button>
            <button className="text-link" onClick={() => setPick(null)}>Cancel</button>
          </div>
        </div>
      )}

      {!m.items.length && !pick && (
        <p className="micro-note block">{freeEdit
          ? "No graphics yet. Import or transcribe timed caption cues to suggest graphics cue by cue, or choose a blank layout and create one from scratch."
          : "No graphics yet. “Suggest from the narration” reads the whole script and proposes a few where they help (none if nothing calls for one); or make one from a passage you choose."}</p>
      )}
      <div className="st-list">
        {m.items.map((x) => (
          <button key={x.id} className={`st-item mg-item ${x.id === selectedId ? "on" : ""} ${time >= x.start && time < x.end ? "now" : ""}`}
            onClick={() => { onSelect(x.id); if (!(time >= x.start && time < x.end)) onSeek(x.start); }}>
            <i className={`mg-badge ${x.status}`}>{STATUS[x.status]}</i>
            <span>{itemName(catalog, x)}</span>
            <small>{kindName(catalog, x)} · {clock(x.start)} · {(x.end - x.start).toFixed(1)} s</small>
          </button>
        ))}
      </div>
      {m.items.some((x) => x.status === "approved") && !m.enabled && (
        <p className="micro-note block mg-warn">Approved graphics are not exported until “Add approved graphics to the export” is on.</p>
      )}
      </>)}
      {focus && sel && sel.status === "approved" && !m.enabled && (
        <p className="micro-note block mg-warn">Approved graphics are not exported until “Add approved graphics to the export” is on (Graphics tab).</p>
      )}

      {sel && listOnly && <p className="micro-note block cc-right-hint">Its settings are in the right panel.</p>}
      {sel && !listOnly && sel.template === "cinematic" && (
        <CinematicEditor sel={sel} info={info} images={images} catalog={catalog} disabled={disabled} busy={busy} update={update} onPlayFrom={onPlayFrom} freeEdit={freeEdit}
          onRemove={() => { setItems(m.items.filter((x) => x.id !== sel.id)); onSelect(null); }} onRemake={remake} onAnother={another} previewStatus={previewStatus} time={time} onUploadPhoto={onUploadPhoto} onSeek={onSeek} />
      )}
      {sel && !listOnly && sel.template === "sports" && (
        <SportsEditor sel={sel} disabled={disabled} busy={busy} update={update} onPlayFrom={onPlayFrom} time={time} previewStatus={previewStatus} freeEdit={freeEdit}
          onRemove={() => { setItems(m.items.filter((x) => x.id !== sel.id)); onSelect(null); }} onRemake={remakeSports} />
      )}
      {sel && !listOnly && sel.template !== "cinematic" && sel.template !== "sports" && (
        <div className="st-edit">
          <div className="section-label sub">
            <span>{TEMPLATES[sel.template].label.toUpperCase()}</span>
            <small className={`mg-badge ${sel.status}`}>{STATUS[sel.status]}</small>
          </div>
          {sel.reason && <p className="micro-note block">Why here: {sel.reason}</p>}
          <div className="st-actions">
            <button className="btn" disabled={disabled} onClick={() => onPlayFrom(Math.max(0, sel.start - 0.5))}>
              <Play size={12} /> Play it
            </button>
            {sel.status !== "approved" ? (
              <button className="btn primary" disabled={disabled} onClick={() => update(sel.id, { status: "approved" })}>
                <Check size={12} /> Approve
              </button>
            ) : (
              <button className="btn" disabled={disabled} onClick={() => update(sel.id, { status: "draft" })}>
                Unapprove
              </button>
            )}
            <button className="btn" disabled={disabled || !!busy} title={freeEdit ? "Make it again from the timed caption cues (keeps the style; if the words are the same, it takes another layout)" : "Make it again from the narration (keeps the style; if the words are the same, it takes another layout)"} onClick={() => regenerate(sel)}>
              <RotateCcw size={12} /> {busy === "regen" ? "…" : "Regenerate"}
            </button>
            <button className="btn" disabled={disabled || layouts.length < 2} title={layouts.length ? `Layouts for this graphic: ${layouts.map((l) => optionLabel(MG.layouts[sel.template], l)).join(", ")}` : "Preparing…"}
              onClick={() => update(sel.id, { layout: nextLayout(sel) })}>
              <Shuffle size={12} /> Another layout
            </button>
            <button className="btn danger" disabled={disabled} onClick={() => { setItems(m.items.filter((x) => x.id !== sel.id)); onSelect(null); }}>
              {sel.status === "suggested" ? <><X size={12} /> Reject</> : <><Trash2 size={12} /> Remove</>}
            </button>
          </div>
          {previewStatus === "preparing" && <p className="micro-note">Preparing the preview…</p>}

          <Choice label="Template" value={sel.template} options={MG.templates.map((t) => [t.id, t.label])} disabled={disabled || !!busy}
            onChange={(v) => regenerate(sel, v)} />
          <Choice label="Layout" value={sel.layout} options={MG.layouts[sel.template].map(([id, t]) => (id === "auto" && info?.id === sel.id && info.layout ? [id, `${t} (${optionLabel(MG.layouts[sel.template], info.layout).toLowerCase()})`] : [id, t]))}
            disabled={disabled} onChange={(v) => update(sel.id, { layout: v })} />

          <div className="section-label sub"><span>TEXT</span></div>
          <label className="field mg-field">
            Heading
            <input aria-label="Heading" key={sel.id + "h" + sel.heading} defaultValue={sel.heading} maxLength={MG.limits.heading} disabled={disabled}
              onBlur={(e) => e.target.value !== sel.heading && update(sel.id, { heading: e.target.value })} />
          </label>
          <label className="field mg-field">
            Title
            <input aria-label="Title" key={sel.id + "t" + sel.title} defaultValue={sel.title} maxLength={MG.limits.title} disabled={disabled}
              onBlur={(e) => e.target.value !== sel.title && update(sel.id, { title: e.target.value })} />
          </label>
          {sel.lines.map((l, i) => {
            const setLine = (patch) => update(sel.id, { lines: sel.lines.map((x, j) => (j === i ? { ...x, ...patch } : x)) });
            return (
              <div key={i} className="mg-line">
                <div className="mg-line-head">
                  <b>{TEMPLATES[sel.template].line_label} {i + 1}</b>
                  <button className="text-link" disabled={disabled} title="Show this line from the playhead" onClick={() => setLine({ at: round3(Math.max(sel.start, Math.min(sel.end, time))) })}>
                    at {clock(l.at)} · set to playhead
                  </button>
                  <button className="icon-btn" aria-label={`Remove line ${i + 1}`} disabled={disabled} onClick={() => update(sel.id, { lines: sel.lines.filter((_, j) => j !== i) })}>
                    <Trash2 size={11} />
                  </button>
                </div>
                {(sel.template === "timeline" || sel.template === "legal" || sel.template === "contrast") && (
                  sel.template === "legal" ? (
                    <select aria-label={`Label ${i + 1}`} value={l.label} disabled={disabled} onChange={(e) => setLine({ label: e.target.value })}>
                      <option value="">No label</option>
                      {MG.legal_labels.map((x) => <option key={x} value={x}>{x}</option>)}
                    </select>
                  ) : (
                    <input aria-label={`Label ${i + 1}`} placeholder={sel.template === "timeline" ? "Date or time" : "Who said it (optional)"} key={sel.id + i + "l" + l.label}
                      defaultValue={l.label} maxLength={MG.limits.label} disabled={disabled} onBlur={(e) => e.target.value !== l.label && setLine({ label: e.target.value })} />
                  )
                )}
                {sel.template === "contrast" && (
                  <div className="mg-row">
                    <select aria-label={`Kind ${i + 1}`} value={l.kind || "statement"} disabled={disabled} onChange={(e) => setLine({ kind: e.target.value })}>
                      {MG.contrast_kinds.map(([id, t]) => <option key={id} value={id}>{t === "Statement" ? "What was said" : "What was found"}</option>)}
                    </select>
                    <label className="cs-check"><input type="checkbox" checked={l.emphasis} disabled={disabled} onChange={(e) => setLine({ emphasis: e.target.checked })} /> Emphasise</label>
                  </div>
                )}
                <textarea aria-label={`Line ${i + 1}`} rows={2} key={sel.id + i + "x" + l.text} defaultValue={l.text} maxLength={MG.limits.text} disabled={disabled}
                  onBlur={(e) => e.target.value.trim() && e.target.value !== l.text && setLine({ text: e.target.value })} />
              </div>
            );
          })}
          {sel.lines.length < TEMPLATES[sel.template].max_lines && (
            <button className="text-link" disabled={disabled}
              onClick={() => update(sel.id, { lines: [...sel.lines, { text: "New line", label: "", kind: "finding", emphasis: false, at: round3(Math.max(sel.start, Math.min(sel.end - 1, time))) }] })}>
              + Add a line at the playhead
            </button>
          )}

          <div className="section-label sub"><span>TIMING</span></div>
          <Step label="Starts at" value={sel.start} display={clock(sel.start)} typed={parseClock} step={0.1} min={0} max={86400} disabled={disabled}
            onChange={(x) => { const d = x - sel.start; update(sel.id, { start: x, end: sel.end + d, lines: sel.lines.map((l) => ({ ...l, at: round3(l.at + d) })) }); }} />
          <Step label="Ends at" value={sel.end} display={clock(sel.end)} typed={parseClock} step={0.5} min={sel.start + MG.limits.length[0]} max={sel.start + MG.limits.length[1]} disabled={disabled}
            onChange={(x) => update(sel.id, { end: x })} />
          <Step label="Animation speed" value={sel.speed} display={`${sel.speed.toFixed(2)}×`} step={0.25} min={MG.limits.speed[0]} max={MG.limits.speed[1]} disabled={disabled} onChange={(x) => update(sel.id, { speed: x })} />
          <Choice label="Entrance" value={sel.enter} options={MG.enters} disabled={disabled} onChange={(v) => update(sel.id, { enter: v })} />
          <Choice label="Exit" value={sel.exit} options={MG.exits} disabled={disabled} onChange={(v) => update(sel.id, { exit: v })} />
          <label className="cs-check">
            <input type="checkbox" checked={sel.hide_captions} disabled={disabled} onChange={(e) => update(sel.id, { hide_captions: e.target.checked })} />
            Hide captions while it is on screen
          </label>

          <div className="section-label sub"><span>LOOK</span></div>
          <Choice label="Background" value={sel.background} options={MG.backgrounds.filter(([id]) => id !== "photo" || images.length)} disabled={disabled}
            onChange={(v) => update(sel.id, { background: v, photo_id: v === "photo" ? sel.photo_id || images[0]?.id || "" : "", still_at: v === "still" ? sel.start : sel.still_at })} />
          {sel.background === "photo" && (
            <Choice label="Photo (from your project)" value={sel.photo_id} options={images.map((a) => [a.id, a.name])} disabled={disabled} onChange={(v) => update(sel.id, { photo_id: v })} />
          )}
          {sel.background === "still" && (
            <div className="mg-still">
              <Step label="Still from" value={sel.still_at} display={clock(sel.still_at)} typed={parseClock} step={0.5} min={0} max={86400} disabled={disabled}
                onChange={(x) => update(sel.id, { still_at: round3(x) })} />
              <button className="text-link" disabled={disabled} title="The footage on the timeline at the playhead" onClick={() => update(sel.id, { still_at: round3(time) })}>set to playhead</button>
              <p className="micro-note">The frame of your own footage that plays on the timeline at that moment, blurred and darkened.</p>
            </div>
          )}
          {(sel.background === "still" || sel.background === "photo") && info?.id === sel.id && info.background === "charcoal" && (
            <p className="micro-note block mg-warn">{sel.background === "still" ? "No footage plays at that moment (a gap, a card or a missing file)" : "That photo's file is missing"}: the charcoal is used. Nothing is made up.</p>
          )}
          {sel.background !== "charcoal" && (
            <Step label="Darken" value={sel.dim} display={pct(sel.dim)} step={0.05} min={MG.limits.dim[0]} max={MG.limits.dim[1]} disabled={disabled} onChange={(x) => update(sel.id, { dim: x })} />
          )}
          <Choice label="Font" value={sel.font} options={MG.fonts} disabled={disabled} onChange={(v) => update(sel.id, { font: v })} />
          <Step label="Text size" value={sel.size} display={pct(sel.size)} step={0.05} min={MG.limits.size[0]} max={MG.limits.size[1]} disabled={disabled} onChange={(x) => update(sel.id, { size: x })} />
          <Swatches label="Accent" value={sel.accent} options={MG.accents} disabled={disabled} onChange={(c) => update(sel.id, { accent: c })} />
          <Swatches label="Text" value={sel.text_color} options={MG.text_colors} disabled={disabled} onChange={(c) => update(sel.id, { text_color: c })} />
          <Choice label="Align" value={sel.align} options={[["left", "Left"], ["center", "Centre"]]} disabled={disabled} onChange={(v) => update(sel.id, { align: v })} />
          <Step label="Left ↔ right" value={sel.x} display={pct(sel.x)} step={0.01} min={MG.limits.xy[0]} max={MG.limits.xy[1]} disabled={disabled} onChange={(x) => update(sel.id, { x })} />
          <Step label="Up ↕ down" value={sel.y} display={pct(sel.y)} step={0.01} min={MG.limits.xy[0]} max={MG.limits.xy[1]} disabled={disabled} onChange={(y) => update(sel.id, { y })} />
        </div>
      )}
    </div>
  );
}
