import React, { useEffect, useMemo, useState } from "react";
import { X, HardDrive, Trash2, Download, ShieldCheck, Loader2 } from "lucide-react";

// v0.4.94 Free up space: cache, leftovers, old records and unused files (ticked by default), and the
// finished videos (never ticked: you pick). Projects, footage, guides and settings are never touched.

export const size = (b) => {
  const m = (b || 0) / 1048576;
  return m >= 1024 ? `${(m / 1024).toFixed(1)} GB` : m >= 10 ? `${Math.round(m)} MB` : `${m.toFixed(1)} MB`;
};
const when = (iso) => {
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleString([], { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
};
const length = (s) => {
  if (!s) return "";
  s = Math.round(s);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};
const key = (v) => `${v.kind}:${v.project_id}:${v.id}`;

export default function CleanUp({ api, onClose, onDone }) {
  const [scan, setScan] = useState(null);
  const [error, setError] = useState("");
  const [cats, setCats] = useState(new Set());
  const [vids, setVids] = useState(new Set());
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const load = () =>
    api("/api/cleanup")
      .then((r) => {
        setScan(r);
        setCats(new Set(r.categories.filter((c) => c.bytes > 0).map((c) => c.id)));
        setVids(new Set());
      })
      .catch((e) => setError(e.message || String(e)));
  useEffect(() => {
    load();
  }, []);
  useEffect(() => {
    const esc = (e) => e.key === "Escape" && !busy && onClose();
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [busy, onClose]);

  const chosen = useMemo(() => {
    if (!scan) return 0;
    return (
      scan.categories.filter((c) => cats.has(c.id)).reduce((a, c) => a + c.bytes, 0) +
      scan.videos.filter((v) => vids.has(key(v))).reduce((a, v) => a + v.size, 0)
    );
  }, [scan, cats, vids]);
  const toggle = (set, setter, k) => {
    const next = new Set(set);
    next.has(k) ? next.delete(k) : next.add(k);
    setter(next);
  };

  async function run() {
    const n = vids.size;
    const msg =
      `Delete ${size(chosen)}?` +
      (n ? `\n\n${n} finished video${n === 1 ? "" : "s"} will be deleted for good. Download any you still need first.` : "") +
      "\n\nYour projects, footage, guides and settings stay. This cannot be undone.";
    if (!window.confirm(msg)) return;
    setBusy(true);
    setError("");
    try {
      const videos = scan.videos.filter((v) => vids.has(key(v))).map((v) => ({ kind: v.kind, project_id: v.project_id, id: v.id }));
      const r = await api("/api/cleanup", "POST", { categories: [...cats], videos });
      setResult(r);
      setScan(r.scan);
      setCats(new Set(r.scan.categories.filter((c) => c.bytes > 0).map((c) => c.id)));
      setVids(new Set());
      onDone?.(r);
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && !busy && onClose()}>
      <section role="dialog" aria-modal="true" aria-label="Free up space" className="modal wide cleanup">
        <header className="modal-header">
          <div>
            <div className="eyebrow">Storage</div>
            <h2>Free up space</h2>
          </div>
          <button className="icon-btn" title="Close dialog" aria-label="Close dialog" onClick={onClose} disabled={busy}>
            <X size={16} />
          </button>
        </header>
        <div className="modal-body">
          {!scan && !error && (
            <p className="cleanup-note">
              <Loader2 size={14} className="spin" /> Measuring what the app keeps on this computer…
            </p>
          )}
          {error && <p className="cleanup-error">{error}</p>}
          {result && (
            <p className="cleanup-done">
              <ShieldCheck size={14} /> {result.summary} Your projects are untouched.
            </p>
          )}
          {scan && (
            <>
              <p className="cleanup-note">
                <HardDrive size={14} /> The app uses <b>{size(scan.total_bytes)}</b> in Docker’s casefile-data volume. Your
                projects, footage, guides, timings and settings ({size(Math.max(0, scan.kept_bytes))}) are never touched here.
              </p>
              {scan.busy?.length > 0 && (
                <p className="cleanup-error">A job is running ({scan.busy.join(", ")}). Wait for it to finish before deleting.</p>
              )}
              <h3 className="cleanup-h">Clean-up</h3>
              <ul className="cleanup-list">
                {scan.categories.map((c) => (
                  <li key={c.id} className={c.bytes ? "" : "empty"}>
                    <label>
                      <input
                        type="checkbox"
                        aria-label={c.label}
                        checked={cats.has(c.id)}
                        disabled={!c.bytes || busy}
                        onChange={() => toggle(cats, setCats, c.id)}
                      />
                      <span>
                        <b>{c.label}</b>
                        <small>{c.detail}</small>
                      </span>
                      <em>{c.bytes ? size(c.bytes) : "nothing"}</em>
                    </label>
                  </li>
                ))}
              </ul>
              <h3 className="cleanup-h">
                Finished videos <small>tick only the ones you want to delete</small>
              </h3>
              {scan.videos.length === 0 ? (
                <p className="cleanup-note">No renders or re-cuts on this computer.</p>
              ) : (
                <ul className="cleanup-list videos">
                  {scan.videos.map((v) => (
                    <li key={key(v)}>
                      <label>
                        <input
                          type="checkbox"
                          aria-label={`Delete ${v.label} of ${v.project_title} from ${when(v.created_at)}`}
                          checked={vids.has(key(v))}
                          disabled={busy}
                          onChange={() => toggle(vids, setVids, key(v))}
                        />
                        <span>
                          <b>{v.project_title}</b>
                          <small>
                            {v.label} · {when(v.created_at)}
                            {v.duration ? ` · ${length(v.duration)}` : ""}
                          </small>
                        </span>
                        <em>{size(v.size)}</em>
                      </label>
                      {v.url && (
                        <a className="cleanup-dl" href={v.url} download aria-label={`Download ${v.label} of ${v.project_title}`} title="Download it first">
                          <Download size={13} />
                        </a>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
        <div className="modal-footer">
          <button className="btn" onClick={onClose} disabled={busy}>
            Close
          </button>
          <button
            className="btn primary"
            aria-label="Delete selected"
            disabled={!scan || busy || chosen === 0 || scan.busy?.length > 0}
            onClick={run}
          >
            {busy ? <Loader2 size={14} className="spin" /> : <Trash2 size={14} />} Delete selected ({size(chosen)})
          </button>
        </div>
      </section>
    </div>
  );
}
