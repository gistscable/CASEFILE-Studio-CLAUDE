import React, { useEffect, useMemo, useRef, useState } from "react";
import { SpeedVideo } from "./SpeedVideo.jsx";
import { splitWho } from "./effects.js";
import { AlertTriangle, CheckCircle2, Info, MessageSquareQuote, Play, Plus, Scissors, Trash2, Upload, X } from "lucide-react";

// v0.4.91 Soundbites on the Edit page. A soundbite is a clip that plays with its own sound inside
// the edit: at "narration stops at" the narration stops, the clip plays, and the narration
// continues from "continues from" (the narrator's words in between are skipped). The server builds
// them into the timeline (soundbites.py); this file is the lane on the timeline and the window
// where each soundbite is set.

// Times are shown and read exactly as typed (1:24.75 stays 1:24.75): never rounded.
export const showTime = (s) => {
  const v = Math.max(0, Number(s) || 0);
  const m = Math.floor(v / 60);
  const r = Math.round((v - m * 60) * 1000) / 1000;
  return `${m}:${r < 10 ? "0" : ""}${r}`;
};
export const readTime = (v) => {
  const parts = String(v).trim().replace(",", ".").split(":").map(Number);
  if (!parts.length || parts.some((n) => !Number.isFinite(n) || n < 0)) return null;
  return parts.reduce((a, b) => a * 60 + b, 0);
};

function Time({ value, onChange, label, disabled }) {
  const [text, setText] = useState(showTime(value));
  useEffect(() => setText(showTime(value)), [value]);
  return (
    <input
      className="rc-time"
      aria-label={label}
      value={text}
      disabled={disabled}
      onChange={(e) => setText(e.target.value)}
      onBlur={() => {
        const n = readTime(text);
        if (n === null) setText(showTime(value));
        else onChange(n);
      }}
    />
  );
}

/** Where a moment on the timeline is in the narration recording (seconds). */
export function narrationAt(scenes, offsets, t) {
  for (let i = 0; i < scenes.length; i++) {
    const s = scenes[i];
    const a = offsets[i] || 0;
    if (t >= a && t < a + (s.duration || 0)) {
      if (s.insert_audio) return Number(s.audio_start) || 0;
      return (Number(s.audio_start) || 0) + (t - a);
    }
  }
  const last = scenes[scenes.length - 1];
  return last ? (Number(last.audio_start) || 0) + (last.insert_audio ? 0 : last.duration || 0) : 0;
}

/** Where a narration moment is on the timeline (for a soundbite that is left out). */
function timelineAt(scenes, offsets, n) {
  for (let i = 0; i < scenes.length; i++) {
    const s = scenes[i];
    if (s.insert_audio) continue;
    const a = Number(s.audio_start) || 0;
    if (n >= a - 0.001 && n < a + (s.duration || 0)) return (offsets[i] || 0) + (n - a);
  }
  return null;
}

const sbLabel = (b) => (b?.who || b?.card_name || "") + (b?.who || b?.card_name ? " · " : "") + (b?.source_id || "clip");

/** The Soundbites lane: each soundbite (and each guide "Audio break:") where it plays. */
export function SoundbiteLane({ project, scenes, offsets, duration, time, onOpen, onSeek }) {
  const stored = project?.episode?.soundbites || [];
  const byId = Object.fromEntries(stored.map((b) => [b.id, b]));
  const skipped = project?.episode?.plan?.soundbites_skipped || [];
  if (!duration) return <div className="sb-lane" />;
  return (
    <div className="sb-lane" onContextMenu={(e) => { e.preventDefault(); e.stopPropagation(); onOpen({ addAt: time }); }}>
      {scenes.map((s, i) => {
        if (!s.insert_audio) return null;
        const a = offsets[i] || 0;
        const b = byId[s.soundbite_id];
        const style = { left: `${(a / duration) * 100}%`, width: `${(s.duration / duration) * 100}%` };
        if (!s.soundbite_id)
          return (
            <button key={s.id} className="sb-clip guide" style={style} title={`Audio break from the guide (${s.guide_cue_id}) · ${showTime(s.duration)} · set in the editing guide`}
              onClick={(e) => { e.stopPropagation(); onSeek(a); }}>
              <span>Guide · {s.guide_cue_id}</span>
            </button>
          );
        return (
          <button key={s.id} className={`sb-clip ${time >= a && time < a + s.duration ? "now" : ""}`} style={style}
            title={`${sbLabel(b)} · ${showTime(s.duration)}${b?.words ? ` · “${b.words}”` : ""}`}
            onClick={(e) => { e.stopPropagation(); onSeek(a + 0.001); onOpen({ id: s.soundbite_id }); }}>
            <MessageSquareQuote size={11} />
            <span>{sbLabel(b)}</span>
          </button>
        );
      })}
      {skipped.map((k) => {
        const b = byId[k.id];
        const at = b ? timelineAt(scenes, offsets, Number(b.narr_at) || 0) : null;
        if (at === null) return null;
        return (
          <button key={"x" + k.id} className="sb-clip left-out" style={{ left: `${(at / duration) * 100}%` }}
            title={`Left out: ${k.label}. ${k.reason}`} onClick={(e) => { e.stopPropagation(); onOpen({ id: k.id }); }}>
            <AlertTriangle size={11} />
          </button>
        );
      })}
    </div>
  );
}

