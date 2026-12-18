import {
  useEffect,
  useRef,
  useState,
} from "react";

const fileName = (filePath) =>
  filePath
    ? filePath
        .split(/[\\/]/)
        .filter(Boolean)
        .at(-1)
    : "";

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
  const minutes = Math.floor(
    safeSeconds / 60
  );
  const remainingSeconds =
    safeSeconds % 60;

  return `${String(minutes).padStart(
    2,
    "0"
  )}:${String(
    remainingSeconds
  ).padStart(2, "0")}`;
};

const SourcePicker = ({
  label,
  description,
  value,
  onChoose,
  disabled,
}) => (
  <div className="planner-source">
    <div>
      <strong>{label}</strong>
      <p>{description}</p>
    </div>

    <div className="planner-source-control">
      <span title={value || undefined}>
        {value
          ? fileName(value)
          : "Not selected"}
      </span>

      <button
        type="button"
        className="choose-button"
        disabled={disabled}
        onClick={onChoose}
      >
        {value ? "Change" : "Choose"}
      </button>
    </div>
  </div>
);

export default function CaptionGenerator({
  onPrepareScenes,
  onBuildVideo,
  onUseExternalCaptions,
}) {
  const [audioFile, setAudioFile] =
    useState("");
  const [scriptFile, setScriptFile] =
    useState("");
  const [outputFolder, setOutputFolder] =
    useState("");
  const [model, setModel] =
    useState("small.en");
  const [busy, setBusy] =
    useState(false);
  const [message, setMessage] =
    useState("");
  const [progress, setProgress] =
    useState({
      stage: "Ready",
      progress: 0,
    });
  const [result, setResult] =
    useState(null);

  // Casefile v0.6.4: a finished video's sound sent from the library
  useEffect(
    () =>
      window.electronAPI.watchLibraryAudio?.(
        "captions",
        (path) => {
          setAudioFile(path);
          setResult(null);
        }
      ),
    []
  );
  const generationStartedAt =
    useRef(null);
  const [liveElapsed, setLiveElapsed] =
    useState(0);

  useEffect(() => {
    if (!busy) {
      return undefined;
    }

    const updateElapsed = () => {
      if (generationStartedAt.current) {
        setLiveElapsed(
          (Date.now() -
            generationStartedAt.current) /
            1_000
        );
      }
    };

    updateElapsed();
    const timer = window.setInterval(
      updateElapsed,
      1_000
    );

    return () =>
      window.clearInterval(timer);
  }, [busy]);

  useEffect(() => {
    const removeListener =
      window.electronAPI
        .onCaptionProgress(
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
                  "Caption generation failed."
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

  const generate = async () => {
    if (
      !audioFile ||
      !scriptFile ||
      !outputFolder
    ) {
      setMessage(
        "Select the narration audio, exact story script, and output folder."
      );
      return;
    }

    setBusy(true);
    generationStartedAt.current =
      Date.now();
    setLiveElapsed(0);
    setMessage("");
    setResult(null);
    setProgress({
      type: "starting",
      stage:
        "Starting caption alignment",
      progress: 0,
    });

    try {
      const generated =
        await window.electronAPI
          .generateCaptions({
            audioFile,
            scriptFile,
            outputFolder,
            model,
            language: "en",
          });

      if (!generated.success) {
        throw new Error(
          generated.message ||
            "Caption generation failed."
        );
      }

      setResult(generated);
      setProgress({
        type: "complete",
        stage: "Captions generated",
        progress: 100,
        alignPercent: 100,
        elapsedSeconds:
          generated.elapsedSeconds ??
          (Date.now() -
            generationStartedAt.current) /
            1_000,
        remainingSeconds: 0,
      });
      setMessage(
        `${generated.captionCount} captions generated. Review the timing, then continue with this SRT or use a CapCut file instead.`
      );
    } catch (error) {
      setProgress((previous) => ({
        ...previous,
        type: "error",
        stage:
          "Caption generation failed",
      }));
      setMessage(
        error instanceof Error
          ? error.message
          : String(error)
      );
    } finally {
      setBusy(false);
    }
  };

  const chooseExternal = async (
    destination
  ) => {
    const selected =
      await window.electronAPI
        .selectSrtFile();

    if (!selected) {
      return;
    }

    onUseExternalCaptions(
      selected,
      destination
    );
  };

  const generatedSrt =
    result?.capcutStyleSrtPath || "";
  const displayedProgress = Math.max(
    0,
    Math.min(
      100,
      Math.round(
        progress.progress || 0
      )
    )
  );
  const displayedElapsed =
    progress.elapsedSeconds ??
    liveElapsed;

  return (
    <main className="caption-workspace">
      <section className="caption-generator-card">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">
              OPTIONAL CAPTION LAB
            </span>
            <h2>
              Generate timed captions
            </h2>
            <p>
              Align your exact story
              script to the narration
              locally. CapCut captions
              remain fully supported.
            </p>
          </div>

          <span className="beta-badge">
            Beta
          </span>
        </div>

        <div className="planner-sources">
          <SourcePicker
            label="Narration audio"
            description="Use the final audio created from this exact story script."
            value={audioFile}
            disabled={busy}
            onChoose={async () => {
              const selected =
                await window
                  .electronAPI
                  .selectAudioFile();
              if (selected) {
                setAudioFile(selected);
                setResult(null);
              }
            }}
          />

          <SourcePicker
            label="Exact story script"
            description="Use the authoritative text that generated the narration."
            value={scriptFile}
            disabled={busy}
            onChoose={async () => {
              const selected =
                await window
                  .electronAPI
                  .selectScriptFile();
              if (selected) {
                setScriptFile(selected);
                setResult(null);
              }
            }}
          />

          <SourcePicker
            label="Caption output folder"
            description="NyRA saves the generated SRT and alignment report here."
            value={outputFolder}
            disabled={busy}
            onChoose={async () => {
              const selected =
                await window
                  .electronAPI
                  .selectOutputFolder();
              if (selected) {
                setOutputFolder(selected);
                setResult(null);
              }
            }}
          />
        </div>

        <label className="caption-model-field">
          <span>Alignment quality</span>
          <select
            value={model}
            disabled={busy}
            onChange={(event) => {
              setModel(
                event.target.value
              );
              setResult(null);
            }}
          >
            <option value="base.en">
              Base · fastest
            </option>
            <option value="small.en">
              Small · recommended
            </option>
            <option value="medium.en">
              Medium · higher accuracy
            </option>
            <option value="large-v3">
              Large V3 · slowest
            </option>
          </select>
        </label>

        <button
          type="button"
          className="build-button planner-primary"
          disabled={
            busy ||
            !audioFile ||
            !scriptFile ||
            !outputFolder
          }
          onClick={generate}
        >
          <span>
            {busy
              ? "Generating captions"
              : "Generate captions"}
          </span>
          <span>→</span>
        </button>

        {busy ||
        progress.type === "complete" ? (
          <div className="caption-progress">
            <div>
              <span>
                {progress.stage}
              </span>
              <strong>
                {displayedProgress}%
              </strong>
            </div>
            <div className="progress-track">
              <span
                className="progress-fill"
                style={{
                  width: `${displayedProgress}%`,
                }}
              />
            </div>

            <div className="caption-metric-grid">
              <div>
                <span>Alignment</span>
                <strong>
                  {progress.alignPercent !==
                  undefined
                    ? `${progress.alignPercent}%`
                    : "Preparing"}
                </strong>
              </div>
              <div>
                <span>Elapsed</span>
                <strong>
                  {formatTime(
                    displayedElapsed
                  )}
                </strong>
              </div>
              <div>
                <span>
                  Estimated remaining
                </span>
                <strong>
                  {formatTime(
                    progress.remainingSeconds
                  )}
                </strong>
              </div>
            </div>
          </div>
        ) : null}

        {message ? (
          <div className="planner-message">
            {message}
          </div>
        ) : null}
      </section>

      <aside className="caption-route-card">
        <span className="eyebrow">
          CHOOSE YOUR ROUTE
        </span>
        <h2>
          Continue your way
        </h2>
        <p className="build-description">
          NyRA’s caption generator is
          optional. You can use its result,
          choose your accurate CapCut SRT,
          or skip directly to the video
          builder.
        </p>

        <div className="caption-result">
          <span>Generated caption SRT</span>
          <strong
            title={
              generatedSrt ||
              undefined
            }
          >
            {generatedSrt
              ? fileName(generatedSrt)
              : "Not generated yet"}
          </strong>
        </div>

        <div className="caption-route-actions">
          <button
            type="button"
            className="build-button"
            disabled={!generatedSrt}
            onClick={() =>
              onPrepareScenes(
                generatedSrt,
                scriptFile,
                audioFile
              )
            }
          >
            <span>
              Use in Prepare scenes
            </span>
            <span>→</span>
          </button>

          <button
            type="button"
            className="secondary-route-button"
            disabled={!generatedSrt}
            onClick={() =>
              onBuildVideo(
                generatedSrt,
                audioFile
              )
            }
          >
            Use in Build video
          </button>

          <div className="route-divider">
            <span>or</span>
          </div>

          <button
            type="button"
            className="secondary-route-button"
            onClick={() =>
              chooseExternal("prepare")
            }
          >
            Use CapCut SRT in Prepare
          </button>

          <button
            type="button"
            className="secondary-route-button"
            onClick={() =>
              chooseExternal("build")
            }
          >
            Use CapCut SRT in Build
          </button>

          <button
            type="button"
            className="text-route-button"
            onClick={() =>
              onBuildVideo("", "")
            }
          >
            Skip to Build video
          </button>
        </div>

        <small className="caption-note">
          For maximum accuracy, you can
          always keep using CapCut’s SRT.
          Nothing in the original workflow
          is removed.
        </small>
      </aside>
    </main>
  );
}
