import React, { useRef, useState } from "react";
import { Upload, RotateCcw, SplitSquareHorizontal, Trash2, Camera, Copy } from "lucide-react";
import { GRADE_SLIDERS, normaliseGrade, gradeIsActive, gradesFor, gradeSteps, stepsKey } from "./grade.js";

// v0.5.5 Colour grading: sliders and LUTs for the whole video or one clip, previewed live on the
// player (GradeFilter) with a before/after switch; "Exact frame" shows the export's own picture.

/** The SVG filter for a scene's grade; returns [element, css] (css: "url(#id)" or ""). */
export function gradeFilterFor(project, scene, bypass) {
  const grades = bypass ? [] : gradesFor(project, scene);
  const steps = gradeSteps(grades, project?.luts);
  if (!steps.length) return [null, ""];
  const id = stepsKey(steps);
  const el = (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true" focusable="false">
      <filter id={id} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
        {steps.map((st, i) =>
          st.table ? (
            <feComponentTransfer key={i}>
              <feFuncR type="table" tableValues={st.table[0].map((v) => v.toFixed(4)).join(" ")} />
              <feFuncG type="table" tableValues={st.table[1].map((v) => v.toFixed(4)).join(" ")} />
              <feFuncB type="table" tableValues={st.table[2].map((v) => v.toFixed(4)).join(" ")} />
            </feComponentTransfer>
          ) : (
            <feColorMatrix
              key={i}
              type="matrix"
              values={[0, 1, 2].map((r) => `${st.matrix[r * 3].toFixed(5)} ${st.matrix[r * 3 + 1].toFixed(5)} ${st.matrix[r * 3 + 2].toFixed(5)} 0 0`).join(" ") + " 0 0 0 1 0"}
            />
          ),
        )}
      </filter>
    </svg>
  );
  return [el, `url(#${id})`];
}

const EMPTY = { exposure: 0, contrast: 0, highlights: 0, shadows: 0, temperature: 0, tint: 0, saturation: 0, vibrance: 0, sharpness: 0, lut: null, lut_strength: 100 };

