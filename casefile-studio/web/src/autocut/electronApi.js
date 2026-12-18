// v0.6.3 NyRA AutoCut in the browser: `window.electronAPI` for its unchanged
// React interface. The desktop app's preload.js exposes the same 18 functions
// over Electron IPC; here each one calls Casefile's /api/autocut routes.
//
// Browser-forced differences (and only these):
// * "Choose" opens the browser's file picker and uploads the file(s) into
//   Casefile storage; the returned value is the stored path, so the cards show
//   the same file name as on the desktop.
// * Output "folders" cannot be picked in a browser: the server makes one.
// * Finished files are downloaded (the MP4 when the build completes, the two
//   scene files when they are exported).
// * Long work runs as a Casefile job; its progress events are polled and
//   delivered to the same onCaptionProgress / onBuildProgress listeners.

const listeners = { caption: new Set(), build: new Set() };
const uploadWatchers = new Set();

const readJson = async (response) => {
  const text = await response.text();
  let body = {};
  try {
    body = text ? JSON.parse(text) : {};
  } catch {
    body = { detail: text };
  }
  if (!response.ok) {
    const detail = Array.isArray(body.detail)
      ? body.detail.map((d) => d.msg).join("; ")
      : body.detail;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return body;
};

const getJson = (url) => fetch(url, { credentials: "same-origin" }).then(readJson);

const postJson = (url, body) =>
  fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  }).then(readJson);

// "Return the IPC result, never throw" — the desktop handlers answer
// {success:false, message} rather than rejecting.
const asResult = async (work) => {
  try {
    return await work();
  } catch (error) {
    return { success: false, message: error instanceof Error ? error.message : String(error) };
  }
};

export const downloadUrl = (path) => `/api/autocut/file?path=${encodeURIComponent(path)}`;

export const download = (path) => {
  if (!path) return;
  const a = document.createElement("a");
  a.href = downloadUrl(path);
  a.download = String(path).split(/[\\/]/).filter(Boolean).at(-1) || "";
  a.rel = "noopener";
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  setTimeout(() => a.remove(), 1000);
};

// The browser's file picker. Resolves to the chosen File objects, or null when
// the producer cancels (the desktop dialog's "canceled").
export const pickFiles = ({ accept = "", multiple = false, directory = false } = {}) =>
  new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    if (accept) input.accept = accept;
    input.multiple = multiple || directory;
    if (directory) {
      input.webkitdirectory = true;
      input.setAttribute("webkitdirectory", "");
      input.setAttribute("directory", "");
    }
    input.style.display = "none";
    let settled = false;
    const done = (files) => {
      if (settled) return;
      settled = true;
      input.remove();
      resolve(files && files.length ? Array.from(files) : null);
    };
    input.addEventListener("change", () => done(input.files));
    input.addEventListener("cancel", () => done(null));
    document.body.appendChild(input);
    input.click();
  });

// Upload with progress, so a large images folder shows how far it has got.
export const uploadFiles = (kind, files, extra = {}) =>
  new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("kind", kind);
    for (const [key, value] of Object.entries(extra)) form.append(key, value);
    for (const file of files) form.append("files", file, file.name);
    const total = files.reduce((sum, f) => sum + (f.size || 0), 0);
    const label =
      kind === "images"
        ? `Uploading ${files.length} image${files.length === 1 ? "" : "s"}`
        : `Uploading ${files.length === 1 ? files[0].name : `${files.length} files`}`;
    const report = (state) => uploadWatchers.forEach((watch) => watch(state));
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/autocut/upload");
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) =>
      report({ label, percent: e.lengthComputable ? Math.round((e.loaded / e.total) * 100) : null, total });
    xhr.onload = () => {
      report(null);
      let body = {};
      try {
        body = JSON.parse(xhr.responseText || "{}");
      } catch {
        body = { detail: xhr.responseText };
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body);
      else reject(new Error(body.detail || `Upload failed (${xhr.status}).`));
    };
    xhr.onerror = () => {
      report(null);
      reject(new Error("The upload was interrupted. Check the connection and choose the file again."));
    };
    report({ label, percent: 0, total });
    xhr.send(form);
  });

export const onUpload = (watch) => {
  uploadWatchers.add(watch);
  return () => uploadWatchers.delete(watch);
};

// Errors while choosing a file are shown by the page (onError), because the
// desktop pickers never fail and the components do not expect them to.
let reportError = (message) => window.alert(message);
export const setErrorReporter = (fn) => {
  reportError = fn;
};

const choose = async (kind, pickOptions, { many = false } = {}) => {
  const files = await pickFiles(pickOptions);
  if (!files) return many ? [] : null;
  try {
    let extra = {};
    let chosen = files;
    if (pickOptions.directory) {
      // only the folder's own files, as the desktop timeline reads them (not subfolders)
      const top = files.filter((f) => (f.webkitRelativePath || f.name).split("/").length <= 2);
      chosen = top.length ? top : files;
      extra = { folder: (files[0].webkitRelativePath || "images").split("/")[0] || "images" };
    }
    const body = await uploadFiles(kind, chosen, extra);
    return many ? body.paths || [] : body.path || null;
  } catch (error) {
    reportError(error instanceof Error ? error.message : String(error));
    return many ? [] : null;
  }
};

