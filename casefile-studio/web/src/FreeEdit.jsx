import React, { useCallback, useEffect, useMemo, useRef, useState, memo } from "react";
import {
  ArrowLeft, Upload, Play, Pause, Scissors, Trash2, Copy, Undo2, Redo2, Plus, Minus, Magnet, Eye, EyeOff,
  Volume2, VolumeX, Lock, Unlock, Type, Film, Music, Image as ImageIcon, Download, X, SkipBack, SkipForward,
  FlipHorizontal, FlipVertical, RotateCcw, Maximize2, Layers, Gauge, Palette, SlidersHorizontal,
} from "lucide-react";
import GradePanel, { gradeFilterFor } from "./GradePanel.jsx";
import FX from "./effectsSpec.json" with { type: "json" };
import CAPTION from "./captionPresets.json" with { type: "json" };
import * as T from "./freeTimeline.js";

// v0.6.0 Free edit: a CapCut-style page for a project of its own kind (mode "free"). Import, then
// edit on a multitrack timeline: layers of video, photos and text (picture in picture, overlays) and
// tracks of sound; clips overlap, leave gaps and go anywhere. No guide, script, sign-off or
// narration rules: the export renders what is on the timeline (freeedit.py).

const LOOKS = FX.looks;
const FONTS = Object.entries(CAPTION.fonts);
const RESOLUTIONS = ["480p", "720p", "1080p", "1440p", "2160p"];
const FPS_CHOICES = [24, 25, 30, 50, 60];
const ROW_H = { video: 56, audio: 44 };
const HEAD_W = 156;
const RULER_H = 26;
const SAVE_DELAY = 450;

function needsProxy(asset) {
  const codec = String(asset?.codec || "").toLowerCase();
  return asset?.kind === "video" && !asset.preview_proxy_url && (Number(asset.size) > 300 * 1024 * 1024 ||
    Number(asset.width) > 1920 || Number(asset.height) > 1080 || (codec && !["h264", "avc1"].includes(codec)));
}
const srcOf = (a) => (a ? a.preview_proxy_url || a.url : "");
const isTyping = (el) => !!el && (el.isContentEditable || el.tagName === "TEXTAREA" || el.tagName === "SELECT" ||
  (el.tagName === "INPUT" && !["range", "checkbox", "radio", "button", "color", "file"].includes((el.type || "").toLowerCase())));
