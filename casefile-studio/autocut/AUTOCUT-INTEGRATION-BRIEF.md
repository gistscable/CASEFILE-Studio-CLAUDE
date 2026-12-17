# Brief: bring NyRA AutoCut into Casefile Studio as its own sub-app

## Goal
NyRA AutoCut is a working Electron desktop app (Mac). Add it to Casefile Studio
as a self-contained section with the same three steps and the same behaviour:
**1. Captions → 2. Prepare scenes → 3. Build video**. Keep the Remotion renderer.
Do not rewrite the render onto Casefile's FFmpeg renderer.
Also add a **9:16** output option (AutoCut is 16:9 only today).

It must run in Casefile's local Docker setup (`casefile-studio/Start Casefile.command`)
and keep working on Render (`render.yaml`, linux/amd64).

## Where things are
- AutoCut source: `~/electron-app` (v1.0.2). It is source only, so dependencies are not
  installed. The lockfiles are present.
  - `src/`: React UI (`App.jsx`, `CaptionGenerator.jsx`, `ScenePlanner.jsx`,
    `scenePlannerCore.js`, `VideoOptionsPanel.jsx`, `AppDialogs.jsx`) plus the Electron
    `main.js` and `preload.js`.
  - `remotion/`: compositions (`src/Root.tsx`, `src/Composition.tsx`) and the scripts
    (`scripts/buildFromElectron.js`, `generateTimeline.js`, `renderVideo.js`).
  - `caption-engine/align_engine.py`: the caption aligner. It uses `stable_whisper`
    (`load_model` then `model.align`) and prints `NYRA_PROGRESS:{json}` lines.
    Ignore `caption-engine/runtime/`. It is a macOS-only PyInstaller build and will
    not run in Linux.
  - `runtime-resources/package.json`: the Node packages the renderer needs at runtime
    (Remotion 4.0.494/495, ffmpeg-static, fs-extra, react).
- Casefile: FastAPI backend (`casefile-studio/app.py` and modules), React frontend in
  `casefile-studio/web/src/` bundled with esbuild into the committed `web/assets/`.
  Read `AGENT-HANDOFF.md` first. Background work uses its jobs system
  (`job_update`, `GET` jobs). Aspect support already exists in `effects.py`
  (`FORMATS`, `frame_size`, `"16:9"`/`"9:16"`).
- Repo: https://github.com/gistscable/CASEFILE-Studio-CLAUDE. Work on a branch.

## What to do
1. **The AutoCut source is already in the repo** at `casefile-studio/autocut/`
   (`src/`, `remotion/`, `caption-engine/align_engine.py`, `runtime-resources/`
   package files, root `package.json`). Work from that copy. `remotion/public/audio`
   and `remotion/public/images` are empty placeholders the render fills; recreate them
   if needed.
2. **Replace the Electron layer.** `src/main.js` has 16 `ipcMain.handle` handlers,
   exposed through `preload.js` (`contextBridge`). Recreate each one as a FastAPI route
   under `/api/autocut/...`. Desktop file and folder pickers become browser uploads
   into Casefile's storage (`storage.resolve_asset`, honour `CASEFILE_DATA_DIR`).
   Progress events become Casefile jobs. The "Export folder" becomes a download of
   the finished MP4 kept in Casefile's exports.
3. **Captions.** Run `align_engine.py` as a subprocess from the backend and parse
   the `NYRA_PROGRESS` lines into job progress. Prefer
   `stable_whisper.load_faster_whisper` so it reuses Casefile's `faster-whisper`
   instead of adding PyTorch. Check that `.align` gives the same SRT as the current app
   on a real narration plus script pair. Fall back to CPU torch only if it doesn't.
   Like Whisper today, it must stay optional: if it isn't installed, the CapCut SRT
   routes still work.
4. **Prepare scenes.** Port `ScenePlanner.jsx` and `scenePlannerCore.js` into the
   frontend. They are plain JS. Keep the "timestamp safe" behaviour exactly: scene
   boundaries come only from original caption boundaries, and the exact-count option
   and export work as now.
5. **Build video (Remotion).** In the `Dockerfile`, add Node 20+ (Debian's Node is too
   old, e.g. `COPY --from=node:22-slim`), the system libraries Remotion's headless
   Chrome needs on Linux, and `npm ci` for the runtime packages. Install Chrome at build
   time (`npx remotion browser ensure`) so renders don't download it at run time. Run
   `buildFromElectron.js`, or a trimmed copy, from the backend. Keep its temporary-
   workspace approach and set `NYRA_NODE_MODULES`. Keep it a single process: the
   app runs one uvicorn worker.
   **Check that this works on Apple Silicon Docker (linux/arm64) as well as amd64.**
   If Remotion's Chrome can't run on arm64, say so and stop to ask. Don't work around it
   silently.
6. **9:16.** `remotion/src/Root.tsx` hard-codes `width={1920} height={1080}`. Read
   the size from `data/render-settings.json` (1920×1080 or 1080×1920), add an
   aspect choice to the Build video options, and check `Composition.tsx` in portrait:
   subtitle size and position (use the safe area idea from `effects.FORMATS["9:16"]`),
   keyframe pans and zooms, and image cover/crop. Default stays 16:9.
7. Add AutoCut as its own entry in Casefile's navigation, without changing other
   features.

## Keep it exactly as it is
The owner wants AutoCut to look, flow and behave the same as the desktop app.
- **Look:** reuse AutoCut's own components and CSS (`src/App.css`, `src/index.css`)
  unchanged. Scope the CSS under an AutoCut root class so it can't leak into Casefile,
  and so Casefile's CSS can't leak into AutoCut. Do not restyle it to match Casefile.
  The header, the Ready/Settings/About controls, the three tabs, the cards, the colours
  and all labels stay the same.
- **Workflow:** same tabs, same order, same buttons and routes between them: "Use in
  Prepare scenes", "Use in Build video", "Use CapCut SRT in Prepare/Build", "Skip to
  Build video", "Use in video builder", "Export scene files". Same required/optional
  rules, same production summary, and the same progress displays (percent, elapsed,
  remaining).
- **Results:** the same inputs must give the same SRT, the same scene count and
  boundaries, and the same video settings (motion order, effects, transitions,
  subtitles, background sound).
- **Only allowed differences** are the ones a browser forces: "Choose" opens an upload
  instead of a Mac file dialog, and "Export folder" becomes a download (or a Casefile
  exports location). List every difference you had to make in your final report.

## Done means
- Running `Start Casefile.command` shows AutoCut. With a narration MP3 and its script
  text you can generate captions, prepare scenes (same scene count as the desktop app
  for the same inputs), and build and download an MP4 in both 16:9 and 9:16.
- Casefile's existing tests still pass (see `AGENT-HANDOFF.md`), and there are new
  tests for the AutoCut routes and the scene planner.
- The version is bumped the Casefile way (`app.py`, `package.json`, both `?v=` refs in
  `web/index.html`), the bundle is rebuilt, and the Docker image size increase is
  reported.
- Work stays on a branch. Do not push or deploy without asking.
