const fs = require("fs-extra");
const path = require("node:path");
const os = require("node:os");
const { spawnSync } = require("node:child_process");

const sendProgress = (data) => {
  console.log(
    `REMOTION_PROGRESS:${JSON.stringify(data)}`
  );
};

const srtTimeToMilliseconds = (
  value
) => {
  const match = value.match(
    /^(\d{2}):(\d{2}):(\d{2}),(\d{3})$/
  );

  if (!match) {
    throw new Error(
      `Invalid subtitle timestamp: ${value}`
    );
  }

  return (
    Number(match[1]) * 3_600_000 +
    Number(match[2]) * 60_000 +
    Number(match[3]) * 1_000 +
    Number(match[4])
  );
};

const parseDisplaySrt = (
  contents
) =>
  contents
    .replace(/\r\n/g, "\n")
    .trim()
    .split(/\n{2,}/)
    .map((block, index) => {
      const lines = block
        .split("\n")
        .map((line) => line.trim());

      const timingIndex =
        lines.findIndex((line) =>
          line.includes(" --> ")
        );

      if (timingIndex === -1) {
        throw new Error(
          `Display subtitle block ${
            index + 1
          } has no timing line.`
        );
      }

      const [start, end] =
        lines[timingIndex].split(
          /\s+-->\s+/
        );

      const text = lines
        .slice(timingIndex + 1)
        .filter(Boolean)
        .join("\n");

      if (!text) {
        throw new Error(
          `Display subtitle block ${
            index + 1
          } has no text.`
        );
      }

      return {
        text,
        startMs:
          srtTimeToMilliseconds(
            start
          ),
        endMs:
          srtTimeToMilliseconds(end),
        timestampMs: null,
        confidence: null,
      };
    });

const runScript = ({
  executable,
  scriptPath,
  workspaceRoot,
  moduleRoot,
}) => {
  const existingNodePath =
    process.env.NODE_PATH || "";

  const nodePath = existingNodePath
    ? `${moduleRoot}${path.delimiter}${existingNodePath}`
    : moduleRoot;

  const result = spawnSync(
    executable,
    [scriptPath],
    {
      cwd: workspaceRoot,
      stdio: "inherit",
      shell: false,

      env: {
        ...process.env,

        ELECTRON_RUN_AS_NODE: "1",

        NODE_PATH: nodePath,
      },
    }
  );

  if (result.error) {
    throw result.error;
  }

  if (result.status !== 0) {
    throw new Error(
      `${path.basename(
        scriptPath
      )} failed with exit code ${result.status}.`
    );
  }
};

