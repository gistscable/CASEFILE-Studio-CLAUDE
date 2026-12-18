import React, { useCallback, useEffect, useMemo, useRef, useState, memo } from "react";
import {
  ArrowLeft, Upload, Play, Pause, Scissors, Trash2, Copy, Undo2, Redo2, Plus, Minus, Magnet, Eye, EyeOff,
  Volume2, VolumeX, Lock, Unlock, Type, Film, Music, Image as ImageIcon, Download, X, SkipBack, SkipForward,
  FlipHorizontal, FlipVertical, RotateCcw, Maximize2, Layers, Gauge, Palette, SlidersHorizontal,
  Images, Music2, Sticker, WandSparkles, ArrowLeftRight, Captions, Shapes, Maximize, Minimize, PanelLeft, PanelRight, Volume1, Info,
  LibraryBig,
} from "lucide-react";
import { useLibraryImport } from "./Library.jsx";
import GradePanel, { gradeFilterFor } from "./GradePanel.jsx";
import FreeAudioPanel from "./FreeAudioPanel.jsx";
import Effects from "./Effects.jsx";
import CaptionStyles from "./CaptionStyles.jsx";
import StickerPanel, { SavedStickers } from "./StickerPanel.jsx";
import StickerDialog, { StickerGallery } from "./StickerDialog.jsx";
import StickerLayer from "./StickerLayer.jsx";
import { makeTracker, grabFreeFrame, simplifyPath, TRACK } from "./tracker.js";
import MotionPanel from "./MotionPanel.jsx";
import MotionLayer, { MotionTry } from "./MotionLayer.jsx";
import CtaOverlay from "./CtaOverlay.jsx";
import FX from "./effectsSpec.json" with { type: "json" };
import CAPTION from "./captionPresets.json" with { type: "json" };
import * as T from "./freeTimeline.js";
import { normaliseCta, ctaSpots, ctaEvents, ctaSpotAlpha, ctaLength } from "./cta.js";
import { normaliseWatermark, watermarkBox, watermarkSpots } from "./watermark.js";
import { normaliseStickers, normaliseStickerKeys, newSticker, stickerAt, stickerLabel, ST } from "./stickers.js";
import { captionAt, captionCss, normaliseStyle } from "./captionStyle.js";
import { transitionId, transitionLength, transitionStyle, transitionUnder, normaliseEffects, letterboxBar } from "./effects.js";
import { graphicsAt, normaliseMotion } from "./motion.js";
import { parseSrt, normaliseFreeCaptions } from "./freeCaptions.js";

// v0.6.1 Free edit: the v0.6.0 multitrack page now includes whole-timeline overlays and captions. Import, then
// edit on a multitrack timeline: layers of video, photos and text (picture in picture, overlays) and
// tracks of sound; clips overlap, leave gaps and go anywhere. No guide, script, sign-off or
// narration rules: the export renders what is on the timeline (freeedit.py).