const SHOWS = ["V / portrait", "V / family", "V / memorial", "C / location", "C / police", "C / night", "S / court", "S / custody"];

function ClipPreview({ asset, start, end }) {
  const ref = useRef(null);
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    const stop = () => {
      if (v.currentTime >= end) v.pause();
    };
    v.addEventListener("timeupdate", stop);
    return () => v.removeEventListener("timeupdate", stop);
  }, [end, asset?.id]);
  if (!asset?.url) return null;
  return (
    <SpeedVideo
      ref={ref}
      key={asset.id + start}
      className="sb-preview"
      controls
      preload="metadata"
      src={`${asset.url}#t=${start},${end}`}
      onLoadedMetadata={(e) => {
        e.currentTarget.currentTime = start;
      }}
    />
  );
}

const blank = (at) => ({ id: "", asset_id: null, source_id: "", in: 0, out: 5, narr_at: at, narr_resume: at, who: "", name_card: false, card_name: "", card_role: "",
  words: "", captions: "own", audio_cleared: false, enabled: true, origin: "hand", cutaways: { auto: true, rows: [], off: [], pick: {} } });
const newId = () => [...crypto.getRandomValues(new Uint8Array(6))].map((x) => x.toString(16).padStart(2, "0")).join("");

const SOURCE_ID = /^([A-Z]{1,3}\d{1,3})(?![A-Za-z0-9])/;

/** v0.4.92 Split the narration at one moment and insert a clip that plays with its own picture
 * and sound (CapCut's split + insert). The narration stops there, the clip plays, and the
 * narration carries on where it stopped; everything after moves later by the clip's length. */
