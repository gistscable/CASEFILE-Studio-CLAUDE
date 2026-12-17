import {
  useMemo,
  useState,
} from "react";
import {
  compressScenesToExactCount,
} from "./scenePlannerCore.js";

const fileName = (filePath) =>
  filePath
    ? filePath
        .split(/[\\/]/)
        .filter(Boolean)
        .at(-1)
    : "";

const seconds = (milliseconds) =>
  `${(
    milliseconds / 1_000
  ).toFixed(2)}s`;

const rangesFromScenes = (scenes) =>
  scenes.map((scene) => ({
    sourceStart: scene.sourceStart,
    sourceEnd: scene.sourceEnd,
  }));

const rebuildScene = (
  originalCaptions,
  sourceStart,
  sourceEnd
) => {
  const captions =
    originalCaptions.slice(
      sourceStart - 1,
      sourceEnd
    );

  const first = captions[0];
  const last =
    captions[captions.length - 1];

  return {
    sourceStart,
    sourceEnd,
    startTimestamp:
      first.startTimestamp,
    endTimestamp: last.endTimestamp,
    startMs: first.startMs,
    endMs: last.endMs,
    durationMs:
      last.endMs - first.startMs,
    text: captions
      .map((caption) => caption.text)
      .join(" "),
  };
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
      <span
        title={value || undefined}
      >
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

export default function ScenePlanner({
  onUseCaptions,
  initialSrtFile = "",
  initialScriptFile = "",
}) {
  const [rawSrt, setRawSrt] =
    useState(initialSrtFile);

  const [scriptFile, setScriptFile] =
    useState(initialScriptFile);

  const [planId, setPlanId] =
    useState("");

  const [
    originalCaptions,
    setOriginalCaptions,
  ] = useState([]);

  const [
    automaticScenes,
    setAutomaticScenes,
  ] = useState([]);

  const [scenes, setScenes] =
    useState([]);

  const [history, setHistory] =
    useState([]);

  const [
    targetSceneCount,
    setTargetSceneCount,
  ] = useState("");

  const [
    advancedMode,
    setAdvancedMode,
  ] = useState(false);

  const [busy, setBusy] =
    useState(false);

  const [message, setMessage] =
    useState("");

  const [
    exportedSrt,
    setExportedSrt,
  ] = useState("");

  const statistics = useMemo(() => {
    if (scenes.length === 0) {
      return null;
    }

    const durations = scenes.map(
      (scene) => scene.durationMs
    );

    return {
      count: scenes.length,
      average:
        durations.reduce(
          (total, duration) =>
            total + duration,
          0
        ) / durations.length,
      longest: Math.max(
        ...durations
      ),
    };
  }, [scenes]);

  const rememberAndSet = (
    nextScenes
  ) => {
    setHistory((previous) => [
      ...previous,
      scenes,
    ]);

    setScenes(nextScenes);
    setExportedSrt("");
    setMessage("");
  };

  const analyse = async () => {
    if (!rawSrt || !scriptFile) {
      setMessage(
        "Select the original CapCut SRT and complete story script."
      );
      return;
    }

    setBusy(true);
    setMessage("");

    try {
      const result =
        await window.electronAPI
          .prepareScenes({
            srtFile: rawSrt,
            scriptFile,
          });

      if (!result.success) {
        throw new Error(
          result.message ||
            "Scene analysis failed."
        );
      }

      setPlanId(result.planId);
      setOriginalCaptions(
        result.originalCaptions
      );
      setAutomaticScenes(
        result.scenes
      );
      setScenes(result.scenes);
      setHistory([]);
      setTargetSceneCount("");
      setExportedSrt("");
      setMessage(
        `${result.scenes.length} visual scenes prepared from ${result.originalCaptionCount} original captions.`
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : String(error)
      );
    } finally {
      setBusy(false);
    }
  };

  const mergeWithNext = (
    sceneIndex
  ) => {
    const current =
      scenes[sceneIndex];
    const next =
      scenes[sceneIndex + 1];

    if (
      !next ||
      current.sourceEnd + 1 !==
        next.sourceStart
    ) {
      return;
    }

    const merged = rebuildScene(
      originalCaptions,
      current.sourceStart,
      next.sourceEnd
    );

    rememberAndSet([
      ...scenes.slice(0, sceneIndex),
      merged,
      ...scenes.slice(
        sceneIndex + 2
      ),
    ]);
  };

  const splitAtBoundary = (
    sceneIndex,
    sourceEnd
  ) => {
    const scene =
      scenes[sceneIndex];

    const boundary =
      Number(sourceEnd);

    if (
      !Number.isInteger(boundary) ||
      boundary < scene.sourceStart ||
      boundary >= scene.sourceEnd
    ) {
      return;
    }

    const first = rebuildScene(
      originalCaptions,
      scene.sourceStart,
      boundary
    );

    const second = rebuildScene(
      originalCaptions,
      boundary + 1,
      scene.sourceEnd
    );

    rememberAndSet([
      ...scenes.slice(0, sceneIndex),
      first,
      second,
      ...scenes.slice(
        sceneIndex + 1
      ),
    ]);
  };

  const undo = () => {
    if (history.length === 0) {
      return;
    }

    setScenes(
      history[history.length - 1]
    );

    setTargetSceneCount("");
    setHistory((previous) =>
      previous.slice(0, -1)
    );

    setExportedSrt("");
    setMessage(
      "The last scene change was undone."
    );
  };

  const applyExactSceneCount = () => {
    const target =
      Number(targetSceneCount);

    if (
      !Number.isInteger(target) ||
      target < 1 ||
      target > automaticScenes.length
    ) {
      setMessage(
        `Enter a whole number from 1 to ${automaticScenes.length}.`
      );
      return;
    }

    try {
      const compressed =
        compressScenesToExactCount({
          captions: originalCaptions,
          scenes: automaticScenes,
          targetCount: target,
        });

      rememberAndSet(compressed);
      setMessage(
        `Compressed to exactly ${target} duration-balanced scenes. Generate exactly ${target} images.`
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : String(error)
      );
    }
  };

  const exportPlan = async () => {
    if (!planId || scenes.length === 0) {
      return;
    }

    setBusy(true);
    setMessage("");

    try {
      const result =
        await window.electronAPI
          .exportScenePlan({
            planId,
            ranges:
              rangesFromScenes(
                scenes
              ),
          });

      if (result.canceled) {
        return;
      }

      if (!result.success) {
        throw new Error(
          result.message ||
            "Scene export failed."
        );
      }

      setExportedSrt(
        result.srtPath
      );

      setMessage(
        `${result.sceneCount} approved scenes exported. Generate exactly ${result.sceneCount} images.`
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : String(error)
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="scene-planner">
      <section className="planner-setup">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">
              SCENE PREPARATION
            </span>

            <h2>
              Prepare visual scenes
            </h2>

            <p>
              NyRA groups short,
              compatible CapCut captions
              while preserving every
              original timestamp boundary.
            </p>
          </div>

          <span className="safe-badge">
            Timestamp safe
          </span>
        </div>

        <div className="planner-sources">
          <SourcePicker
            label="Original CapCut SRT"
            description="Use the untouched caption export, not an already merged file."
            value={rawSrt}
            disabled={busy}
            onChoose={async () => {
              const selected =
                await window
                  .electronAPI
                  .selectSrtFile();

              if (selected) {
                setRawSrt(selected);
                setPlanId("");
                setScenes([]);
              }
            }}
          />

          <SourcePicker
            label="Complete story script"
            description="The punctuated script helps NyRA avoid joining separate ideas."
            value={scriptFile}
            disabled={busy}
            onChoose={async () => {
              const selected =
                await window
                  .electronAPI
                  .selectScriptFile();

              if (selected) {
                setScriptFile(
                  selected
                );
                setPlanId("");
                setScenes([]);
              }
            }}
          />
        </div>

        <button
          type="button"
          className="build-button planner-primary"
          disabled={
            busy ||
            !rawSrt ||
            !scriptFile
          }
          onClick={analyse}
        >
          <span>
            {busy
              ? "Preparing scenes"
              : "Prepare scenes"}
          </span>
          <span>→</span>
        </button>

        {message ? (
          <div className="planner-message">
            {message}
          </div>
        ) : null}
      </section>

      <section className="planner-review">
        <div className="review-toolbar">
          <div>
            <span className="eyebrow">
              SCENE REVIEW
            </span>
            <h2>
              {scenes.length
                ? `${scenes.length} images required`
                : "No scene plan yet"}
            </h2>
          </div>

          {scenes.length ? (
            <div className="review-actions">
              <label className="advanced-toggle">
                <input
                  type="checkbox"
                  checked={advancedMode}
                  onChange={(event) =>
                    setAdvancedMode(
                      event.target.checked
                    )
                  }
                />
                Advanced safe review
              </label>

              <button
                type="button"
                className="text-button undo-button"
                disabled={
                  history.length === 0
                }
                onClick={undo}
              >
                Undo
              </button>
            </div>
          ) : null}
        </div>

        {statistics ? (
          <div className="planner-metrics">
            <div>
              <span>
                Original captions
              </span>
              <strong>
                {
                  originalCaptions.length
                }
              </strong>
            </div>
            <div>
              <span>Final scenes</span>
              <strong>
                {statistics.count}
              </strong>
            </div>
            <div>
              <span>
                Average scene
              </span>
              <strong>
                {seconds(
                  statistics.average
                )}
              </strong>
            </div>
            <div>
              <span>
                Longest scene
              </span>
              <strong>
                {seconds(
                  statistics.longest
                )}
              </strong>
            </div>
          </div>
        ) : null}

        {statistics ? (
          <section className="exact-count-panel">
            <div className="exact-count-copy">
              <span className="eyebrow">
                Optional exact compression
              </span>
              <h3>
                Choose an exact scene count
              </h3>
              <p>
                NyRA merges adjacent scenes and
                balances them by duration. The
                requested total is exact, and every
                boundary still comes from the
                original CapCut captions.
              </p>
            </div>

            <div className="exact-count-controls">
              <label
                htmlFor="target-scene-count"
              >
                Final scenes
              </label>

              <div className="exact-count-action">
                <input
                  id="target-scene-count"
                  type="number"
                  min="1"
                  max={
                    automaticScenes.length
                  }
                  step="1"
                  value={targetSceneCount}
                  placeholder="e.g. 50"
                  disabled={busy}
                  onChange={(event) =>
                    setTargetSceneCount(
                      event.target.value
                    )
                  }
                />

                <button
                  type="button"
                  className="choose-button"
                  disabled={
                    busy ||
                    targetSceneCount === ""
                  }
                  onClick={
                    applyExactSceneCount
                  }
                >
                  Apply exact count
                </button>
              </div>

              <small>
                Available range: 1–
                {automaticScenes.length}.
                Current result:{" "}
                {scenes.length} scenes.
              </small>
            </div>
          </section>
        ) : null}

        <div className="scene-list">
          {scenes.map(
            (scene, sceneIndex) => (
              <article
                className="scene-row"
                key={`${scene.sourceStart}-${scene.sourceEnd}`}
              >
                <div className="scene-index">
                  {String(
                    sceneIndex + 1
                  ).padStart(2, "0")}
                </div>

                <div className="scene-copy">
                  <div className="scene-meta">
                    <span>
                      {
                        scene.startTimestamp
                      }{" "}
                      →{" "}
                      {
                        scene.endTimestamp
                      }
                    </span>
                    <strong>
                      {seconds(
                        scene.durationMs
                      )}
                    </strong>
                    <span>
                      Captions{" "}
                      {
                        scene.sourceStart
                      }
                      –
                      {scene.sourceEnd}
                    </span>
                  </div>

                  <p>{scene.text}</p>
                </div>

                {advancedMode ? (
                  <div className="safe-controls">
                    {scene.sourceStart <
                    scene.sourceEnd ? (
                      <select
                        aria-label={`Split scene ${
                          sceneIndex + 1
                        } at an original caption boundary`}
                        defaultValue=""
                        onChange={(
                          event
                        ) => {
                          if (
                            event.target
                              .value
                          ) {
                            splitAtBoundary(
                              sceneIndex,
                              event.target
                                .value
                            );
                          }
                        }}
                      >
                        <option value="">
                          Split…
                        </option>
                        {Array.from(
                          {
                            length:
                              scene.sourceEnd -
                              scene.sourceStart,
                          },
                          (_, offset) =>
                            scene.sourceStart +
                            offset
                        ).map(
                          (boundary) => (
                            <option
                              key={
                                boundary
                              }
                              value={
                                boundary
                              }
                            >
                              After caption{" "}
                              {boundary}
                            </option>
                          )
                        )}
                      </select>
                    ) : null}

                    {sceneIndex <
                    scenes.length - 1 ? (
                      <button
                        type="button"
                        className="safe-action"
                        onClick={() =>
                          mergeWithNext(
                            sceneIndex
                          )
                        }
                      >
                        Merge next
                      </button>
                    ) : null}
                  </div>
                ) : null}
              </article>
            )
          )}

          {!scenes.length ? (
            <div className="empty-review">
              Select the two source files,
              then prepare scenes. Advanced
              review remains optional.
            </div>
          ) : null}
        </div>

        {scenes.length ? (
          <div className="planner-export">
            <div>
              <strong>
                Scene count is the image
                count
              </strong>
              <p>
                Export this approved SRT,
                generate one image per entry,
                then use the same SRT in the
                video builder.
              </p>
            </div>

            <div className="planner-export-actions">
              <button
                type="button"
                className="choose-button"
                disabled={busy}
                onClick={exportPlan}
              >
                Export scene files
              </button>

              {exportedSrt ? (
                <button
                  type="button"
                  className="build-button use-scenes-button"
                  onClick={() =>
                    onUseCaptions(
                      exportedSrt
                    )
                  }
                >
                  Use in video builder
                </button>
              ) : null}
            </div>
          </div>
        ) : null}
      </section>
    </main>
  );
}