const LOOKS = FX.looks;
// v0.6.2 the same left tabs and sections as the guided Edit page (main.jsx LEFT_TABS), for a free edit
const FREE_TABS = [
  ["media", "Media", Images, [["all", "Library"], ["video", "Videos"], ["image", "Photos"], ["audio", "Audio files"]]],
  ["audio", "Audio", Music2, [["music", "Music"], ["sfx", "Sound effects"], ["mine", "Your audio"]]],
  ["text", "Text", Type, [["cards", "Text & styles"], ["templates", "Templates"], ["titles", "Scene titles"]]],
  ["stickers", "Stickers", Sticker, [["mark", "Point & mark"], ["text", "Text templates"], ["subscribe", "Subscribe"], ["shapes", "Arrows & shapes"], ["yours", "Yours"], ["favs", "★ Favourites"], ["saved", "Saved"], ["placed", "On your video"]]],
  ["effects", "Effects", WandSparkles, [["video", "Video effects"], ["logo", "Logo"], ["subscribe", "Subscribe"]]],
  ["transitions", "Transitions", ArrowLeftRight, null],
  ["captions", "Captions", Captions, [["cues", "Your captions"], ["styles", "Styles"], ["text", "Text"], ["box", "Box & position"]]],
  ["filters", "Filters", Palette, [["looks", "Looks"], ["grade", "Colour grade"]]],
  ["graphics", "Graphics", Shapes, null],
];
const RATES = [0.5, 1, 1.5, 2];
const FONTS = Object.entries(CAPTION.fonts);
const RESOLUTIONS = ["480p", "720p", "1080p", "1440p", "2160p"];
const FPS_CHOICES = [24, 25, 30, 50, 60];
const ROW_H = { video: 56, audio: 44, effects: 36, stickers: 36, captions: 38 };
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
  const [selectedLane, setSelectedLane] = useState(null);
  const [selectedCaptionIndex, setSelectedCaptionIndex] = useState(null);
  const [stickerId, setStickerId] = useState(null);
  const [stickerDialog, setStickerDialog] = useState(false);
  const [stickerPickingId, setStickerPickingId] = useState(null);
  const [stickerTracking, setStickerTracking] = useState(null);
  const trackRef = useRef(null);
  const panelNav = useRef(null);
  const [leftSub, setLeftSub] = useState({});
  const textSub = leftSub.text || "cards";
  const [rightFocus, setRightFocus] = useState(null); // v0.6.2 what the right panel shows: clip | sticker | graphic
  const [rate, setRate] = useState(1); // v0.6.2 the preview's playback speed
  const rateRef = useRef(1);
  const [master, setMaster] = useState({ volume: 1, muted: false }); // v0.6.2 the preview's volume (not the export's)
  const [hideLeft, setHideLeft] = useState(false);
  const [hideRight, setHideRight] = useState(false);
  const [full, setFull] = useState(false);
  const centerRef = useRef(null);
  const [motionId, setMotionId] = useState(null);
  const [motionTry, setMotionTry] = useState(null);
  const [motionStatus, setMotionStatus] = useState("idle");
  const [hoverLook, setHoverLook] = useState(null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [pps, setPps] = useState(48); // timeline pixels a second
  const [snapOn, setSnapOn] = useState(true);
  const [panel, setPanel] = useState("media");
  const [inspector, setInspector] = useState("video");
  const [saveState, setSaveState] = useState("saved");
  const [uploading, setUploading] = useState(null);
  // v0.6.4 "From finished videos": the free edit gets its own copy in its media bin
  const fromLibrary = useLibraryImport(api, initial.id, {
    onProject: (p) => { setProject((cur) => ({ ...cur, assets: p.assets })); onReplace?.(p); },
    report: (e) => notify(e.message || String(e), "error"),
    notify: (m) => notify(m),
  });
  const [exporting, setExporting] = useState(false);
  const [bypass, setBypass] = useState(false);
  const [dims, setDims] = useState({}); // asset id -> [width, height] as the browser decodes it
  const [frameThumb, setFrameThumb] = useState(null);
  useEffect(() => { if (motionId) setRightFocus("graphic"); }, [motionId]);
  useEffect(() => { if (stickerId) setRightFocus("sticker"); }, [stickerId]);
  useEffect(() => { if (selected) setRightFocus("clip"); }, [selected]);
  useEffect(() => {
    const on = () => setFull(!!document.fullscreenElement && document.fullscreenElement === centerRef.current);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);
  const pending = useRef(null);
  const timer = useRef(null);
  const saveInFlight = useRef(null);
  const rev = useRef(0);
  const tlRef = useRef(tl);
  tlRef.current = tl;
  const projectRef = useRef(project);
  projectRef.current = project;

  useEffect(() => {
    panelNav.current?.querySelector(".on")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [panel]);

  const assets = useMemo(() => Object.fromEntries((project.assets || []).map((a) => [a.id, a])), [project.assets]);
  const total = useMemo(() => T.totalDuration(tl), [tl]);
  const canvas = T.CANVAS[project.aspect] || T.CANVAS["16:9"];
  const sel = tl.clips.find((c) => c.id === selected) || null;
  const selAsset = sel ? assets[sel.asset_id] : null;
  const selTrack = sel ? T.trackOf(tl, sel.track) : null;
  const ctaPlaceRows = useMemo(() => ctaSpots(project, [], () => [], true, total), [project, total]);
  const ctaEventRows = useMemo(() => ctaEvents(project, [], () => [], total), [project, total]);
  const ctaNatural = ctaPlaceRows[0]?.natural || ctaLength(normaliseCta(project.cta), project.assets || []);
  const mainTrack = T.mainTrack(tl);
  const mainClips = useMemo(() => (tl.clips || []).filter((c) => c.track === mainTrack?.id)
    .sort((a, b) => a.start - b.start || a.id.localeCompare(b.id)), [tl, mainTrack?.id]);
  // v0.6.2 the clip a transition is set on: the selected photo or video on the main track, else the one at the playhead
  const pictureClip = (c) => !!c && c.type === "media" && ["image", "video"].includes(assets[c.asset_id]?.kind) && c.track === mainTrack?.id;
  const trClip = pictureClip(sel) ? sel : mainClips.find((c) => pictureClip(c) && time >= c.start && time < T.clipEnd(c)) || null;
  const transitionIndex = mainClips.findIndex((c) => c.id === trClip?.id);
  const transitionPrevious = transitionIndex > 0 ? mainClips[transitionIndex - 1] : null;
  const transitionEligible = !!trClip;
  const transitionChoice = T.transitionOf(trClip);
  const transitionScene = transitionEligible ? {
    ...trClip,
    duration: trClip.dur,
    transition: transitionChoice.kind,
    transition_duration: transitionLength({ transition: transitionChoice.kind, transition_duration: transitionChoice.length }, trClip.dur),
  } : null;
  const transitionAdjacent = !!(transitionEligible && transitionPrevious &&
    Math.abs(T.clipEnd(transitionPrevious) - trClip.start) < 1 / T.FPS / 2);
  const captionCues = useMemo(() => normaliseFreeCaptions(project.free_captions), [project.free_captions]);
  // v0.6.2 the tiles of Looks, Effects and Logo show your real picture: the player's frame at the playhead (taken
  // when it stops), else the first photo or video of the edit
  const firstPicture = useMemo(() => {
    const c = (tl.clips || []).filter((x) => x.type === "media" && ["image", "video"].includes(assets[x.asset_id]?.kind)).sort((x, y) => x.start - y.start)[0];
    const a = c ? assets[c.asset_id] : (project.assets || []).find((x) => x.kind === "image" || (x.kind === "video" && x.thumbnail));
    return a ? a.thumbnail || a.url : null;
  }, [tl.clips, assets]);
  useEffect(() => {
    if (playing || !["effects", "filters"].includes(panel)) return undefined;
    let tries = 0;
    let id = 0;
    const take = () => {
      const url = grabPicture(document.querySelector(".fe .fe-canvas"));
      if (url) setFrameThumb(url);
      else if (tries++ < 4) id = setTimeout(take, 500);
      else setFrameThumb(firstPicture);
    };
    id = setTimeout(take, 300);
    return () => clearTimeout(id);
  }, [Math.round(time * 4), playing, panel, tl, firstPicture]);
  const stickerLaneItems = useMemo(() => normaliseStickers(project.stickers, project.assets || []).map((sticker) => ({
    id: `sticker:${sticker.id}`, entityId: sticker.id, kind: "sticker", start: sticker.start,
    end: sticker.start + sticker.length, label: stickerLabel(sticker, project.assets || []),
  })), [project.stickers, project.assets]);
  const effectLaneItems = useMemo(() => {
    const items = normaliseMotion(project.motion).items.map((item) => ({
      id: `motion:${item.id}`, entityId: item.id, kind: "motion", start: Number(item.start), end: Number(item.end),
      label: item.title || item.heading || item.lines?.[0]?.text || "Motion graphic", status: item.status,
    })).filter((item) => Number.isFinite(item.start) && Number.isFinite(item.end) && item.end > item.start);
    ctaEventRows.forEach(([start, end, event], index) => items.push({
      id: `cta:${event?.key || index}`, entityId: event?.key, kind: "cta", start, end, label: "Subscribe animation",
    }));
    const mainId = T.mainTrack(tl)?.id;
    for (const clip of tl.clips) {
      if (clip.track !== mainId || clip.type !== "media" || !["image", "video"].includes(assets[clip.asset_id]?.kind)) continue;
      const transition = T.transitionOf(clip);
      if (transition.kind === "none") continue;
      items.push({ id: `transition:${clip.id}`, entityId: clip.id, kind: "transition", start: clip.start,
        end: Math.min(T.clipEnd(clip), clip.start + transition.length), label: `${transition.kind} transition` });
    }
    return items.filter((item) => Number.isFinite(item.start) && Number.isFinite(item.end) && item.end > item.start)
      .sort((a, b) => a.start - b.start || a.end - b.end);
  }, [project.motion, ctaEventRows, tl, assets]);

  // ------------------------------------------------------------ saving
  const save = useCallback(async function flush(throwOnError = false) {
    clearTimeout(timer.current);
    if (saveInFlight.current) {
      try {
        await saveInFlight.current;
      } catch (e) {
        if (throwOnError) throw e;
      }
    }
    const body = pending.current;
    if (!body) return;
    pending.current = null;
    const mine = rev.current;
    setSaveState("saving");
    const request = (async () => {
      try {
        const p = await api(`/api/projects/${projectRef.current.id}`, "PATCH", body);
        const latest = pending.current ? { ...p, ...pending.current } : p;
        setProject(latest);
        onReplace?.(latest);
        if (rev.current === mine && p.timeline) setTl(p.timeline); // the server's checked copy, unless you edited since
        setSaveState(pending.current ? "pending" : "saved");
      } catch (e) {
        // Keep the failed patch (with newer edits taking precedence) so a later Save can retry it.
        pending.current = { ...body, ...(pending.current || {}) };
        setSaveState("error");
        if (!throwOnError) notify(e.message || String(e), "error");
        throw e;
      }
    })();
    saveInFlight.current = request;
    try {
      await request;
    } catch (e) {
      if (throwOnError) throw e;
      return;
    } finally {
      if (saveInFlight.current === request) saveInFlight.current = null;
    }
    if (pending.current) return flush(throwOnError);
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
  const setProjectAndSave = useCallback((changes) => {
    setProject((p) => ({ ...p, ...changes }));
    queue(changes);
  }, [queue]);

  useEffect(() => () => {
    if (trackRef.current) trackRef.current.stop = true;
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
      const t = c.at + ((now - c.from) / 1000) * rateRef.current;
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
  const changeRate = (r) => {
    // the clock restarts from where it is, at the new speed
    clock.current.at = clock.current.at + ((performance.now() - clock.current.from) / 1000) * rateRef.current;
    clock.current.from = performance.now();
    if (!playing) clock.current.at = time;
    rateRef.current = r;
    setRate(r);
  };
  const seek = useCallback((t) => {
    const v = Math.max(0, Math.min(T.totalDuration(tlRef.current) || 0, t));
    clock.current.at = v;
    clock.current.from = performance.now();
    setTime(v);
  }, []);

  // ------------------------------------------------------------ editing actions
  function addAsset(asset, at = time, trackId = null) {
    if (!asset) return false;
    const r = T.addMedia(tlRef.current, asset, at, trackId);
    if (!r) {
      notify(`A free edit has up to ${T.MAX_TRACKS} tracks.`, "error");
      return false;
    }
    commit(r.tl);
    setSelectedLane(null);
    setSelectedCaptionIndex(null);
    setSelected(r.clip.id);
    setInspector(T.hasSound(asset) && !T.hasPicture(asset) ? "audio" : "video");
    if (needsProxy(asset)) makeProxy(asset);
    return true;
  }

  function useLibraryMusic(asset, previousMusicId) {
    if (!asset || !T.hasSound(asset)) return false;
    const current = tlRef.current;
    const removedClips = current.clips.filter((clip) => previousMusicId && previousMusicId !== asset.id &&
      clip.asset_id === previousMusicId && T.trackOf(current, clip.track)?.kind === "audio");
    let next = { ...current, clips: current.clips.filter((clip) => !removedClips.some((removed) => removed.id === clip.id)) };
    let placed = next.clips.find((clip) => clip.asset_id === asset.id && T.trackOf(next, clip.track)?.kind === "audio");
    if (!placed) {
      const trackMap = new Map(next.tracks.map((track) => [track.id, track]));
      const pictureEnd = Math.max(0, ...next.clips.filter((clip) => trackMap.get(clip.track)?.kind === "video").map(T.clipEnd));
      const target = pictureEnd || T.totalDuration(next) || T.mediaLength(asset);
      const result = T.addLoopedAudio(next, asset, target, projectRef.current.music_volume ?? 0.12);
      if (!result.firstClip) return false;
      next = result.tl;
      placed = result.firstClip;
      if (!result.complete) notify("Music was placed only up to a timeline capacity limit. Shorten the picture or free up clip and track space.", "info");
    }
    commit(next);
    setSelectedLane(null);
    setSelectedCaptionIndex(null);
    setSelected(placed.id);
    setInspector("audio");
    seek(placed.start);
    return true;
  }

  function openLeft(tab, sub) {
    setPanel(tab);
    if (sub) setLeftSub((cur) => ({ ...cur, [tab]: sub }));
  }

  function selectTimelineLane(item) {
    if (!item) return;
    stopStickerFollow();
    setPlaying(false);
    setSelectedLane({ kind: item.kind, id: item.id });
    setSelected(null);
    setSelectedCaptionIndex(null);
    setStickerId(null);
    setMotionId(null);
    seek(item.start);
    if (item.kind === "caption") {
      setSelectedCaptionIndex(item.cueIndex);
      openLeft("captions", "cues");
    } else if (item.kind === "sticker") {
      setStickerId(item.entityId);
      openLeft("stickers", "placed");
    } else if (item.kind === "motion") {
      setMotionId(item.entityId);
      setPanel("graphics");
    } else if (item.kind === "transition") {
      setSelected(item.entityId);
      setPanel("transitions");
    } else if (item.kind === "cta") {
      openLeft("effects", "subscribe");
    }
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
    const r = T.addText(tlRef.current, time, preset.text || "Your text", preset.style, preset.transform, preset.duration || T.STILL_SECONDS);
    if (!r) return;
    commit(r.tl);
    setSelectedLane(null);
    setSelectedCaptionIndex(null);
    setSelected(r.clip.id);
    setInspector("text");
  }
  function addSceneTitle(clip, index, title) {
    const heading = String(title || "").trim().slice(0, 100);
    if (!clip || !heading) return notify("Enter a title and choose a video or photo clip first.", "info");
    const text = `SCENE ${String(index + 1).padStart(2, "0")}\n${heading}`;
    const r = T.addText(tlRef.current, clip.start, text,
      { font: "inter-black", size: 0.055, color: "#ffffff", bg: "#090a0c", bg_opacity: 0.56, align: "left" },
      { x: -0.26, y: -0.30 }, clip.dur);
    if (!r) return notify("There is no free video layer for this title. Add or unlock a video track first.", "error");
    commit(r.tl);
    setSelectedLane(null);
    setSelectedCaptionIndex(null);
    setSelected(r.clip.id);
    setStickerId(null);
    setInspector("text");
    setPlaying(false);
    setTime(clip.start);
    notify("Scene title added as an editable text overlay across the selected clip.");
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

  // v0.6.2 a photo for a cinematic graphic: into the project's media (not onto the timeline), then onto the graphic
  async function uploadGraphicPhoto(file) {
    if (!file) return null;
    try {
      await save();
      const before = new Set((projectRef.current.assets || []).map((a) => a.id));
      const form = new FormData();
      form.append("files", file);
      const p = await api(`/api/projects/${projectRef.current.id}/upload`, "POST", form);
      setProject(p);
      onReplace?.(p);
      const added = p.assets.filter((a) => !before.has(a.id) && a.kind === "image").at(-1);
      if (!added) notify("That file was not recognised as a photo.", "error");
      return added || null;
    } catch (e) {
      notify(e.message || String(e));
      return null;
    }
  }

  async function uploadOverlayAsset(file, role) {
    if (!file) return null;
    try {
      await save();
      const before = new Set((projectRef.current.assets || []).map((a) => a.id));
      const form = new FormData();
      form.append("files", file);
      const p = await api(`/api/projects/${projectRef.current.id}/upload`, "POST", form);
      const expected = role === "animation" ? "video" : "image";
      const added = p.assets.filter((a) => !before.has(a.id) && a.kind === expected).at(-1);
      setProject(p);
      onReplace?.(p);
      if (!added) throw new Error(`The uploaded file was not recognised as ${expected} media.`);
      if (role === "sticker") {
        const existing = normaliseStickers(p.stickers, p.assets || []);
        const item = newSticker("image", time, added.id, existing);
        const changes = { stickers: normaliseStickers([...existing, item], p.assets || []) };
        setProject((cur) => ({ ...cur, ...changes }));
        queue(changes);
        setStickerId(item.id);
        setSelected(null);
        setStickerDialog(false);
        notify(`${added.name} added as a sticker.`);
        return added;
      }
      const changes = role === "logo"
        ? { watermark: { ...normaliseWatermark(p.watermark), enabled: true, asset_id: added.id } }
        : role === "animation"
          ? { cta: { ...normaliseCta(p.cta), enabled: true, source: "file", file_id: added.id } }
          : { cta: { ...normaliseCta(p.cta), enabled: true, source: "casefile", asset_id: added.id } };
      setProject((cur) => ({ ...cur, ...changes }));
      queue(changes);
      notify(`${added.name} added to the project.`);
      return added;
    } catch (e) {
      notify(e.message || String(e), "error");
      return null;
    }
  }

  async function needPreview(assetId) {
    try {
      const a = await api(`/api/projects/${projectRef.current.id}/assets/${assetId}/preview`, "POST");
      setProject((p) => p.id === projectRef.current.id
        ? { ...p, assets: p.assets.map((x) => (x.id === a.id ? { ...x, ...a } : x)) }
        : p);
    } catch (e) {
      setProject((p) => ({ ...p, assets: p.assets.map((x) => (x.id === assetId ? { ...x, preview_error: e.message || String(e) } : x)) }));
      notify(e.message || String(e), "warning");
    }
  }

  function addSticker(kind, assetId = null, preset = null) {
    const assetsNow = projectRef.current.assets || [];
    const list = normaliseStickers(projectRef.current.stickers, assetsNow);
    const fresh = newSticker(kind, time, assetId, list);
    const item = preset ? { ...fresh, ...preset, id: fresh.id, start: fresh.start, kind } : fresh;
    const next = normaliseStickers([...list, item], assetsNow);
    setProjectAndSave({ stickers: next });
    setStickerId(fresh.id);
    setSelected(null);
    setStickerDialog(false);
    openLeft("stickers", "placed");
    setStickerPickingId(null);
    setStickerTracking(null);
    return next.find((sticker) => sticker.id === fresh.id);
  }

  function editSticker(id, patch, local = null) {
    const assetsNow = projectRef.current.assets || [];
    const list = normaliseStickers(projectRef.current.stickers, assetsNow);
    const current = list.find((s) => s.id === id);
    if (!current) return;
    const values = typeof patch === "function" ? patch(current) : patch;
    let changed = { ...current, ...values };
    if (local !== null && current.keyframes.length && ("x" in values || "y" in values || "size" in values || "opacity" in values || "ratio" in values)) {
      const at = Math.max(0, Math.min(current.length, local));
      const value = stickerAt(current, at);
      const near = current.keyframes.find((k) => Math.abs(k.t - at) < 0.05);
      const key = { t: at, x: value.x, y: value.y, size: value.size, opacity: value.raw, ...(near ? { ease: near.ease } : {}), ...values };
      changed = { ...current, keyframes: normaliseStickerKeys([...current.keyframes.filter((k) => Math.abs(k.t - at) >= 0.05), key], current.length, current) };
    }
    const next = normaliseStickers(list.map((s) => (s.id === id ? changed : s)), assetsNow);
    setProjectAndSave({ stickers: next });
  }

  function stopStickerFollow() {
    if (trackRef.current) trackRef.current.stop = true;
    setStickerPickingId(null);
  }

  async function followSticker(id, point = null) {
    if (trackRef.current) return;
    const assetsNow = projectRef.current.assets || [];
    const list = normaliseStickers(projectRef.current.stickers, assetsNow);
    const sticker = list.find((item) => item.id === id);
    const box = document.querySelector(".fe-canvas");
    if (!sticker || !box) {
      notify("Add a sticker and put the playhead over it before following a target.", "info");
      return;
    }
    const t0 = Math.max(0, Math.min(sticker.length - TRACK.step, time - sticker.start));
    const initial = stickerAt(sticker, t0);
    const start = point ? { x: point.x, y: point.y } : { x: initial.x, y: initial.y };
    const run = { stop: false };
    trackRef.current = run;
    setStickerPickingId(null);
    setPlaying(false);
    setStickerTracking({ id, progress: 0 });
    const frame = () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const settle = async () => {
      await frame();
      const until = Date.now() + 2500;
      for (;;) {
        const visible = (el) => {
          const css = window.getComputedStyle(el);
          return css.display !== "none" && css.visibility !== "hidden";
        };
        const videos = [...box.querySelectorAll("video.fe-layer")].filter(visible);
        const images = [...box.querySelectorAll("img.fe-layer")].filter(visible);
        const ready = videos.every((video) => !video.seeking && video.readyState >= 2) &&
          images.every((image) => image.complete && image.naturalWidth > 0);
        if (ready || Date.now() > until || run.stop) break;
        await new Promise((resolve) => setTimeout(resolve, 30));
      }
      await frame();
    };
    const points = [];
    let note = "";
    try {
      setTime(sticker.start + t0);
      await settle();
      const tracker = makeTracker();
      const first = grabFreeFrame(box);
      if (!first || !tracker.start(first, start.x, start.y, initial.size)) {
        throw new Error("Casefile could not read this preview frame. Try a local image or video and make sure the target is visible.");
      }
      points.push({ t: t0, ...start });
      const steps = Math.floor((sticker.length - t0) / TRACK.step);
      for (let i = 1; i <= steps && !run.stop; i++) {
        const local = Math.round((t0 + i * TRACK.step) * 1000) / 1000;
        setTime(sticker.start + local);
        await settle();
        if (run.stop) break;
        const picture = grabFreeFrame(box);
        const match = picture && tracker.next(picture);
        if (!match || match.lost) {
          note = `Lost it at ${(sticker.start + local).toFixed(1)} s (the target left the picture or the shot changed). The path stops at its last match.`;
          break;
        }
        points.push({ t: local, x: match.x, y: match.y });
        setStickerTracking({ id, progress: i / Math.max(1, steps) });
      }
      if (run.stop) note = "Stopped. The path so far is kept.";
      const path = simplifyPath(points).map((p) => {
        const value = stickerAt(sticker, p.t);
        return { t: p.t, x: p.x, y: p.y, size: value.size, opacity: value.raw, ease: "linear" };
      });
      const currentAssets = projectRef.current.assets || [];
      const current = normaliseStickers(projectRef.current.stickers, currentAssets);
      setProjectAndSave({ stickers: current.map((item) => {
        if (item.id !== id) return item;
        const before = item.keyframes.filter((key) => key.t < t0 - 0.02);
        if (!before.length && t0 > 0.001) {
          const base = stickerAt(item, 0);
          before.push({ t: 0, x: base.x, y: base.y, size: base.size, opacity: base.raw, ease: "linear" });
        }
        return { ...item, keyframes: normaliseStickerKeys([...before, ...path], item.length, item) };
      }) });
      const seconds = points.length > 1 ? points[points.length - 1].t - t0 : 0;
      note = `${note ? `${note} ` : ""}Followed for ${seconds.toFixed(1)} s · ${path.length} keyframes.`;
    } catch (error) {
      note = error.message || String(error);
    } finally {
      if (trackRef.current === run) trackRef.current = null;
      setStickerTracking({ id, done: true, note });
      setTime(sticker.start + t0);
      notify(note || "Follow complete.");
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
      else if (e.key === "Escape") {
        if (stickerPickingId || trackRef.current) stopStickerFollow();
        else if (document.fullscreenElement) return;
        else if (rightFocus === "graphic" && motionId) setMotionId(null);
        else if (rightFocus === "sticker" && stickerId) setStickerId(null);
        else setSelected(null);
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  });

  // ------------------------------------------------------------ page
  const saveLabel = { saved: "Saved", saving: "Saving…", pending: "Saving…", error: "Not saved" }[saveState];
  const undoName = project.history?.undo?.slice(-1)[0];
  const redoName = project.history?.redo?.slice(-1)[0];

  function setClipTransition(patch) {
    if (!transitionEligible) return;
    const current = T.transitionOf(trClip);
    const kind = transitionId(patch.transition ?? current.kind);
    const length = Number(patch.transition_duration ?? current.length);
    const cur = tlRef.current;
    commit({ ...cur, clips: cur.clips.map((c) => c.id === trClip.id ? T.setTransition(c, kind, length) : c) });
  }

  // v0.6.2 "Use it on every clip of the main video track"
  function setAllTransitions(patch, label) {
    const kind = transitionId(patch.transition);
    const length = Number(patch.transition_duration) || 0.5;
    const cur = tlRef.current;
    const main = T.mainTrack(cur);
    commit({ ...cur, clips: cur.clips.map((c) => c.track === main?.id && c.type === "media" && ["image", "video"].includes(assets[c.asset_id]?.kind) ? T.setTransition(c, kind, length) : c) });
    notify(`${label || "This transition"} is on every clip of the main video track now. Undo puts the old ones back.`, "info");
  }

  async function suggestGraphics(body = {}) {
    await save();
    const r = await api(`/api/projects/${projectRef.current.id}/motion/suggest`, "POST", body);
    setProject(r.project);
    onReplace?.(r.project);
    const what = body.engine === "cinematic" ? "cinematic graphic" : body.engine === "sports" ? "sports graphic" : "motion graphic";
    notify(r.added ? `${r.added} ${what}${r.added > 1 ? "s" : ""} suggested from timed caption cues. Review each one, then approve it.` : `No caption cues support a ${what}.`, "info");
    return r;
  }

  async function presentGraphics(body = {}) {
    await save();
    const r = await api(`/api/projects/${projectRef.current.id}/motion/present`, "POST", body);
    if (r.project) {
      setProject(r.project);
      onReplace?.(r.project);
      notify(r.applied ? `Presentation applied to ${r.applied} graphic${r.applied > 1 ? "s" : ""}. Undo puts them back.` : "Nothing to change.", "info");
    }
    return r;
  }

  function renderEffectPanel(only) {
    const picOf = (c) => { const a = assets[c?.asset_id]; return a ? a.thumbnail || (a.kind === "image" ? a.url : null) : null; };
    const isTr = only.includes("transitions");
    const thumb = isTr ? picOf(trClip) : frameThumb || picOf(sel);
    const prevThumb = picOf(transitionPrevious);
    return (
      <>
        {panel === "transitions" && transitionEligible && (mainTrack?.hidden || (transitionPrevious && !transitionAdjacent)) && (
          <p className="micro-note block mg-warn fe-transition-note">
            {mainTrack?.hidden ? "The main video track is hidden, so its transitions will appear again when you unhide it." : "There is a gap before this clip, so only “Fade in and out” shows; a blend from the clip before is not exported."}
          </p>
        )}
        <Effects only={only} project={project} scene={transitionScene} sceneIndex={Math.max(0, transitionIndex)} thumb={thumb} prevThumb={prevThumb}
          unit="clip" onAllScenes={isTr && transitionEligible ? setAllTransitions : undefined}
          disabled={exporting || (panel === "transitions" && !transitionEligible)} onProject={setProjectAndSave} onScene={setClipTransition}
          onHoverLook={setHoverLook} ctaEvents={ctaEventRows} ctaSpots={ctaPlaceRows} ctaNatural={ctaNatural} playhead={time}
          sceneStart={sel?.start || 0} onSeek={(at) => { setPlaying(false); seek(at); }}
          api={api} onUploadBanner={(file, animation = false) => uploadOverlayAsset(file, animation === true ? "animation" : "banner")}
          onUploadLogo={(file) => uploadOverlayAsset(file, "logo")} onPlayCta={(at) => { seek(at); setPlaying(true); }} />
      </>
    );
  }

  function renderMotionPanel(mode) {
    return <MotionPanel freeEdit focus={mode === "focus"} listOnly={mode === "list"} project={project} time={time} playing={playing} selectedId={motionId}
      onSelect={(id) => { setMotionId(id); if (id) { setSelected(null); setStickerId(null); setRightFocus("graphic"); setHideRight(false); } }}
      onChange={(motion) => setProjectAndSave({ motion })} onSuggest={suggestGraphics}
      onDraft={async (body) => (await api(`/api/projects/${projectRef.current.id}/motion/draft`, "POST", body)).item}
      onCinematic={(kind, body) => api(`/api/projects/${projectRef.current.id}/motion/cinematic/${kind}`, "POST", body)}
      onPresent={presentGraphics} onSeek={(at) => { setPlaying(false); seek(at); }}
      onPlayFrom={(at) => { seek(at); setPlaying(true); }} previewStatus={motionStatus} disabled={exporting}
      onTry={(body) => api(`/api/projects/${projectRef.current.id}/motion/try`, "POST", body)}
      onPreview={setMotionTry} tryShown={!!motionTry} onUploadPhoto={uploadGraphicPhoto} />;
  }

  // v0.6.2 the overlay cards at the top of Effects, as on the guided page: a preview, whether it is on, a switch
  function featureCards(current) {
    const fx = normaliseEffects(project.effects);
    const wm = normaliseWatermark(project.watermark);
    const cta = normaliseCta(project.cta);
    const logoAsset = assets[wm.asset_id];
    const fxOn = [fx.grain > 0, fx.vignette > 0, fx.letterbox].filter(Boolean).length;
    const ctaReadyNow = cta.source === "file" ? !!assets[cta.file_id] : !!assets[cta.asset_id] || cta.source === "builtin" || cta.source === "animated";
    const cards = [
      ["video", "Video effects", fxOn ? `${fxOn} on` : "Off", fxOn > 0, null, "fx"],
      ["logo", "Logo", wm.enabled ? (logoAsset ? "On" : "On · choose a logo") : "Off", wm.enabled, (v) => setProjectAndSave({ watermark: { ...wm, enabled: v } }), "logo"],
      ["subscribe", "Subscribe", cta.enabled ? (ctaReadyNow ? "On" : "On · choose a banner") : "Off", cta.enabled, (v) => setProjectAndSave({ cta: { ...cta, enabled: v } }), "cta"],
    ];
    return (
      <div className="cc-feature-cards" role="group" aria-label="Overlays on your video">
        {cards.map(([sub, label, state, on, toggle, kind]) => (
          <div key={kind} className={`cc-feature ${current === sub ? "open" : ""} ${on ? "on" : ""}`}>
            <button className="cc-feature-main" aria-label={`${label} settings`} aria-current={current === sub || undefined} onClick={() => openLeft("effects", sub)}>
              <span className={`cc-feature-prev fp-${kind}`} style={frameThumb ? { backgroundImage: `url("${frameThumb}")` } : undefined}>
                {kind === "logo" && <i style={logoAsset?.url ? { backgroundImage: `url("${logoAsset.url}")` } : undefined} />}
                {kind === "cta" && <i>Subscribe</i>}
                {kind === "fx" && <i />}
              </span>
              <span className="cc-feature-name">{label}</span>
              <small className="cc-feature-state">{state}</small>
            </button>
            {toggle && <Toggle checked={!!on} label={`${label} on the video`} onChange={(v) => !exporting && toggle(v)} />}
          </div>
        ))}
      </div>
    );
  }

  function renderLeft() {
    const def = FREE_TABS.find((t) => t[0] === panel) || FREE_TABS[0];
    const [key, , , subs] = def;
    const sub = subs ? (subs.some((x) => x[0] === leftSub[key]) ? leftSub[key] : subs[0][0]) : null;
    const placedCount = normaliseStickers(project.stickers, project.assets || []).length;
    let content;
    if (key === "media") {
      content = <MediaBin kind="media" filter={sub} assets={project.assets || []} used={tl.clips} uploading={uploading}
        onUpload={(f) => upload(f)} onAdd={(a) => addAsset(a)} onDelete={deleteAsset}
        onLibrary={async () => { await save(); fromLibrary.pick(); }} />;
    } else if (key === "audio") {
      content = <FreeAudioPanel tab={sub} project={project} api={api} time={time} uploading={uploading} disabled={exporting} save={save}
        onUpload={(files) => upload(files)} onAddAsset={addAsset} onDelete={deleteAsset} onUseMusic={useLibraryMusic}
        onProject={(p) => { setProject(p); onReplace?.(p); }} notify={notify} version={version} />;
    } else if (key === "text") {
      content = sub === "cards" ? <TextPresets onAdd={addTextClip} disabled={exporting} />
        : sub === "templates" ? (
          <div className="inspector-content fe-text-templates">
            <div className="section-label"><span>CLICK TO ADD AT {T.clock(time)}</span></div>
            <p className="micro-note block">Animated text templates (an intro, words you type). Add one, then edit its lines under Stickers › On your video.</p>
            <SavedStickers disabled={exporting} empty={false} only={(item) => !!ST.catalog.find((entry) => entry.id === item.kind)?.fields}
              onAdd={(preset) => addSticker(preset.kind, null, preset)} />
            <StickerGallery tab="text" assets={project.assets || []} niche={project.niche || ""}
              grid="sticker-grid cc-sticker-grid" disabled={exporting} onAdd={(kind, assetId) => addSticker(kind, assetId)}
              onUpload={(file) => uploadOverlayAsset(file, "sticker")} />
          </div>
        ) : (
          <SceneTitles clips={mainClips.filter((clip) => clip.type === "media" && T.hasPicture(assets[clip.asset_id]))}
            assets={assets} disabled={exporting}
            onSelectClip={(clip) => { setStickerPickingId(null); setSelectedLane(null); setStickerId(null); setMotionId(null); setSelected(clip.id); setPlaying(false); }}
            onSeek={(at) => seek(at)} onAdd={addSceneTitle} />
        );
    } else if (key === "stickers") {
      content = sub === "placed" ? (
        <StickerPanel project={project} time={time} selectedId={stickerId} listOnly={!hideRight}
          onSelect={(id) => { setStickerPickingId(null); setStickerId(id); setSelected(null); setMotionId(null); if (id) { setRightFocus("sticker"); setHideRight(false); } }}
          onChange={(stickers) => setProjectAndSave({ stickers: normaliseStickers(stickers, projectRef.current.assets || []) })}
          onOpenDialog={() => openLeft("stickers", "mark")} onSeek={(at) => { setPlaying(false); seek(at); }}
          tracking={stickerTracking} picking={!!stickerPickingId} onStopFollow={stopStickerFollow}
          onFollow={followFromPanel} disabled={exporting || !!(stickerTracking && !stickerTracking.done)} />
      ) : sub === "saved" ? (
        <div className="inspector-content">
          <div className="section-label"><span>YOUR PRESETS · CLICK + ADD TO PUT ONE AT {T.clock(time)}</span></div>
          <SavedStickers disabled={exporting} onAdd={(preset) => addSticker(preset.kind, null, preset)} />
        </div>
      ) : (
        <div className="inspector-content">
          <div className="section-label">
            <span>CLICK TO ADD AT {T.clock(time)}</span>
            {placedCount > 0 && <button className="text-link" onClick={() => openLeft("stickers", "placed")}>{placedCount} on your video ↗</button>}
          </div>
          <StickerGallery tab={sub} assets={project.assets || []} niche={project.niche || ""} grid="sticker-grid cc-sticker-grid" disabled={exporting}
            onAdd={(kind, assetId) => addSticker(kind, assetId)} onUpload={(file) => uploadOverlayAsset(file, "sticker")} />
          <p className="cc-foot"><Info size={12} /> Drag a sticker in the preview to move it. Size, timing, keyframes and follow are in the right panel.</p>
        </div>
      );
    } else if (key === "effects") {
      content = <>{featureCards(sub)}{renderEffectPanel(sub === "logo" ? ["watermark"] : sub === "subscribe" ? ["cta"] : ["fx"])}</>;
    } else if (key === "transitions") {
      content = renderEffectPanel(["transitions"]);
    } else if (key === "captions") {
      content = sub === "cues" ? (
        <CaptionPanel project={project} cues={captionCues} selectedCueIndex={selectedCaptionIndex} assets={project.assets || []}
          clips={tl.clips} tracks={tl.tracks} time={time} total={total} api={api} notify={notify} disabled={exporting}
          onSeek={(at) => { setPlaying(false); seek(at); }} onProject={setProjectAndSave} />
      ) : (
        <CaptionStyles section={sub} niche={project.niche} value={project.caption_style} enabled={project.captions} disabled={exporting}
          onChange={(v) => setProjectAndSave({ caption_style: v })} onToggle={(v) => setProjectAndSave({ captions: v })} />
      );
    } else if (key === "filters") {
      content = sub === "grade" ? (
        <div className="fe-grade-left">
          {sel && sel.type === "media" && selTrack?.kind === "video" ? (
            <GradePanel key={sel.id} project={project} scene={sel} scenes={tl.clips}
              onProject={(ch) => { setProject((p) => ({ ...p, ...ch })); patchProject(ch); }} onScenes={(clips) => commit({ ...tlRef.current, clips })}
              onProjectReplace={(p) => { setProject(p); onReplace?.(p); }} api={api} bypass={bypass} onBypass={setBypass}
              playheadInScene={Math.max(0, time - sel.start)} notify={notify} localScenes
              frameUrl={(t, g) => `/api/projects/${project.id}/clips/${sel.id}/frame.jpg?t=${t}&w=640&grade=${g}&_=${Date.now()}`} />
          ) : (
            <>
              <p className="micro-note block fe-grade-note">The grade of the whole video. Select a clip on a video track to grade just that clip.</p>
              <GradePanel key="project" project={project} scene={null} scenes={tl.clips}
                onProject={(ch) => { setProject((p) => ({ ...p, ...ch })); patchProject(ch); }} onScenes={(clips) => commit({ ...tlRef.current, clips })}
                onProjectReplace={(p) => { setProject(p); onReplace?.(p); }} api={api} bypass={bypass} onBypass={setBypass} notify={notify} localScenes />
            </>
          )}
        </div>
      ) : renderEffectPanel(["looks"]);
    } else {
      content = renderMotionPanel(hideRight ? undefined : "list");
    }
    return (
      <>
        <div className="cc-tabs-wrap">
          <div ref={panelNav} className="cc-tabs fe-cc-tabs" role="tablist" aria-label="Add to your video">
            {FREE_TABS.map(([k, label, Icon]) => (
              <button key={k} role="tab" aria-selected={panel === k} aria-label={label} title={label} className={panel === k ? "active on" : ""}
                onClick={() => { if (k !== "stickers") stopStickerFollow(); setPanel(k); }}>
                <Icon size={17} />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </div>
        <div className={`cc-left-body ${subs ? "" : "no-sub"}`}>
          {subs && (
            <nav className="cc-subnav" aria-label={`${def[1]} sections`}>
              {subs.map(([k, label]) => (
                <button key={k} className={sub === k ? "active" : ""} aria-current={sub === k ? "true" : undefined} onClick={() => openLeft(key, k)}>
                  {label}
                  {key === "media" && <small>{(project.assets || []).filter((a) => k === "all" ? ["image", "video", "audio"].includes(a.kind) : a.kind === k).length}</small>}
                  {key === "stickers" && k === "placed" && placedCount > 0 && <small>{placedCount}</small>}
                </button>
              ))}
            </nav>
          )}
          <div className="cc-content inspector cc-inner fe-panel">{content}</div>
        </div>
      </>
    );
  }

  function followFromPanel(id, pick) {
    setStickerId(id);
    setSelected(null);
    setPlaying(false);
    if (pick) setStickerPickingId(id);
    else followSticker(id);
  }

  // v0.6.2 the right panel shows what is selected (as on the guided page): a graphic, a sticker or a clip; else the project
  function renderRight() {
    const motionItem = motionId ? normaliseMotion(project.motion).items.find((x) => x.id === motionId) : null;
    const stickerItem = stickerId ? normaliseStickers(project.stickers, project.assets || []).find((x) => x.id === stickerId) : null;
    const order = [rightFocus, "graphic", "sticker", "clip"];
    const show = order.find((k) => (k === "graphic" && motionItem) || (k === "sticker" && stickerItem) || (k === "clip" && sel));
    if (show === "graphic") {
      return (
        <div className="fe-insp">
          <div className="fe-insp-head">
            <span title="Graphic"><Shapes size={14} /> Graphic</span>
            <button className="fe-iconbtn" onClick={() => setMotionId(null)} aria-label="Close" title="Deselect (Esc)"><X size={14} /></button>
          </div>
          <div className="fe-insp-body cc-inner">{renderMotionPanel("focus")}</div>
        </div>
      );
    }
    if (show === "sticker") {
      return (
        <div className="fe-insp">
          <div className="fe-insp-head">
            <span title={stickerLabel(stickerItem, project.assets || [])}><Sticker size={14} /> {stickerLabel(stickerItem, project.assets || [])}</span>
            <button className="fe-iconbtn" onClick={() => { stopStickerFollow(); setStickerId(null); }} aria-label="Close" title="Deselect (Esc)"><X size={14} /></button>
          </div>
          <div className="fe-insp-body cc-inner">
            <StickerPanel focus project={project} time={time} selectedId={stickerId}
              onSelect={(id) => { setStickerPickingId(null); setStickerId(id); setSelected(null); }}
              onChange={(stickers) => setProjectAndSave({ stickers: normaliseStickers(stickers, projectRef.current.assets || []) })}
              onOpenDialog={() => openLeft("stickers", "mark")} onSeek={(at) => { setPlaying(false); seek(at); }}
              tracking={stickerTracking} picking={!!stickerPickingId} onStopFollow={stopStickerFollow}
              onFollow={followFromPanel} disabled={exporting || !!(stickerTracking && !stickerTracking.done)} />
          </div>
        </div>
      );
    }
    if (show === "clip") {
      return (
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
          onTransitions={transitionEligible ? () => openLeft("transitions") : null}
        />
      );
    }
    return (
      <ProjectPanel
        project={project}
        tl={tl}
        total={total}
        api={api}
        notify={notify}
        bypass={bypass}
        setBypass={setBypass}
        onTimeline={(next) => commit(next)}
        onProject={(ch) => { setProject((p) => ({ ...p, ...ch })); patchProject(ch); }}
        onProjectReplace={(p) => { setProject(p); onReplace?.(p); }}
        onOpen={openLeft}
      />
    );
  }

  function toggleFullscreen() {
    const el = centerRef.current;
    if (!el) return;
    if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
    else el.requestFullscreen?.().catch(() => notify("This browser would not go full screen.", "info"));
  }

  const playerGraphic = graphicsAt(project.motion, time, motionId).slice(-1)[0];
  const atPlayhead = T.picturesAt(tl, time).filter((c) => c.type === "media")[0];

  return (
    <div className="fe cc" role="main" aria-label="Free edit">
      {fromLibrary.picker}
      <header className="fe-top">
        <button className="fe-iconbtn" onClick={async () => { stopStickerFollow(); await save(); setPlaying(false); onHome(); }} title="Home" aria-label="Home">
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
          <button className="fe-export" onClick={async () => { stopStickerFollow(); await save(); setPlaying(false); setExporting(true); }} disabled={!total}>
            <Download size={15} /> Export
          </button>
        </div>
      </header>

      <div className={`fe-body ${hideLeft ? "no-left" : ""} ${hideRight ? "no-right" : ""}`}>
        {!hideLeft && <aside className="fe-left">{renderLeft()}</aside>}

        <section className={`fe-center ${full ? "is-full" : ""}`} ref={centerRef}>
          <div className="fe-player-head">
            <b>Player</b>
            <span className="fe-player-what">
              {atPlayhead ? `${assets[atPlayhead.asset_id]?.name || "Clip"} · ${T.trackOf(tl, atPlayhead.track)?.name || ""}` : total ? "Gap (background)" : "Nothing on the timeline yet"}
            </span>
            {playerGraphic && !playerGraphic.exported && (
              <button className="fe-player-tag" onClick={() => { setMotionId(playerGraphic.item.id); openLeft("graphics"); }} title="Open this graphic">
                {playerGraphic.item.status === "approved" ? "Graphic approved · export is off" : "Graphic preview · not approved"}
              </button>
            )}
            <span className="fe-player-tools">
              <button className={`fe-iconbtn ${hideLeft ? "" : "on"}`} aria-pressed={!hideLeft} onClick={() => setHideLeft((v) => !v)} title={hideLeft ? "Show the left panel" : "Hide the left panel (a bigger player)"} aria-label="Left panel"><PanelLeft size={15} /></button>
              <button className={`fe-iconbtn ${hideRight ? "" : "on"}`} aria-pressed={!hideRight} onClick={() => setHideRight((v) => !v)} title={hideRight ? "Show the right panel" : "Hide the right panel (a bigger player)"} aria-label="Right panel"><PanelRight size={15} /></button>
            </span>
          </div>
          <Monitor
            tl={tl}
            time={time}
            playing={playing}
            rate={rate}
            master={master}
            assets={assets}
            project={project}
            canvas={canvas}
            selected={sel}
            bypass={bypass}
            dims={dims}
            previewLook={hoverLook}
            stickerId={stickerId}
            stickerPicking={!!stickerPickingId}
            stickerDisabled={exporting || !!(stickerTracking && !stickerTracking.done)}
            onStickerPick={(x, y) => {
              const id = stickerPickingId;
              if (id) followSticker(id, { x, y });
            }}
            motionId={motionId}
            motionTry={motionTry}
            onMotionStatus={setMotionStatus}
            freeCaptions={captionCues}
            total={total}
            ctaNatural={ctaNatural}
            onNeedPreview={needPreview}
            onCaptionStyle={(style) => setProjectAndSave({ caption_style: style })}
            onStickerSelect={(id) => { setStickerId(id); setSelected(null); setMotionId(null); if (id) setRightFocus("sticker"); }}
            onStickerMove={(id, x, y, local) => editSticker(id, { x, y }, local)}
            onStickerResize={(id, patch, local) => editSticker(id, patch, local)}
            onDims={(id, wh) => setDims((d) => (d[id] && d[id][0] === wh[0] && d[id][1] === wh[1] ? d : { ...d, [id]: wh }))}
            onSelect={(id) => { setSelected(id); if (id) { setStickerId(null); setMotionId(null); } }}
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
            <div className="fe-transport-right">
              <label className="fe-rate" title="Preview speed (the export is not changed)">
                <Gauge size={13} />
                <select aria-label="Preview speed" value={rate} onChange={(e) => changeRate(Number(e.target.value))}>
                  {RATES.map((r) => <option key={r} value={r}>{r}×</option>)}
                </select>
              </label>
              <span className="fe-vol" title="Preview volume (the export is not changed)">
                <button className="fe-iconbtn" aria-label={master.muted ? "Unmute the preview" : "Mute the preview"} onClick={() => setMaster((m) => ({ ...m, muted: !m.muted }))}>
                  {master.muted || master.volume === 0 ? <VolumeX size={15} /> : master.volume < 0.5 ? <Volume1 size={15} /> : <Volume2 size={15} />}
                </button>
                <input type="range" min="0" max="1" step="0.05" aria-label="Preview volume" value={master.muted ? 0 : master.volume}
                  onChange={(e) => setMaster({ volume: Number(e.target.value), muted: false })} />
              </span>
              <select className="fe-aspect" aria-label="Format" value={project.aspect || "16:9"} onChange={(e) => { setProject((p) => ({ ...p, aspect: e.target.value })); patchProject({ aspect: e.target.value }); }}>
                {Object.entries(FX.formats).map(([k, f]) => <option key={k} value={k}>{f.label || k}</option>)}
              </select>
              <button className="fe-iconbtn" onClick={toggleFullscreen} aria-label={full ? "Exit full screen" : "Full screen"} title={full ? "Exit full screen (Esc)" : "Full screen"}>
                {full ? <Minimize size={15} /> : <Maximize size={15} />}
              </button>
            </div>
          </div>
        </section>

        {!hideRight && <aside className="fe-right">{renderRight()}</aside>}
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
        selectedLane={selectedLane}
        captions={captionCues}
        captionsEnabled={!!project.captions}
        effectItems={effectLaneItems}
        stickerItems={stickerLaneItems}
        onSelectLane={selectTimelineLane}
        onToggleCaptions={() => setProjectAndSave({ captions: !project.captions })}
        onSelect={(id) => { stopStickerFollow(); setSelectedLane(null); setSelectedCaptionIndex(null); setSelected(id); }}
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
        undoName={undoName}
        redoName={redoName}
        onHistory={history}
        onAddText={() => addTextClip()}
        onGraphic={() => { openLeft("graphics"); setHideLeft(false); }}
      />

      {exporting && (
        <ExportDialog project={project} api={api} total={total} notify={notify}
          onProject={(p) => { setProject(p); onReplace?.(p); }} onClose={() => setExporting(false)} />
      )}
      {stickerDialog && <StickerDialog time={time} assets={project.assets || []} niche={project.niche || ""}
        onAdd={(kind, assetId) => addSticker(kind, assetId)} onUpload={(file) => uploadOverlayAsset(file, "sticker")}
        onClose={() => setStickerDialog(false)} />}
    </div>
  );
}

// ================================================================ media bin

function Toggle({ checked, onChange, label }) {
  return (
    <button role="switch" aria-checked={checked} aria-label={label} className={`toggle ${checked ? "on" : ""}`} onClick={() => onChange(!checked)}>
      <span />
    </button>
  );
}

// v0.6.2 the picture on the player now (without the look), as a small JPEG for the Looks, Effects and Logo tiles
function grabPicture(box, w = 320) {
  if (!box) return null;
  const fr = box.getBoundingClientRect();
  if (!fr.width || !fr.height) return null;
  const h = Math.max(8, Math.round((w * fr.height) / fr.width));
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const ctx = c.getContext("2d");
  if (!ctx) return null;
  ctx.fillStyle = getComputedStyle(box).backgroundColor || "#000";
  ctx.fillRect(0, 0, w, h);
  const media = [...box.querySelectorAll("video.fe-layer, img.fe-layer")]
    .map((el, i) => ({ el, i, css: getComputedStyle(el) }))
    .filter(({ el, css }) => css.display !== "none" && css.visibility !== "hidden" && (el.tagName === "VIDEO" ? el.readyState >= 2 : el.complete && el.naturalWidth))
    .sort((a, b) => (Number(a.css.zIndex) || 0) - (Number(b.css.zIndex) || 0) || a.i - b.i);
  if (!media.length) return null;
  const k = w / fr.width;
  for (const { el, css } of media) {
    const r = el.getBoundingClientRect();
    ctx.globalAlpha = Math.min(1, Math.max(0, Number(css.opacity) || 0));
    try {
      ctx.drawImage(el, (r.left - fr.left) * k, (r.top - fr.top) * k, r.width * k, r.height * k);
    } catch {
      /* not decodable yet */
    }
  }
  try {
    return c.toDataURL("image/jpeg", 0.8);
  } catch {
    return null;
  }
}

function MediaBin({ kind, filter = "all", assets, used, uploading, onUpload, onAdd, onDelete, onLibrary }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const [q, setQ] = useState("");
  const [unused, setUnused] = useState(false);
  const [sort, setSort] = useState("newest");
  const usedIds = useMemo(() => new Set(used.map((c) => c.asset_id)), [used]);
  // v0.6.2 the guided Media tab's Library: Videos, Photos and Audio, search, "not used yet" and sorting
  let list = assets.filter((a) => (kind === "audio" ? a.kind === "audio" : filter === "all" ? ["image", "video", "audio"].includes(a.kind) : a.kind === filter))
    .filter((a) => (!q.trim() || a.name.toLowerCase().includes(q.trim().toLowerCase())) && (!unused || !usedIds.has(a.id)));
  if (sort === "oldest") list = list.slice();
  else if (sort === "newest") list = list.slice().reverse();
  else if (sort === "name") list = list.slice().sort((a, b) => a.name.localeCompare(b.name));
  else if (sort === "longest") list = list.slice().sort((a, b) => (Number(b.duration) || 0) - (Number(a.duration) || 0));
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
      {onLibrary && (
        <button className="fe-import fe-from-library" onClick={onLibrary} disabled={uploading !== null} title="Use a video from the finished videos library">
          <LibraryBig size={15} />
          <span>From finished videos</span>
        </button>
      )}
      <div className="fe-bin-tools">
        <label className="cc-search"><input aria-label="Search media" placeholder="Search media" value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <button className={`cc-chip ${unused ? "on" : ""}`} aria-pressed={unused} title="Only files that are not on the timeline yet" onClick={() => setUnused((v) => !v)}>Not used yet</button>
        <select aria-label="Sort media" value={sort} onChange={(e) => setSort(e.target.value)}>
          {[["newest", "Newest first"], ["oldest", "Oldest first"], ["name", "Name A–Z"], ["longest", "Longest first"]].map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
      </div>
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

function TextPresets({ onAdd, disabled = false }) {
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  return (
    <div className="fe-bin">
      <div className="section-label"><span>NAME CARD · LOWER THIRD</span></div>
      <p className="fe-hint">Build a manual editable lower-third at the playhead. The guided Edit’s automatic, guide-based name cards are not part of Free Edit.</p>
      <label className="fe-field">Name<input aria-label="Name card name" maxLength={80} value={name} disabled={disabled} placeholder="e.g. Dana Brooks" onChange={(e) => setName(e.target.value)} /></label>
      <label className="fe-field">Role or description<input aria-label="Name card role" maxLength={100} value={role} disabled={disabled} placeholder="e.g. Former investigator" onChange={(e) => setRole(e.target.value)} /></label>
      <button className="btn fe-namecard-add" disabled={disabled || !(name.trim() || role.trim())} onClick={() => onAdd({
        text: [name.trim(), role.trim()].filter(Boolean).join("\n"), duration: 5,
        style: { font: "inter", size: 0.052, color: "#ffffff", bg: "#111214", bg_opacity: 0.76, align: "left" },
        transform: { x: -0.27, y: 0.32 },
      })}><Plus size={13} /> Add name card at the playhead</button>
      <div className="section-label fe-text-presets-label"><span>TEXT STYLES</span></div>
      <p className="fe-hint">Click a style to add text at the playhead, on the top layer. Edit it on the right.</p>
      <div className="fe-grid">
        {TEXT_PRESETS.map((p) => (
          <button key={p.name} className="fe-textpreset" disabled={disabled} onClick={() => onAdd(p)} title={`Add “${p.name}” text`}>
            <span className="fe-textpreset-sample" style={textCss(p.style, 0.22)}>{p.name === "Lower third" ? "Name" : "Aa"}</span>
            <span className="fe-name">{p.name}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

function SceneTitles({ clips, assets, disabled, onSelectClip, onSeek, onAdd }) {
  const [clipId, setClipId] = useState("");
  const [title, setTitle] = useState("");
  const clip = clips.find((item) => item.id === clipId) || null;
  const index = clip ? clips.findIndex((item) => item.id === clip.id) : -1;
  const asset = clip ? assets[clip.asset_id] : null;
  useEffect(() => {
    if (!clips.some((item) => item.id === clipId)) setClipId(clips[0]?.id || "");
  }, [clips, clipId]);
  useEffect(() => {
    if (!clip) return;
    const raw = String(asset?.name || "").replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
    setTitle(raw || `Scene ${index + 1}`);
  }, [clip?.id]);
  return (
    <div className="fe-bin fe-scene-titles">
      <div className="section-label"><span>SCENE TITLES · FREE EDIT</span></div>
      <p className="fe-hint">Free Edit uses timeline clips rather than guided scenes. Add an editable title overlay to a photo or video; it spans that clip and can be restyled on the right.</p>
      {!clips.length ? <p className="micro-note block">Add a photo or video to the main video track to create a scene title.</p> : (
        <>
          <div className="fe-title-sources">
            {clips.map((item, i) => {
              const source = assets[item.asset_id];
              return (
                <button key={item.id} className={`fe-title-source ${item.id === clipId ? "on" : ""}`} aria-pressed={item.id === clipId}
                  onClick={() => { setClipId(item.id); onSelectClip(item); onSeek(item.start); }}>
                  <b>{String(i + 1).padStart(2, "0")}</b>
                  <span>{source?.name || "Untitled picture"}</span>
                  <small>{T.clock(item.start, true)} · {item.dur.toFixed(1)} s</small>
                </button>
              );
            })}
          </div>
          {clip && (
            <>
              <label className="fe-field">Title for scene {index + 1}
                <input aria-label={`Title for scene ${index + 1}`} maxLength={100} value={title} disabled={disabled}
                  onChange={(e) => setTitle(e.target.value)} />
              </label>
              <button className="btn fe-namecard-add" disabled={disabled || !title.trim()} onClick={() => onAdd(clip, index, title)}>
                <Plus size={13} /> Add title across this clip
              </button>
              <p className="micro-note block">This creates a regular text clip on an upper video layer, not the Edit page’s automatic guide-based scene-title system.</p>
            </>
          )}
        </>
      )}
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

function Monitor({ tl, time, playing, rate = 1, master = { volume: 1, muted: false }, assets, project, canvas, selected, bypass, dims, previewLook, stickerId, stickerPicking, stickerDisabled, onStickerPick, motionId, motionTry, onMotionStatus, freeCaptions, total, ctaNatural,
  onNeedPreview, onCaptionStyle, onStickerSelect, onStickerMove, onStickerResize, onDims, onSelect, onTransform, onCommit }) {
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

  const mainTrack = T.mainTrack(tl);
  const mainClips = (tl.clips || []).filter((c) => c.track === mainTrack?.id).sort((a, b) => a.start - b.start || a.id.localeCompare(b.id));
  const transition = (() => {
    if (!mainTrack || mainTrack.hidden) return null;
    for (let i = 1; i < mainClips.length; i++) {
      const incoming = mainClips[i];
      const asset = assets[incoming.asset_id];
      const chosen = T.transitionOf(incoming);
      const kind = transitionId(chosen.kind);
      if (incoming.type !== "media" || !["image", "video"].includes(asset?.kind) || kind === "none" || kind === "fade") continue;
      const previous = mainClips[i - 1];
      if (Math.round(T.clipEnd(previous) * T.FPS) !== Math.round(incoming.start * T.FPS)) continue;
      const seconds = Math.max(2 / T.FPS, Math.min(2, chosen.length, incoming.dur / 2));
      if (time < incoming.start || time >= incoming.start + seconds) continue;
      return { incoming, outgoing: previous, kind, length: seconds, q: Math.max(0, Math.min(1, (time - incoming.start) / seconds)) };
    }
    return null;
  })();
  const current = T.picturesAt(tl, time);
  const shownMap = new Map(current.map((c) => [c.id, c]));
  if (transition) shownMap.set(transition.outgoing.id, transition.outgoing);
  const trackOrder = new Map(tl.tracks.map((t, i) => [t.id, i]));
  const shown = [...shownMap.values()].sort((a, b) => trackOrder.get(b.track) - trackOrder.get(a.track) || a.start - b.start);
  const order = new Map(shown.map((c, i) => [c.id, i]));
  // media elements: the clips on screen now and those starting within 2.5 s (preloaded, paused)
  const nearMap = new Map(tl.clips.filter((c) => c.type !== "text" && time >= c.start - 2.5 && time < T.clipEnd(c) + 0.2).map((c) => [c.id, c]));
  if (transition) nearMap.set(transition.outgoing.id, transition.outgoing);
  const near = [...nearMap.values()];
  const look = LOOKS.find((l) => l.id === (previewLook || project.look));
  const lookCss = look && look.css && look.css !== "none" ? look.css : "";
  const mutedTracks = new Set(tl.tracks.filter((t) => t.muted).map((t) => t.id));
  const hiddenTracks = new Set(tl.tracks.filter((t) => t.hidden).map((t) => t.id));
  const filters = [];
  const liveCta = ctaEvents(project, [], () => [], total).find(([a, b]) => time >= a && time < b);
  const ctaConfig = normaliseCta(project.cta);
  const ctaBanner = liveCta && assets[ctaConfig.asset_id];
  const ctaFile = liveCta && ctaConfig.source === "file" && assets[ctaConfig.file_id];
  const activeWatermark = normaliseWatermark(project.watermark);
  const logo = activeWatermark.enabled ? assets[activeWatermark.asset_id] : null;
  const activeCaptions = project.captions ? (freeCaptions || []) : [];
  const caption = activeCaptions.length ? captionAt({ duration: total, captions_exact: true, captions: activeCaptions }, time, project.caption_style, (s) => s) : null;
  const captionStyle = caption ? captionCss(project.caption_style, size[0], size[1]) : null;
  const graphics = graphicsAt(project.motion, time, motionId);
  const pictureEffects = normaliseEffects(project.effects);
  const cinemaBar = pictureEffects.letterbox ? letterboxBar(size[0], size[1]) : 0;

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

  function applyTransitionStyle(style, clip, active, outgoing, incoming) {
    if (outgoing && transition) style.opacity *= transitionUnder(transition.kind, transition.q).prevOpacity;
    if (incoming && transition) {
      const effect = transitionStyle(transition.kind, transition.q);
      if (effect.opacity !== undefined) style.opacity *= effect.opacity;
      if (effect.transform) style.transform = `${style.transform} ${effect.transform}`;
      if (effect.filter) style.filter = [style.filter, effect.filter].filter(Boolean).join(" ");
      for (const [key, value] of Object.entries(effect)) if (!["opacity", "transform", "filter"].includes(key)) style[key] = value;
    }
    if (T.transitionOf(clip).kind === "fade" && active) {
      const span = Math.max(2 / T.FPS, Math.min(2, T.transitionOf(clip).length, clip.dur / 2));
      const local = time - clip.start;
      style.opacity *= Math.max(0, Math.min(1, local / span, (clip.dur - local) / span));
    }
    return style;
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
          const outgoing = transition?.outgoing.id === c.id;
          const incoming = transition?.incoming.id === c.id;
          const displayTime = outgoing ? Math.max(c.start, T.clipEnd(c) - 1 / T.FPS) : time;
          const asPicture = track?.kind === "video" && a.kind === "video";
          const visible = (active || outgoing) && asPicture && !hiddenTracks.has(c.track);
          const heard = active && !c.muted && !mutedTracks.has(c.track) && T.hasSound(a);
          let style = { display: "none" };
          if (asPicture) {
            const b = T.boxFor(c, dims[a.id] || [a.width, a.height], canvas);
            const [el, css] = gradeFilterFor(project, c, bypass);
            if (el) filters.push(<React.Fragment key={c.id}>{el}</React.Fragment>);
            const z = transition ? (outgoing ? 0 : 2 + (order.get(c.id) ?? 0)) : (order.get(c.id) ?? 0);
            style = applyTransitionStyle(layerStyle(c, b, displayTime, z, [lookCss, css].filter(Boolean).join(" "), visible), c, active, outgoing, incoming);
          }
          return (
            <MediaEl key={c.id} clip={c} asset={a} time={displayTime} playing={playing} active={active} heard={heard && !master.muted && master.volume > 0} video={asPicture}
              rate={rate} gain={master.volume}
              style={style} onDims={onDims} onPointerDown={visible ? (e) => startMove(e, c, "move") : undefined} />
          );
        })}
        {transition && (() => {
          const under = transitionUnder(transition.kind, transition.q);
          if (!under.colour) return null;
          const fade = transition.q <= 0.5 ? transition.q * 2 : (1 - transition.q) * 2;
          return <div className="fe-transition-under" style={{ background: under.colour, opacity: Math.max(0, fade) }} />;
        })()}
        {shown.map((c) => {
          const outgoing = transition?.outgoing.id === c.id;
          const displayTime = outgoing ? Math.max(c.start, T.clipEnd(c) - 1 / T.FPS) : time;
          const z = transition ? (outgoing ? 0 : 2 + (order.get(c.id) ?? 0)) : (order.get(c.id) ?? 0);
          if (c.type === "text") {
            const tr = { ...T.TRANSFORM, ...(c.transform || {}) };
            const opacity = T.opacityAt(c, displayTime) * (outgoing && transition ? transitionUnder(transition.kind, transition.q).prevOpacity : 1);
            return (
              <div key={c.id} className="fe-layer fe-textlayer" onPointerDown={(e) => startMove(e, c, "move")}
                style={{ left: pct(0.5 + tr.x), top: pct(0.5 + tr.y), zIndex: z, opacity,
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
          const style = applyTransitionStyle(layerStyle(c, b, displayTime, z, [lookCss, css].filter(Boolean).join(" "), true), c,
            time >= c.start && time < T.clipEnd(c), outgoing, transition?.incoming.id === c.id);
          return (
            <img key={c.id} className="fe-layer" src={a.url} alt="" draggable={false}
              onLoad={(e) => onDims(a.id, [e.target.naturalWidth, e.target.naturalHeight])}
              onPointerDown={(e) => startMove(e, c, "move")}
              style={style} />
          );
        })}
        {pictureEffects.vignette > 0 && <div className="fx-vignette fe-preview-fx" style={{ zIndex: 30,
          background: `radial-gradient(ellipse at center, transparent 42%, rgba(0,0,0,${(0.9 * pictureEffects.vignette).toFixed(3)}) 100%)` }} />}
        {pictureEffects.grain > 0 && <div className="fx-grain fe-preview-fx" style={{ zIndex: 30, opacity: (0.06 + 0.3 * pictureEffects.grain).toFixed(3) }} />}
        {cinemaBar > 0 && <>
          <div className="fx-bar top fe-preview-fx" style={{ zIndex: 30, height: cinemaBar }} />
          <div className="fx-bar bottom fe-preview-fx" style={{ zIndex: 30, height: cinemaBar }} />
        </>}
        {liveCta && (ctaBanner || ctaFile) && (
          <div className="fe-overlay-stage" style={{ zIndex: 31 }}>
            <CtaOverlay project={project} banner={ctaBanner} file={ctaFile} t={time - liveCta[0]}
              fade={ctaSpotAlpha(time, liveCta[0], liveCta[1], liveCta[2]?.natural ?? ctaNatural)}
              width={size[0]} height={size[1]} playing={playing} onNeedPreview={onNeedPreview} />
          </div>
        )}
        <div className="fe-overlay-stage" style={{ zIndex: 32 }}>
          <StickerLayer project={project} time={time} playing={playing} width={size[0]} height={size[1]}
            selectedId={stickerId} disabled={stickerDisabled} onSelect={onStickerSelect} onMove={onStickerMove} onResize={onStickerResize}
            picking={stickerPicking} onPick={onStickerPick} />
        </div>
        {motionTry ? (
          <div className="fe-overlay-stage" style={{ zIndex: 33 }}>
            <MotionTry projectId={project.id} item={motionTry.item} origin={motionTry.origin} look={project.motion?.look} width={size[0]} height={size[1]} />
          </div>
        ) : graphics.map((g, i) => (
          <div key={g.item.id} className="fe-overlay-stage" style={{ zIndex: 33 }}>
            <div className={`motion-wrap ${g.exported ? "" : "draft"}`}>
              <MotionLayer projectId={project.id} item={g.item} look={project.motion?.look} time={time} width={size[0]} height={size[1]}
                playing={playing} onStatus={i === graphics.length - 1 ? onMotionStatus : undefined} />
            </div>
          </div>
        ))}
        {logo?.kind === "image" && watermarkSpots(activeWatermark).map((spot) => {
          const b = watermarkBox(size[0], size[1], logo.width || 1, logo.height || 1, spot.position, spot.size);
          return <img key={spot.position} className="film-watermark" alt="" src={logo.url}
            style={{ left: b.x, top: b.y, width: b.w, height: b.h, opacity: spot.opacity, zIndex: 34 }} />;
        })}
        {caption && captionStyle && !((motionTry && motionTry.item.hide_captions !== false) || (!motionTry && graphics.some((g) => g.item.hide_captions))) && (
          <div className="film-captions styled fe-captions" style={{ ...captionStyle.wrap, zIndex: 104 }}
            title="Drag up or down to move captions" onPointerDown={(e) => {
              e.preventDefault();
              e.stopPropagation();
              const frame = e.currentTarget.closest(".fe-canvas").getBoundingClientRect();
              const startY = e.clientY;
              const start = normaliseStyle(project.caption_style).position;
              let latest = start;
              const move = (ev) => {
                latest = Math.min(0.85, Math.max(0.03, start + (startY - ev.clientY) / frame.height));
                onCaptionStyle({ ...normaliseStyle(project.caption_style), position: Math.round(latest * 1000) / 1000 });
              };
              const up = () => {
                window.removeEventListener("pointermove", move);
                window.removeEventListener("pointerup", up);
              };
              window.addEventListener("pointermove", move);
              window.addEventListener("pointerup", up, { once: true });
            }}>
            <span key={caption.key} className={`cap-text anim-${captionStyle.animation}`} style={captionStyle.text}>
              {caption.words.map((word, i) => <React.Fragment key={i}>{i > 0 && " "}<span style={i === caption.active ? { color: captionStyle.highlight } : undefined}>{word}</span></React.Fragment>)}
            </span>
          </div>
        )}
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
const MediaEl = memo(function MediaEl({ clip, asset, time, playing, active, heard, video, style, onDims, onPointerDown, rate = 1, gain = 1 }) {
  const ref = useRef(null);
  const src = srcOf(asset);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const target = T.sourceTime(clip, Math.max(time, clip.start));
    const len = Number(asset.duration) || 0;
    const want = len ? Math.min(target, Math.max(0, len - 0.05)) : target;
    el.playbackRate = Math.min(16, (clip.speed || 1) * rate);
    el.volume = Math.min(1, Math.max(0, T.volumeAt(clip, time) * gain));
    el.muted = !heard;
    if (playing && active) {
      if (Math.abs(el.currentTime - want) > 0.3 * Math.max(1, rate) && !el.seeking) el.currentTime = want;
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

function Timeline({ tl, assets, time, total, pps, setPps, snapOn, setSnapOn, selected, selectedLane, captions, captionsEnabled, effectItems, stickerItems,
  onSelect, onSelectLane, onToggleCaptions, onSeek, onChange, onSplit, onDelete, onDuplicate,
  onTrackFlag, onNewTrack, onDropTrack, onDropAsset, onDropFiles, canSplit, undoName, redoName, onHistory, onAddText, onGraphic }) {
  const scroller = useRef(null);
  const rows = useRef(null);
  const drag = useRef(null);
  const [ghost, setGhost] = useState(null); // the timeline while dragging (saved when the drag ends)
  const [dropAt, setDropAt] = useState(null);
  const view = ghost || tl;
  const length = Math.max(total + 10, 30);
  const width = length * pps;
  const virtualTracks = useMemo(() => [
    { id: "__effects__", kind: "effects", name: "Effects / overlays", count: effectItems.length, virtual: true },
    { id: "__stickers__", kind: "stickers", name: "Stickers", count: stickerItems.length, virtual: true },
    { id: "__captions__", kind: "captions", name: "Captions", count: captions.length, virtual: true },
  ], [effectItems.length, stickerItems.length, captions.length]);
  const displayTracks = useMemo(() => [...virtualTracks, ...view.tracks], [virtualTracks, view.tracks]);
  const tops = useMemo(() => {
    let y = 0;
    return displayTracks.map((track) => {
      const top = y;
      y += ROW_H[track.kind];
      return top;
    });
  }, [displayTracks]);
  const rowsHeight = displayTracks.reduce((h, track) => h + ROW_H[track.kind], 0);

  function trackAtY(clientY) {
    const r = rows.current.getBoundingClientRect();
    const y = clientY - r.top;
    let i = tops.findIndex((top, k) => y >= top && y < top + ROW_H[displayTracks[k].kind]);
    if (i < 0) i = y < 0 ? 0 : displayTracks.length - 1;
    return displayTracks[i];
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
      const trackId = over && !over.virtual && T.fits(over, c, asset) && !over.locked ? over.id : c.track;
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
    const trackId = t?.virtual ? null : t?.id;
    if (id) onDropAsset(id, at, trackId);
    else if (e.dataTransfer.files?.length) onDropFiles(e.dataTransfer.files, at, trackId);
  }

  const ticks = T.ticks(pps, 0, length);
  return (
    <section className="fe-timeline" aria-label="Timeline">
      <div className="fe-tl-tools">
        {onHistory && <>
          <button className="fe-iconbtn" disabled={!undoName} onClick={() => onHistory("undo")} title={undoName ? `Undo: ${undoName} (Ctrl+Z)` : "Nothing to undo"} aria-label="Undo (timeline)"><Undo2 size={15} /></button>
          <button className="fe-iconbtn" disabled={!redoName} onClick={() => onHistory("redo")} title={redoName ? `Redo: ${redoName} (Ctrl+Shift+Z)` : "Nothing to redo"} aria-label="Redo (timeline)"><Redo2 size={15} /></button>
          <span className="fe-sep" />
        </>}
        <button className="fe-iconbtn" onClick={onSplit} disabled={!canSplit} title="Split at the playhead (S)" aria-label="Split"><Scissors size={15} /></button>
        <button className="fe-iconbtn" onClick={onDelete} disabled={!selected} title="Delete the clip (Delete)" aria-label="Delete clip"><Trash2 size={15} /></button>
        <button className="fe-iconbtn" onClick={onDuplicate} disabled={!selected} title="Duplicate the clip (Ctrl+D)" aria-label="Duplicate clip"><Copy size={15} /></button>
        <span className="fe-sep" />
        <button className="fe-tl-add" onClick={() => onNewTrack("video")} title="Add a video layer (picture in picture, overlays, text)"><Layers size={13} /> Video track</button>
        <button className="fe-tl-add" onClick={() => onNewTrack("audio")} title="Add an audio track"><Music size={13} /> Audio track</button>
        {onAddText && <button className="fe-tl-add" onClick={onAddText} title="A text clip at the playhead"><Type size={13} /> Text</button>}
        {onGraphic && <button className="fe-tl-add" onClick={onGraphic} title="Cinematic and motion graphics"><Shapes size={13} /> Graphic</button>}
        <div className="fe-tl-right">
          <span className="fe-tl-count" title="Clips on the timeline · tracks · length">
            <i className="tiny-dot" /> {tl.clips.length} clip{tl.clips.length === 1 ? "" : "s"} · {tl.tracks.length} track{tl.tracks.length === 1 ? "" : "s"} · {T.clock(total)}
          </span>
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
              {displayTracks.map((t) => t.virtual ? (
                <div key={t.id} className={`fe-head fe-head-virtual ${t.kind}`} style={{ height: ROW_H[t.kind] }}>
                  <span className="fe-head-name" title={`${t.name} track`}>
                    {t.kind === "effects" ? <SlidersHorizontal size={12} /> : t.kind === "stickers" ? <ImageIcon size={12} /> : <Type size={12} />}{t.name}
                  </span>
                  <span className="fe-head-btns">
                    <small>{t.count} {t.kind === "captions" ? "cues" : "items"}</small>
                    {t.kind === "captions" && <button onClick={onToggleCaptions} aria-label={captionsEnabled ? "Hide captions" : "Show captions"}
                      title={captionsEnabled ? "Captions are visible in preview and export" : "Captions are hidden in preview and export"}>
                      {captionsEnabled ? <Eye size={12} /> : <EyeOff size={12} />}
                    </button>}
                  </span>
                </div>
              ) : (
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
              {displayTracks.map((t, i) => (
                <div key={t.id} className={`fe-row ${t.kind} ${t.virtual ? "fe-virtual-row" : ""} ${t.locked ? "locked" : ""} ${dropAt?.track === t.id ? "drop" : ""}`} style={{ top: tops[i], height: ROW_H[t.kind] }} />
              ))}
              {[
                ...effectItems,
                ...stickerItems,
                ...captions.map((cue, cueIndex) => ({
                  id: `caption:${cueIndex}:${cue.start}:${cue.end}`, kind: "caption", cueIndex, start: cue.start, end: cue.end, label: cue.text,
                })),
              ].map((item) => {
                const laneKind = item.kind === "sticker" ? "stickers" : item.kind === "caption" ? "captions" : "effects";
                const laneIndex = displayTracks.findIndex((track) => track.virtual && track.kind === laneKind);
                if (laneIndex < 0) return null;
                return <button key={item.id} className={`fe-lane-clip ${laneKind} ${item.kind} ${selectedLane?.id === item.id ? "selected" : ""} ${laneKind === "captions" && !captionsEnabled ? "off" : ""} ${item.status || ""}`}
                  aria-label={`${laneKind} item: ${item.label}, ${T.clock(item.start, true)} to ${T.clock(item.end, true)}${laneKind === "captions" && !captionsEnabled ? ", captions hidden" : ""}`}
                  title={`${item.label} · ${T.clock(item.start, true)}–${T.clock(item.end, true)}${laneKind === "captions" && !captionsEnabled ? " · captions hidden in preview and export" : ""}`}
                  style={{ left: Math.max(0, item.start) * pps, width: Math.max(4, (item.end - item.start) * pps), top: tops[laneIndex] + 4, height: ROW_H[laneKind] - 8 }}
                  onPointerDown={(e) => e.stopPropagation()} onClick={(e) => { e.stopPropagation(); onSelectLane(item); }}>
                  {item.label}
                </button>;
              })}
              {view.clips.map((c) => {
                const i = displayTracks.findIndex((t) => !t.virtual && t.id === c.track);
                if (i < 0) return null;
                return (
                  <ClipBlock key={c.id} clip={c} asset={assets[c.asset_id]} track={displayTracks[i]} top={tops[i]} pps={pps}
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

function Inspector({ clip, asset, track, tab, setTab, project, tl, time, api, notify, bypass, setBypass, onClip, onTransform, onClips, onProject, onProjectReplace, onClose, onTransitions }) {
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
            {onTransitions && (
              <p className="fe-note">Transition in: <b>{(FX.transitions.find((t) => t.id === T.transitionOf(clip).kind) || { label: "None" }).label}</b>{" "}
                <button className="text-link" onClick={onTransitions}>change in Transitions ↗</button></p>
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

function CaptionPanel({ project, cues, selectedCueIndex, assets, clips, tracks, time, total, api, notify, disabled, onSeek, onProject }) {
  const fileRef = useRef(null);
  const [sourceClipId, setSourceClipId] = useState("");
  const [whisper, setWhisper] = useState(null);
  const [model, setModel] = useState("base");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(0);
  const [lastSrt, setLastSrt] = useState(null);
  const pageSize = 50;
  useEffect(() => {
    let live = true;
    api("/api/transcription/status").then((result) => {
      if (!live) return;
      const status = result.whisper || { ready: false, models: [], error: "Transcription status was not returned." };
      setWhisper(status);
      setModel((current) => (status.models || []).includes(current) ? current : status.models?.[0] || "base");
    }).catch((error) => {
      if (live) setWhisper({ ready: false, models: [], error: error.message || String(error) });
    });
    return () => { live = false; };
  }, [api]);
  const sourceClips = useMemo(() => clips.filter((clip) => {
    const asset = assets.find((a) => a.id === clip.asset_id);
    return clip.type === "media" && T.hasSound(asset);
  }).sort((a, b) => a.start - b.start), [clips, assets]);
  const pages = Math.max(1, Math.ceil(cues.length / pageSize));
  const startAt = page * pageSize;
  const visible = cues.slice(startAt, startAt + pageSize);
  const sourceClip = sourceClips.find((c) => c.id === sourceClipId) || sourceClips[0];
  const sourceAsset = sourceClip && assets.find((a) => a.id === sourceClip.asset_id);
  const trackById = Object.fromEntries(tracks.map((t) => [t.id, t]));
  useEffect(() => {
    if (!sourceClips.some((c) => c.id === sourceClipId)) setSourceClipId(sourceClips[0]?.id || "");
  }, [sourceClips, sourceClipId]);
  useEffect(() => setPage((p) => Math.min(p, pages - 1)), [pages]);

  function updateCue(index, patch) {
    const next = normaliseFreeCaptions(cues.map((cue, i) => i === index ? { ...cue, ...patch } : cue));
    onProject({ free_captions: next });
  }
  function removeCue(index) {
    onProject({ free_captions: cues.filter((_, i) => i !== index) });
  }
  function addCue() {
    const start = Math.min(6 * 3600 - 0.1, Math.max(0, time));
    const next = normaliseFreeCaptions([...cues, { start, end: Math.min(6 * 3600, Math.max(start + 0.1, Math.min(total || start + 2, start + 2))), text: "Your caption" }]);
    onProject({ free_captions: next, captions: true });
  }
  function srtOf(list) {
    const stamp = (value) => {
      const ms = Math.max(0, Math.round(Number(value) * 1000));
      const h = Math.floor(ms / 3600000), m = Math.floor(ms / 60000) % 60, s = Math.floor(ms / 1000) % 60, rem = ms % 1000;
      return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},${String(rem).padStart(3, "0")}`;
    };
    return list.map((cue, i) => `${i + 1}\n${stamp(cue.start)} --> ${stamp(cue.end)}\n${cue.text}\n`).join("\n");
  }
  function downloadSrt(record = lastSrt) {
    if (!record?.content) return;
    const url = URL.createObjectURL(new Blob([record.content], { type: "text/plain;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = record.name || "captions.srt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function importSrt(file) {
    if (!file || disabled) return;
    if (file.size > 40 * 1024 * 1024) return notify("SRT files must be 40 MB or smaller.", "error");
    setBusy(true);
    try {
      const imported = parseSrt(await file.text());
      if (!imported.length) throw new Error("No valid timestamped captions were found in that SRT file.");
      onProject({ free_captions: imported, captions: true });
      setPage(0);
      setLastSrt({ name: file.name || "captions.srt", content: srtOf(imported) });
      notify(`${imported.length} caption cues imported on the free-edit timeline.`);
    } catch (e) {
      notify(e.message || String(e), "error");
    } finally {
      setBusy(false);
    }
  }
  async function transcribe() {
    if (!sourceClip || !sourceAsset || disabled || busy) return;
    setBusy(true);
    try {
      const result = await api(`/api/projects/${project.id}/assets/${sourceAsset.id}/local-captions`, "POST", { model, use_script: false });
      const speed = Math.max(0.25, Number(sourceClip.speed) || 1);
      const sourceStart = Math.max(0, Number(sourceClip.in) || 0);
      const sourceEnd = sourceStart + Math.max(0.1, Number(sourceClip.dur) || 0.1) * speed;
      const mapped = [];
      for (const cue of result.captions || []) {
        const a = Math.max(sourceStart, Number(cue.start));
        const b = Math.min(sourceEnd, Number(cue.end));
        if (b <= a) continue;
        mapped.push({
          start: sourceClip.start + (a - sourceStart) / speed,
          end: sourceClip.start + (b - sourceStart) / speed,
          text: cue.text,
        });
      }
      const clipStart = sourceClip.start, clipEnd = T.clipEnd(sourceClip);
      const kept = cues.filter((cue) => cue.end <= clipStart || cue.start >= clipEnd);
      const next = normaliseFreeCaptions([...kept, ...mapped]);
      if (!next.length) throw new Error("No speech was found inside this timeline clip.");
      onProject({ free_captions: next, captions: true });
      setPage(Math.floor(Math.max(0, next.findIndex((c) => c.start >= clipStart)) / pageSize));
      setLastSrt({ name: `${sourceAsset.name || "captions"}.srt`, content: srtOf(next) });
      notify(`${mapped.length} timed caption lines added for ${sourceAsset.name || "the selected clip"}${result.cached ? " (transcription cached)" : ""}.`);
    } catch (e) {
      notify(e.message || String(e), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="inspector-content cs fe-caption-panel">
      <div className="section-label"><span>WHISPER · WHOLE-TIMELINE CAPTIONS</span><b>{cues.length.toLocaleString()} cues</b></div>
      <p className="micro-note block">Import an SRT already timed to this edit, or transcribe a media clip locally. The chosen clip’s source in-point and speed are mapped onto the timeline.</p>
      <div className="fe-caption-actions">
        <button className="btn" disabled={disabled || busy} onClick={() => fileRef.current?.click()}><Upload size={13} /> Import SRT</button>
        <input ref={fileRef} type="file" accept=".srt,application/x-subrip,text/plain" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; importSrt(f); }} />
        <button className="btn" disabled={disabled || busy || !cues.length} onClick={() => downloadSrt({ name: lastSrt?.name || "captions.srt", content: srtOf(cues) })}><Download size={13} /> Export SRT</button>
      </div>
      <label className="field fe-caption-source">Transcribe from a timeline clip
        <select aria-label="Clip to transcribe" value={sourceClip?.id || ""} disabled={disabled || busy || !sourceClips.length} onChange={(e) => setSourceClipId(e.target.value)}>
          {!sourceClips.length && <option value="">Add an audio/video clip with sound first</option>}
          {sourceClips.map((clip) => {
            const asset = assets.find((a) => a.id === clip.asset_id);
            const track = trackById[clip.track];
            return <option key={clip.id} value={clip.id}>{asset?.name || "Media"} · {T.clock(clip.start, true)} · {clip.dur.toFixed(1)} s{track ? ` · ${track.name}` : ""}</option>;
          })}
        </select>
      </label>
      <p className={`micro-note block ${whisper && !whisper.ready ? "mg-warn" : ""}`} role="status">
        {!whisper ? "Checking local speech recognition…" : whisper.ready
          ? "Whisper runs locally on this machine. The first use of a model may download it."
          : `Whisper is unavailable in this runtime${whisper.error ? `: ${whisper.error}` : "."} Install the optional faster-whisper dependency to enable it; SRT import and export still work.`}
      </p>
      {whisper?.models?.length > 0 && <label className="field fe-caption-source">Whisper model
        <select aria-label="Local transcription model" value={model} disabled={disabled || busy} onChange={(e) => setModel(e.target.value)}>
          {whisper.models.map((choice) => <option key={choice} value={choice}>{choice}{choice.endsWith(".en") ? " · English only" : " · multilingual"}</option>)}
        </select>
      </label>}
      <button className="btn fe-transcribe" disabled={disabled || busy || !sourceClip || !whisper?.ready} onClick={transcribe}>
        {busy ? "Working…" : "Transcribe locally and add to captions"}
      </button>
      <button className="btn fe-caption-add" disabled={disabled} onClick={addCue}><Plus size={13} /> Add a cue at {T.clock(time, true)}</button>
      <div className="fe-caption-list-head">
        <div className="section-label"><span>EDIT CUES</span></div>
        <div className="fe-caption-pages">
          <button className="fe-iconbtn" aria-label="Previous caption page" disabled={page <= 0} onClick={() => setPage((p) => Math.max(0, p - 1))}>‹</button>
          <span>{cues.length ? `${page + 1}/${pages}` : "0"}</span>
          <button className="fe-iconbtn" aria-label="Next caption page" disabled={page >= pages - 1} onClick={() => setPage((p) => Math.min(pages - 1, p + 1))}>›</button>
        </div>
      </div>
      {!visible.length ? <p className="micro-note block">No caption cues yet. Import an SRT, transcribe a timeline clip, or add one at the playhead.</p> : (
        <div className="fe-caption-cues">
          {visible.map((cue, i) => {
            const index = startAt + i;
            return <FreeCaptionRow key={`${cue.start}:${cue.end}:${index}`} cue={cue} index={index} active={selectedCueIndex === index} disabled={disabled}
              onSeek={onSeek} onUpdate={updateCue} onRemove={removeCue} />;
          })}
        </div>
      )}
      <CaptionStyles value={project.caption_style} enabled={!!project.captions} niche={project.niche || ""}
        disabled={disabled} section="styles" onChange={(style) => onProject({ caption_style: style })}
        onToggle={(enabled) => onProject({ captions: enabled })} />
    </div>
  );
}

function FreeCaptionRow({ cue, index, active, disabled, onSeek, onUpdate, onRemove }) {
  const [start, setStart] = useState(String(cue.start));
  const [end, setEnd] = useState(String(cue.end));
  const [text, setText] = useState(cue.text);
  useEffect(() => { setStart(String(cue.start)); setEnd(String(cue.end)); setText(cue.text); }, [cue.start, cue.end, cue.text]);
  const commit = () => onUpdate(index, { start: Number(start), end: Number(end), text });
  return (
    <div className={`fe-caption-cue ${active ? "active" : ""}`}>
      <button className="fe-caption-jump" title="Go to cue" onClick={() => onSeek(cue.start)}>{T.clock(cue.start, true)}</button>
      <div className="fe-caption-times">
        <label>In<input type="number" min="0" max={6 * 3600} step="0.05" value={start} disabled={disabled} onChange={(e) => setStart(e.target.value)} onBlur={commit} /></label>
        <label>Out<input type="number" min="0" max={6 * 3600} step="0.05" value={end} disabled={disabled} onChange={(e) => setEnd(e.target.value)} onBlur={commit} /></label>
      </div>
      <input className="fe-caption-text" aria-label={`Caption ${index + 1} text`} value={text} maxLength={500} disabled={disabled}
        onChange={(e) => setText(e.target.value)} onBlur={commit} />
      <button className="fe-iconbtn fe-caption-remove" aria-label={`Remove caption ${index + 1}`} disabled={disabled} onClick={() => onRemove(index)}><Trash2 size={13} /></button>
    </div>
  );
}

function ProjectPanel({ project, tl, total = 0, api, notify, bypass, setBypass, onTimeline, onProject, onProjectReplace, onOpen }) {
  const [tab, setTab] = useState("project");
  const media = tl.clips.filter((c) => c.type === "media").length;
  const texts = tl.clips.filter((c) => c.type === "text").length;
  const motion = normaliseMotion(project.motion).items;
  const stickers = normaliseStickers(project.stickers, project.assets || []).length;
  const cues = normaliseFreeCaptions(project.free_captions).length;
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
            <div className="fe-group-title">Your edit</div>
            <div className="fe-summary">
              <button onClick={() => onOpen?.("media")}><b>{media}</b><small>clip{media === 1 ? "" : "s"}</small></button>
              <button onClick={() => onOpen?.("text", "cards")}><b>{texts}</b><small>text{texts === 1 ? "" : "s"}</small></button>
              <button onClick={() => onOpen?.("graphics")}><b>{motion.length}</b><small>graphic{motion.length === 1 ? "" : "s"}</small></button>
              <button onClick={() => onOpen?.("stickers", "placed")}><b>{stickers}</b><small>sticker{stickers === 1 ? "" : "s"}</small></button>
              <button onClick={() => onOpen?.("captions", "cues")}><b>{cues}</b><small>caption{cues === 1 ? "" : "s"}</small></button>
              <span><b>{T.clock(total)}</b><small>long</small></span>
            </div>
            <p className="fe-note">Select a clip, a sticker or a graphic (on the timeline or the player) and its settings open here.</p>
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
      const j = await api(`/api/projects/${project.id}/render`, "POST", { resolution, fps, quality, draft: false });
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