export function SplitInsert({ project, api, at, onProject, onClose, onSeek, onMore, onError, onNotify }) {
  const videos = (project?.assets || []).filter((a) => a.kind === "video" && !String(a.name).toUpperCase().startsWith("BASE-"));
  const [assetId, setAssetId] = useState(() => (videos.find((a) => a.has_audio) || videos[0])?.id || "");
  const asset = videos.find((a) => a.id === assetId);
  const [from, setFrom] = useState(0);
  const [to, setTo] = useState(() => Math.min(10, asset?.duration || 10));
  const [who, setWho] = useState("");
  const [words, setWords] = useState("");
  const [cleared, setCleared] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    setFrom(0);
    setTo(Math.min(10, asset?.duration || 10));
  }, [assetId]);
  useEffect(() => {
    const key = (e) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  });
  const length = to - from;
  const problem = !asset
    ? "Choose the video the clip comes from."
    : !asset.has_audio
      ? "This video has no sound. Choose one with sound."
      : length < 0.5
        ? "The clip must be at least 0.5 s long."
        : length > 90
          ? "A clip can be at most 90 s long."
          : asset.duration && to > asset.duration + 0.001
            ? `The video is only ${showTime(asset.duration)} long.`
            : "";

  async function insert(more) {
    if (problem) return;
    setBusy(true);
    const b = {
      ...blank(Math.round(at * 1000) / 1000), id: newId(), asset_id: asset.id, source_id: (asset.name.match(SOURCE_ID) || [])[1] || "",
      in: from, out: to, who: who.trim(), words: words.trim(), name_card: !!who.trim(), audio_cleared: cleared,
    };
    try {
      const r = await api(`/api/projects/${project.id}/soundbites`, "PUT", { soundbites: [...(project.episode?.soundbites || []), b] });
      onProject(r.project);
      if (more) return onMore(b.id);
      let t = 0;
      for (const s of r.project.scenes || []) {
        if (s.soundbite_id === b.id) {
          onSeek(t);
          break;
        }
        t += s.duration;
      }
      onNotify(
        cleared
          ? `Split at narration ${showTime(at)}. The clip (${showTime(length)}) is in with its own picture and sound; everything after it moved later.`
          : "Added, but it stays out of the video until you tick “I may play this clip’s original audio” (click the soundbite to open it).",
      );
      onClose();
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <section className="modal sb-split" role="dialog" aria-modal="true" aria-label="Split and insert a soundbite">
        <header className="modal-header">
          <h2><Scissors size={16} /> Split the narration at {showTime(at)} and insert a clip</h2>
          <button className="icon-btn" aria-label="Close" onClick={onClose}><X size={16} /></button>
        </header>
        <div className="sb-split-map" aria-hidden="true">
          <span className="narr">Narration</span>
          <Scissors size={13} />
          <span className="clip">The clip: its own picture and sound</span>
          <Scissors size={13} />
          <span className="narr">Narration continues</span>
        </div>
        {videos.length ? (
          <>
            <label className="sb-field">
              Video
              <select aria-label="The video the clip comes from" value={assetId} onChange={(e) => setAssetId(e.target.value)}>
                {videos.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}{a.has_audio ? "" : " (no sound)"}
                  </option>
                ))}
              </select>
            </label>
            <ClipPreview asset={asset} start={from} end={to} />
            <div className="rc-row">
              <label className="sb-field">Clip from <Time label="Clip from" value={from} onChange={setFrom} /></label>
              <label className="sb-field">to <Time label="Clip to" value={to} onChange={setTo} /></label>
              <span className="rc-note">{length > 0 ? `${showTime(length)} long` : ""}</span>
            </div>
            <label className="sb-field">
              Who speaks (optional, shown as a name card)
              <input aria-label="Who speaks" value={who} placeholder="Dana Rivers (mother)" onChange={(e) => setWho(e.target.value)} />
            </label>
            <label className="sb-field">
              Their words (optional, shown as captions)
              <textarea aria-label="Their words" rows={2} value={words} onChange={(e) => setWords(e.target.value)} />
            </label>
            <label className="rc-check sb-all">
              <input type="checkbox" aria-label="I may play this clip's original audio" checked={cleared} onChange={(e) => setCleared(e.target.checked)} />
              I may play this clip’s original audio (needed before it plays in the video)
            </label>
            <p className="rc-note">
              The narration carries on where it stopped. To skip some narration, or to change the clip’s length, drag the edges on the timeline afterwards.
            </p>
            {problem && <p className="rc-warn">{problem}</p>}
          </>
        ) : (
          <p className="rc-warn">There is no video in the project yet. Fetch it from the guide or upload it (Media), then come back.</p>
        )}
        <footer className="modal-footer">
          <button className="btn" onClick={onClose}>Cancel</button>
          <button className="btn" disabled={busy || !!problem} onClick={() => insert(true)}>More settings…</button>
          <button className="btn primary" disabled={busy || !!problem} aria-label="Split and insert" onClick={() => insert(false)}>
            <Scissors size={13} /> Split and insert
          </button>
        </footer>
      </section>
    </div>
  );
}

