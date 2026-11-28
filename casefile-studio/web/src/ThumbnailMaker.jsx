// v0.4.84 The thumbnail maker: the niche's thumbnail template (or any other) with one of this project's own
// photos, or a still of one of its clips, and the words you type. Nothing is generated or fetched.
import React from "react";
import { Image as ImageIcon, Download, RotateCcw } from "lucide-react";
import { nicheOf, useNiches } from "./NichePicker.jsx";
import { nicheFirst, thumbDesign, thumbUrl, thumbPictures } from "./nicheKit.js";

let catalogCache = null;

export default function ThumbnailMaker({ project, disabled, onSave }) {
  const niches = useNiches();
  const niche = nicheOf(project, niches);
  const [catalog, setCatalog] = React.useState(catalogCache);
  const [d, setD] = React.useState(() => thumbDesign(project, niche));
  const [shown, setShown] = React.useState(() => thumbUrl(project.id, thumbDesign(project, niche)));
  const [error, setError] = React.useState(false);
  React.useEffect(() => {
    if (catalogCache) return;
    fetch("/api/thumbnails", { credentials: "same-origin" })
      .then((r) => r.json())
      .then((c) => { catalogCache = c; setCatalog(c); })
      .catch(() => setCatalog({ templates: [] }));
  }, []);
  // a project without a saved design follows its niche's template once the niches have loaded
  React.useEffect(() => {
    if (!project.thumbnail_design?.template) setD((cur) => ({ ...cur, template: niche?.thumbnail || cur.template }));
  }, [niche?.thumbnail]);
  // the preview follows your changes after a short pause (one image request, not one per key)
  React.useEffect(() => {
    const id = setTimeout(() => { setError(false); setShown(thumbUrl(project.id, d)); }, 350);
    return () => clearTimeout(id);
  }, [d.template, d.asset_id, d.t, d.headline, d.kicker]);
  const pictures = thumbPictures(project.assets);
  const pic = pictures.find((a) => a.id === d.asset_id);
  const templates = nicheFirst(catalog?.templates || [], (t) => t.niche === niche?.key);
  const set = (patch) => setD((cur) => ({ ...cur, ...patch }));
  const save = (next = d) =>
    onSave({ thumbnail_design: { template: next.template, asset_id: next.asset_id || null, t: next.t, lines: [next.headline, next.kicker] } });

  return (
    <section className="content-card thumb-maker" aria-label="Thumbnail">
      <div className="card-heading">
        <h3>
          <ImageIcon size={17} /> Thumbnail
        </h3>
        <span>1280 × 720 · your photo and your words only</span>
      </div>
      <div className="thumb-layout">
        <div className="thumb-preview">
          <img src={shown} alt="Thumbnail preview" onError={() => setError(true)} />
          {error && <p className="micro-note mg-warn">This picture cannot be read. Choose another one.</p>}
        </div>
        <div className="thumb-fields">
          <label className="field">
            Template
            <select aria-label="Thumbnail template" value={d.template} disabled={disabled}
              onChange={(e) => { const n = { ...d, template: e.target.value }; setD(n); save(n); }}>
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}{t.niche === niche?.key ? ` · for ${niche.label}` : ""}
                </option>
              ))}
              {!templates.length && <option value={d.template}>{d.template}</option>}
            </select>
          </label>
          {templates.find((t) => t.id === d.template) && <p className="micro-note">{templates.find((t) => t.id === d.template).about}</p>}
          <label className="field">
            Picture
            <select aria-label="Thumbnail picture" value={d.asset_id} disabled={disabled}
              onChange={(e) => { const n = { ...d, asset_id: e.target.value, t: 0 }; setD(n); save(n); }}>
              <option value="">No picture (the template's plain background)</option>
              {pictures.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.kind === "video" ? "Clip · " : ""}{a.name}
                </option>
              ))}
            </select>
          </label>
          {pic?.kind === "video" && (
            <label className="field">
              Still from the clip at (seconds)
              <input aria-label="Still time" type="number" min={0} max={Math.max(0, Math.floor(pic.duration || 36000))} step={0.5}
                value={d.t} disabled={disabled}
                onChange={(e) => set({ t: Math.max(0, +e.target.value || 0) })} onBlur={() => save()} />
            </label>
          )}
          <label className="field">
            Headline
            <input aria-label="Thumbnail headline" maxLength={80} value={d.headline} disabled={disabled}
              onChange={(e) => set({ headline: e.target.value })} onBlur={() => save()} />
          </label>
          <label className="field">
            Kicker (optional)
            <input aria-label="Thumbnail kicker" maxLength={80} value={d.kicker} disabled={disabled} placeholder="A short line above the headline"
              onChange={(e) => set({ kicker: e.target.value })} onBlur={() => save()} />
          </label>
          <div className="st-actions">
            <a className="btn primary" href={thumbUrl(project.id, d, { download: true })} download>
              <Download size={13} /> Download PNG
            </a>
            <button className="btn" disabled={disabled} title="Back to the niche's template and the project title"
              onClick={() => { const n = thumbDesign({ title: project.title }, niche); setD(n); save(n); }}>
              <RotateCcw size={12} /> Reset
            </button>
          </div>
          <p className="micro-note">
            Write only what the film shows and your sources support: no claims the video does not make. Use a picture you have the right to use.
          </p>
        </div>
      </div>
    </section>
  );
}
