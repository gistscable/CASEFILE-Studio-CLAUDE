import React, { useEffect, useMemo, useRef, useState } from "react";
import { Download, Music2, Pause, Play, Plus, Search, Trash2, Upload } from "lucide-react";
import MusicLibrary from "./MusicLibrary.jsx";
import { useFavourites, favouritesFirst, FavStar } from "./favourites.jsx";

const shortTime = (seconds) => {
  const n = Math.max(0, Math.round(Number(seconds) || 0));
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
};

export default function FreeAudioPanel({ project, api, time, uploading, disabled, onUpload, onAddAsset, onDelete, onProject, onUseMusic, notify, version, save, tab: tabProp }) {
  const [ownTab, setTab] = useState("music");
  const tab = tabProp || ownTab; // v0.6.2 the left panel's sections pick it (as on the guided page)
  const [musicBusy, setMusicBusy] = useState(false);
  const [musicJob, setMusicJob] = useState(null);
  const [musicVersion, setMusicVersion] = useState(0);
  const pollTimer = useRef(null);

  async function finishMusicUse(nextProject, track, previousMusicId) {
    const asset = (nextProject.assets || []).find((a) => a.library_track?.id === track.id)
      || (nextProject.assets || []).find((a) => a.id === nextProject.music_id);
    onProject(nextProject);
    if (!asset) throw new Error("The music track was selected, but its project audio file was not returned.");
    const placed = await onUseMusic(asset, previousMusicId);
    if (placed === false) throw new Error("The music file was added to the project, but could not fit on its audio tracks.");
    setMusicVersion((v) => v + 1);
  }

  async function useTrack(track) {
    if (musicBusy) return;
    setMusicBusy(true);
    const previousMusicId = project.music_id;
    try {
      await save?.(true);
      const result = await api(`/api/projects/${project.id}/musiclib/use`, "POST", { track_id: track.id });
      if (result.project) {
        await finishMusicUse(result.project, track, previousMusicId);
        setMusicBusy(false);
        notify(result.summary || `${track.title} added to the free-edit audio timeline.`);
      } else if (result.job_id) {
        setMusicJob({ id: result.job_id, purpose: "use", track, previousMusicId });
        notify(track.kind === "studio" ? "Writing an original score to match the picture edit…" : "Downloading and preparing the music…", "info");
      } else {
        throw new Error("The music library did not return a project or a background job.");
      }
    } catch (e) {
      setMusicBusy(false);
      throw e;
    }
  }

  function watchLibraryJob(result) {
    if (!result?.job_id || musicBusy) return;
    setMusicBusy(true);
    setMusicJob({ id: result.job_id, purpose: "library" });
    notify("Updating the music library in the background…", "info");
  }

  useEffect(() => {
    if (!musicJob) return undefined;
    let live = true;
    const poll = async () => {
      try {
        const jobs = await api(`/api/projects/${project.id}/jobs`);
        const job = (jobs || []).find((x) => x.id === musicJob.id);
        if (!live) return;
        if (job && !["running", "queued"].includes(job.status)) {
          if (job.status !== "done") throw new Error(job.message || "The music operation did not finish.");
          if (musicJob.purpose === "use") {
            const nextProject = await api(`/api/projects/${project.id}`);
            await finishMusicUse(nextProject, musicJob.track, musicJob.previousMusicId);
            notify(job.result?.summary || `${musicJob.track.title} added to the free-edit audio timeline.`);
          } else {
            setMusicVersion((v) => v + 1);
            notify(job.result?.summary || "The music library has been updated.");
          }
          setMusicJob(null);
          setMusicBusy(false);
          return;
        }
      } catch (e) {
        if (live) {
          notify(e.message || String(e), "error");
          setMusicJob(null);
          setMusicBusy(false);
          return;
        }
      }
      if (live) pollTimer.current = setTimeout(poll, 1300);
    };
    poll();
    return () => {
      live = false;
      clearTimeout(pollTimer.current);
    };
  }, [musicJob?.id]);

  const audioAssets = (project.assets || []).filter((a) => a.kind === "audio");

  return (
    <div className="fe-audio-panel">
      {!tabProp && <div className="fe-audio-tabs" role="tablist" aria-label="Audio sources">
        {[["music", "Music library"], ["sfx", "Sound effects"], ["mine", "Your audio"]].map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? "on" : ""} onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>}
      {tab === "music" && <>
        <p className="micro-note block">Use a studio score or a free CC0 track. It is placed on an audio lane, trimmed or repeated to cover the picture, then adjustable like any other clip.</p>
        {musicBusy && <p className="fe-audio-busy">{musicJob?.purpose === "library" ? "Updating the music library…" : musicJob ? "Preparing music…" : "Adding music to the timeline…"}</p>}
        <MusicLibrary project={project} api={api} locked={disabled || musicBusy} notify={notify} version={`${version || ""}-${musicVersion}`}
          onProject={onProject} onJob={watchLibraryJob} onUseTrack={useTrack} />
      </>}
      {tab === "sfx" && <SfxLibrary project={project} api={api} time={time} disabled={disabled} save={save} onAddAsset={onAddAsset} onProject={onProject} notify={notify} />}
      {tab === "mine" && <>
        <div className="section-label"><span>YOUR AUDIO</span><small>{audioAssets.length} file{audioAssets.length === 1 ? "" : "s"}</small></div>
        <label className={`fe-audio-import ${uploading !== null ? "busy" : ""}`}>
          <Upload size={15} /> {uploading !== null ? `Importing… ${uploading}%` : "Import music, narration or a sound"}
          <input type="file" accept="audio/*,.mp3,.wav,.m4a,.aac,.ogg,.flac" multiple hidden disabled={disabled || uploading !== null}
            onChange={(e) => { const files = e.target.files; e.target.value = ""; onUpload(files); }} />
        </label>
        <p className="micro-note block">Use your own recordings or audio you have permission to use. Add a file to the timeline to trim, move, fade, mute and set its level.</p>
        {!audioAssets.length ? <p className="micro-note block">No audio imported yet.</p> : (
          <div className="fe-audio-assets">
            {audioAssets.map((asset) => (
              <div className="fe-audio-asset" key={asset.id}>
                <div className="fe-audio-asset-meta">
                  <b title={asset.name}>{asset.name}</b>
                  <small>{shortTime(asset.duration)}{asset.audio_role ? ` · ${asset.audio_role}` : ""}</small>
                </div>
                <audio controls preload="none" src={asset.url} />
                <div className="fe-audio-asset-actions">
                  <button className="btn" disabled={disabled} onClick={() => onAddAsset(asset, time)}><Plus size={12} /> Add at playhead</button>
                  <button className="icon-btn" aria-label={`Remove ${asset.name}`} disabled={disabled} onClick={() => onDelete(asset)}><Trash2 size={12} /></button>
                </div>
              </div>
            ))}
          </div>
        )}
      </>}
    </div>
  );
}