/** The Soundbites window: load a re-cut list, add soundbites by hand, and set each one. */
export function SoundbiteDialog({ project, api, locked, request, onProject, onClose, onSeek, onError, onNotify }) {
  const saved = project?.episode?.soundbites || [];
  const [items, setItems] = useState(() => saved.map((b) => ({ ...b })));
  const [current, setCurrent] = useState(null);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cuts, setCuts] = useState({});
  const fileRef = useRef(null);
  const plan = project?.episode?.plan || {};
  const skipped = Object.fromEntries((plan.soundbites_skipped || []).map((k) => [k.id, k.reason]));
  const playing = new Set((plan.soundbites || []).map((k) => k.id));
  const videos = (project?.assets || []).filter((a) => a.kind === "video" && !String(a.name).toUpperCase().startsWith("BASE-"));
  const bases = (project?.assets || []).filter((a) => String(a.name).toUpperCase().startsWith("BASE-"));
  const off = locked || busy;

  useEffect(() => {
    api(`/api/projects/${project.id}/soundbites`).then((v) => setCuts(v.cutaways || {})).catch(() => {});
  }, [project.id]);
  // Open on the soundbite you clicked, or a new one at the narration point you chose.
  useEffect(() => {
    if (request?.addAt != null) {
      const b = { ...blank(Math.round(request.addAt * 1000) / 1000), id: newId(), asset_id: videos.find((a) => a.has_audio)?.id || null };
      setItems((xs) => [...xs, b]);
      setCurrent(b.id);
      setDirty(true);
    } else if (request?.id) setCurrent(request.id);
    else if (saved[0]) setCurrent(saved[0].id);
  }, [request]);

  const sorted = useMemo(() => [...items].sort((a, b) => a.narr_at - b.narr_at), [items]);
  const cur = items.find((b) => b.id === current);
  const set = (patch) => {
    setItems((xs) => xs.map((b) => (b.id === current ? { ...b, ...patch } : b)));
    setDirty(true);
  };
  // a soundbite from the guide or a list finds its file by its source ID (S16 → S16.mp4), as the export does
  const fileFor = (b) =>
    (project.assets || []).find((a) => a.id === b?.asset_id) ||
    (b?.source_id ? videos.find((a) => (a.name.match(/^([A-Z]{1,3}\d{1,3})(?![A-Za-z0-9])/) || [])[1] === b.source_id) : null);
  const asset = cur && fileFor(cur);
  const switchedOn = items.filter((b) => b.enabled);

  async function save(list = items, quiet = false) {
    setBusy(true);
    try {
      const r = await api(`/api/projects/${project.id}/soundbites`, "PUT", { soundbites: list });
      onProject(r.project);
      setItems(r.project.episode.soundbites.map((b) => ({ ...b })));
      setCuts(r.cutaways || {});
      setDirty(false);
      if (!quiet) onNotify("Soundbites saved. The edit has been rebuilt with them.");
      return r.project;
    } catch (e) {
      onError(e);
      return null;
    } finally {
      setBusy(false);
    }
  }
  async function loadList(file) {
    if (!file) return;
    setBusy(true);
    try {
      const text = await file.text();
      const r = await api(`/api/projects/${project.id}/soundbites/list`, "POST", { text });
      onProject(r.project);
      const list = r.project.episode.soundbites.map((b) => ({ ...b }));
      setItems(list);
      setCuts(r.cutaways || {});
      setDirty(false);
      setCurrent(list[0]?.id || null);
      onNotify(`${r.read} soundbite${r.read === 1 ? "" : "s"} read from the list.${r.missing.length ? ` Not in the project yet: ${r.missing.join(", ")} (fetch or upload them).` : ""} Tick “I may play this clip’s original audio” on each one you use.`);
    } catch (e) {
      onError(e);
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }
  async function hear() {
    const p = dirty ? await save(items, true) : project;
    if (!p) return;
    let t = 0;
    for (const s of p.scenes) {
      if (s.soundbite_id === current) {
        onSeek(Math.max(0, t - 2), true);
        onClose();
        return;
      }
      t += s.duration;
    }
    onNotify("This soundbite is not in the edit yet: " + (skipped[current] || "save it and check the notes."), "error");
  }
  const close = () => {
    if (dirty && !window.confirm("You have changes that are not saved. Close without saving them?")) return;
    onClose();
  };
  useEffect(() => {
    const key = (e) => {
      if (e.key === "Escape") close();
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  });
  const plannedCuts = cur ? cuts[cur.id] : null;
  const cutCfg = cur?.cutaways || { auto: true, rows: [], off: [], pick: {} };
  const setCuts2 = (patch) => set({ cutaways: { ...cutCfg, ...patch } });

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(e) => e.target === e.currentTarget && close()}>
      <section className="modal wide sb-modal" role="dialog" aria-modal="true" aria-label="Soundbites">
        <header className="modal-header">
          <div>
            <div className="eyebrow">EDIT · SOUNDBITES</div>
            <h2>Real voices in the edit</h2>
          </div>
          <button className="icon-btn" aria-label="Close the soundbites" onClick={close}>
            <X size={16} />
          </button>
        </header>
        <p className="rc-note">
          At each soundbite the narration stops, the clip plays with its own picture and sound, and the narration carries on from “continues from”. The narrator’s words in between are left out, so each line is heard once. Everything after a soundbite moves later. The music dips under it.
        </p>
        <div className="rc-row sb-tools">
          <button className="btn" disabled={off} onClick={() => fileRef.current?.click()} aria-label="Load my re-cut list">
            <Upload size={13} /> Load my re-cut list
          </button>
          <input ref={fileRef} type="file" accept=".md,.txt,.markdown,text/markdown,text/plain" hidden onChange={(e) => loadList(e.target.files?.[0])} />
          <button className="btn" disabled={off} aria-label="Add a soundbite by hand" onClick={() => {
            const b = { ...blank(cur ? cur.narr_resume : 0), id: newId(), asset_id: videos.find((a) => a.has_audio)?.id || null };
            setItems((xs) => [...xs, b]);
            setCurrent(b.id);
            setDirty(true);
          }}>
            <Plus size={13} /> Add a soundbite
          </button>
          <span className="rc-note">Soundbites in your editing guide’s “## Soundbites” section come in by themselves when you load the guide. To add one, right-click a caption or the narration and choose “Add soundbite here”.</span>
        </div>
        <div className="sb-body">
          <div className="sb-side">
          {switchedOn.length > 0 && (
            <label className="rc-check sb-all">
              <input type="checkbox" aria-label="I may play the original audio of every soundbite that is on" disabled={off}
                checked={switchedOn.every((b) => b.audio_cleared)}
                onChange={(e) => {
                  const on = e.target.checked;
                  const list = items.map((b) => (b.enabled ? { ...b, audio_cleared: on } : b));
                  setItems(list);
                  save(list, true).then((p) => p && onNotify(on ? `Ticked for all ${switchedOn.length} soundbites that are on. They are in the edit now.` : "Unticked. Those soundbites are left out until you tick them."));
                }} />
              I may play the original audio of all {switchedOn.length} that are on
            </label>
          )}
          <ul className="sb-list" aria-label="Your soundbites">
            {sorted.length === 0 && <li className="rc-note">No soundbites yet. Load the re-cut list your guide writer gave you, or add one by hand.</li>}
            {sorted.map((b, n) => (
              <li key={b.id} className={(b.id === current ? "on " : "") + (b.enabled ? "" : "off")}>
                <input type="checkbox" aria-label={`Use soundbite ${n + 1}`} checked={b.enabled} disabled={off}
                  onChange={(e) => { setItems((xs) => xs.map((x) => (x.id === b.id ? { ...x, enabled: e.target.checked } : x))); setDirty(true); }} />
                <button onClick={() => setCurrent(b.id)}>
                  <b>{n + 1}. {sbLabel(b)}</b>
                  <small>
                    narration {showTime(b.narr_at)}
                    {b.narr_resume > b.narr_at ? `–${showTime(b.narr_resume)}` : ""} · clip {showTime(b.in)}–{showTime(b.out)}
                    {b.optional ? " · optional" : ""}
                    {b.origin === "guide" ? " · from the guide" : b.origin === "list" ? " · from a list" : ""}
                  </small>
                  {!dirty && b.enabled && (playing.has(b.id) ? <small className="ok"><CheckCircle2 size={10} /> in the edit</small> : skipped[b.id] ? <small className="warn"><AlertTriangle size={10} /> {skipped[b.id]}</small> : null)}
                </button>
              </li>
            ))}
          </ul>
          </div>
          {cur ? (
            <div className="sb-edit">
              <div className="rc-fields">
                <label>
                  <span>Narration stops at</span>
                  <Time label="Narration stops at" value={cur.narr_at} disabled={off} onChange={(v) => set({ narr_at: v, narr_resume: Math.max(cur.narr_resume, v) })} />
                </label>
                <label>
                  <span>and continues from</span>
                  <Time label="Narration continues from" value={cur.narr_resume} disabled={off} onChange={(v) => set({ narr_resume: Math.max(v, cur.narr_at) })} />
                </label>
              </div>
              <p className="rc-note">
                {cur.narr_resume > cur.narr_at
                  ? `${showTime(Math.round((cur.narr_resume - cur.narr_at) * 1000) / 1000)} of narration is skipped here: the narrator’s version of these words is left out.`
                  : "Nothing is skipped: the clip is added and the narration carries on from the same word."}{" "}
                These are times in your narration recording.
              </p>
              <div className="rc-fields">
                <label>
                  <span>Play this clip</span>
                  <select aria-label="Soundbite clip file" value={cur.asset_id || asset?.id || ""} disabled={off} onChange={(e) => {
                    const a = videos.find((x) => x.id === e.target.value);
                    const sid = (a?.name.match(/^([A-Z]{1,3}\d{1,3})(?![A-Za-z0-9])/) || [])[1];
                    set({ asset_id: e.target.value || null, ...(sid ? { source_id: sid } : {}) });
                  }}>
                    <option value="">{cur.source_id ? `${cur.source_id} (not in the project yet)` : "Choose a video"}</option>
                    {videos.map((a) => (
                      <option key={a.id} value={a.id} disabled={!a.has_audio}>
                        {a.name}
                        {a.has_audio ? "" : " (no sound)"}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>from</span>
                  <Time label="Clip from" value={cur.in} disabled={off} onChange={(v) => set({ in: v })} />
                </label>
                <label>
                  <span>to</span>
                  <Time label="Clip to" value={cur.out} disabled={off} onChange={(v) => set({ out: v })} />
                </label>
              </div>
              <ClipPreview asset={asset} start={cur.in} end={cur.out} />
              <label className="sb-field">
                <span>Who speaks</span>
                <input aria-label="Who speaks" placeholder="Name (who they are)" value={cur.who || ""} disabled={off} onChange={(e) => set({ who: e.target.value })} />
              </label>
              <label className="sb-field">
                <span>Their words</span>
                <textarea aria-label="The words in the clip" rows={2} value={cur.words || ""} disabled={off} onChange={(e) => set({ words: e.target.value })} />
              </label>
              <div className="rc-row">
                <label className="rc-check">
                  <input type="radio" name="sb-captions" checked={cur.captions !== "none"} disabled={off} onChange={() => set({ captions: "own" })} />
                  Captions: their words
                </label>
                <label className="rc-check">
                  <input type="radio" name="sb-captions" checked={cur.captions === "none"} disabled={off} onChange={() => set({ captions: "none" })} />
                  No captions on this clip
                </label>
              </div>
              <label className="rc-check">
                <input type="checkbox" aria-label="Name card on this clip" checked={!!cur.name_card} disabled={off} onChange={(e) => {
                  const w = splitWho(cur.who || "");
                  set({ name_card: e.target.checked, ...(e.target.checked && !cur.card_name ? { card_name: w.name || "", card_role: w.role || "" } : {}) });
                }} />
                Name card on this clip
              </label>
              {cur.name_card && (
                <div className="rc-card-fields">
                  <input aria-label="Name card name" placeholder="Name" value={cur.card_name || ""} disabled={off} onChange={(e) => set({ card_name: e.target.value })} />
                  <input aria-label="Name card role" placeholder="Who they are" value={cur.card_role || ""} disabled={off} onChange={(e) => set({ card_role: e.target.value })} />
                </div>
              )}
              <div className="rc-cuts">
                <span className="rc-cuts-title">Cutaways (pictures over the speaker; their voice plays on)</span>
                <label className="rc-check">
                  <input type="checkbox" aria-label="Automatic cutaways" checked={cutCfg.auto !== false} disabled={off} onChange={(e) => setCuts2({ auto: e.target.checked })} />
                  Automatic cutaways on clips of 12 s or more (from your BASE- pictures)
                </label>
                {(cutCfg.rows || []).map((r, k) => (
                  <div key={k} className="rc-fields">
                    <label><span>from</span><Time label={`Cutaway ${k + 1} from`} value={r.from} disabled={off} onChange={(v) => setCuts2({ rows: cutCfg.rows.map((x, j) => (j === k ? { ...x, from: v } : x)) })} /></label>
                    <label><span>to</span><Time label={`Cutaway ${k + 1} to`} value={r.to} disabled={off} onChange={(v) => setCuts2({ rows: cutCfg.rows.map((x, j) => (j === k ? { ...x, to: v } : x)) })} /></label>
                    <label>
                      <span>show</span>
                      <select aria-label={`Cutaway ${k + 1} picture`} value={r.asset_id || r.show} disabled={off}
                        onChange={(e) => setCuts2({ rows: cutCfg.rows.map((x, j) => (j === k ? (bases.some((a) => a.id === e.target.value) ? { ...x, asset_id: e.target.value, show: "" } : { from: x.from, to: x.to, show: e.target.value }) : x)) })}>
                        {!SHOWS.includes(r.show) && !r.asset_id && <option value={r.show}>{r.show || "choose"}</option>}
                        {SHOWS.map((v) => <option key={v} value={v}>{v} (rotates)</option>)}
                        {bases.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                      </select>
                    </label>
                    <button className="btn rc-remove" aria-label={`Remove cutaway ${k + 1}`} disabled={off} onClick={() => setCuts2({ rows: cutCfg.rows.filter((_, j) => j !== k) })}><Trash2 size={12} /></button>
                  </div>
                ))}
                <button className="btn" disabled={off} aria-label="Add a cutaway" onClick={() => {
                  const len = cur.out - cur.in;
                  const a = Math.min(3, Math.max(0, len / 3));
                  setCuts2({ rows: [...(cutCfg.rows || []), { from: Math.round(a * 100) / 100, to: Math.round(Math.min(len - 1.5, a + 3) * 100) / 100, show: "V / portrait" }] });
                }}><Plus size={12} /> Add a cutaway</button>
                {plannedCuts && !dirty && (
                  <div className="sb-cut-plan">
                    {plannedCuts.planned.length === 0 && <span className="rc-note">None: the speaker stays on screen.</span>}
                    {plannedCuts.planned.map((c) => {
                      const got = plannedCuts.cutaways.find((x) => x.n === c.n);
                      return (
                        <label key={c.n} className="rc-check">
                          <input type="checkbox" aria-label={`Cutaway at ${showTime(c.from)}`} checked={!c.off} disabled={off}
                            onChange={(e) => {
                              const o = new Set(cutCfg.off || []);
                              e.target.checked ? o.delete(c.n) : o.add(c.n);
                              save(items.map((b) => (b.id === cur.id ? { ...b, cutaways: { ...cutCfg, off: [...o] } } : b)), true);
                            }} />
                          {showTime(c.from)}–{showTime(c.to)} · {got ? got.name : c.label}
                        </label>
                      );
                    })}
                    {plannedCuts.warnings.map((w, k) => <p key={k} className="rc-note"><Info size={11} /> {w}</p>)}
                  </div>
                )}
              </div>
              <label className="rc-check sb-audio">
                <input type="checkbox" aria-label="I may play this clip's original audio" checked={!!cur.audio_cleared} disabled={off} onChange={(e) => set({ audio_cleared: e.target.checked })} />
                I may play this clip’s original audio in my video
              </label>
              {!dirty && skipped[cur.id] && cur.enabled && (
                <p className="rc-warn"><AlertTriangle size={12} /> Left out of the edit: {skipped[cur.id]}</p>
              )}
              <div className="rc-row">
                <button className="btn" disabled={off} aria-label="Hear it in the edit" onClick={hear}><Play size={12} /> Hear it in the edit</button>
                {cur.origin === "guide" ? (
                  <span className="rc-note">From your editing guide. To leave it out, untick it in the list (it would come back if removed and the guide loaded again).</span>
                ) : (
                  <button className="btn rc-remove" disabled={off} aria-label="Remove this soundbite" onClick={() => {
                    setItems((xs) => xs.filter((b) => b.id !== cur.id));
                    setCurrent(null);
                    setDirty(true);
                  }}><Trash2 size={12} /> Remove</button>
                )}
              </div>
            </div>
          ) : (
            <div className="sb-edit rc-note">Choose a soundbite on the left.</div>
          )}
        </div>
        <footer className="modal-footer">
          <span className="rc-note">{dirty ? "Changes not saved yet." : `${playing.size} soundbite${playing.size === 1 ? "" : "s"} in the edit.`}</span>
          <button className="btn" onClick={close}>Close</button>
          <button className="btn primary" disabled={off || !dirty} aria-label="Save the soundbites" onClick={() => save()}>
            {busy ? "Saving…" : "Save and rebuild the edit"}
          </button>
        </footer>
      </section>
    </div>
  );
}
