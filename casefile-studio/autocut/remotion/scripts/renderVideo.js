const { bundle } = require("@remotion/bundler");
const {
  renderMedia,
  selectComposition,
} = require("@remotion/renderer");
const path = require("node:path");
const fs = require("node:fs");

const sendProgress = (data) => {
  console.log(`REMOTION_PROGRESS:${JSON.stringify(data)}`);
};

const getStageMessage = (stitchStage) => {
  if (stitchStage === "muxing") {
    return "Combining video and audio...";
  }

  if (stitchStage === "encoding") {
    return "Rendering and encoding...";
  }

  return "Rendering video...";
};

const calculateRemainingSeconds = (
  progress,
  elapsedSeconds
) => {
  if (progress <= 0 || progress >= 1) {
    return progress >= 1 ? 0 : null;
  }

  return Math.max(
    0,
    Math.round(elapsedSeconds / progress - elapsedSeconds)
  );
};

(async () => {
  try {
    const projectRoot = path.resolve(__dirname, "..");

    const entry = path.join(
      projectRoot,
      "src",
      "index.ts"
    );

    const outputLocation = path.join(
      projectRoot,
      "out",
      "final-video.mp4"
    );

    const audioPath = path.join(
      projectRoot,
      "public",
      "audio",
      "voice.mp3"
    );

    const inputProps = {
      hasAudio: fs.existsSync(audioPath),
    };

    /*
     * Casefile (web): the server installs Chrome once at image build time
     * and passes its path here, because this script runs from a fresh
     * temporary workspace where Remotion's own browser cache is empty.
     * Unset (the desktop app), Remotion finds or downloads Chrome as before.
     */
    const browserExecutable =
      process.env.NYRA_BROWSER_EXECUTABLE || null;

    sendProgress({
      type: "stage",
      stage: "Bundling Remotion project...",
      percent: 10,
    });

    const bundleLocation = await bundle({
      entryPoint: entry,
    });

    sendProgress({
      type: "stage",
      stage: "Loading composition...",
      percent: 15,
    });

    const composition = await selectComposition({
      serveUrl: bundleLocation,
      id: "MyComp",
      inputProps,
      browserExecutable,
    });

    const totalFrames = composition.durationInFrames;
    const startedAt = Date.now();

    let lastSentPercent = -1;
    let lastSentTime = 0;

    await renderMedia({
      composition,
      serveUrl: bundleLocation,
      codec: "h264",
      outputLocation,
      inputProps,
      browserExecutable,

      onStart: ({ frameCount }) => {
        sendProgress({
          type: "render-start",
          stage: "Starting render...",
          percent: 15,
          renderPercent: 0,
          currentFrame: 0,
          totalFrames: frameCount || totalFrames,
          encodedFrames: 0,
          elapsedSeconds: 0,
          remainingSeconds: null,
        });
      },

      onProgress: ({
        progress,
        renderedFrames,
        encodedFrames,
        stitchStage,
      }) => {
        const now = Date.now();

        const safeProgress = Math.max(
          0,
          Math.min(1, progress || 0)
        );

        const renderPercent = Math.round(
          safeProgress * 100
        );

        /*
         * App progress:
         * 0–15% prepares files and bundles the project.
         * 15–95% represents the real Remotion render.
         * 95–100% exports the completed video.
         */
        const appPercent = Math.round(
          15 + safeProgress * 80
        );

        const elapsedSeconds = Math.floor(
          (now - startedAt) / 1000
        );

        const remainingSeconds =
          calculateRemainingSeconds(
            safeProgress,
            elapsedSeconds
          );

        const calculatedFrame = Math.min(
          totalFrames,
          Math.round(safeProgress * totalFrames)
        );

        const currentFrame =
          typeof renderedFrames === "number"
            ? Math.min(renderedFrames, totalFrames)
            : calculatedFrame;

        const shouldSendUpdate =
          renderPercent !== lastSentPercent ||
          now - lastSentTime >= 250 ||
          safeProgress >= 1;

        if (!shouldSendUpdate) {
          return;
        }

        lastSentPercent = renderPercent;
        lastSentTime = now;

        sendProgress({
          type: "render-progress",
          stage: getStageMessage(stitchStage),
          percent: appPercent,
          renderPercent,
          currentFrame,
          totalFrames,
          encodedFrames:
            typeof encodedFrames === "number"
              ? encodedFrames
              : 0,
          elapsedSeconds,
          remainingSeconds,
        });
      },
    });

    sendProgress({
      type: "render-complete",
      stage: "Render complete. Preparing final video...",
      percent: 95,
      renderPercent: 100,
      currentFrame: totalFrames,
      totalFrames,
      elapsedSeconds: Math.floor(
        (Date.now() - startedAt) / 1000
      ),
      remainingSeconds: 0,
    });

    console.log("✅ Video rendered successfully!");
  } catch (error) {
    sendProgress({
      type: "error",
      stage: "Rendering failed",
      message: error.message,
    });

    console.error(error);
    process.exit(1);
  }
})();