function SfxLibrary({ project, api, time, disabled, save, onAddAsset, onProject, notify }) {
  const [catalog, setCatalog] = useState(null);
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [playing, setPlaying] = useState("");
  const [adding, setAdding] = useState("");
  const audio = useRef(null);
  const notifyRef = useRef(notify);
  notifyRef.current = notify;
  const fav = useFavourites("sfx");

  useEffect(() => {
    let live = true;
    api("/api/sound/catalog")
      .then((data) => live && setCatalog(data))
      .catch((error) => live && notifyRef.current(error.message || String(error), "error"));
    return () => { live = false; };
  }, [api]);
  useEffect(() => () => audio.current?.pause(), []);

  const sounds = useMemo(() => {
    const q = query.trim().toLowerCase();
    const all = catalog?.sounds || [];
    const filtered = all.filter((sound) => (category === "all" || (category === "favs" ? fav.has(sound.id) : sound.category === category))
      && (!q || `${sound.label} ${sound.category} ${sound.id} ${sound.tags || ""}`.toLowerCase().includes(q)));
    return favouritesFirst(filtered, (sound) => sound.id, fav);
  }, [catalog, category, query, fav.ids.join(",")]);

  function audition(sound) {
    const player = audio.current;
    if (!player) return;
    if (playing === sound.id) {
      player.pause();
      setPlaying("");
      return;
    }
    player.src = `/api/sound/lib/${encodeURIComponent(sound.id)}.wav`;
    player.currentTime = 0;
    player.play().then(() => setPlaying(sound.id)).catch((error) => {
      setPlaying("");
      notify(error.message || "The sound preview could not play.", "error");
    });
  }

  async function add(sound) {
    if (adding) return;
    setAdding(sound.id);
    try {
      await save?.(true);
      const result = await api(`/api/projects/${project.id}/sound/import`, "POST", { sound_id: sound.id });
      onProject(result.project);
      const placed = onAddAsset(result.asset, time);
      if (placed !== false) notify(`${sound.label} added to the audio timeline.`);
    } catch (error) {
      notify(error.message || String(error), "error");
    } finally {
      setAdding("");
    }
  }

  const categories = catalog?.categories || [];
  return (
    <div className="fe-sfx-library">
      <audio ref={audio} preload="none" onEnded={() => setPlaying("")} />
      <div className="section-label"><span>SOUND EFFECTS LIBRARY</span><small>{catalog?.sounds?.length || 0} sounds</small></div>
      <p className="micro-note block">Preview a sound, then add it at the playhead as a normal editable audio clip. It can be moved, trimmed, faded and mixed on the timeline.</p>
      <label className="fe-sfx-search"><Search size={13} /><input aria-label="Search sound effects" placeholder="Search effects" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <div className="fe-sfx-categories" role="group" aria-label="Sound effect category">
        <button className={category === "all" ? "on" : ""} onClick={() => setCategory("all")}>All</button>
        <button className={category === "favs" ? "on" : ""} onClick={() => setCategory("favs")}>★ Favourites</button>
        {categories.map((name) => <button key={name} className={category === name ? "on" : ""} onClick={() => setCategory(name)}>{name}</button>)}
      </div>
      {!sounds.length ? <p className="micro-note block">{category === "favs" && !fav.ids.length ? "Star a sound to keep it here." : "No sounds match."}</p> : (
        <ul className="fe-sfx-list">
          {sounds.map((sound) => (
            <li key={sound.id}>
              <button className="fe-sfx-play" aria-label={`${playing === sound.id ? "Pause" : "Play"} ${sound.label}`} title="Preview" onClick={() => audition(sound)}>
                {playing === sound.id ? <Pause size={13} /> : <Play size={13} />}
              </button>
              <div className="fe-sfx-meta"><b>{sound.label}</b><small>{sound.category}</small></div>
              <FavStar on={fav.has(sound.id)} label={sound.label} onToggle={() => fav.toggle(sound.id)} />
              <button className="btn" disabled={disabled || !!adding} onClick={() => add(sound)} title="Add as an audio clip">
                {adding === sound.id ? <Download size={12} /> : <Plus size={12} />} {adding === sound.id ? "Adding…" : "Add"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