async function main() {
  const [
    ,
    ,
    imagesFolder,
    srtFile,
    audioFile,
    outputFolder,
    renderOptionsBase64,
  ] = process.argv;

  if (
    !imagesFolder ||
    !srtFile ||
    !outputFolder
  ) {
    throw new Error(
      "Missing images folder, SRT file, or output folder."
    );
  }

  const bundledProjectRoot =
    path.resolve(__dirname, "..");

  const renderOptions =
    renderOptionsBase64
      ? JSON.parse(
          Buffer.from(
            renderOptionsBase64,
            "base64"
          ).toString("utf8")
        )
      : {
          displaySubtitleFile: "",
          subtitleStyle: {},
          visualStyle: {},
          backgroundTracks: [],
        };

  /*
   * In development this resolves to:
   * electron-app/node_modules
   *
   * In the packaged application the Electron
   * virtual filesystem resolves it from app.asar.
   */
  const moduleRoot =
    process.env.NYRA_NODE_MODULES ||
    path.resolve(
      bundledProjectRoot,
      "..",
      "node_modules"
    );

  const temporaryParent =
    await fs.mkdtemp(
      path.join(
        os.tmpdir(),
        "nyra-autocut-"
      )
    );

  const workspaceRoot = path.join(
    temporaryParent,
    "remotion"
  );

  const imagesDestination = path.join(
    workspaceRoot,
    "public",
    "images"
  );

  const captionsDestination = path.join(
    workspaceRoot,
    "data",
    "captions.srt"
  );

  const audioDestination = path.join(
    workspaceRoot,
    "public",
    "audio",
    "voice.mp3"
  );

  const backgroundAudioDestination =
    path.join(
      workspaceRoot,
      "public",
      "background-audio"
    );

  const customFontDestination =
    path.join(
      workspaceRoot,
      "public",
      "fonts"
    );

  const displayCaptionsDestination =
    path.join(
      workspaceRoot,
      "data",
      "display-captions.json"
    );

  const renderSettingsDestination =
    path.join(
      workspaceRoot,
      "data",
      "render-settings.json"
    );

  const timelineScript = path.join(
    workspaceRoot,
    "scripts",
    "generateTimeline.js"
  );

  const renderScript = path.join(
    workspaceRoot,
    "scripts",
    "renderVideo.js"
  );

  const renderedVideo = path.join(
    workspaceRoot,
    "out",
    "final-video.mp4"
  );

  const exportedVideo = path.join(
    outputFolder,
    "final-video.mp4"
  );

  try {
    sendProgress({
      type: "stage",
      stage: "Preparing project...",
      percent: 2,
    });

    /*
     * Copy the engine into a writable workspace.
     * node_modules is not copied.
     */
    await fs.copy(
      bundledProjectRoot,
      workspaceRoot,
      {
        filter: (source) => {
          const relativePath =
            path.relative(
              bundledProjectRoot,
              source
            );

          if (!relativePath) {
            return true;
          }

          const firstPart =
            relativePath.split(
              path.sep
            )[0];

          return (
            firstPart !== "node_modules" &&
            firstPart !== "out"
          );
        },
      }
    );

    await fs.emptyDir(
      imagesDestination
    );

    sendProgress({
      type: "stage",
      stage: "Importing images...",
      percent: 5,
    });

    await fs.copy(
      imagesFolder,
      imagesDestination
    );

    sendProgress({
      type: "stage",
      stage: "Importing captions...",
      percent: 7,
    });

    await fs.ensureDir(
      path.dirname(
        captionsDestination
      )
    );

    await fs.copy(
      srtFile,
      captionsDestination,
      {
        overwrite: true,
      }
    );

    sendProgress({
      type: "stage",
      stage:
        "Preparing subtitles and effects...",
      percent: 8,
    });

    let displayCaptions = [];

    if (
      renderOptions
        .displaySubtitleFile
    ) {
      const displaySrt =
        await fs.readFile(
          renderOptions
            .displaySubtitleFile,
          "utf8"
        );

      displayCaptions =
        parseDisplaySrt(displaySrt);
    }

    await fs.writeJson(
      displayCaptionsDestination,
      displayCaptions,
      {
        spaces: 2,
      }
    );

    let customFontFile = null;

    await fs.emptyDir(
      customFontDestination
    );

    if (
      renderOptions.subtitleStyle
        .customFontPath
    ) {
      const sourceFont =
        renderOptions.subtitleStyle
          .customFontPath;

      const fontExtension =
        path.extname(sourceFont)
          .toLowerCase();

      const allowedFontExtensions =
        new Set([
          ".otf",
          ".ttf",
          ".woff",
          ".woff2",
        ]);

      if (
        !allowedFontExtensions.has(
          fontExtension
        )
      ) {
        throw new Error(
          "The selected subtitle font must be OTF, TTF, WOFF, or WOFF2."
        );
      }

      customFontFile =
        `subtitle-font${fontExtension}`;

      await fs.copy(
        sourceFont,
        path.join(
          customFontDestination,
          customFontFile
        ),
        {
          overwrite: true,
        }
      );
    }

    await fs.emptyDir(
      backgroundAudioDestination
    );

    const preparedTracks = [];

    for (
      let index = 0;
      index <
      renderOptions.backgroundTracks
        .length;
      index += 1
    ) {
      const track =
        renderOptions.backgroundTracks[
          index
        ];

      const extension =
        path.extname(
          track.sourcePath
        ) || ".mp3";

      const fileName =
        `track-${String(
          index + 1
        ).padStart(3, "0")}${extension.toLowerCase()}`;

      await fs.copy(
        track.sourcePath,
        path.join(
          backgroundAudioDestination,
          fileName
        ),
        {
          overwrite: true,
        }
      );

      preparedTracks.push({
        file: fileName,
        startSeconds:
          track.startSeconds,
        endSeconds: track.endSeconds,
        volume: track.volume,
        loop: track.loop,
      });
    }

    await fs.writeJson(
      renderSettingsDestination,
      {
        subtitleStyle:
          {
            ...renderOptions.subtitleStyle,
            customFontFile,
          },
        visualStyle:
          renderOptions.visualStyle,
        backgroundTracks:
          preparedTracks,
        /*
         * Casefile: output frame size. 9:16 is 1080x1920; anything else
         * (and the desktop app, which never sends it) is 1920x1080.
         */
        ...(renderOptions.visualStyle &&
        renderOptions.visualStyle
          .aspectRatio === "9:16"
          ? { width: 1080, height: 1920 }
          : { width: 1920, height: 1080 }),
      },
      {
        spaces: 2,
      }
    );

    if (
      audioFile &&
      audioFile.trim()
    ) {
      sendProgress({
        type: "stage",
        stage: "Importing audio...",
        percent: 9,
      });

      await fs.ensureDir(
        path.dirname(
          audioDestination
        )
      );

      await fs.copy(
        audioFile,
        audioDestination,
        {
          overwrite: true,
        }
      );
    } else {
      sendProgress({
        type: "stage",
        stage:
          "Preparing video without audio...",
        percent: 9,
      });

      await fs.remove(
        audioDestination
      );
    }

    sendProgress({
      type: "stage",
      stage: "Generating timeline...",
      percent: 10,
    });

    runScript({
      executable:
        process.execPath,

      scriptPath:
        timelineScript,

      workspaceRoot,
      moduleRoot,
    });

    runScript({
      executable:
        process.execPath,

      scriptPath:
        renderScript,

      workspaceRoot,
      moduleRoot,
    });

    if (
      !(await fs.pathExists(
        renderedVideo
      ))
    ) {
      throw new Error(
        `Rendered video was not found at: ${renderedVideo}`
      );
    }

    sendProgress({
      type: "stage",
      stage: "Saving final video...",
      percent: 97,
    });

    await fs.ensureDir(
      outputFolder
    );

    await fs.copy(
      renderedVideo,
      exportedVideo,
      {
        overwrite: true,
      }
    );

    sendProgress({
      type: "complete",
      stage:
        "Video exported successfully",
      percent: 100,
      renderPercent: 100,
      outputPath:
        exportedVideo,
      remainingSeconds: 0,
    });

    console.log(
      `Final video saved to: ${exportedVideo}`
    );
  } finally {
    await fs.remove(
      temporaryParent
    );
  }
}

main().catch((error) => {
  sendProgress({
    type: "error",
    stage: "Build failed",
    message: error.message,
  });

  console.error(error);
  process.exit(1);
});