const hexA = (hex, a) => {
  const n = parseInt((hex || "#000000").slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};
const pct = (v) => `${Math.round(v * 100)}%`;

export default function FreeEdit({ initial, api, onHome, onReplace, notify, version }) {
  const [project, setProject] = useState(initial);
  const [tl, setTl] = useState(() => initial.timeline || { tracks: [], clips: [], background: "#000000" });
  const [selected, setSelected] = useState(null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [pps, setPps] = useState(48); // timeline pixels a second
  const [snapOn, setSnapOn] = useState(true);
  const [panel, setPanel] = useState("media");
  const [inspector, setInspector] = useState("video");
  const [saveState, setSaveState] = useState("saved");
  const [uploading, setUploading] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [bypass, setBypass] = useState(false);
  const [dims, setDims] = useState({}); // asset id -> [width, height] as the browser decodes it
  const pending = useRef(null);
  const timer = useRef(null);
  const rev = useRef(0);
  const tlRef = useRef(tl);
  tlRef.current = tl;
  const projectRef = useRef(project);
  projectRef.current = project;

  const assets = useMemo(() => Object.fromEntries((project.assets || []).map((a) => [a.id, a])), [project.assets]);
  const total = useMemo(() => T.totalDuration(tl), [tl]);
  const canvas = T.CANVAS[project.aspect] || T.CANVAS["16:9"];
  const sel = tl.clips.find((c) => c.id === selected) || null;
  const selAsset = sel ? assets[sel.asset_id] : null;
  const selTrack = sel ? T.trackOf(tl, sel.track) : null;

  // ------------------------------------------------------------ saving
  const save = useCallback(async () => {
    clearTimeout(timer.current);
    const body = pending.current;
    if (!body) return;
    pending.current = null;
    const mine = rev.current;
    setSaveState("saving");
    try {
      const p = await api(`/api/projects/${projectRef.current.id}`, "PATCH", body);
      setProject(p);
      onReplace?.(p);
      if (rev.current === mine && p.timeline) setTl(p.timeline); // the server's checked copy, unless you edited since
      setSaveState(pending.current ? "pending" : "saved");
    } catch (e) {
      setSaveState("error");
      notify(e.message || String(e), "error");
    }
  }, [api, notify, onReplace]);

  const queue = useCallback((changes) => {
    pending.current = { ...(pending.current || {}), ...changes };
    setSaveState("pending");
    clearTimeout(timer.current);
    timer.current = setTimeout(save, SAVE_DELAY);
  }, [save]);

  /** Change the timeline (and save it soon). `live`: during a drag, save when it ends. */
  const commit = useCallback((next, live = false) => {
    if (!next) return;
    rev.current += 1;
    setTl(next);
    if (!live) queue({ timeline: next });
  }, [queue]);

  const patchProject = useCallback((changes) => queue(changes), [queue]);

  useEffect(() => () => {
    // leaving the page: whatever is still waiting is saved
    clearTimeout(timer.current);
    if (pending.current) {
      fetch(`/api/projects/${projectRef.current.id}`, { method: "PATCH", keepalive: true, credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(pending.current) }).catch(() => {});
    }
  }, []);

  async function history(which) {
    await save();
    try {
      const p = await api(`/api/projects/${project.id}/${which}`, "POST", {});
      rev.current += 1;
      setProject(p);
      setTl(p.timeline);
      onReplace?.(p);
    } catch (e) {
      notify(e.message || String(e), "info");
    }
  }

  // ------------------------------------------------------------ playback clock
  const clock = useRef({ raf: 0, from: 0, at: 0 });
  useEffect(() => {
    if (!playing) return undefined;
    const c = clock.current;
    c.from = performance.now();
    c.at = time >= total - 0.01 ? 0 : time;
    const tick = (now) => {
      const t = c.at + (now - c.from) / 1000;
      if (t >= total) {
        setTime(total);
        setPlaying(false);
        return;
      }
      setTime(t);
      c.raf = requestAnimationFrame(tick);
    };
    c.raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(c.raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing]);
  const seek = useCallback((t) => {
    const v = Math.max(0, Math.min(T.totalDuration(tlRef.current) || 0, t));
    clock.current.at = v;
    clock.current.from = performance.now();
    setTime(v);
  }, []);

  // ------------------------------------------------------------ editing actions
  function addAsset(asset, at = time, trackId = null) {
    if (!asset) return;
    const r = T.addMedia(tlRef.current, asset, at, trackId);
    if (!r) return notify(`A free edit has up to ${T.MAX_TRACKS} tracks.`, "error");
    commit(r.tl);
    setSelected(r.clip.id);
    if (needsProxy(asset)) makeProxy(asset);
  }
  async function makeProxy(asset) {
    try {
      notify("Preparing a lightweight edit copy for smooth playback. The original is used for the export.", "info");
      const a = await api(`/api/projects/${project.id}/assets/${asset.id}/preview-proxy`, "POST", {});
      setProject((p) => ({ ...p, assets: p.assets.map((x) => (x.id === a.id ? { ...x, ...a } : x)) }));
    } catch (e) {
      notify(e.message || String(e), "error");
    }
  }
  function addTextClip(preset = {}) {
    const r = T.addText(tlRef.current, time, preset.text || "Your text", preset.style, preset.transform);
    if (!r) return;
    commit(r.tl);
    setSelected(r.clip.id);
    setInspector("text");
  }
  function updateClip(id, patch, live = false) {
    const cur = tlRef.current;
    commit({ ...cur, clips: cur.clips.map((c) => (c.id === id ? { ...c, ...(typeof patch === "function" ? patch(c) : patch) } : c)) }, live);
  }
  function setTransform(id, patch, live = false) {
    updateClip(id, (c) => ({ transform: { ...T.TRANSFORM, ...(c.transform || {}), ...patch } }), live);
  }
  function splitNow() {
    const cur = tlRef.current;
    const targets = sel ? [sel] : cur.clips.filter((c) => time > c.start && time < T.clipEnd(c) && !T.trackOf(cur, c.track)?.locked);
    let next = cur, last = null;
    for (const c of targets) [next, last] = T.split(next, c.id, time);
    if (next !== cur) {
      commit(next);
      if (last && sel) setSelected(last);
    } else notify("Put the playhead inside a clip to split it.", "info");
  }
  function removeSelected() {
    if (!sel || selTrack?.locked) return;
    commit(T.removeClips(tlRef.current, [sel.id]));
    setSelected(null);
  }
  function duplicateSelected() {
    if (!sel) return;
    const [next, id] = T.duplicate(tlRef.current, sel.id, selAsset);
    if (id) {
      commit(next);
      setSelected(id);
    }
  }
  function trackFlag(id, flag) {
    const cur = tlRef.current;
    commit({ ...cur, tracks: cur.tracks.map((t) => (t.id === id ? { ...t, [flag]: !t[flag] } : t)) });
  }
  function newTrack(kind) {
    const [next, t] = T.addTrack(tlRef.current, kind);
    if (!t) return notify(`A free edit has up to ${T.MAX_TRACKS} tracks.`, "error");
    commit(next);
  }
  function dropTrack(id) {
    const cur = tlRef.current;
    const t = T.trackOf(cur, id);
    const n = cur.clips.filter((c) => c.track === id).length;
    if (cur.tracks.filter((x) => x.kind === t.kind).length <= 1 && t.kind === "video") return notify("A free edit keeps at least one video track.", "info");
    if (n && !window.confirm(`Delete “${t.name}” and its ${n} clip${n > 1 ? "s" : ""}?`)) return;
    commit(T.removeTrack(cur, id));
  }

  async function upload(files, at = null, trackId = null) {
    files = [...(files || [])].filter(Boolean);
    if (!files.length) return;
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    setUploading(0);
    try {
      await save();
      const before = new Set(project.assets.map((a) => a.id));
      const p = await api(`/api/projects/${project.id}/upload`, "POST", form, (x) => setUploading(Math.round(x * 100)));
      setProject(p);
      onReplace?.(p);
      const added = p.assets.filter((a) => !before.has(a.id));
      notify(`${added.length} file${added.length === 1 ? "" : "s"} imported.`);
      if (at !== null) {
        let cur = tlRef.current, t = at;
        for (const a of added) {
          const r = T.addMedia(cur, a, t, trackId);
          if (r) {
            cur = r.tl;
            t = T.clipEnd(r.clip);
          }
        }
        commit(cur);
      }
    } catch (e) {
      notify(e.message || String(e), "error");
    } finally {
      setUploading(null);
    }
  }

  async function deleteAsset(a) {
    const used = tl.clips.filter((c) => c.asset_id === a.id).length;
    if (!window.confirm(`Remove “${a.name}” from this project?${used ? ` Its ${used} clip${used > 1 ? "s" : ""} on the timeline go too.` : ""}`)) return;
    try {
      await save();
      const p = await api(`/api/projects/${project.id}/assets/${a.id}`, "DELETE");
      rev.current += 1;
      setProject(p);
      setTl(p.timeline);
      onReplace?.(p);
      if (sel?.asset_id === a.id) setSelected(null);
    } catch (e) {
      notify(e.message || String(e), "error");
    }
  }

  // ------------------------------------------------------------ keyboard
  useEffect(() => {
    const onKey = (e) => {
      if (isTyping(e.target)) return;
      // the guided Edit page stays mounted (hidden) under this one: its shortcuts (undo, play,
      // save…) must not run too, so this page takes every key first and keeps it
      e.stopPropagation();
      const t = e.target;
      // a focused slider, checkbox or radio keeps its own keys (arrows, Home, End, Space)
      if (t?.tagName === "INPUT" && ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End", "PageUp", "PageDown", " "].includes(e.key)) return;
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key.toLowerCase() === "s") {
        e.preventDefault();
        save();
      } else if (e.code === "Space") {
        e.preventDefault();
        setPlaying((p) => !p);
      } else if (mod && e.key.toLowerCase() === "z") {
        e.preventDefault();
        history(e.shiftKey ? "redo" : "undo");
      } else if (mod && e.key.toLowerCase() === "y") {
        e.preventDefault();
        history("redo");
      } else if (mod && e.key.toLowerCase() === "d") {
        e.preventDefault();
        duplicateSelected();
      } else if (!mod && e.key.toLowerCase() === "s") {
        e.preventDefault();
        splitNow();
      } else if (e.key === "Delete" || e.key === "Backspace") {
        e.preventDefault();
        removeSelected();
      } else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        setPlaying(false);
        seek(time + (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 1 : 1 / T.FPS));
      } else if (e.key === "Home") seek(0);
      else if (e.key === "End") seek(total);
      else if (e.key === "Escape") setSelected(null);
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  // ------------------------------------------------------------ page
  const saveLabel = { saved: "Saved", saving: "Saving…", pending: "Saving…", error: "Not saved" }[saveState];
  const undoName = project.history?.undo?.slice(-1)[0];
  const redoName = project.history?.redo?.slice(-1)[0];
  return (
    <div className="fe" role="main" aria-label="Free edit">
      <header className="fe-top">
        <button className="fe-iconbtn" onClick={async () => { await save(); setPlaying(false); onHome(); }} title="Home" aria-label="Home">
          <ArrowLeft size={16} />
        </button>
        <span className="fe-badge">FREE EDIT</span>
        <input className="fe-title" aria-label="Project title" defaultValue={project.title} key={project.id}
          onBlur={(e) => e.target.value.trim() && e.target.value !== project.title && patchProject({ title: e.target.value.trim() })}
          onKeyDown={(e) => e.key === "Enter" && e.target.blur()} maxLength={180} />
        <span className={`fe-save ${saveState}`}>{saveLabel}</span>
        <div className="fe-top-mid">
          <button className="fe-iconbtn" disabled={!undoName} onClick={() => history("undo")} title={undoName ? `Undo: ${undoName} (Ctrl+Z)` : "Nothing to undo"} aria-label="Undo"><Undo2 size={15} /></button>
          <button className="fe-iconbtn" disabled={!redoName} onClick={() => history("redo")} title={redoName ? `Redo: ${redoName} (Ctrl+Shift+Z)` : "Nothing to redo"} aria-label="Redo"><Redo2 size={15} /></button>
        </div>
        <div className="fe-top-right">
          <span className="fe-version">v{version}</span>
          <button className="fe-export" onClick={async () => { await save(); setPlaying(false); setExporting(true); }} disabled={!total}>
            <Download size={15} /> Export
          </button>
        </div>
      </header>

      <div className="fe-body">
        <aside className="fe-left">
          <nav className="fe-tabs" role="tablist">
            {[["media", "Media", Film], ["audio", "Audio", Music], ["text", "Text", Type]].map(([id, label, Icon]) => (
              <button key={id} role="tab" aria-selected={panel === id} className={panel === id ? "on" : ""} onClick={() => setPanel(id)}>
                <Icon size={16} />
                <span>{label}</span>
              </button>
            ))}
          </nav>
          <div className="fe-panel">
            {panel === "text" ? (
              <TextPresets onAdd={addTextClip} />
            ) : (
              <MediaBin
                kind={panel}
                assets={project.assets || []}
                used={tl.clips}
                uploading={uploading}
                onUpload={(f) => upload(f)}
                onAdd={(a) => addAsset(a)}
                onDelete={deleteAsset}
              />
            )}
          </div>
        </aside>

        <section className="fe-center">
          <Monitor
            tl={tl}
            time={time}
            playing={playing}
            assets={assets}
            project={project}
            canvas={canvas}
            selected={sel}
            bypass={bypass}
            dims={dims}
            onDims={(id, wh) => setDims((d) => (d[id] && d[id][0] === wh[0] && d[id][1] === wh[1] ? d : { ...d, [id]: wh }))}
            onSelect={(id) => setSelected(id)}
            onTransform={(id, patch, live) => setTransform(id, patch, live)}
            onCommit={() => commit(tlRef.current)}
          />
          <div className="fe-transport">
            <span className="fe-time"><b>{T.clock(time, true)}</b> / {T.clock(total, true)}</span>
            <div className="fe-transport-mid">
              <button className="fe-iconbtn" onClick={() => seek(0)} aria-label="To the start" title="To the start (Home)"><SkipBack size={15} /></button>
              <button className="fe-play" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause" : "Play"} title="Play / pause (Space)" disabled={!total}>
                {playing ? <Pause size={18} /> : <Play size={18} />}
              </button>
              <button className="fe-iconbtn" onClick={() => seek(total)} aria-label="To the end" title="To the end (End)"><SkipForward size={15} /></button>
            </div>
            <select className="fe-aspect" aria-label="Format" value={project.aspect || "16:9"} onChange={(e) => { setProject((p) => ({ ...p, aspect: e.target.value })); patchProject({ aspect: e.target.value }); }}>
              {Object.entries(FX.formats).map(([k, f]) => <option key={k} value={k}>{f.label || k}</option>)}
            </select>
          </div>
        </section>

        <aside className="fe-right">
          {sel ? (
            <Inspector
              key={sel.id}
              clip={sel}
              asset={selAsset}
              track={selTrack}
              tab={inspector}
              setTab={setInspector}
              project={project}
              tl={tl}
              time={time}
              api={api}
              notify={notify}
              bypass={bypass}
              setBypass={setBypass}
              onClip={(patch, live) => updateClip(sel.id, patch, live)}
              onTransform={(patch, live) => setTransform(sel.id, patch, live)}
              onClips={(clips) => commit({ ...tlRef.current, clips })}
              onProject={(ch) => { setProject((p) => ({ ...p, ...ch })); patchProject(ch); }}
              onProjectReplace={(p) => { setProject(p); onReplace?.(p); }}
              onClose={() => setSelected(null)}
            />
          ) : (
            <ProjectPanel
              project={project}
              tl={tl}
              api={api}
              notify={notify}
              bypass={bypass}
              setBypass={setBypass}
              onTimeline={(next) => commit(next)}
              onProject={(ch) => { setProject((p) => ({ ...p, ...ch })); patchProject(ch); }}
              onProjectReplace={(p) => { setProject(p); onReplace?.(p); }}
            />
          )}
        </aside>
      </div>

      <Timeline
        tl={tl}
        assets={assets}
        time={time}
        total={total}
        pps={pps}
        setPps={setPps}
        snapOn={snapOn}
        setSnapOn={setSnapOn}
        selected={selected}
        onSelect={setSelected}
        onSeek={(t) => { setPlaying(false); seek(t); }}
        onChange={commit}
        onSplit={splitNow}
        onDelete={removeSelected}
        onDuplicate={duplicateSelected}
        onTrackFlag={trackFlag}
        onNewTrack={newTrack}
        onDropTrack={dropTrack}
        onDropAsset={(id, at, trackId) => addAsset(assets[id], at, trackId)}
        onDropFiles={(files, at, trackId) => upload(files, at, trackId)}
        canSplit={!!total}
      />

      {exporting && (
        <ExportDialog project={project} api={api} total={total} notify={notify}
          onProject={(p) => { setProject(p); onReplace?.(p); }} onClose={() => setExporting(false)} />
      )}
    </div>
  );
}

// ================================================================ media bin

function MediaBin({ kind, assets, used, uploading, onUpload, onAdd, onDelete }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const list = assets.filter((a) => (kind === "audio" ? a.kind === "audio" : a.kind === "image" || a.kind === "video"));
  const count = useMemo(() => {
    const m = {};
    for (const c of used) m[c.asset_id] = (m[c.asset_id] || 0) + 1;
    return m;
  }, [used]);
  return (
    <div
      className={`fe-bin ${over ? "over" : ""}`}
      onDragOver={(e) => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); setOver(true); } }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); onUpload(e.dataTransfer.files); }}
    >
      <button className="fe-import" onClick={() => input.current?.click()} disabled={uploading !== null}>
        <Upload size={16} />
        <span>{uploading !== null ? `Importing… ${uploading}%` : kind === "audio" ? "Import sound" : "Import"}</span>
      </button>
      <input ref={input} type="file" multiple hidden
        accept={kind === "audio" ? "audio/*,.mp3,.wav,.m4a,.aac,.ogg,.flac" : "video/*,image/*,audio/*,.mov,.mkv,.webm"}
        onChange={(e) => { onUpload(e.target.files); e.target.value = ""; }} />
      <p className="fe-hint">{kind === "audio" ? "Music, voice and sound effects. Drag onto an audio track, or click +." : "Drop files here or click Import. Drag onto the timeline, or click + to add at the playhead."}</p>
      {list.length === 0 ? (
        <div className="fe-empty">{kind === "audio" ? <Music size={26} /> : <Film size={26} />}<span>Nothing imported yet</span></div>
      ) : (
        <div className={`fe-grid ${kind === "audio" ? "rows" : ""}`}>
          {list.map((a) => (
            <div key={a.id} className="fe-asset" draggable title={a.name}
              onDragStart={(e) => { e.dataTransfer.setData("application/x-casefile-asset", a.id); e.dataTransfer.effectAllowed = "copy"; }}
              onDoubleClick={() => onAdd(a)}>
              <div className="fe-thumb" style={{ backgroundImage: a.thumbnail || a.kind === "image" ? `url("${a.thumbnail || a.url}")` : undefined }}>
                {a.kind === "audio" && <Wave peaks={a.waveform} />}
                <span className="fe-kind">{a.kind === "image" ? <ImageIcon size={11} /> : a.kind === "video" ? <Film size={11} /> : <Music size={11} />}</span>
                {a.duration > 0 && <span className="fe-dur">{T.clock(a.duration)}</span>}
                {count[a.id] > 0 && <span className="fe-used" title="Clips of this file on the timeline">{count[a.id]}</span>}
                <button className="fe-add" onClick={() => onAdd(a)} aria-label={`Add ${a.name} at the playhead`} title="Add at the playhead"><Plus size={14} /></button>
                <button className="fe-del" onClick={() => onDelete(a)} aria-label={`Remove ${a.name}`} title="Remove from the project"><X size={12} /></button>
              </div>
              <span className="fe-name">{a.name}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function Wave({ peaks, className = "fe-wave" }) {
  if (!Array.isArray(peaks) || !peaks.length) return null;
  const max = Math.max(...peaks, 0.001);
  const d = peaks.map((v, i) => `M${i + 0.5} ${50 - (v / max) * 46}V${50 + (v / max) * 46}`).join("");
  return (
    <svg className={className} viewBox={`0 0 ${peaks.length} 100`} preserveAspectRatio="none" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}

const TEXT_PRESETS = [
  { name: "Plain", text: "Your text", style: {} },
  { name: "Title", text: "TITLE", style: { font: "inter-black", size: 0.14 }, transform: { y: 0 } },
  { name: "Lower third", text: "Name\nRole", style: { font: "inter", size: 0.05, bg: "#000000", bg_opacity: 0.65, align: "left" }, transform: { x: -0.3, y: 0.32 } },
  { name: "Outline", text: "Your text", style: { font: "poppins", size: 0.09, stroke: "#000000" } },
  { name: "Boxed", text: "Your text", style: { font: "inter", size: 0.07, color: "#111111", bg: "#ffd60a", bg_opacity: 1 } },
  { name: "Typewriter", text: "Your text", style: { font: "mono", size: 0.06 } },
];

function TextPresets({ onAdd }) {
  return (
    <div className="fe-bin">
      <p className="fe-hint">Click a style to add text at the playhead, on the top layer. Edit it on the right.</p>
      <div className="fe-grid">
        {TEXT_PRESETS.map((p) => (
          <button key={p.name} className="fe-textpreset" onClick={() => onAdd(p)} title={`Add “${p.name}” text`}>
            <span className="fe-textpreset-sample" style={textCss(p.style, 0.22)}>{p.name === "Lower third" ? "Name" : "Aa"}</span>
            <span className="fe-name">{p.name}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

/** CSS for a text clip's style (font size in container-height units of the frame). */
function textCss(style, sizeOverride = null, scale = 1) {
  const s = { ...T.TEXT_STYLE, ...(style || {}) };
  const size = sizeOverride ?? s.size * scale;
  return {
    fontFamily: `"cf-${s.font}", "DM Sans", sans-serif`,
    fontSize: sizeOverride ? `${size * 100}px` : `${size * 100}cqh`,
    color: s.color,
    background: s.bg ? hexA(s.bg, s.bg_opacity) : "transparent",
    WebkitTextStroke: s.stroke ? `0.12em ${s.stroke}` : undefined,
    paintOrder: "stroke fill",
    textAlign: s.align,
    lineHeight: 1.2,
    padding: "0.25em",
    borderRadius: "0.18em",
    whiteSpace: "pre",
  };
}

// ================================================================ the monitor

function Monitor({ tl, time, playing, assets, project, canvas, selected, bypass, dims, onDims, onSelect, onTransform, onCommit }) {
  const box = useRef(null);
  const [size, setSize] = useState([640, 360]);
  useEffect(() => {
    const el = box.current;
    if (!el) return undefined;
    const fit = () => {
      const r = el.getBoundingClientRect();
      const ar = canvas[0] / canvas[1];
      let w = r.width - 24, h = w / ar;
      if (h > r.height - 24) {
        h = r.height - 24;
        w = h * ar;
      }
      setSize([Math.max(80, w), Math.max(45, h)]);
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, [canvas[0], canvas[1]]);

  const shown = T.picturesAt(tl, time);
  const order = new Map(shown.map((c, i) => [c.id, i]));
  // media elements: the clips on screen now and those starting within 2.5 s (preloaded, paused)
  const near = tl.clips.filter((c) => c.type !== "text" && time >= c.start - 2.5 && time < T.clipEnd(c) + 0.2);
  const look = LOOKS.find((l) => l.id === project.look);
  const lookCss = look && look.css && look.css !== "none" ? look.css : "";
  const mutedTracks = new Set(tl.tracks.filter((t) => t.muted).map((t) => t.id));
  const hiddenTracks = new Set(tl.tracks.filter((t) => t.hidden).map((t) => t.id));
  const filters = [];

  const drag = useRef(null);
  function startMove(e, clip, mode) {
    e.stopPropagation();
    onSelect(clip.id);
    if (T.trackOf(tl, clip.track)?.locked) return;
    const tr = { ...T.TRANSFORM, ...(clip.transform || {}) };
    const rect = e.currentTarget.closest(".fe-canvas").getBoundingClientRect();
    const cx = rect.left + rect.width * (0.5 + tr.x), cy = rect.top + rect.height * (0.5 + tr.y);
    drag.current = { mode, id: clip.id, x0: e.clientX, y0: e.clientY, tr, rect, d0: Math.hypot(e.clientX - cx, e.clientY - cy) || 1, cx, cy, moved: false };
    e.currentTarget.setPointerCapture?.(e.pointerId);
  }
  function onMove(e) {
    const d = drag.current;
    if (!d) return;
    d.moved = true;
    if (d.mode === "move") {
      let x = d.tr.x + (e.clientX - d.x0) / d.rect.width, y = d.tr.y + (e.clientY - d.y0) / d.rect.height;
      if (Math.abs(x) < 0.012) x = 0; // snap to the centre lines
      if (Math.abs(y) < 0.012) y = 0;
      onTransform(d.id, { x: +x.toFixed(4), y: +y.toFixed(4) }, true);
    } else {
      const k = Math.hypot(e.clientX - d.cx, e.clientY - d.cy) / d.d0;
      onTransform(d.id, { scale: +Math.min(5, Math.max(0.05, d.tr.scale * k)).toFixed(4) }, true);
    }
  }
  function onUp() {
    if (drag.current?.moved) onCommit();
    drag.current = null;
  }

  return (
    <div className="fe-monitor" ref={box} onPointerDown={() => onSelect(null)}>
      <div className="fe-canvas" style={{ width: size[0], height: size[1], background: tl.background || "#000" }}
        onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp}>
        {near.map((c) => {
          const a = assets[c.asset_id];
          if (!a || a.kind === "image") return null;
          const track = T.trackOf(tl, c.track);
          const active = time >= c.start && time < T.clipEnd(c);
          const asPicture = track?.kind === "video" && a.kind === "video";
          const visible = active && asPicture && !hiddenTracks.has(c.track);
          const heard = !c.muted && !mutedTracks.has(c.track) && T.hasSound(a);
          let style = { display: "none" };
          if (asPicture) {
            const b = T.boxFor(c, dims[a.id] || [a.width, a.height], canvas);
            const [el, css] = gradeFilterFor(project, c, bypass);
            if (el) filters.push(<React.Fragment key={c.id}>{el}</React.Fragment>);
            style = layerStyle(c, b, time, order.get(c.id) ?? 0, [lookCss, css].filter(Boolean).join(" "), visible);
          }
          return (
            <MediaEl key={c.id} clip={c} asset={a} time={time} playing={playing} active={active} heard={heard} video={asPicture}
              style={style} onDims={onDims} onPointerDown={visible ? (e) => startMove(e, c, "move") : undefined} />
          );
        })}
        {shown.map((c) => {
          if (c.type === "text") {
            const tr = { ...T.TRANSFORM, ...(c.transform || {}) };
            return (
              <div key={c.id} className="fe-layer fe-textlayer" onPointerDown={(e) => startMove(e, c, "move")}
                style={{ left: pct(0.5 + tr.x), top: pct(0.5 + tr.y), zIndex: order.get(c.id), opacity: T.opacityAt(c, time),
                  transform: `translate(-50%, -50%) rotate(${tr.rotation}deg)`, ...textCss(c.style, null, tr.scale) }}>
                {c.text}
              </div>
            );
          }
          const a = assets[c.asset_id];
          if (!a || a.kind !== "image") return null;
          const b = T.boxFor(c, dims[a.id] || [a.width, a.height], canvas);
          const [el, css] = gradeFilterFor(project, c, bypass);
          if (el) filters.push(<React.Fragment key={c.id}>{el}</React.Fragment>);
          return (
            <img key={c.id} className="fe-layer" src={a.url} alt="" draggable={false}
              onLoad={(e) => onDims(a.id, [e.target.naturalWidth, e.target.naturalHeight])}
              onPointerDown={(e) => startMove(e, c, "move")}
              style={layerStyle(c, b, time, order.get(c.id), [lookCss, css].filter(Boolean).join(" "), true)} />
          );
        })}
        {selected && shown.some((c) => c.id === selected.id) && (
          <SelectionBox clip={selected} asset={assets[selected.asset_id]} canvas={canvas} dims={dims} size={size}
            onScale={(e) => startMove(e, selected, "scale")} />
        )}
        {!tl.clips.length && <div className="fe-canvas-empty">Import media on the left, then drag it onto the timeline</div>}
        <div style={{ position: "absolute", width: 0, height: 0 }}>{filters}</div>
      </div>
    </div>
  );
}

function layerStyle(c, b, time, z, filter, visible) {
  const tr = { ...T.TRANSFORM, ...(c.transform || {}) };
  return {
    left: pct(b.cx), top: pct(b.cy), width: `${b.width * 100}%`, height: `${b.height * 100}%`,
    transform: `translate(-50%, -50%) rotate(${tr.rotation}deg) scale(${tr.flip_h ? -1 : 1}, ${tr.flip_v ? -1 : 1})`,
    opacity: T.opacityAt(c, time), zIndex: z, filter: filter || undefined, visibility: visible ? "visible" : "hidden",
  };
}

function SelectionBox({ clip, asset, canvas, dims, size, onScale }) {
  const tr = { ...T.TRANSFORM, ...(clip.transform || {}) };
  let style;
  if (clip.type === "text") {
    return null; // the text layer itself shows the outline (.fe-textlayer:hover / selected)
  }
  const b = T.boxFor(clip, dims[asset?.id] || [asset?.width, asset?.height], canvas);
  style = { left: pct(b.cx), top: pct(b.cy), width: `${b.width * 100}%`, height: `${b.height * 100}%`, transform: `translate(-50%, -50%) rotate(${tr.rotation}deg)` };
  return (
    <div className="fe-selbox" style={style}>
      {["nw", "ne", "sw", "se"].map((k) => <span key={k} className={`fe-handle ${k}`} onPointerDown={onScale} title="Drag to resize" />)}
    </div>
  );
}

/** A clip's <video> or <audio>, kept in step with the timeline clock. */
const MediaEl = memo(function MediaEl({ clip, asset, time, playing, active, heard, video, style, onDims, onPointerDown }) {
  const ref = useRef(null);
  const src = srcOf(asset);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const target = T.sourceTime(clip, Math.max(time, clip.start));
    const len = Number(asset.duration) || 0;
    const want = len ? Math.min(target, Math.max(0, len - 0.05)) : target;
    el.playbackRate = clip.speed || 1;
    el.volume = Math.min(1, Math.max(0, T.volumeAt(clip, time)));
    el.muted = !heard;
    if (playing && active) {
      if (Math.abs(el.currentTime - want) > 0.3 && !el.seeking) el.currentTime = want;
      if (el.paused) el.play().catch(() => {});
    } else {
      if (!el.paused) el.pause();
      if (Math.abs(el.currentTime - want) > 0.02 && !el.seeking) {
        try {
          el.currentTime = want;
        } catch {
          /* not loaded yet */
        }
      }
    }
  });
  if (!video) return <audio ref={ref} src={src} preload="auto" />;
  return (
    <video ref={ref} className="fe-layer" src={src} preload="auto" playsInline muted={!heard} style={style} onPointerDown={onPointerDown}
      onLoadedMetadata={(e) => e.target.videoWidth && onDims(asset.id, [e.target.videoWidth, e.target.videoHeight])} />
  );
});

// ================================================================ the timeline

function Timeline({ tl, assets, time, total, pps, setPps, snapOn, setSnapOn, selected, onSelect, onSeek, onChange, onSplit, onDelete, onDuplicate,
  onTrackFlag, onNewTrack, onDropTrack, onDropAsset, onDropFiles, canSplit }) {
  const scroller = useRef(null);
  const rows = useRef(null);
  const drag = useRef(null);
  const [ghost, setGhost] = useState(null); // the timeline while dragging (saved when the drag ends)
  const [dropAt, setDropAt] = useState(null);
  const view = ghost || tl;
  const length = Math.max(total + 10, 30);
  const width = length * pps;
  const tops = useMemo(() => {
    let y = 0;
    return view.tracks.map((t) => {
      const top = y;
      y += ROW_H[t.kind];
      return top;
    });
  }, [view.tracks]);
  const rowsHeight = view.tracks.reduce((h, t) => h + ROW_H[t.kind], 0);

  function trackAtY(clientY) {
    const r = rows.current.getBoundingClientRect();
    const y = clientY - r.top;
    let i = tops.findIndex((top, k) => y >= top && y < top + ROW_H[view.tracks[k].kind]);
    if (i < 0) i = y < 0 ? 0 : view.tracks.length - 1;
    return view.tracks[i];
  }
  const timeAtX = (clientX) => Math.max(0, (clientX - rows.current.getBoundingClientRect().left) / pps);

  function begin(e, clip, mode) {
    e.stopPropagation();
    if (e.button !== 0) return;
    onSelect(clip.id);
    if (T.trackOf(tl, clip.track)?.locked) return;
    drag.current = { mode, clip, x0: e.clientX, y0: e.clientY, moved: false, points: T.snapPoints(tl, clip.id, time) };
    e.currentTarget.setPointerCapture?.(e.pointerId);
  }
  function move(e) {
    const d = drag.current;
    if (!d) return;
    const dt = (e.clientX - d.x0) / pps;
    if (!d.moved && Math.abs(e.clientX - d.x0) < 3 && Math.abs(e.clientY - d.y0) < 3) return;
    d.moved = true;
    const tol = snapOn ? 8 / pps : 0;
    const c = d.clip;
    const asset = assets[c.asset_id];
    let next;
    if (d.mode === "move") {
      let start = Math.max(0, c.start + dt);
      if (snapOn) {
        const s1 = T.snap(start, d.points, tol), s2 = T.snap(start + c.dur, d.points, tol) - c.dur;
        start = Math.abs(s1 - start) <= Math.abs(s2 - start) || s2 < 0 ? s1 : s2;
      }
      const over = trackAtY(e.clientY);
      const trackId = over && T.fits(over, c, asset) && !over.locked ? over.id : c.track;
      next = { ...tl, clips: tl.clips.map((x) => (x.id === c.id ? { ...x, start: T.frame(start), track: trackId } : x)) };
      d.target = { start, trackId };
    } else {
      let moved = T.trim(c, d.mode, dt, asset);
      if (snapOn) {
        const edge = d.mode === "start" ? moved.start : T.clipEnd(moved);
        const s = T.snap(edge, d.points, tol);
        if (s !== edge) moved = T.trim(c, d.mode, d.mode === "start" ? s - c.start : s - T.clipEnd(c), asset);
      }
      next = { ...tl, clips: tl.clips.map((x) => (x.id === c.id ? moved : x)) };
    }
    setGhost(next);
  }
  function end() {
    const d = drag.current;
    drag.current = null;
    if (!d || !d.moved) return setGhost(null);
    if (d.mode === "move" && d.target) onChange(T.move(tl, d.clip.id, d.target.start, d.target.trackId, assets[d.clip.asset_id]));
    else if (ghost) onChange(ghost);
    setGhost(null);
  }

  function scrub(e) {
    if (e.button !== 0) return;
    onSelect(null);
    const go = (ev) => onSeek(timeAtX(ev.clientX));
    go(e);
    const up = () => {
      window.removeEventListener("pointermove", go);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", go);
    window.addEventListener("pointerup", up);
  }

  function onWheel(e) {
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    const el = scroller.current;
    const r = el.getBoundingClientRect();
    const at = (el.scrollLeft + e.clientX - r.left - HEAD_W) / pps;
    const next = Math.min(400, Math.max(4, pps * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
    setPps(next);
    requestAnimationFrame(() => { el.scrollLeft = at * next - (e.clientX - r.left - HEAD_W); });
  }
  useEffect(() => {
    const el = scroller.current;
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  });
  function fit() {
    const w = (scroller.current?.clientWidth || 800) - HEAD_W - 40;
    setPps(Math.min(400, Math.max(4, w / Math.max(5, total))));
    scroller.current.scrollLeft = 0;
  }
  // keep the playhead in view while playing
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const x = time * pps;
    const viewW = el.clientWidth - HEAD_W;
    if (x < el.scrollLeft || x > el.scrollLeft + viewW - 30) el.scrollLeft = Math.max(0, x - viewW * 0.25);
  }, [Math.floor((time * pps) / 200)]);

  function dragOver(e) {
    const types = e.dataTransfer.types;
    if (!types.includes("application/x-casefile-asset") && !types.includes("Files")) return;
    e.preventDefault();
    const t = trackAtY(e.clientY);
    setDropAt({ t: T.frame(timeAtX(e.clientX)), track: t?.id });
  }
  function drop(e) {
    e.preventDefault();
    const at = T.frame(timeAtX(e.clientX));
    const t = trackAtY(e.clientY);
    setDropAt(null);
    const id = e.dataTransfer.getData("application/x-casefile-asset");
    if (id) onDropAsset(id, at, t?.id);
    else if (e.dataTransfer.files?.length) onDropFiles(e.dataTransfer.files, at, t?.id);
  }

  const ticks = T.ticks(pps, 0, length);
  return (
    <section className="fe-timeline" aria-label="Timeline">
      <div className="fe-tl-tools">
        <button className="fe-iconbtn" onClick={onSplit} disabled={!canSplit} title="Split at the playhead (S)" aria-label="Split"><Scissors size={15} /></button>
        <button className="fe-iconbtn" onClick={onDelete} disabled={!selected} title="Delete the clip (Delete)" aria-label="Delete clip"><Trash2 size={15} /></button>
        <button className="fe-iconbtn" onClick={onDuplicate} disabled={!selected} title="Duplicate the clip (Ctrl+D)" aria-label="Duplicate clip"><Copy size={15} /></button>
        <span className="fe-sep" />
        <button className="fe-tl-add" onClick={() => onNewTrack("video")} title="Add a video layer (picture in picture, overlays, text)"><Layers size={13} /> Video track</button>
        <button className="fe-tl-add" onClick={() => onNewTrack("audio")} title="Add an audio track"><Music size={13} /> Audio track</button>
        <div className="fe-tl-right">
          <button className={`fe-iconbtn ${snapOn ? "on" : ""}`} aria-pressed={snapOn} onClick={() => setSnapOn(!snapOn)} title="Snap to clips and the playhead" aria-label="Snap"><Magnet size={15} /></button>
          <button className="fe-iconbtn" onClick={() => setPps(Math.max(4, pps / 1.4))} aria-label="Zoom out" title="Zoom out (Ctrl+wheel)"><Minus size={14} /></button>
          <input type="range" min="0" max="100" aria-label="Zoom" value={Math.round((Math.log(pps / 4) / Math.log(100)) * 100)} onChange={(e) => setPps(4 * Math.pow(100, e.target.value / 100))} />
          <button className="fe-iconbtn" onClick={() => setPps(Math.min(400, pps * 1.4))} aria-label="Zoom in" title="Zoom in (Ctrl+wheel)"><Plus size={14} /></button>
          <button className="fe-iconbtn" onClick={fit} aria-label="Fit the timeline" title="Fit the whole edit"><Maximize2 size={14} /></button>
        </div>
      </div>
      <div className="fe-tl-scroll" ref={scroller}>
        <div className="fe-tl-inner" style={{ width: width + HEAD_W }}>
          <div className="fe-ruler" style={{ height: RULER_H }}>
            <div className="fe-corner" style={{ width: HEAD_W }} />
            <div className="fe-ruler-ticks" style={{ width }} onPointerDown={scrub}>
              {ticks.map((k) => (
                <span key={k.t} className={k.major ? "major" : ""} style={{ left: k.t * pps }}>{k.major ? T.clock(k.t, k.t % 1 !== 0) : ""}</span>
              ))}
            </div>
          </div>
          <div className="fe-tracks">
            <div className="fe-heads" style={{ width: HEAD_W }}>
              {view.tracks.map((t) => (
                <div key={t.id} className={`fe-head ${t.kind}`} style={{ height: ROW_H[t.kind] }}>
                  <span className="fe-head-name" title={t.name}>{t.kind === "audio" ? <Music size={12} /> : <Film size={12} />}{t.name}</span>
                  <span className="fe-head-btns">
                    {t.kind === "video" && (
                      <button onClick={() => onTrackFlag(t.id, "hidden")} aria-label={t.hidden ? "Show track" : "Hide track"} title={t.hidden ? "Show" : "Hide"}>{t.hidden ? <EyeOff size={12} /> : <Eye size={12} />}</button>
                    )}
                    <button onClick={() => onTrackFlag(t.id, "muted")} aria-label={t.muted ? "Unmute track" : "Mute track"} title={t.muted ? "Unmute" : "Mute"}>{t.muted ? <VolumeX size={12} /> : <Volume2 size={12} />}</button>
                    <button onClick={() => onTrackFlag(t.id, "locked")} aria-label={t.locked ? "Unlock track" : "Lock track"} title={t.locked ? "Unlock" : "Lock"}>{t.locked ? <Lock size={12} /> : <Unlock size={12} />}</button>
                    <button onClick={() => onDropTrack(t.id)} aria-label="Delete track" title="Delete track"><Trash2 size={12} /></button>
                  </span>
                </div>
              ))}
            </div>
            <div className="fe-rows" ref={rows} style={{ width, height: rowsHeight }} onPointerDown={scrub}
              onPointerMove={move} onPointerUp={end} onPointerCancel={end}
              onDragOver={dragOver} onDragLeave={() => setDropAt(null)} onDrop={drop}>
              {view.tracks.map((t, i) => (
                <div key={t.id} className={`fe-row ${t.kind} ${t.locked ? "locked" : ""} ${dropAt?.track === t.id ? "drop" : ""}`} style={{ top: tops[i], height: ROW_H[t.kind] }} />
              ))}
              {view.clips.map((c) => {
                const i = view.tracks.findIndex((t) => t.id === c.track);
                if (i < 0) return null;
                return (
                  <ClipBlock key={c.id} clip={c} asset={assets[c.asset_id]} track={view.tracks[i]} top={tops[i]} pps={pps}
                    selected={selected === c.id} onBegin={begin} />
                );
              })}
              {dropAt && <div className="fe-dropline" style={{ left: dropAt.t * pps }} />}
              <div className="fe-playhead" style={{ left: time * pps, height: rowsHeight + RULER_H, top: -RULER_H }} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

const ClipBlock = memo(function ClipBlock({ clip, asset, track, top, pps, selected, onBegin }) {
  const w = Math.max(3, clip.dur * pps);
  const kind = clip.type === "text" ? "text" : track.kind === "audio" ? "audio" : asset?.kind === "image" ? "image" : "video";
  const name = clip.type === "text" ? clip.text.split("\n")[0] || "Text" : asset?.name || "Missing media";
  const len = T.mediaLength(asset);
  const peaks = Array.isArray(asset?.waveform) && len ? asset.waveform : null;
  let wave = null;
  if (peaks && (kind === "audio" || kind === "video")) {
    const a = Math.floor(((clip.in || 0) / len) * peaks.length), b = Math.ceil((((clip.in || 0) + clip.dur * (clip.speed || 1)) / len) * peaks.length);
    wave = peaks.slice(a, Math.max(a + 1, b));
  }
  return (
    <div className={`fe-clip ${kind} ${selected ? "sel" : ""} ${track.hidden ? "dim" : ""}`}
      style={{ left: clip.start * pps, width: w, top: top + 3, height: ROW_H[track.kind] - 6,
        backgroundImage: kind === "video" || kind === "image" ? `url("${asset?.thumbnail || asset?.url}")` : undefined }}
      onPointerDown={(e) => onBegin(e, clip, "move")} title={`${name} · ${T.clock(clip.dur, true)}${clip.speed && clip.speed !== 1 ? ` · ${clip.speed}x` : ""}`}>
      {wave && <Wave peaks={wave} className={`fe-clipwave ${kind}`} />}
      <span className="fe-clip-label">
        {kind === "text" ? <Type size={11} /> : null}
        {name}
        {clip.speed && clip.speed !== 1 ? <em>{clip.speed}x</em> : null}
        {clip.muted ? <VolumeX size={10} /> : null}
      </span>
      {(clip.pic_in > 0 || clip.fade_in > 0) && <span className="fe-fade in" style={{ width: Math.min(w / 2, (clip.pic_in || clip.fade_in) * pps) }} />}
      {(clip.pic_out > 0 || clip.fade_out > 0) && <span className="fe-fade out" style={{ width: Math.min(w / 2, (clip.pic_out || clip.fade_out) * pps) }} />}
      <span className="fe-trim l" onPointerDown={(e) => onBegin(e, clip, "start")} title="Drag to trim the start" />
      <span className="fe-trim r" onPointerDown={(e) => onBegin(e, clip, "end")} title="Drag to trim the end" />
    </div>
  );
});

// ================================================================ the inspector

function Slider({ label, value, min, max, step = 0.01, onChange, onDone, format = (v) => v, reset }) {
  return (
    <label className="fe-slider" onDoubleClick={() => reset !== undefined && onDone(reset)} title={reset !== undefined ? "Double-click to reset" : undefined}>
      <span>{label}<b>{format(value)}</b></span>
      <input type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        onPointerUp={(e) => onDone(Number(e.target.value))} onKeyUp={(e) => onDone(Number(e.target.value))} />
    </label>
  );
}

function Inspector({ clip, asset, track, tab, setTab, project, tl, time, api, notify, bypass, setBypass, onClip, onTransform, onClips, onProject, onProjectReplace, onClose }) {
  const isText = clip.type === "text";
  const picture = track?.kind === "video";
  const sound = !isText && T.hasSound(asset);
  const tabs = [
    picture && ["video", isText ? "Position" : "Video", SlidersHorizontal],
    isText && ["text", "Text", Type],
    sound && ["audio", "Audio", Volume2],
    !isText && asset?.kind !== "image" && ["speed", "Speed", Gauge],
    picture && !isText && ["colour", "Colour", Palette],
  ].filter(Boolean);
  const current = tabs.some((t) => t[0] === tab) ? tab : tabs[0]?.[0];
  const tr = { ...T.TRANSFORM, ...(clip.transform || {}) };
  const live = (patch) => onTransform(patch, true);
  const done = (patch) => onTransform(patch, false);
  const name = isText ? "Text" : asset?.name || "Clip";
  return (
    <div className="fe-insp">
      <div className="fe-insp-head">
        <span title={name}>{name}</span>
        <button className="fe-iconbtn" onClick={onClose} aria-label="Close" title="Deselect (Esc)"><X size={14} /></button>
      </div>
      <nav className="fe-insp-tabs" role="tablist">
        {tabs.map(([id, label, Icon]) => (
          <button key={id} role="tab" aria-selected={current === id} className={current === id ? "on" : ""} onClick={() => setTab(id)}><Icon size={13} />{label}</button>
        ))}
      </nav>
      <div className="fe-insp-body">
        <p className="fe-meta">
          {T.clock(clip.start, true)} → {T.clock(T.clipEnd(clip), true)} · {clip.dur.toFixed(2)} s{track ? ` · ${track.name}` : ""}
        </p>
        {current === "video" && (
          <>
            {!isText && (
              <div className="fe-seg" role="group" aria-label="Fit">
                {[["contain", "Fit"], ["cover", "Fill"]].map(([v, l]) => (
                  <button key={v} aria-pressed={tr.fit === v} onClick={() => done({ fit: v })}>{l}</button>
                ))}
              </div>
            )}
            <Slider label="Scale" value={tr.scale} min={0.05} max={isText ? 4 : 5} onChange={(v) => live({ scale: v })} onDone={(v) => done({ scale: v })} format={pct} reset={1} />
            <Slider label="Position X" value={tr.x} min={-1} max={1} step={0.005} onChange={(v) => live({ x: v })} onDone={(v) => done({ x: v })} format={(v) => (v * 100).toFixed(0)} reset={0} />
            <Slider label="Position Y" value={tr.y} min={-1} max={1} step={0.005} onChange={(v) => live({ y: v })} onDone={(v) => done({ y: v })} format={(v) => (v * 100).toFixed(0)} reset={0} />
            <Slider label="Rotation" value={tr.rotation} min={-180} max={180} step={1} onChange={(v) => live({ rotation: v })} onDone={(v) => done({ rotation: v })} format={(v) => `${v}°`} reset={0} />
            <Slider label="Opacity" value={tr.opacity} min={0} max={1} onChange={(v) => live({ opacity: v })} onDone={(v) => done({ opacity: v })} format={pct} reset={1} />
            {!isText && (
              <div className="fe-row-btns">
                <button aria-pressed={tr.flip_h} onClick={() => done({ flip_h: !tr.flip_h })}><FlipHorizontal size={14} /> Flip</button>
                <button aria-pressed={tr.flip_v} onClick={() => done({ flip_v: !tr.flip_v })}><FlipVertical size={14} /> Flip</button>
                <button onClick={() => done({ ...T.TRANSFORM })}><RotateCcw size={14} /> Reset</button>
              </div>
            )}
            <div className="fe-group-title">Fade the picture</div>
            <Slider label="Fade in" value={clip.pic_in || 0} min={0} max={Math.min(10, clip.dur)} step={0.05} onChange={(v) => onClip({ pic_in: v }, true)} onDone={(v) => onClip({ pic_in: v })} format={(v) => `${v.toFixed(2)} s`} reset={0} />
            <Slider label="Fade out" value={clip.pic_out || 0} min={0} max={Math.min(10, clip.dur)} step={0.05} onChange={(v) => onClip({ pic_out: v }, true)} onDone={(v) => onClip({ pic_out: v })} format={(v) => `${v.toFixed(2)} s`} reset={0} />
          </>
        )}
        {current === "text" && <TextEditor clip={clip} onClip={onClip} />}
        {current === "audio" && (
          <>
            <Slider label="Volume" value={clip.volume ?? 1} min={0} max={2} onChange={(v) => onClip({ volume: v }, true)} onDone={(v) => onClip({ volume: v })} format={pct} reset={1} />
            {(clip.volume ?? 1) > 1 && <p className="fe-note">Above 100% plays at 100% here; the export is louder.</p>}
            <Slider label="Fade in" value={clip.fade_in || 0} min={0} max={Math.min(10, clip.dur)} step={0.05} onChange={(v) => onClip({ fade_in: v }, true)} onDone={(v) => onClip({ fade_in: v })} format={(v) => `${v.toFixed(2)} s`} reset={0} />
            <Slider label="Fade out" value={clip.fade_out || 0} min={0} max={Math.min(10, clip.dur)} step={0.05} onChange={(v) => onClip({ fade_out: v }, true)} onDone={(v) => onClip({ fade_out: v })} format={(v) => `${v.toFixed(2)} s`} reset={0} />
            <label className="fe-check"><input type="checkbox" checked={!!clip.muted} onChange={(e) => onClip({ muted: e.target.checked })} /> Mute this clip</label>
          </>
        )}
        {current === "speed" && (
          <>
            <Slider label="Speed" value={clip.speed || 1} min={0.25} max={4} step={0.05} onChange={() => {}} onDone={(v) => onClip((c) => T.setSpeed(c, v, asset))} format={(v) => `${v}x`} reset={1} />
            <div className="fe-row-btns">
              {[0.5, 1, 1.5, 2, 3].map((v) => (
                <button key={v} aria-pressed={(clip.speed || 1) === v} onClick={() => onClip((c) => T.setSpeed(c, v, asset))}>{v}x</button>
              ))}
            </div>
            <p className="fe-note">The clip keeps the part of the file it plays: faster makes it shorter on the timeline. Sound keeps its pitch.</p>
          </>
        )}
        {current === "colour" && (
          <GradePanel
            project={project}
            scene={clip}
            scenes={tl.clips}
            onProject={onProject}
            onScenes={onClips}
            onProjectReplace={onProjectReplace}
            api={api}
            bypass={bypass}
            onBypass={setBypass}
            playheadInScene={Math.max(0, time - clip.start)}
            notify={notify}
            localScenes
            frameUrl={(t, g) => `/api/projects/${project.id}/clips/${clip.id}/frame.jpg?t=${t}&w=640&grade=${g}&_=${Date.now()}`}
          />
        )}
      </div>
    </div>
  );
}

function TextEditor({ clip, onClip }) {
  const s = { ...T.TEXT_STYLE, ...(clip.style || {}) };
  const setStyle = (patch, live = false) => onClip((c) => ({ style: { ...T.TEXT_STYLE, ...(c.style || {}), ...patch } }), live);
  return (
    <>
      <textarea className="fe-textarea" aria-label="Text" value={clip.text} rows={3} maxLength={500}
        onChange={(e) => onClip({ text: e.target.value }, true)} onBlur={(e) => onClip({ text: e.target.value })} />
      <label className="fe-field">Font
        <select value={s.font} onChange={(e) => setStyle({ font: e.target.value })}>
          {FONTS.map(([k, f]) => <option key={k} value={k}>{f.label}</option>)}
        </select>
      </label>
      <Slider label="Size" value={s.size} min={0.02} max={0.3} step={0.005} onChange={(v) => setStyle({ size: v }, true)} onDone={(v) => setStyle({ size: v })} format={(v) => (v * 100).toFixed(1)} reset={T.TEXT_STYLE.size} />
      <div className="fe-colors">
        <label>Colour<input type="color" value={s.color} onChange={(e) => setStyle({ color: e.target.value })} /></label>
        <label>Box<input type="color" value={s.bg || "#000000"} onChange={(e) => setStyle({ bg: e.target.value })} />
          <input type="checkbox" aria-label="Box behind the text" checked={!!s.bg} onChange={(e) => setStyle({ bg: e.target.checked ? s.bg || "#000000" : "" })} /></label>
        <label>Outline<input type="color" value={s.stroke || "#000000"} onChange={(e) => setStyle({ stroke: e.target.value })} />
          <input type="checkbox" aria-label="Outline" checked={!!s.stroke} onChange={(e) => setStyle({ stroke: e.target.checked ? s.stroke || "#000000" : "" })} /></label>
      </div>
      {s.bg && <Slider label="Box opacity" value={s.bg_opacity} min={0} max={1} onChange={(v) => setStyle({ bg_opacity: v }, true)} onDone={(v) => setStyle({ bg_opacity: v })} format={pct} reset={0.6} />}
      <div className="fe-seg" role="group" aria-label="Alignment">
        {["left", "center", "right"].map((v) => <button key={v} aria-pressed={s.align === v} onClick={() => setStyle({ align: v })}>{v[0].toUpperCase() + v.slice(1)}</button>)}
      </div>
    </>
  );
}

function ProjectPanel({ project, tl, api, notify, bypass, setBypass, onTimeline, onProject, onProjectReplace }) {
  const [tab, setTab] = useState("project");
  return (
    <div className="fe-insp">
      <div className="fe-insp-head"><span>Project</span></div>
      <nav className="fe-insp-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "project"} className={tab === "project" ? "on" : ""} onClick={() => setTab("project")}><SlidersHorizontal size={13} />Settings</button>
        <button role="tab" aria-selected={tab === "colour"} className={tab === "colour" ? "on" : ""} onClick={() => setTab("colour")}><Palette size={13} />Colour</button>
      </nav>
      <div className="fe-insp-body">
        {tab === "project" ? (
          <>
            <label className="fe-field">Background
              <span className="fe-inline"><input type="color" value={tl.background || "#000000"} onChange={(e) => onTimeline({ ...tl, background: e.target.value })} /> shows in gaps and around fitted clips</span>
            </label>
            <label className="fe-field">Look
              <select value={project.look || "natural"} onChange={(e) => onProject({ look: e.target.value })}>
                {LOOKS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
              </select>
            </label>
            <div className="fe-group-title">Shortcuts</div>
            <ul className="fe-keys">
              <li><kbd>Space</kbd> play / pause</li>
              <li><kbd>S</kbd> split at the playhead</li>
              <li><kbd>Delete</kbd> delete the clip</li>
              <li><kbd>Ctrl</kbd>+<kbd>D</kbd> duplicate</li>
              <li><kbd>Ctrl</kbd>+<kbd>Z</kbd> undo · <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Z</kbd> redo</li>
              <li><kbd>←</kbd> <kbd>→</kbd> one frame · with <kbd>Shift</kbd> one second</li>
              <li><kbd>Ctrl</kbd>+wheel zoom the timeline</li>
            </ul>
            <p className="fe-note">A free edit has no guide, script or sign-off: it exports exactly what is on the timeline. Drag clips anywhere; a clip dropped on a busy spot goes onto a free track.</p>
          </>
        ) : (
          <GradePanel project={project} scene={null} scenes={tl.clips} onProject={onProject} onScenes={(clips) => onTimeline({ ...tl, clips })}
            onProjectReplace={onProjectReplace} api={api} bypass={bypass} onBypass={setBypass} notify={notify} localScenes />
        )}
      </div>
    </div>
  );
}

// ================================================================ export

function ExportDialog({ project, api, total, notify, onProject, onClose }) {
  const [resolution, setResolution] = useState("1080p");
  const [fps, setFps] = useState(30);
  const [quality, setQuality] = useState("standard");
  const [job, setJob] = useState(null);
  const [done, setDone] = useState(null);
  const poll = useRef(0);
  useEffect(() => {
    // reopened while an export is still running: follow it again
    api(`/api/projects/${project.id}/jobs`)
      .then((jobs) => {
        const j = (jobs || []).find((x) => x.kind === "render" && ["running", "queued"].includes(x.status));
        if (j) watch(j.id);
      })
      .catch(() => {});
    return () => clearTimeout(poll.current);
  }, []);

  async function start() {
    try {
      setDone(null);
      const j = await api(`/api/projects/${project.id}/render`, "POST", { resolution, fps, quality, draft: false, captions: false });
      setJob({ id: j.job_id, status: "queued", progress: 0, message: "Queued" });
      watch(j.job_id);
    } catch (e) {
      notify(e.message || String(e), "error");
    }
  }
  async function watch(id) {
    try {
      const jobs = await api(`/api/projects/${project.id}/jobs`);
      const j = jobs.find((x) => x.id === id);
      setJob(j);
      if (j && ["running", "queued"].includes(j.status)) {
        poll.current = setTimeout(() => watch(id), 800);
        return;
      }
      if (j?.status === "done") {
        const p = await api(`/api/projects/${project.id}`);
        onProject(p);
        setDone(j.result);
      } else if (j?.status === "error") notify(j.message || "The export failed.", "error");
      else if (j?.status === "cancelled") {
        setJob(null);
        notify("Export cancelled.");
      }
    } catch (e) {
      notify(e.message || String(e), "error");
    }
  }
  const running = job && ["running", "queued"].includes(job.status);
  const exports = (project.exports || []).slice(0, 6);
  return (
    <div className="fe-modal-back" onPointerDown={(e) => e.target === e.currentTarget && !running && onClose()}>
      <div className="fe-modal" role="dialog" aria-label="Export">
        <div className="fe-modal-head">
          <b>Export</b>
          <button className="fe-iconbtn" onClick={onClose} aria-label="Close"><X size={15} /></button>
        </div>
        <div className="fe-modal-body">
          <p className="fe-meta">{T.clock(total, true)} · {project.aspect || "16:9"} · H.264 MP4 with AAC sound</p>
          <label className="fe-field">Resolution
            <select value={resolution} onChange={(e) => setResolution(e.target.value)} disabled={running}>
              {RESOLUTIONS.map((r) => <option key={r} value={r}>{r === "1440p" ? "1440p (2K)" : r === "2160p" ? "2160p (4K)" : r}</option>)}
            </select>
          </label>
          <label className="fe-field">Frame rate
            <select value={fps} onChange={(e) => setFps(Number(e.target.value))} disabled={running}>
              {FPS_CHOICES.map((f) => <option key={f} value={f}>{f} fps</option>)}
            </select>
          </label>
          <label className="fe-check"><input type="checkbox" checked={quality === "high"} disabled={running} onChange={(e) => setQuality(e.target.checked ? "high" : "standard")} /> High quality (larger file, about twice the encoding time)</label>
          {job && (
            <div className="fe-progress">
              <div className="fe-bar"><span style={{ width: `${job.progress || 0}%` }} /></div>
              <span>{job.message}</span>
            </div>
          )}
          {done && (
            <div className="fe-done">
              <video src={done.url} controls playsInline />
              <a className="fe-export" href={`/api/projects/${project.id}/exports/${done.id}/download`} download><Download size={15} /> Download MP4</a>
              {done.warnings?.length > 0 && <p className="fe-note">{done.warnings.join(" ")}</p>}
            </div>
          )}
          {!done && exports.length > 0 && (
            <div className="fe-past">
              <div className="fe-group-title">Earlier exports</div>
              {exports.map((x) => (
                <a key={x.id} href={`/api/projects/${project.id}/exports/${x.id}/download`} download>
                  {new Date(x.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })} · {x.resolution} · {T.clock(x.duration)}
                </a>
              ))}
            </div>
          )}
        </div>
        <div className="fe-modal-foot">
          {running ? (
            <button className="fe-btn" onClick={() => api(`/api/jobs/${job.id}/cancel`, "POST", {}).catch(() => {})}>Cancel</button>
          ) : (
            <button className="fe-export" onClick={start} disabled={!total}><Download size={15} /> {done ? "Export again" : "Export"}</button>
          )}
        </div>
      </div>
    </div>
  );
}
