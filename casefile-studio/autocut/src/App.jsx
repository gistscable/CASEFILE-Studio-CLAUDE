import {
  useEffect,
  useMemo,
  useState,
} from "react";

import "./App.css";
import CaptionGenerator from "./CaptionGenerator";
import ScenePlanner from "./ScenePlanner";
import {
  AboutDialog,
  SettingsDialog,
} from "./AppDialogs";
import VideoOptionsPanel, {
  defaultSubtitleStyle,
  defaultVisualStyle,
} from "./VideoOptionsPanel";

const initialProgress = {
  type: "idle",
  stage: "Ready to build",
  percent: 0,
  renderPercent: 0,
  currentFrame: 0,
  totalFrames: 0,
  encodedFrames: 0,
  elapsedSeconds: 0,
  remainingSeconds: null,
  outputPath: "",
};

const formatTime = (seconds) => {
  if (
    seconds === null ||
    seconds === undefined ||
    !Number.isFinite(seconds)
  ) {
    return "--:--";
  }

  const safeSeconds = Math.max(
    0,
    Math.floor(seconds)
  );

  const hours = Math.floor(
    safeSeconds / 3600
  );

  const minutes = Math.floor(
    (safeSeconds % 3600) / 60
  );

  const remainingSeconds =
    safeSeconds % 60;

  if (hours > 0) {
    return `${hours}:${String(
      minutes
    ).padStart(2, "0")}:${String(
      remainingSeconds
    ).padStart(2, "0")}`;
  }

  return `${String(minutes).padStart(
    2,
    "0"
  )}:${String(
    remainingSeconds
  ).padStart(2, "0")}`;
};

const getNameFromPath = (
  filePath
) => {
  if (!filePath) {
    return "";
  }

  const parts = filePath
    .split(/[\\/]/)
    .filter(Boolean);

  return (
    parts[parts.length - 1] ||
    filePath
  );
};

const FileInputCard = ({
  number,
  title,
  description,
  value,
  emptyText,
  optional = false,
  disabled = false,
  onSelect,
  onClear,
}) => {
  const selected = Boolean(value);

  return (
    <article
      className={`file-card ${
        selected
          ? "file-card-selected"
          : ""
      }`}
    >
      <div className="file-number">
        {number}
      </div>

      <div className="file-content">
        <div className="file-heading-row">
          <div>
            <div className="file-title-row">
              <h3>{title}</h3>

              {optional ? (
                <span className="optional-tag">
                  Optional
                </span>
              ) : null}
            </div>

            <p>{description}</p>
          </div>

          <div
            className={`selection-state ${
              selected
                ? "selection-state-ready"
                : ""
            }`}
          >
            <span />
            {selected
              ? "Selected"
              : optional
                ? "Not selected"
                : "Required"}
          </div>
        </div>

        <div className="file-control-row">
          <div className="selected-path">
            <strong>
              {selected
                ? getNameFromPath(value)
                : emptyText}
            </strong>

            {selected ? (
              <small>{value}</small>
            ) : null}
          </div>

          <div className="file-buttons">
            {selected && onClear ? (
              <button
                type="button"
                className="text-button"
                disabled={disabled}
                onClick={onClear}
              >
                Clear
              </button>
            ) : null}

            <button
              type="button"
              className="choose-button"
              disabled={disabled}
              onClick={onSelect}
            >
              {selected
                ? "Change"
                : "Choose"}
            </button>
          </div>
        </div>
      </div>
    </article>
  );
};

const StatusRow = ({
  label,
  value,
  ready,
}) => {
  return (
    <div className="status-row">
      <span>{label}</span>

      <strong
        className={
          ready
            ? "status-ready"
            : "status-missing"
        }
      >
        <i />
        {value}
      </strong>
    </div>
  );
};

const Metric = ({
  label,
  value,
}) => {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
};

