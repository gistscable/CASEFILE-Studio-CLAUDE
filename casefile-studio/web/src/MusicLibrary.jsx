import React, { useEffect, useMemo, useRef, useState } from "react";
import { libraryFilter } from "./musicLibrary.js";
import { useFavourites, onlyFavourites, FavStar } from "./favourites.jsx";
import { Play, Pause, Download, Check, Trash2, Sparkles, RefreshCw, Search, Music2, ExternalLink } from "lucide-react";

// v0.4.80 The music library (Edit › Audio › Music): original studio scores made here (the sports score from
// "Four goals" and many more in its spirit, for every niche) and free CC0 tracks from public no-copyright
// libraries, downloaded on request and checked against each library's checksum. Only CC0 (public domain) works
// are listed: nothing needs a credit line.

const TABS = [
  ["picks", "For this niche"],
  ["studio", "Studio scores"],
  ["cc0", "Free (CC0)"],
  ["favs", "★ Favourites"],
];
const MOOD_LABEL = { lofi: "lo-fi", stinger: "jingles" };

function mmss(s) {
  s = Math.round(+s || 0);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export { libraryFilter };

export default function MusicLibrary({ project, api, locked, onJob, onProject, onUseTrack, notify, version }) {
  const [data, setData] = useState(null);
  const [tab, setTab] = useState("picks");
  const [mood, setMood] = useState("");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(40);
  const [playing, setPlaying] = useState(null);
  const [err, setErr] = useState("");
  const audio = useRef(null);
  const niche = project.niche || "general";
  const current = project.assets?.find((a) => a.id === project.music_id)?.library_track?.id;

  const load = async () => {
    try {
      setData(await api(`/api/musiclib?niche=${encodeURIComponent(niche)}`));
      setErr("");
    } catch (e) {
      setErr(e.message || String(e));
    }
  };
  useEffect(() => {
    load();
  }, [niche, version]);
  useEffect(() => () => audio.current?.pause(), []);

  const tracks = data?.tracks || [];
  // v0.4.89 your starred tracks: their own tab (in the order you starred them), in every project
  const fav = useFavourites("music");
  const list = useMemo(() => {
    const got = libraryFilter(tracks, { tab: tab === "favs" ? "all" : tab, picks: data?.picks, mood, q });
    return tab === "favs" ? onlyFavourites(got, (t) => t.id, fav) : got;
  }, [tracks, tab, data?.picks, mood, q, fav.ids.join(",")]);
  const moods = useMemo(() => {
    const seen = new Set(tracks.flatMap((t) => t.moods || []));
    return (data?.moods || []).filter((m) => seen.has(m));
  }, [tracks, data?.moods]);
  const loaded = (data?.sources || []).filter((s) => s.loaded);

  function play(t) {
    const el = audio.current;
    if (!el) return;
    if (playing === t.id) {
      el.pause();
      setPlaying(null);
      return;
    }
    el.src = t.preview;
    el.currentTime = 0;
    el.play().then(() => setPlaying(t.id)).catch(() => {
      setPlaying(null);
      notify?.(t.kind === "studio" ? "The preview could not play." : "This track can't be previewed from here: download it first.", "error");
    });
  }
  async function post(path, body) {
    try {
      const r = await api(`/api/projects/${project.id}/musiclib/${path}`, "POST", body);
      if (r.project) {
        onProject?.(r.project);
        notify?.(r.summary || "Music set.");
        load();
      } else if (r.job_id) onJob?.(r);
    } catch (e) {
      notify?.(e.message || String(e), "error");
    }
  }
  async function useTrack(t) {
    if (onUseTrack) {
      try {
        await onUseTrack(t);
      } catch (e) {
        notify?.(e.message || String(e), "error");
      }
      return;
    }
    await post("use", { track_id: t.id });
  }
  async function remove(t) {
    try {
      await api(`/api/musiclib/track/${encodeURIComponent(t.id)}`, "DELETE");
      load();
    } catch (e) {
      notify?.(e.message || String(e), "error");
    }
  }
  const nicheLabel = { truecrime: "true crime", boxing: "boxing & MMA", general: "general documentaries" }[niche] || niche;
  const toFetch = tab === "cc0" || tab === "picks" ? list.filter((t) => t.kind === "cc0" && !t.downloaded).length : 0;

  return (
    <div className="mlib">
      <audio ref={audio} onEnded={() => setPlaying(null)} preload="none" />
      <div className="section-label">
        <span>MUSIC LIBRARY</span>
        <small>{tracks.length} tracks · no copyright claims</small>
      </div>
      <div className="mlib-tabs" role="tablist">
        {TABS.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => { setTab(k); setLimit(40); }}>
            {label}
          </button>
        ))}
      </div>
      {tab === "picks" && <p className="micro-note block">Picked for {nicheLabel}: the studio scores written for it first, then free tracks whose mood fits.</p>}
      {tab === "favs" && (
        <p className="micro-note block">
          {fav.ids.length ? "The tracks you starred (☆), in every project." : "No favourites yet. Click the star (☆) beside any track to keep it here for next time."}
        </p>
      )}
      {tab === "studio" && (
        <p className="micro-note block">
          Original music made here (synthesised, nothing sampled): free to use, no credit needed. “Use” writes the score to the length of your
          timeline; the sports score from “Four goals” is the first one.
        </p>
      )}
      {(tab === "cc0" || (tab === "picks" && !loaded.length)) && (
        <div className="mlib-sources">
          <p className="micro-note block">
            Free tracks from public libraries that dedicate them to the public domain (CC0 1.0: no copyright, no credit needed). Only CC0 works are
            listed. Each download is checked against the library’s checksum and kept with its source page and licence.
          </p>
          <div className="mlib-row-actions">
            <button className="btn" disabled={locked} onClick={() => post("refresh", { source: "all" })}>
              <RefreshCw size={13} /> {loaded.length ? "Reload the catalogues" : "Load the free catalogues"}
            </button>
            {loaded.length > 0 && (
              <button className="btn" disabled={locked} onClick={() => post("download", { niche })} title="Every free track whose mood suits this niche">
                <Download size={13} /> Download all for {nicheLabel}
              </button>
            )}
          </div>
          {tab === "cc0" && (
            <ul className="mlib-source-list">
              {(data?.sources || []).map((s) => (
                <li key={s.key}>
                  <b>{s.label}</b> <span className="mlib-lic">{s.license}</span>
                  <a href={s.home} target="_blank" rel="noreferrer" title="The source">
                    <ExternalLink size={11} />
                  </a>
                  <small>{s.about}</small>
                  <small>
                    {s.loaded ? `${s.count} tracks · ${s.downloaded} downloaded` : "Catalogue not loaded"}
                    {s.loaded && s.downloaded < s.count && (
                      <button className="text-link" disabled={locked} onClick={() => post("download", { source: s.key })}>
                        Download all {s.count - s.downloaded}
                      </button>
                    )}
                  </small>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      <div className="mlib-filter">
        <label className="mlib-search">
          <Search size={12} />
          <input aria-label="Search the music library" placeholder="Search title, artist, mood" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <div className="mlib-moods">
          <button className={!mood ? "on" : ""} onClick={() => setMood("")}>All</button>
          {moods.map((m) => (
            <button key={m} className={mood === m ? "on" : ""} onClick={() => setMood(mood === m ? "" : m)}>
              {MOOD_LABEL[m] || m}
            </button>
          ))}
        </div>
      </div>
      {err && <p className="micro-note block mg-warn">{err}</p>}
      {toFetch > 1 && tab === "cc0" && (mood || q) && (
        <button className="text-link" disabled={locked} onClick={() => post("download", { ids: list.filter((t) => t.kind === "cc0" && !t.downloaded).map((t) => t.id) })}>
          Download these {toFetch}
        </button>
      )}
      <ul className="mlib-list">
        {list.slice(0, limit).map((t) => (
          <li key={t.id} className={`mlib-track${current === t.id ? " current" : ""}`}>
            <button className="mlib-play" aria-label={playing === t.id ? `Pause ${t.title}` : `Play ${t.title}`} disabled={!t.preview} onClick={() => play(t)}>
              {playing === t.id ? <Pause size={13} /> : <Play size={13} />}
            </button>
            <div className="mlib-meta">
              <b title={t.about || t.title}>
                {t.kind === "studio" && <Sparkles size={11} className="mlib-studio" />} {t.title}
              </b>
              <small>
                {[t.kind === "studio" ? "Studio score" : t.artist, t.kind === "cc0" ? (data?.sources || []).find((s) => s.key === t.source)?.label : null,
                  t.duration ? mmss(t.duration) : t.kind === "studio" ? `${t.bpm} bpm · any length` : null].filter(Boolean).join(" · ")}
              </small>
              <span className="mlib-tags">
                {(t.moods || []).slice(0, 4).map((m) => (
                  <i key={m}>{MOOD_LABEL[m] || m}</i>
                ))}
                {t.kind === "cc0" && <i className="lic">CC0</i>}
              </span>
              {t.note && <small className="mlib-note">{t.note}</small>}
            </div>
            <div className="mlib-act">
              <FavStar on={fav.has(t.id)} label={t.title} onToggle={() => fav.toggle(t.id)} />
              {current === t.id && !onUseTrack ? (
                <span className="mlib-in"><Check size={12} /> Your music</span>
              ) : (
                <button className="btn" disabled={locked} onClick={() => useTrack(t)} title={onUseTrack ? "Add this track to the edit's audio timeline" : "Make this the project's music"}>
                  <Music2 size={12} /> {current === t.id && onUseTrack ? "Add to timeline" : "Use"}
                </button>
              )}
              {t.kind === "cc0" &&
                (t.downloaded ? (
                  <button className="icon-btn" aria-label={`Remove ${t.title} from the library`} title="Remove the downloaded file" disabled={locked} onClick={() => remove(t)}>
                    <Trash2 size={12} />
                  </button>
                ) : (
                  <button className="icon-btn" aria-label={`Download ${t.title}`} title="Download (checked against the library's checksum)" disabled={locked} onClick={() => post("download", { ids: [t.id] })}>
                    <Download size={12} />
                  </button>
                ))}
            </div>
          </li>
        ))}
      </ul>
      {list.length > limit && (
        <button className="text-link" onClick={() => setLimit(limit + 60)}>
          Show more ({list.length - limit})
        </button>
      )}
      {!list.length && data && (
        <p className="micro-note block">{tab === "cc0" && !loaded.length ? "Load the free catalogues to browse them." : tab === "favs" && !fav.ids.length ? "" : "Nothing matches."}</p>
      )}
    </div>
  );
}
