// v0.6.4 Finished videos: one library of every finished video (Edit and Free edit exports, Re-cuts,
// NyRA AutoCut builds and videos you upload). Every page can pick from it (LibraryPicker) and each video
// can be sent on to another page (LibraryPage → onSend).
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Film, Upload, Search, Trash2, EyeOff, Eye, Download, Send, X, Play, Clapperboard, Layers, Scissors, AudioLines, FolderInput, LoaderCircle, Plus } from "lucide-react";
import "./library.css";

const SOURCE_FILTERS = [
  ["all", "All"],
  ["edit", "Edit"],
  ["free", "Free edit"],
  ["recut", "Re-cut"],
  ["autocut", "NyRA AutoCut"],
  ["upload", "Uploaded"],
];

export const fmtTime = (s) => {
  s = Math.max(0, Math.round(Number(s) || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}` : `${m}:${String(x).padStart(2, "0")}`;
};
export const fmtSize = (b) => (b >= 1073741824 ? `${(b / 1073741824).toFixed(1)} GB` : `${Math.max(0.1, b / 1048576).toFixed(1)} MB`);
const fmtDate = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
};

export function useLibrary(api, { removed = false } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try {
      setData(await api(`/api/library${removed ? "?removed=1" : ""}`));
      setError("");
    } catch (e) {
      setError(e.message || String(e));
    }
  }, [api, removed]);
  useEffect(() => {
    load();
  }, [load]);
  return { data, setData, error, load };
}

function filterVideos(videos, { q, source, aspect }) {
  const needle = q.trim().toLowerCase();
  return (videos || []).filter(
    (v) =>
      (source === "all" || v.source === source) &&
      (aspect === "all" || (aspect === "other" ? !["16:9", "9:16"].includes(v.aspect) : v.aspect === aspect)) &&
      (!needle || `${v.title} ${v.project_title || ""} ${v.source_label}`.toLowerCase().includes(needle)),
  );
}

function Filters({ q, setQ, source, setSource, aspect, setAspect, videos }) {
  const count = (k) => (videos || []).filter((v) => k === "all" || v.source === k).length;
  return (
    <div className="lib-filters">
      <label className="cc-search lib-search">
        <Search size={13} />
        <input aria-label="Search finished videos" placeholder="Search finished videos" value={q} onChange={(e) => setQ(e.target.value)} />
      </label>
      <div className="lib-chips" role="group" aria-label="Made in">
        {SOURCE_FILTERS.map(([k, label]) => (
          <button key={k} className={`cc-chip ${source === k ? "on" : ""}`} aria-pressed={source === k} onClick={() => setSource(k)}>
            {label} <span>{count(k)}</span>
          </button>
        ))}
      </div>
      <select aria-label="Format" value={aspect} onChange={(e) => setAspect(e.target.value)}>
        <option value="all">Any format</option>
        <option value="16:9">16:9</option>
        <option value="9:16">9:16</option>
        <option value="other">Other</option>
      </select>
    </div>
  );
}

function Thumb({ v, onPlay }) {
  const [broken, setBroken] = useState(false);
  return (
    <button className={`lib-thumb ${v.aspect === "9:16" || v.aspect === "portrait" ? "tall" : ""}`} onClick={onPlay} aria-label={`Play ${v.title}`}>
      {broken ? <Film size={26} /> : <img src={v.thumb} alt="" loading="lazy" onError={() => setBroken(true)} />}
      <span className="lib-play"><Play size={16} /></span>
      <span className="lib-dur">{fmtTime(v.duration)}</span>
    </button>
  );
}

function Meta({ v }) {
  return (
    <div className="lib-meta">
      <span className={`lib-badge src-${v.source}`}>{v.source_label}</span>
      {v.aspect && <span className="lib-badge">{v.aspect}</span>}
      {!v.has_audio && <span className="lib-badge muted">No sound</span>}
      <small>
        {v.project_title ? `${v.project_title} · ` : ""}
        {fmtDate(v.created_at)} · {fmtSize(v.size)}
      </small>
    </div>
  );
}

function Player({ v, onClose }) {
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="lib-overlay" role="dialog" aria-label={v.title} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="lib-player">
        <header>
          <b>{v.title}</b>
          <button className="icon-btn" aria-label="Close" onClick={onClose}><X size={16} /></button>
        </header>
        <video src={v.url} controls autoPlay playsInline />
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ the picker every page opens

export function LibraryPicker({ api, title = "Finished videos", hint, needSound = false, onPick, onClose, busy = false }) {
  const { data, error } = useLibrary(api);
  const [q, setQ] = useState("");
  const [source, setSource] = useState("all");
  const [aspect, setAspect] = useState("all");
  const [playing, setPlaying] = useState(null);
  useEffect(() => {
    const k = (e) => e.key === "Escape" && !playing && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose, playing]);
  const list = filterVideos(data?.videos, { q, source, aspect });
  return (
    <div className="lib-overlay" role="dialog" aria-label={title} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="lib-picker">
        <header>
          <div>
            <b>{title}</b>
            {hint && <p>{hint}</p>}
          </div>
          <button className="icon-btn" aria-label="Close" onClick={onClose}><X size={16} /></button>
        </header>
        <Filters {...{ q, setQ, source, setSource, aspect, setAspect }} videos={data?.videos} />
        {error && <p className="lib-error">{error}</p>}
        {!data && !error && <p className="lib-empty"><LoaderCircle className="spin" size={16} /> Loading…</p>}
        {data && !list.length && <p className="lib-empty">{data.videos.length ? "Nothing matches." : "No finished videos yet. Export a video on any page, or upload one in the library."}</p>}
        <div className="lib-grid">
          {list.map((v) => {
            const off = needSound && !v.has_audio;
            return (
              <div className={`lib-card ${off ? "off" : ""}`} key={v.key}>
                <Thumb v={v} onPlay={() => setPlaying(v)} />
                <b className="lib-title" title={v.title}>{v.title}</b>
                <Meta v={v} />
                <button className="btn primary lib-use" disabled={off || busy} onClick={() => onPick(v)} title={off ? "This video has no sound" : ""}>
                  {busy ? <LoaderCircle className="spin" size={13} /> : <Plus size={13} />} Use this video
                </button>
              </div>
            );
          })}
        </div>
      </div>
      {playing && <Player v={playing} onClose={() => setPlaying(null)} />}
    </div>
  );
}

// ------------------------------------------------------------------ send a video on to another page

const TARGETS = [
  { id: "edit", label: "Open in Edit", icon: Clapperboard, kind: "guided", note: "Added to the project's media, ready for its scenes." },
  { id: "free", label: "Open in Free edit", icon: Layers, kind: "free", note: "Added to the free edit's media bin. Drag it onto the timeline." },
  { id: "recut", label: "Use in Re-cut", icon: Scissors, kind: "guided", sound: true, note: "Becomes the video to re-cut in that project." },
  { id: "footage", label: "Use as raw footage", icon: FolderInput, kind: "guided", note: "Added to the project's source footage." },
  { id: "autocut", label: "Use sound in NyRA AutoCut", icon: AudioLines, kind: null, sound: true, note: "Its sound becomes AutoCut's audio (an MP3)." },
];

function ProjectChooser({ target, projects, currentId, onChoose, onClose }) {
  const t = TARGETS.find((x) => x.id === target);
  const list = (projects || []).filter((p) => (t.kind === "free" ? p.mode === "free" : p.mode !== "free"));
  const [pick, setPick] = useState(list.some((p) => p.id === currentId) ? currentId : list[0]?.id || (t.kind === "free" ? "new" : ""));
  return (
    <div className="lib-overlay" role="dialog" aria-label={t.label} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="lib-chooser">
        <header>
          <b>{t.label}</b>
          <button className="icon-btn" aria-label="Close" onClick={onClose}><X size={16} /></button>
        </header>
        <p>{t.note} The project gets its own copy (it uses no extra space on this computer).</p>
        <div className="lib-project-list" role="radiogroup" aria-label="Project">
          {t.kind === "free" && (
            <label className={pick === "new" ? "on" : ""}>
              <input type="radio" name="lib-project" checked={pick === "new"} onChange={() => setPick("new")} /> <b>New free edit</b>
            </label>
          )}
          {list.map((p) => (
            <label key={p.id} className={pick === p.id ? "on" : ""}>
              <input type="radio" name="lib-project" checked={pick === p.id} onChange={() => setPick(p.id)} />
              <b>{p.title || "Untitled"}</b>
              {p.id === currentId && <small>open now</small>}
              {p.is_demo && <small>sample</small>}
            </label>
          ))}
          {!list.length && t.kind !== "free" && <p className="lib-empty">No project yet. Create one on Home first.</p>}
        </div>
        <footer>
          <button className="btn" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={!pick} onClick={() => onChoose(pick === "new" ? null : pick)}>{t.label}</button>
        </footer>
      </div>
    </div>
  );
}

function SendMenu({ v, onSend, onClose }) {
  const ref = useRef(null);
  useEffect(() => {
    const away = (e) => ref.current && !ref.current.contains(e.target) && onClose();
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [onClose]);
  return (
    <div className="lib-menu" ref={ref} role="menu">
      {TARGETS.map((t) => {
        const off = t.sound && !v.has_audio;
        return (
          <button key={t.id} role="menuitem" disabled={off} title={off ? "This video has no sound" : t.note} onClick={() => onSend(t.id)}>
            <t.icon size={14} /> {t.label}
          </button>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------ the library page

export default function LibraryPage({ api, projects, currentId, notify, report, onSend, onChanged }) {
  const [showRemoved, setShowRemoved] = useState(false);
  const { data, setData, error, load } = useLibrary(api, { removed: showRemoved });
  const [q, setQ] = useState("");
  const [source, setSource] = useState("all");
  const [aspect, setAspect] = useState("all");
  const [menu, setMenu] = useState(null);
  const [choose, setChoose] = useState(null); // {v, target}
  const [playing, setPlaying] = useState(null);
  const [uploading, setUploading] = useState(null);
  const [busy, setBusy] = useState("");
  const input = useRef(null);
  const list = useMemo(() => filterVideos(data?.videos, { q, source, aspect }), [data, q, source, aspect]);
  const total = (data?.videos || []).filter((v) => !v.hidden).reduce((n, v) => n + (v.size || 0), 0);

  async function upload(files) {
    files = [...(files || [])];
    if (!files.length) return;
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    setUploading(0);
    try {
      const r = await api("/api/library/upload", "POST", form, (p) => setUploading(p.total ? Math.round((p.loaded / p.total) * 100) : 0));
      notify(`${r.added.length} video${r.added.length === 1 ? "" : "s"} added to the library.`);
      await load();
    } catch (e) {
      report(e);
    } finally {
      setUploading(null);
    }
  }
  async function remove(v) {
    try {
      setBusy(v.key);
      await api("/api/library/remove", "POST", { key: v.key });
      notify(`"${v.title}" removed from the library. Projects that use it keep their copy; "Show removed" brings it back.`);
      await load();
    } catch (e) {
      report(e);
    } finally {
      setBusy("");
    }
  }
  async function restore(v) {
    try {
      await api("/api/library/restore", "POST", { key: v.key });
      await load();
    } catch (e) {
      report(e);
    }
  }
  async function destroy(v) {
    const uses = v.used_in || [];
    const where = [
      v.project_title && v.source !== "upload" && v.source !== "autocut" ? `• its ${v.source_label} export in "${v.project_title}"` : null,
      ...uses.map((u) => `• the copy in "${u.project_title}" (taken out of its scenes and timeline)`),
    ].filter(Boolean);
    const ok = window.confirm(
      `Delete "${v.title}" permanently?\n\nThis deletes the video file (${fmtSize(v.size)}) from this computer${where.length ? ", plus:\n" + where.join("\n") : "."}\n\nIt cannot be undone. Download it first if you still need it.`,
    );
    if (!ok) return;
    try {
      setBusy(v.key);
      const r = await api("/api/library/delete", "POST", { key: v.key, confirm: true });
      setData(r);
      notify(`Deleted permanently. Freed ${fmtSize(r.freed)}.`);
      onChanged?.(r);
    } catch (e) {
      report(e);
    } finally {
      setBusy("");
    }
  }
  function send(v, target) {
    setMenu(null);
    if (target === "autocut") return onSend({ target, key: v.key, video: v });
    setChoose({ v, target });
  }

  return (
    <div className="library">
      <div className="library-inner">
        <header className="library-head">
          <div>
            <h1>Finished videos</h1>
            <p>
              Every video finished in Casefile (Edit, Free edit, Re-cut, NyRA AutoCut) and the ones you upload. Use any of them on another page.
              {data && <span> · {data.videos.filter((v) => !v.hidden).length} videos · {fmtSize(total)}</span>}
            </p>
          </div>
          <div className="library-actions">
            <button className={`cc-chip ${showRemoved ? "on" : ""}`} aria-pressed={showRemoved} onClick={() => setShowRemoved((x) => !x)}>
              {showRemoved ? <Eye size={13} /> : <EyeOff size={13} />} Show removed{data?.removed ? ` (${data.removed})` : ""}
            </button>
            <button className="btn primary" onClick={() => input.current?.click()} disabled={uploading !== null}>
              {uploading !== null ? <LoaderCircle className="spin" size={14} /> : <Upload size={14} />}
              {uploading !== null ? ` Uploading… ${uploading}%` : " Upload a finished video"}
            </button>
            <input ref={input} type="file" multiple hidden accept="video/*,.mp4,.mov,.webm,.mkv,.m4v" onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
          </div>
        </header>
        <Filters {...{ q, setQ, source, setSource, aspect, setAspect }} videos={data?.videos} />
        {error && <p className="lib-error">{error}</p>}
        {!data && !error && <p className="lib-empty"><LoaderCircle className="spin" size={16} /> Loading…</p>}
        {data && !list.length && (
          <div className="lib-empty big" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files); }}>
            <Film size={30} />
            <b>{data.videos.length ? "Nothing matches." : "No finished videos yet."}</b>
            <span>Export a video on any page and it appears here, or drop a video file here to upload it.</span>
          </div>
        )}
        <div className="lib-grid lib-grid-page" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files); }}>
          {list.map((v) => (
            <div className={`lib-card ${v.hidden ? "removed" : ""}`} key={v.key}>
              <Thumb v={v} onPlay={() => setPlaying(v)} />
              <b className="lib-title" title={v.title}>{v.title}</b>
              <Meta v={v} />
              {v.used_in?.length > 0 && <small className="lib-used">Used in {v.used_in.map((u) => u.project_title).join(", ")}</small>}
              <div className="lib-row">
                {v.hidden ? (
                  <button className="btn" onClick={() => restore(v)}><Eye size={13} /> Put back</button>
                ) : (
                  <div className="lib-send">
                    <button className="btn primary" aria-haspopup="menu" aria-expanded={menu === v.key} onClick={() => setMenu(menu === v.key ? null : v.key)}>
                      <Send size={13} /> Send to
                    </button>
                    {menu === v.key && <SendMenu v={v} onSend={(t) => send(v, t)} onClose={() => setMenu(null)} />}
                  </div>
                )}
                <a className="btn icon-only" href={`${v.url}&download=1`} download aria-label="Download" title="Download"><Download size={14} /></a>
                {!v.hidden && (
                  <button className="btn icon-only" disabled={busy === v.key} onClick={() => remove(v)} aria-label="Remove from library" title="Remove from library (projects keep their copy)">
                    <EyeOff size={14} />
                  </button>
                )}
                <button className="btn icon-only danger" disabled={busy === v.key} onClick={() => destroy(v)} aria-label="Delete permanently" title="Delete permanently (frees the space)">
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
      {playing && <Player v={playing} onClose={() => setPlaying(null)} />}
      {choose && (
        <ProjectChooser
          target={choose.target}
          projects={projects}
          currentId={currentId}
          onClose={() => setChoose(null)}
          onChoose={(projectId) => {
            const c = choose;
            setChoose(null);
            onSend({ target: c.target, key: c.v.key, video: c.v, projectId });
          }}
        />
      )}
    </div>
  );
}

// A small button for the pages: "Finished videos" next to their Import/Upload buttons.
export function FromLibraryButton({ onClick, disabled, className = "btn", label = "Finished videos" }) {
  return (
    <button className={`${className} lib-from`} onClick={onClick} disabled={disabled} title="Use a video from the finished videos library">
      <Film size={13} /> {label}
    </button>
  );
}

// Pages call this: pick a library video and give the project its own copy. Returns {project, asset_id} or null.
export function useLibraryImport(api, projectId, { onProject, report, notify, role, needSound = false }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const resolver = useRef(null);
  const pick = useCallback(() => new Promise((resolve) => { resolver.current = resolve; setOpen(true); }), []);
  const picker = open ? (
    <LibraryPicker
      api={api}
      busy={busy}
      needSound={needSound}
      hint={`The project gets its own copy. It uses no extra space on this computer.${needSound ? " Re-cut needs a video with sound." : ""}`}
      onClose={() => { setOpen(false); resolver.current?.(null); }}
      onPick={async (v) => {
        setBusy(true);
        try {
          const r = await api(`/api/projects/${projectId}/library-import`, "POST", role ? { key: v.key, role } : { key: v.key });
          onProject?.(r.project);
          notify?.(r.already ? `"${v.title}" is already in this project.` : `"${v.title}" added to this project's ${role === "sources" ? "source footage" : "media"}.`);
          setOpen(false);
          resolver.current?.(r);
        } catch (e) {
          report?.(e);
        } finally {
          setBusy(false);
        }
      }}
    />
  ) : null;
  return { pick, picker };
}