// v0.6.0 the Free edit page passes its clips as `scenes`, `frameUrl(t, grade)` for "Exact frame" and
// `localScenes` (a LUT import grades its own clips list, not the saved project's scenes).
export default function GradePanel({ project, scene, scenes = [], disabled, onProject, onScenes, onProjectReplace, api, bypass, onBypass, playheadInScene = 0, notify, frameUrl, localScenes = false }) {
  const [scope, setScope] = useState(scene ? (scene.grade ? "clip" : "video") : "video");
  const [exact, setExact] = useState(null); // {before, after, busy, error}
  const fileRef = useRef(null);
  const luts = project.luts || [];
  const clipScope = scope === "clip" && !!scene;
  const current = { ...EMPTY, ...((clipScope ? scene.grade : project.grade) || {}) };
  const ids = luts.map((l) => l.id);

  function save(next) {
    const g = normaliseGrade(next, ids);
    if (clipScope) onScenes(scenes.map((s) => (s.id === scene.id ? (g ? { ...s, grade: g } : (({ grade, ...rest }) => rest)(s)) : s)));
    else onProject({ grade: g });
    setExact(null);
  }
  const set = (patch) => save({ ...current, ...patch });

  async function importLut(file) {
    if (!file) return;
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await api(`/api/projects/${project.id}/luts`, "POST", form);
      onProjectReplace(r.project);
      // use it straight away in the grade being edited
      const g = normaliseGrade({ ...current, lut: r.lut.id }, [...ids, r.lut.id]);
      if (clipScope) onScenes((localScenes ? scenes : r.project.scenes).map((s) => (s.id === scene.id ? { ...s, grade: g } : s)));
      else onProject({ grade: g });
      notify?.(`LUT “${r.lut.name}” imported (${r.lut.size}-point cube).`, "success");
    } catch (e) {
      notify?.(e.message || String(e), "error");
    }
  }

  async function removeLut(id) {
    try {
      const p = await api(`/api/projects/${project.id}/luts/${id}`, "DELETE");
      onProjectReplace(p);
    } catch (e) {
      notify?.(e.message || String(e), "error");
    }
  }

  async function showExact() {
    if (!scene) return;
    setExact({ busy: true });
    try {
      const t = Math.max(0, playheadInScene).toFixed(2);
      const base = `/api/projects/${project.id}/scenes/${scene.id}/frame.jpg?t=${t}&w=640&_=${Date.now()}`;
      const load = async (g) => {
        const r = await fetch(frameUrl ? frameUrl(t, g) : `${base}&grade=${g}`);
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Could not render the frame.");
        return URL.createObjectURL(await r.blob());
      };
      const [before, after] = await Promise.all([load(false), load(true)]);
      setExact({ before, after });
    } catch (e) {
      setExact({ error: e.message || String(e) });
    }
  }

  const groups = [...new Set(GRADE_SLIDERS.map((s) => s.group))];
  const clipCount = scenes.filter((s) => s.grade).length;
  const anyGrade = gradeIsActive(project.grade) || clipCount > 0;
  return (
    <div className="inspector-content cs fx grade-panel">
      <div className="section-label">
        <span>COLOUR GRADE</span>
        <button
          type="button"
          className={`grade-compare ${bypass ? "on" : ""}`}
          aria-pressed={!!bypass}
          disabled={!anyGrade}
          title="Show the player without the colour grade (before) or with it (after)"
          onClick={() => onBypass(!bypass)}
        >
          <SplitSquareHorizontal size={13} /> {bypass ? "Before" : "After"}
        </button>
      </div>
      <div className="fx-seg" role="group" aria-label="What the grade applies to">
        <button aria-pressed={!clipScope} onClick={() => setScope("video")}>
          Whole video{gradeIsActive(project.grade) ? " •" : ""}
        </button>
        <button aria-pressed={clipScope} disabled={!scene} onClick={() => setScope("clip")} title={scene ? "Only the selected clip (on top of the whole-video grade)" : "Select a clip on the timeline first"}>
          This clip{scene?.grade ? " •" : ""}
        </button>
      </div>
      <p className="micro-note block">
        {clipScope
          ? "This clip only, on top of the whole-video grade. The player shows it live."
          : "Every clip and photo. The player shows it live; photos are graded once in the export, so it costs no render time on them."}
      </p>
      {groups.map((group) => (
        <div key={group} className="grade-group">
          <div className="grade-group-title">{group}</div>
          {GRADE_SLIDERS.filter((s) => s.group === group).map((s) => {
            const min = s.min ?? -100;
            const v = current[s.key] || 0;
            return (
              <label key={s.key} className="cs-slider grade-slider" title={`${s.hint}. Double-click to reset.`}>
                <span>
                  {s.label} <b>{v > 0 && min < 0 ? `+${v}` : v}</b>
                </span>
                <input
                  type="range"
                  aria-label={s.label}
                  min={min}
                  max="100"
                  value={v}
                  disabled={disabled}
                  className={min < 0 ? "centred" : ""}
                  onChange={(e) => set({ [s.key]: Number(e.target.value) })}
                  onDoubleClick={() => set({ [s.key]: 0 })}
                />
              </label>
            );
          })}
        </div>
      ))}
      <div className="grade-group">
        <div className="grade-group-title">LUT</div>
        <div className="grade-lut-row">
          <select aria-label="LUT" value={current.lut || ""} disabled={disabled} onChange={(e) => set({ lut: e.target.value || null })}>
            <option value="">No LUT</option>
            {luts.map((l) => (
              <option key={l.id} value={l.id}>{l.name}</option>
            ))}
          </select>
          <button type="button" className="grade-btn" disabled={disabled} onClick={() => fileRef.current?.click()} title="Import a .cube LUT">
            <Upload size={13} /> Import .cube
          </button>
          <input ref={fileRef} type="file" accept=".cube" hidden aria-label="Import a .cube LUT file" onChange={(e) => { importLut(e.target.files?.[0]); e.target.value = ""; }} />
        </div>
        {current.lut && (
          <>
            <label className="cs-slider grade-slider">
              <span>
                LUT strength <b>{current.lut_strength}%</b>
              </span>
              <input type="range" aria-label="LUT strength" min="0" max="100" value={current.lut_strength} disabled={disabled} onChange={(e) => set({ lut_strength: Number(e.target.value) })} />
            </label>
            <button type="button" className="text-link grade-remove-lut" disabled={disabled} onClick={() => removeLut(current.lut)}>
              <Trash2 size={12} /> Remove this LUT from the project
            </button>
            <p className="micro-note block">The player approximates a LUT; “Exact frame” shows the export's own colours.</p>
          </>
        )}
      </div>
      <div className="grade-actions">
        <button type="button" className="grade-btn" disabled={disabled || !gradeIsActive(current)} onClick={() => save(null)}>
          <RotateCcw size={13} /> Reset {clipScope ? "this clip" : "whole video"}
        </button>
        {clipScope && (
          <button
            type="button"
            className="grade-btn"
            disabled={disabled || !scene?.grade}
            title="Give every clip this clip's grade"
            onClick={() => { onScenes(scenes.map((s) => ({ ...s, grade: scene.grade }))); notify?.("Every clip has this grade now. Undo puts the old ones back.", "success"); }}
          >
            <Copy size={13} /> Apply to every clip
          </button>
        )}
        <button type="button" className="grade-btn" disabled={!scene} onClick={showExact} title="Render this frame exactly as the export will (look, grade, LUT, HDR)">
          <Camera size={13} /> Exact frame
        </button>
      </div>
      {exact && (
        <div className="grade-exact" role="region" aria-label="Exact export frame">
          {exact.busy && <p className="micro-note">Rendering the frame…</p>}
          {exact.error && <p className="micro-note error">{exact.error}</p>}
          {exact.after && (
            <div className="grade-exact-pair">
              <figure><img src={exact.before} alt="Export frame before the grade" /><figcaption>Before</figcaption></figure>
              <figure><img src={exact.after} alt="Export frame with the grade" /><figcaption>After (export)</figcaption></figure>
            </div>
          )}
        </div>
      )}
      {clipCount > 0 && !clipScope && <p className="micro-note block">{clipCount} clip{clipCount === 1 ? " has its" : "s have their"} own grade too.</p>}
    </div>
  );
}