const makeFolder = async (kind) => {
  try {
    const body = await postJson(`/api/autocut/folder?kind=${kind}`);
    return body.path || null;
  } catch (error) {
    reportError(error instanceof Error ? error.message : String(error));
    return null;
  }
};

// A job: start it, deliver its progress events, resolve with the IPC result.
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const runJob = async (url, body, channel) => {
  const started = await postJson(url, body);
  if (!started.job_id) return started; // an immediate {success:false, message}
  let after = 0;
  let failures = 0;
  for (;;) {
    await sleep(after === 0 ? 250 : 600);
    let state;
    try {
      state = await getJson(`/api/autocut/jobs/${started.job_id}?after=${after}`);
      failures = 0;
    } catch (error) {
      failures += 1;
      if (failures >= 20) throw error;
      continue;
    }
    for (const event of state.events || []) {
      listeners[channel].forEach((listener) => {
        try {
          listener(event);
        } catch (e) {
          console.error(e);
        }
      });
    }
    after = state.next ?? after;
    if (state.status !== "running" && state.status !== "queued") {
      return state.result || { success: false, message: state.message || "The operation stopped." };
    }
  }
};

const listen = (channel) => (callback) => {
  if (typeof callback !== "function") return () => {};
  listeners[channel].add(callback);
  return () => listeners[channel].delete(callback);
};

let applySize = () => {};
export const setInterfaceSizer = (fn) => {
  applySize = fn;
};

// v0.6.4 (an addition, not a desktop function) a finished video's sound sent from Casefile's library.
// The Captions tab and the Build tab each take it once, into their narration audio card.
let libraryAudio = { path: "", seq: 0 };
const libraryAudioTaken = {};
const libraryAudioWatchers = new Set();
export const offerLibraryAudio = (path) => {
  libraryAudio = { path, seq: libraryAudio.seq + 1 };
  libraryAudioWatchers.forEach((fn) => fn());
};
const takeLibraryAudio = (who) => {
  if (!libraryAudio.seq || libraryAudioTaken[who] === libraryAudio.seq) return "";
  libraryAudioTaken[who] = libraryAudio.seq;
  return libraryAudio.path;
};
// calls `apply(path)` now (if a sound is waiting) and whenever one is sent; returns the unsubscribe
const watchLibraryAudio = (who, apply) => {
  const check = () => {
    const path = takeLibraryAudio(who);
    if (path) apply(path);
  };
  libraryAudioWatchers.add(check);
  check();
  return () => libraryAudioWatchers.delete(check);
};

export const electronAPI = {
  watchLibraryAudio,
  getAppInfo: () => getJson("/api/autocut/info"),
  getSettings: () => getJson("/api/autocut/settings"),
  chooseDefaultExportFolder: () => makeFolder("exports"),
  saveSettings: (settings) => asResult(() => postJson("/api/autocut/settings", settings)),
  applyInterfaceSize: async (interfaceSize) => {
    const safe = ["standard", "comfortable", "large"].includes(interfaceSize) ? interfaceSize : "standard";
    applySize(safe);
    return safe;
  },
  selectImagesFolder: () => choose("images", { directory: true }),
  selectSrtFile: () => choose("srt", { accept: ".srt" }),
  selectScriptFile: () => choose("script", { accept: ".txt,.md,text/plain,text/markdown" }),
  selectAudioFile: () => choose("audio", { accept: ".mp3,audio/mpeg" }),
  selectBackgroundAudioFiles: () =>
    choose("background", { accept: ".mp3,.wav,.m4a,.aac,.ogg,audio/*", multiple: true }, { many: true }),
  selectSubtitleFontFile: () => choose("font", { accept: ".otf,.ttf,.woff,.woff2" }),
  selectOutputFolder: () => makeFolder("exports"),
  buildVideo: (data) =>
    asResult(async () => {
      const result = await runJob("/api/autocut/build", data, "build");
      if (result.success && result.outputPath) download(result.outputPath);
      return result;
    }),
  prepareScenes: (data) => asResult(() => postJson("/api/autocut/prepare", data)),
  exportScenePlan: (data) =>
    asResult(async () => {
      const result = await postJson("/api/autocut/export-plan", data);
      if (result.success) {
        download(result.srtPath);
        setTimeout(() => download(result.manifestPath), 700);
      }
      return result;
    }),
  generateCaptions: (data) => asResult(() => runJob("/api/autocut/captions", data, "caption")),
  onCaptionProgress: listen("caption"),
  onBuildProgress: listen("build"),
};