export default function App() {
  const [appInfo, setAppInfo] =
    useState(null);

  const [settings, setSettings] =
    useState({
      defaultExportFolder: "",
      startupWorkspace: "build",
      appearanceTheme: "dark",
      interfaceSize: "standard",
    });

  const [openDialog, setOpenDialog] =
    useState("");

  const [
    workspaceMode,
    setWorkspaceMode,
  ] = useState("build");

  const [
    preparedInput,
    setPreparedInput,
  ] = useState({
    srtFile: "",
    scriptFile: "",
    audioFile: "",
  });

  const [
    imagesFolder,
    setImagesFolder,
  ] = useState("");

  const [srtFile, setSrtFile] =
    useState("");

  const [audioFile, setAudioFile] =
    useState("");

  // Casefile v0.6.4: a finished video's sound sent from the library
  useEffect(
    () =>
      window.electronAPI.watchLibraryAudio?.(
        "build",
        (path) => {
          setAudioFile(path);
          setMessage("");
        }
      ),
    []
  );

  const [
    captionAudioRequired,
    setCaptionAudioRequired,
  ] = useState(false);

  const [
    displaySubtitleFile,
    setDisplaySubtitleFile,
  ] = useState("");

  const [
    subtitleStyle,
    setSubtitleStyle,
  ] = useState(
    defaultSubtitleStyle
  );

  const [
    visualStyle,
    setVisualStyle,
  ] = useState(defaultVisualStyle);

  const [
    backgroundTracks,
    setBackgroundTracks,
  ] = useState([]);

  const [
    outputFolder,
    setOutputFolder,
  ] = useState("");

  const [building, setBuilding] =
    useState(false);

  const [message, setMessage] =
    useState("");

  const [progress, setProgress] =
    useState(initialProgress);

  useEffect(() => {
    const appearanceTheme =
      settings.appearanceTheme ===
      "light"
        ? "light"
        : "dark";

    document.documentElement.dataset
      .theme = appearanceTheme;

    window.electronAPI
      .applyInterfaceSize(
        settings.interfaceSize ||
          "standard"
      )
      .catch(() => {});
  }, [
    settings.appearanceTheme,
    settings.interfaceSize,
  ]);

  useEffect(() => {
    document.title =
      "NyRA AutoCut";

    Promise.all([
      window.electronAPI.getAppInfo(),
      window.electronAPI.getSettings(),
    ])
      .then(
        ([
          loadedAppInfo,
          loadedSettings,
        ]) => {
          setAppInfo(loadedAppInfo);
          setSettings(loadedSettings);
          setWorkspaceMode(
            loadedSettings
              .startupWorkspace
          );

          if (
            loadedSettings
              .defaultExportFolder
          ) {
            setOutputFolder(
              loadedSettings
                .defaultExportFolder
            );
          }
        }
      )
      .catch((error) => {
        setMessage(
          `Settings could not be loaded: ${
            error instanceof Error
              ? error.message
              : String(error)
          }`
        );
      });

    const removeListener =
      window.electronAPI
        .onBuildProgress(
          (progressData) => {
            setProgress(
              (previous) => ({
                ...previous,
                ...progressData,
              })
            );

            if (
              progressData.type ===
              "error"
            ) {
              setMessage(
                progressData.message ||
                  "The video build failed."
              );
            }

            if (
              progressData.type ===
              "complete"
            ) {
              setMessage(
                "Your video was exported successfully."
              );
            }
          }
        );

    return () => {
      if (
        typeof removeListener ===
        "function"
      ) {
        removeListener();
      }
    };
  }, []);

  const requiredInputsReady =
    useMemo(() => {
      return Boolean(
        imagesFolder &&
          srtFile &&
          outputFolder &&
          (!captionAudioRequired ||
            audioFile)
      );
    }, [
      imagesFolder,
      srtFile,
      outputFolder,
      captionAudioRequired,
      audioFile,
    ]);

  const displayedPercent =
    Math.max(
      0,
      Math.min(
        100,
        Math.round(
          progress.percent || 0
        )
      )
    );

  const isError =
    progress.type === "error";

  const buildVideo = async () => {
    if (!requiredInputsReady) {
      setMessage(
        captionAudioRequired
          ? "Select the images folder, generated scene SRT, its original narration audio, and export folder."
          : "Select the images folder, subtitle file, and export folder."
      );

      return;
    }

    setBuilding(true);
    setMessage("");

    setProgress({
      ...initialProgress,
      type: "starting",
      stage:
        "Starting NyRA AutoCut",
    });

    try {
      const result =
        await window.electronAPI
          .buildVideo({
            imagesFolder,
            srtFile,
            audioFile,
            outputFolder,
            displaySubtitleFile,
            subtitleStyle,
            visualStyle,
            backgroundTracks,
          });

      if (!result.success) {
        throw new Error(
          result.message ||
            "The video build failed."
        );
      }

      setProgress(
        (previous) => ({
          ...previous,
          type: "complete",
          stage: "Export complete",
          percent: 100,
          renderPercent: 100,
          remainingSeconds: 0,
          outputPath:
            result.outputPath ||
            previous.outputPath,
        })
      );

      setMessage(
        "Your video was exported successfully."
      );
    } catch (error) {
      setProgress(
        (previous) => ({
          ...previous,
          type: "error",
          stage: "Build failed",
        })
      );

      setMessage(
        error instanceof Error
          ? error.message
          : String(error)
      );
    } finally {
      setBuilding(false);
    }
  };

  return (
    <div className="app">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            N
          </div>

          <div>
            <h1>NyRA AutoCut</h1>

            <p>
              Automated video production
            </p>
          </div>
        </div>

        <div className="topbar-actions">
          <div className="engine-status">
            <span />
            Ready
          </div>

          <button
            type="button"
            className="topbar-button"
            onClick={() =>
              setOpenDialog(
                "settings"
              )
            }
          >
            Settings
          </button>

          <button
            type="button"
            className="topbar-button"
            onClick={() =>
              setOpenDialog("about")
            }
          >
            About
          </button>
        </div>
      </header>

      <nav className="workspace-tabs">
        <button
          type="button"
          className={
            workspaceMode === "captions"
              ? "workspace-tab workspace-tab-active"
              : "workspace-tab"
          }
          onClick={() =>
            setWorkspaceMode("captions")
          }
        >
          1. Captions
        </button>

        <button
          type="button"
          className={
            workspaceMode === "prepare"
              ? "workspace-tab workspace-tab-active"
              : "workspace-tab"
          }
          onClick={() =>
            setWorkspaceMode("prepare")
          }
        >
          2. Prepare scenes
        </button>

        <button
          type="button"
          className={
            workspaceMode === "build"
              ? "workspace-tab workspace-tab-active"
              : "workspace-tab"
          }
          onClick={() =>
            setWorkspaceMode("build")
          }
        >
          3. Build video
        </button>
      </nav>

      {workspaceMode === "captions" ? (
        <CaptionGenerator
          onPrepareScenes={(
            filePath,
            scriptPath,
            narrationPath
          ) => {
            setPreparedInput({
              srtFile: filePath,
              scriptFile:
                scriptPath || "",
              audioFile:
                narrationPath || "",
            });
            setAudioFile(
              narrationPath || ""
            );
            setDisplaySubtitleFile(
              filePath
            );
            setCaptionAudioRequired(
              Boolean(narrationPath)
            );
            setWorkspaceMode("prepare");
            setMessage(
              "Caption SRT is ready for optional scene preparation."
            );
          }}
          onBuildVideo={(
            filePath,
            narrationPath
          ) => {
            if (filePath) {
              setSrtFile(filePath);
              setDisplaySubtitleFile(
                filePath
              );
            }

            if (narrationPath) {
              setAudioFile(
                narrationPath
              );
            }

            setCaptionAudioRequired(
              Boolean(
                filePath &&
                narrationPath
              )
            );

            if (
              !filePath &&
              !narrationPath
            ) {
              setAudioFile("");
            }

            setWorkspaceMode("build");
            setMessage(
              filePath
                ? "Caption SRT is loaded for timing and optional display. Select the matching images and export folder."
                : "Build video is ready. Select your existing scene SRT and project assets."
            );
          }}
          onUseExternalCaptions={(
            filePath,
            destination
          ) => {
            if (
              destination === "prepare"
            ) {
              setPreparedInput({
                srtFile: filePath,
                scriptFile: "",
                audioFile: "",
              });
              setDisplaySubtitleFile(
                filePath
              );
              setCaptionAudioRequired(
                false
              );
              setWorkspaceMode(
                "prepare"
              );
              return;
            }

            setSrtFile(filePath);
            setDisplaySubtitleFile(
              filePath
            );
            setCaptionAudioRequired(
              false
            );
            setWorkspaceMode("build");
            setMessage(
              "CapCut SRT is loaded. Select the matching images and other project assets."
            );
          }}
        />
      ) : workspaceMode === "prepare" ? (
        <ScenePlanner
          key={`${preparedInput.srtFile}:${preparedInput.scriptFile}`}
          initialSrtFile={
            preparedInput.srtFile
          }
          initialScriptFile={
            preparedInput.scriptFile
          }
          onUseCaptions={(filePath) => {
            setSrtFile(filePath);
            setWorkspaceMode("build");
            setMessage(
              "Approved scene captions are ready. Select the matching images folder and export folder."
            );
          }}
        />
      ) : (
      <main className="workspace">
        <section className="inputs-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">
                PROJECT ASSETS
              </span>

              <h2>
                Prepare your production
              </h2>

              <p>
                Select the assets for this
                build. Audio is required when
                NyRA generated the captions;
                otherwise it remains optional.
              </p>
            </div>

            <div className="required-count">
              {captionAudioRequired
                ? "4 required"
                : "3 required"}
            </div>
          </div>

          <div className="file-grid">
            <FileInputCard
              number="01"
              title="Images folder"
              description="All images used to build the video."
              value={imagesFolder}
              emptyText="No images folder selected"
              disabled={building}
              onSelect={async () => {
                const selected =
                  await window
                    .electronAPI
                    .selectImagesFolder();

                if (selected) {
                  setImagesFolder(
                    selected
                  );

                  setMessage("");
                }
              }}
            />

            <FileInputCard
              number="02"
              title="Scene timing SRT"
              description="Approved scene-level SRT used to time images. One entry per image."
              value={srtFile}
              emptyText="No scene timing file selected"
              disabled={building}
              onSelect={async () => {
                const selected =
                  await window
                    .electronAPI
                    .selectSrtFile();

                if (selected) {
                  setSrtFile(selected);
                  setCaptionAudioRequired(
                    false
                  );
                  setMessage("");
                }
              }}
            />

            <FileInputCard
              number="03"
              title="Audio"
              description={
                captionAudioRequired
                  ? "Required: this is the narration NyRA used to generate the caption timing."
                  : "Add narration or leave this empty for a silent video."
              }
              value={audioFile}
              emptyText={
                captionAudioRequired
                  ? "Original narration audio required"
                  : "No audio will be added"
              }
              optional={
                !captionAudioRequired
              }
              disabled={building}
              onClear={
                captionAudioRequired
                  ? undefined
                  : () => {
                      setAudioFile("");
                    }
              }
              onSelect={async () => {
                const selected =
                  await window
                    .electronAPI
                    .selectAudioFile();

                if (selected) {
                  setAudioFile(
                    selected
                  );

                  setMessage("");
                }
              }}
            />

            <FileInputCard
              number="04"
              title="Export folder"
              description="Where the finished MP4 will be saved."
              value={outputFolder}
              emptyText="No export folder selected"
              disabled={building}
              onSelect={async () => {
                const selected =
                  await window
                    .electronAPI
                    .selectOutputFolder();

                if (selected) {
                  setOutputFolder(
                    selected
                  );

                  setMessage("");
                }
              }}
            />

            <FileInputCard
              number="05"
              title="Display subtitles"
              description="Optional untouched CapCut SRT shown on the finished video."
              value={
                displaySubtitleFile
              }
              emptyText="No subtitles will be shown"
              optional
              disabled={building}
              onClear={() => {
                setDisplaySubtitleFile(
                  ""
                );
              }}
              onSelect={async () => {
                const selected =
                  await window
                    .electronAPI
                    .selectSrtFile();

                if (selected) {
                  setDisplaySubtitleFile(
                    selected
                  );
                  setMessage("");
                }
              }}
            />
          </div>

          <VideoOptionsPanel
            disabled={building}
            hasDisplaySubtitles={Boolean(
              displaySubtitleFile
            )}
            subtitleStyle={
              subtitleStyle
            }
            setSubtitleStyle={
              setSubtitleStyle
            }
            visualStyle={visualStyle}
            setVisualStyle={
              setVisualStyle
            }
            backgroundTracks={
              backgroundTracks
            }
            setBackgroundTracks={
              setBackgroundTracks
            }
          />
        </section>

        <aside className="build-panel">
          <section className="build-card">
            <span className="eyebrow">
              PRODUCTION SUMMARY
            </span>

            <h2>
              {building
                ? "Production in progress"
                : "Ready to create"}
            </h2>

            <p className="build-description">
              NyRA AutoCut will replace the
              temporary project assets,
              generate the timeline, and
              render the final video locally.
            </p>

            <div className="status-list">
              <StatusRow
                label="Images"
                value={
                  imagesFolder
                    ? "Ready"
                    : "Required"
                }
                ready={Boolean(
                  imagesFolder
                )}
              />

              <StatusRow
                label="Captions"
                value={
                  srtFile
                    ? "Ready"
                    : "Required"
                }
                ready={Boolean(srtFile)}
              />

              <StatusRow
                label="Audio"
                value={
                  audioFile
                    ? captionAudioRequired
                      ? "Synced source"
                      : "Included"
                    : captionAudioRequired
                      ? "Required"
                      : "Silent video"
                }
                ready={
                  !captionAudioRequired ||
                  Boolean(audioFile)
                }
              />

              <StatusRow
                label="Subtitles"
                value={
                  displaySubtitleFile
                    ? "Included"
                    : "Not shown"
                }
                ready
              />

              <StatusRow
                label="Background"
                value={
                  backgroundTracks.length
                    ? `${backgroundTracks.length} track${
                        backgroundTracks.length ===
                        1
                          ? ""
                          : "s"
                      }`
                    : "None"
                }
                ready
              />

              <StatusRow
                label="Format"
                value={
                  visualStyle.aspectRatio ===
                  "9:16"
                    ? "9:16 vertical"
                    : "16:9"
                }
                ready
              />

              <StatusRow
                label="Export"
                value={
                  outputFolder
                    ? "Ready"
                    : "Required"
                }
                ready={Boolean(
                  outputFolder
                )}
              />
            </div>

            <button
              type="button"
              className="build-button"
              disabled={
                building ||
                !requiredInputsReady
              }
              onClick={buildVideo}
            >
              <span>
                {building
                  ? "Building video"
                  : "Build video"}
              </span>

              <span className="build-arrow">
                {building ? "•••" : "→"}
              </span>
            </button>

            {!requiredInputsReady &&
            !building ? (
              <small className="build-help">
                Complete the required
                selections to begin.
              </small>
            ) : null}
          </section>

          <section className="progress-card">
            <div className="progress-heading">
              <div>
                <span className="eyebrow">
                  BUILD PROGRESS
                </span>

                <h3>
                  {progress.stage}
                </h3>
              </div>

              <strong
                className={
                  isError
                    ? "progress-error"
                    : ""
                }
              >
                {displayedPercent}%
              </strong>
            </div>

            <div className="progress-track">
              <div
                className={`progress-fill ${
                  isError
                    ? "progress-fill-error"
                    : ""
                }`}
                style={{
                  width: `${displayedPercent}%`,
                }}
              />
            </div>

            <div className="metric-grid">
              <Metric
                label="Frames"
                value={
                  progress.totalFrames > 0
                    ? `${
                        progress.currentFrame ||
                        0
                      } / ${
                        progress.totalFrames
                      }`
                    : "Waiting"
                }
              />

              <Metric
                label="Render"
                value={`${Math.round(
                  progress.renderPercent ||
                    0
                )}%`}
              />

              <Metric
                label="Elapsed"
                value={formatTime(
                  progress.elapsedSeconds
                )}
              />

              <Metric
                label="Remaining"
                value={formatTime(
                  progress.remainingSeconds
                )}
              />
            </div>

            {progress.outputPath ? (
              <div className="output-path">
                <span>OUTPUT FILE</span>
                <strong>
                  {progress.outputPath}
                </strong>
              </div>
            ) : null}
          </section>

          {message ? (
            <div
              className={`message ${
                isError
                  ? "message-error"
                  : "message-success"
              }`}
            >
              {message}
            </div>
          ) : null}
        </aside>
      </main>
      )}

      <footer className="footer">
        <span>
          NyRA AutoCut
        </span>

        <span>
          Private on-device processing
        </span>
      </footer>

      {openDialog === "settings" ? (
        <SettingsDialog
          initialSettings={settings}
          onClose={() =>
            setOpenDialog("")
          }
          onSave={async (
            nextSettings
          ) => {
            const result =
              await window
                .electronAPI
                .saveSettings(
                  nextSettings
                );

            if (!result.success) {
              throw new Error(
                result.message ||
                  "Settings could not be saved."
              );
            }

            setSettings(
              result.settings
            );

            if (
              result.settings
                .defaultExportFolder
            ) {
              setOutputFolder(
                result.settings
                  .defaultExportFolder
              );
            }

            setMessage(
              "Settings saved."
            );
          }}
        />
      ) : null}

      {openDialog === "about" ? (
        <AboutDialog
          appInfo={appInfo}
          onClose={() =>
            setOpenDialog("")
          }
        />
      ) : null}
    </div>
  );
}
