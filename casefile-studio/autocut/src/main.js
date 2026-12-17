import {
  app,
  BrowserWindow,
  dialog,
  ipcMain,
} from "electron";

import started from "electron-squirrel-startup";

import { spawn } from "node:child_process";
import readline from "node:readline";
import path from "node:path";
import fs from "node:fs";
import crypto from "node:crypto";

import {
  parseSrt,
  planScenes,
  scenesToManifest,
  scenesToSrt,
  validateSceneRanges,
} from "./scenePlannerCore.js";

if (started) {
  app.quit();
}

let mainWindow = null;
const scenePlans = new Map();

const ensureWindowsShortcut = () => {
  if (
    process.platform !== "win32" ||
    !app.isPackaged
  ) {
    return;
  }

  const desktopShortcut = path.join(
    app.getPath("desktop"),
    "NyRA AutoCut.lnk"
  );

  if (fs.existsSync(desktopShortcut)) {
    return;
  }

  const updateExecutable = path.resolve(
    path.dirname(process.execPath),
    "..",
    "Update.exe"
  );

  if (!fs.existsSync(updateExecutable)) {
    console.warn(
      "Could not repair the Windows shortcut because Update.exe was not found:",
      updateExecutable
    );
    return;
  }

  const shortcutProcess = spawn(
    updateExecutable,
    [
      `--createShortcut=${path.basename(
        process.execPath
      )}`,
    ],
    {
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    }
  );

  shortcutProcess.on(
    "error",
    (error) => {
      console.error(
        "Could not create the Windows shortcut:",
        error
      );
    }
  );

  shortcutProcess.unref();
};

const defaultSettings = {
  defaultExportFolder: "",
  startupWorkspace: "build",
  appearanceTheme: "dark",
  interfaceSize: "standard",
};

const workspaceModes = new Set([
  "captions",
  "prepare",
  "build",
]);

const appearanceThemes = new Set([
  "dark",
  "light",
]);

const interfaceSizes = new Set([
  "standard",
  "comfortable",
  "large",
]);

const interfaceZoomFactors = {
  standard: 1,
  comfortable: 1.15,
  large: 1.3,
};

const getSettingsPath = () =>
  path.join(
    app.getPath("userData"),
    "settings.json"
  );

const readSettings = async () => {
  try {
    const contents =
      await fs.promises.readFile(
        getSettingsPath(),
        "utf8"
      );

    const saved = JSON.parse(contents);

    return {
      ...defaultSettings,
      ...saved,
      startupWorkspace:
        workspaceModes.has(
          saved.startupWorkspace
        )
          ? saved.startupWorkspace
          : "build",
      appearanceTheme:
        appearanceThemes.has(
          saved.appearanceTheme
        )
          ? saved.appearanceTheme
          : "dark",
      interfaceSize:
        interfaceSizes.has(
          saved.interfaceSize
        )
          ? saved.interfaceSize
          : "standard",
    };
  } catch (error) {
    if (error?.code === "ENOENT") {
      return {
        ...defaultSettings,
      };
    }

    throw error;
  }
};

const writeSettings = async (
  settings
) => {
  const safeSettings = {
    defaultExportFolder:
      typeof settings
        ?.defaultExportFolder ===
      "string"
        ? settings.defaultExportFolder
        : "",
    startupWorkspace:
      workspaceModes.has(
        settings?.startupWorkspace
      )
        ? settings.startupWorkspace
        : "build",
    appearanceTheme:
      appearanceThemes.has(
        settings?.appearanceTheme
      )
        ? settings.appearanceTheme
        : "dark",
    interfaceSize:
      interfaceSizes.has(
        settings?.interfaceSize
      )
        ? settings.interfaceSize
        : "standard",
  };

  await fs.promises.mkdir(
    path.dirname(getSettingsPath()),
    {
      recursive: true,
    }
  );

  await fs.promises.writeFile(
    getSettingsPath(),
    `${JSON.stringify(
      safeSettings,
      null,
      2
    )}\n`,
    "utf8"
  );

  return safeSettings;
};

const createWindow = () => {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1050,
    minHeight: 700,
    show: false,
    title: "NyRA AutoCut",
    backgroundColor: "#0c0d10",

    webPreferences: {
      preload: path.join(
        __dirname,
        "preload.js"
      ),

      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.setMenuBarVisibility(false);

  mainWindow.once(
    "ready-to-show",
    () => {
      mainWindow.maximize();
      mainWindow.show();
    }
  );

  if (
    typeof MAIN_WINDOW_VITE_DEV_SERVER_URL !==
    "undefined"
  ) {
    mainWindow.loadURL(
      MAIN_WINDOW_VITE_DEV_SERVER_URL
    );
  } else {
    mainWindow.loadFile(
      path.join(
        __dirname,
        `../renderer/${MAIN_WINDOW_VITE_NAME}/index.html`
      )
    );
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
};

const openDirectory = async (title) => {
  const result =
    await dialog.showOpenDialog(
      mainWindow,
      {
        title,
        properties: ["openDirectory"],
      }
    );

  if (result.canceled) {
    return null;
  }

  return result.filePaths[0] || null;
};

const openFile = async ({
  title,
  filters,
}) => {
  const result =
    await dialog.showOpenDialog(
      mainWindow,
      {
        title,
        properties: ["openFile"],
        filters,
      }
    );

  if (result.canceled) {
    return null;
  }

  return result.filePaths[0] || null;
};

const getRemotionProjectRoot = () => {
  if (app.isPackaged) {
    return path.join(
      process.resourcesPath,
      "remotion"
    );
  }

  return path.join(
    app.getAppPath(),
    "remotion"
  );
};

const getCaptionEngineRoot = () => {
  if (app.isPackaged) {
    return process.resourcesPath;
  }

  return path.join(
    app.getAppPath(),
    "caption-engine"
  );
};

const getCaptionCommand = () => {
  const engineRoot =
    getCaptionEngineRoot();
  const scriptPath = path.join(
    engineRoot,
    "align_engine.py"
  );

  const packagedExecutable =
    process.platform === "win32"
      ? path.join(
          engineRoot,
          "runtime",
          "nyra-caption-engine.exe"
        )
      : path.join(
          engineRoot,
          "runtime",
          "nyra-caption-engine"
        );

  if (
    fs.existsSync(packagedExecutable)
  ) {
    return {
      executable:
        packagedExecutable,
      prefixArguments: [],
    };
  }

  const candidates =
    process.platform === "win32"
      ? [
          path.join(
            engineRoot,
            ".venv",
            "Scripts",
            "python.exe"
          ),
          path.join(
            engineRoot,
            "python",
            "python.exe"
          ),
        ]
      : [
          path.join(
            engineRoot,
            ".venv",
            "bin",
            "python"
          ),
          path.join(
            engineRoot,
            "python",
            "bin",
            "python3"
          ),
        ];

  const pythonPath =
    candidates.find((candidate) =>
      fs.existsSync(candidate)
    );

  return pythonPath
    ? {
        executable: pythonPath,
        prefixArguments: [
          scriptPath,
        ],
      }
    : null;
};

const getNodeModulesRoot = () => {
  if (app.isPackaged) {
    /*
     * forge.config.js copies node_modules using
     * packagerConfig.extraResource.
     *
     * Packaged macOS location:
     * Contents/Resources/node_modules
     */
    return path.join(
      process.resourcesPath,
      "node_modules"
    );
  }

  /*
   * Development location:
   * electron-app/node_modules
   */
  return path.join(
    app.getAppPath(),
    "node_modules"
  );
};

const createChildEnvironment = () => {
  const nodeModulesRoot =
    getNodeModulesRoot();

  const existingNodePath =
    process.env.NODE_PATH || "";

  const nodePath =
    existingNodePath
      ? `${nodeModulesRoot}${path.delimiter}${existingNodePath}`
      : nodeModulesRoot;

  return {
    ...process.env,

    ELECTRON_RUN_AS_NODE: "1",

    /*
     * Allows buildFromElectron.js to resolve fs-extra
     * before the rest of the script executes.
     */
    NODE_PATH: nodePath,

    /*
     * Makes the physical dependency directory available
     * to buildFromElectron.js and its temporary workspace.
     */
    NYRA_NODE_MODULES:
      nodeModulesRoot,
  };
};

const clampNumber = (
  value,
  minimum,
  maximum,
  fallback
) => {
  const parsed = Number(value);

  if (!Number.isFinite(parsed)) {
    return fallback;
  }

  return Math.min(
    maximum,
    Math.max(minimum, parsed)
  );
};

const safeColor = (
  value,
  fallback
) =>
  /^#[0-9a-f]{6}$/i.test(value)
    ? value
    : fallback;

const createRenderOptions = (
  data
) => {
  const fontFamilies = new Set([
    "Arial",
    "Arial Black",
    "Druk Wide",
    "Avenir Next",
    "Avenir Next Condensed",
    "Futura",
    "Helvetica Neue",
    "Gill Sans",
    "Copperplate",
    "Verdana",
    "Trebuchet MS",
    "Georgia",
    "Impact",
  ]);

  const motions = new Set([
    "none",
    "alternate",
    "zoom-in",
    "zoom-out",
    "pan-left",
    "pan-right",
    "pan-up",
    "pan-down",
    "zoom-in-left",
    "zoom-in-right",
  ]);

  const effects = new Set([
    "none",
    "cinematic",
    "warm",
    "monochrome",
    "vivid",
    "cool",
    "vintage",
    "dreamy",
    "noir",
    "soft",
  ]);

  const motionStrengths = new Set([
    "gentle",
    "normal",
    "strong",
  ]);

  const transitions = new Set([
    "none",
    "alternate",
    "crossfade",
    "mix",
    "black-fade",
    "slide-left",
    "slide-right",
    "slide-up",
    "slide-down",
    "wipe-left",
    "wipe-right",
    "page-left",
    "page-right",
    "zoom-through",
    "blur-dissolve",
    "white-flash",
  ]);

  const defaultMotionOrder = [
    "zoom-in",
    "pan-left",
    "zoom-out",
    "pan-right",
  ];

  const defaultTransitionOrder = [
    "crossfade",
    "mix",
    "page-left",
    "wipe-left",
  ];

  const positions = new Set([
    "top",
    "center",
    "bottom",
  ]);

  const subtitleStyle =
    data?.subtitleStyle || {};

  const visualStyle =
    data?.visualStyle || {};

  const backgroundTracks =
    Array.isArray(
      data?.backgroundTracks
    )
      ? data.backgroundTracks
          .filter(
            (track) =>
              typeof track?.path ===
                "string" &&
              track.path.trim()
          )
          .map((track) => {
            const startSeconds =
              clampNumber(
                track.startSeconds,
                0,
                86_400,
                0
              );

            const hasEnd =
              track.endSeconds !==
                "" &&
              track.endSeconds !==
                null &&
              track.endSeconds !==
                undefined;

            const endSeconds = hasEnd
              ? clampNumber(
                  track.endSeconds,
                  0,
                  86_400,
                  startSeconds
                )
              : null;

            if (
              endSeconds !== null &&
              endSeconds <=
                startSeconds
            ) {
              throw new Error(
                `Background audio "${path.basename(
                  track.path
                )}" must end after it starts.`
              );
            }

            return {
              sourcePath: track.path,
              startSeconds,
              endSeconds,
              volume:
                clampNumber(
                  track.volume,
                  0,
                  100,
                  15
                ) / 100,
              loop:
                track.loop !== false,
            };
          })
      : [];

  return {
    displaySubtitleFile:
      typeof data
        ?.displaySubtitleFile ===
        "string"
        ? data.displaySubtitleFile
        : "",
    subtitleStyle: {
      fontFamily:
        fontFamilies.has(
          subtitleStyle.fontFamily
        )
          ? subtitleStyle.fontFamily
          : "Arial",
      customFontPath:
        typeof subtitleStyle
          .customFontPath ===
          "string"
          ? subtitleStyle
              .customFontPath
          : "",
      fontSize: clampNumber(
        subtitleStyle.fontSize,
        24,
        120,
        64
      ),
      color: safeColor(
        subtitleStyle.color,
        "#ffffff"
      ),
      strokeWidth: clampNumber(
        subtitleStyle.strokeWidth,
        0,
        12,
        4
      ),
      strokeColor: safeColor(
        subtitleStyle.strokeColor,
        "#000000"
      ),
      position: positions.has(
        subtitleStyle.position
      )
        ? subtitleStyle.position
        : "bottom",
      backgroundOpacity:
        clampNumber(
          subtitleStyle
            .backgroundOpacity,
          0,
          1,
          0
        ),
    },
    visualStyle: {
      motion: motions.has(
        visualStyle.motion
      )
          ? visualStyle.motion
          : "alternate",
      motionOrder:
        Array.isArray(
          visualStyle.motionOrder
        ) &&
        visualStyle.motionOrder
          .filter(
            (motion) =>
              motions.has(motion) &&
              motion !== "alternate"
          )
          .slice(0, 12).length >
          0
          ? visualStyle.motionOrder
              .filter(
                (motion) =>
                  motions.has(
                    motion
                  ) &&
                  motion !==
                    "alternate"
              )
              .slice(0, 12)
          : defaultMotionOrder,
      motionStrength:
        motionStrengths.has(
          visualStyle.motionStrength
        )
          ? visualStyle.motionStrength
          : "normal",
      fadeSeconds: clampNumber(
        visualStyle.fadeSeconds,
        0,
        1.5,
        0
      ),
      effect: effects.has(
        visualStyle.effect
      )
        ? visualStyle.effect
        : "none",
      transition: transitions.has(
        visualStyle.transition
      )
        ? visualStyle.transition
        : "none",
      transitionOrder:
        Array.isArray(
          visualStyle.transitionOrder
        ) &&
        visualStyle.transitionOrder
          .filter(
            (transition) =>
              transitions.has(
                transition
              ) &&
              transition !==
                "alternate"
          )
          .slice(0, 12).length >
          0
          ? visualStyle.transitionOrder
              .filter(
                (transition) =>
                  transitions.has(
                    transition
                  ) &&
                  transition !==
                    "alternate"
              )
              .slice(0, 12)
          : defaultTransitionOrder,
      transitionSeconds:
        clampNumber(
          visualStyle
            .transitionSeconds,
          0.1,
          1.5,
          0.45
        ),
    },
    backgroundTracks,
  };
};

app.whenReady().then(() => {
  ensureWindowsShortcut();

  ipcMain.handle(
    "get-app-info",
    () => ({
      name: app.getName(),
      version: app.getVersion(),
      platform: process.platform,
      architecture: process.arch,
      electronVersion:
        process.versions.electron,
    })
  );

  ipcMain.handle(
    "get-settings",
    async () => readSettings()
  );

  ipcMain.handle(
    "apply-interface-size",
    (event, interfaceSize) => {
      const safeSize =
        interfaceSizes.has(interfaceSize)
          ? interfaceSize
          : "standard";

      event.sender.setZoomFactor(
        interfaceZoomFactors[safeSize]
      );

      return safeSize;
    }
  );

  ipcMain.handle(
    "choose-default-export-folder",
    async () =>
      openDirectory(
        "Choose default export folder"
      )
  );

  ipcMain.handle(
    "save-settings",
    async (_event, settings) => {
      try {
        const saved =
          await writeSettings(
            settings
          );

        return {
          success: true,
          settings: saved,
        };
      } catch (error) {
        return {
          success: false,
          message:
            error instanceof Error
              ? error.message
              : String(error),
        };
      }
    }
  );

  ipcMain.handle(
    "select-images-folder",
    () =>
      openDirectory(
        "Select images folder"
      )
  );

  ipcMain.handle(
    "select-srt-file",
    () =>
      openFile({
        title:
          "Select subtitle file",

        filters: [
          {
            name: "Subtitle Files",
            extensions: ["srt"],
          },
        ],
      })
  );

  ipcMain.handle(
    "select-script-file",
    () =>
      openFile({
        title:
          "Select complete story script",

        filters: [
          {
            name: "Text Files",
            extensions: ["txt", "md"],
          },
        ],
      })
  );

  ipcMain.handle(
    "select-audio-file",
    () =>
      openFile({
        title:
          "Select optional MP3 audio",

        filters: [
          {
            name: "MP3 Audio",
            extensions: ["mp3"],
          },
        ],
      })
  );

  ipcMain.handle(
    "select-background-audio-files",
    async () => {
      const result =
        await dialog.showOpenDialog(
          mainWindow,
          {
            title:
              "Select background audio",
            properties: [
              "openFile",
              "multiSelections",
            ],
            filters: [
              {
                name: "Audio Files",
                extensions: [
                  "mp3",
                  "wav",
                  "m4a",
                  "aac",
                  "ogg",
                ],
              },
            ],
          }
        );

      return result.canceled
        ? []
        : result.filePaths;
    }
  );

  ipcMain.handle(
    "select-subtitle-font-file",
    () =>
      openFile({
        title:
          "Select subtitle font file",
        filters: [
          {
            name: "Font Files",
            extensions: [
              "otf",
              "ttf",
              "woff",
              "woff2",
            ],
          },
        ],
      })
  );

  ipcMain.handle(
    "select-output-folder",
    () =>
      openDirectory(
        "Select export folder"
      )
  );

  ipcMain.handle(
    "generate-captions",
    async (event, data) => {
      const {
        audioFile,
        scriptFile,
        outputFolder,
        model = "small.en",
        language = "en",
      } = data || {};

      if (
        !audioFile ||
        !scriptFile ||
        !outputFolder
      ) {
        return {
          success: false,
          message:
            "Select the narration audio, exact story script, and caption output folder.",
        };
      }

      const engineRoot =
        getCaptionEngineRoot();
      const scriptPath = path.join(
        engineRoot,
        "align_engine.py"
      );
      const captionCommand =
        getCaptionCommand();

      if (
        captionCommand &&
        captionCommand
          .prefixArguments.length > 0 &&
        !fs.existsSync(scriptPath)
      ) {
        return {
          success: false,
          message:
            `Caption engine was not found:\n${scriptPath}`,
        };
      }

      if (!captionCommand) {
        return {
          success: false,
          message:
            "The local caption engine is not installed. CapCut SRT and the original NyRA workflow are still available.",
        };
      }

      return new Promise((resolve) => {
        let completed = false;
        let errorOutput = "";
        let completionData = null;
        let lastAlignPercent = -1;
        let stderrProgressBuffer = "";
        const startedAt = Date.now();

        const finish = (result) => {
          if (completed) {
            return;
          }

          completed = true;
          resolve(result);
        };

        const sendProgress = (
          progressData
        ) => {
          if (
            !event.sender.isDestroyed()
          ) {
            event.sender.send(
              "caption-progress",
              progressData
            );
          }
        };

        const parseOutputLine = (
          line
        ) => {
          const marker =
            "NYRA_PROGRESS:";
          const markerPosition =
            line.indexOf(marker);

          if (markerPosition === -1) {
            return;
          }

          try {
            const progressData =
              JSON.parse(
                line.slice(
                  markerPosition +
                    marker.length
                )
              );

            const timedProgress =
              progressData.type ===
              "complete"
                ? {
                    ...progressData,
                    alignPercent: 100,
                    elapsedSeconds:
                      (Date.now() -
                        startedAt) /
                      1_000,
                    remainingSeconds: 0,
                  }
                : progressData;

            sendProgress(timedProgress);

            if (
              progressData.type ===
              "complete"
            ) {
              completionData =
                timedProgress;
            }
          } catch (error) {
            console.error(
              "Could not parse caption progress:",
              error
            );
          }
        };

        const parseAlignmentProgress = (
          text
        ) => {
          stderrProgressBuffer =
            `${stderrProgressBuffer}${text}`
              .slice(-8_192);

          const matches = [
            ...stderrProgressBuffer.matchAll(
              /Align:\s*(\d{1,3})%/g
            ),
          ];

          if (matches.length === 0) {
            return;
          }

          const alignPercent = Math.max(
            0,
            Math.min(
              100,
              Number(
                matches[
                  matches.length - 1
                ][1]
              )
            )
          );

          if (
            alignPercent <=
            lastAlignPercent
          ) {
            return;
          }

          lastAlignPercent =
            alignPercent;

          const elapsedSeconds =
            (Date.now() - startedAt) /
            1_000;
          const remainingSeconds =
            alignPercent > 0
              ? (elapsedSeconds /
                  alignPercent) *
                (100 - alignPercent)
              : null;

          sendProgress({
            type: "progress",
            stage:
              "Aligning script to narration",
            progress:
              15 +
              alignPercent * 0.67,
            alignPercent,
            elapsedSeconds,
            remainingSeconds,
          });
        };

        const child = spawn(
          captionCommand.executable,
          [
            ...captionCommand
              .prefixArguments,
            "--audio",
            audioFile,
            "--script",
            scriptFile,
            "--output",
            outputFolder,
            "--model",
            model,
            "--language",
            language,
          ],
          {
            cwd: engineRoot,
            shell: false,
            env: {
              ...process.env,
              PYTHONUNBUFFERED: "1",
              TK_SILENCE_DEPRECATION:
                "1",
              PATH: [
                path.join(
                  getNodeModulesRoot(),
                  "ffmpeg-static"
                ),
                process.env.PATH || "",
              ].join(path.delimiter),
            },
          }
        );

        if (child.stdout) {
          const stdoutReader =
            readline.createInterface({
              input: child.stdout,
            });

          stdoutReader.on(
            "line",
            parseOutputLine
          );
        }

        if (child.stderr) {
          child.stderr.on(
            "data",
            (chunk) => {
              const text =
                chunk.toString();

              console.error(text);
              parseAlignmentProgress(
                text
              );

              for (const line of text.split(
                /[\r\n]+/
              )) {
                if (line) {
                  parseOutputLine(line);
                }
              }

              if (
                !text.includes(
                  "Align:"
                ) &&
                !text.includes(
                  "Adjustment:"
                )
              ) {
                errorOutput += text;
              }
            }
          );
        }

        child.on("error", (error) => {
          const message =
            error instanceof Error
              ? error.message
              : String(error);

          sendProgress({
            type: "error",
            stage:
              "Could not start caption engine",
            message,
          });

          finish({
            success: false,
            message,
          });
        });

        child.on(
          "close",
          (exitCode) => {
            if (
              exitCode === 0 &&
              completionData
            ) {
              finish({
                success: true,
                ...completionData,
                captionCount:
                  completionData
                    .report
                    ?.captionCount || 0,
              });
              return;
            }

            const message =
              errorOutput.trim() ||
              `Caption generation failed with exit code ${exitCode}.`;

            sendProgress({
              type: "error",
              stage:
                "Caption generation failed",
              message,
            });

            finish({
              success: false,
              message,
            });
          }
        );
      });
    }
  );

  ipcMain.handle(
    "prepare-scenes",
    async (_event, data) => {
      const {
        srtFile,
        scriptFile,
      } = data || {};

      if (!srtFile || !scriptFile) {
        return {
          success: false,
          message:
            "Select the original CapCut SRT and complete story script.",
        };
      }

      try {
        const [
          srtContents,
          scriptContents,
        ] = await Promise.all([
          fs.promises.readFile(
            srtFile,
            "utf8"
          ),
          fs.promises.readFile(
            scriptFile,
            "utf8"
          ),
        ]);

        const captions =
          parseSrt(srtContents);

        const scenes = planScenes({
          captions,
          script: scriptContents,
        });

        const planId =
          crypto.randomUUID();

        scenePlans.set(planId, {
          captions,
          createdAt: Date.now(),
        });

        return {
          success: true,
          planId,
          originalCaptionCount:
            captions.length,
          originalCaptions:
            captions,
          scenes,
        };
      } catch (error) {
        return {
          success: false,
          message:
            error instanceof Error
              ? error.message
              : String(error),
        };
      }
    }
  );

  ipcMain.handle(
    "export-scene-plan",
    async (_event, data) => {
      const {
        planId,
        ranges,
      } = data || {};

      const plan =
        scenePlans.get(planId);

      if (!plan) {
        return {
          success: false,
          message:
            "This scene review session expired. Analyse the source files again.",
        };
      }

      try {
        /*
         * Never trust scene timestamps or text from
         * the renderer. Rebuild every scene from the
         * original CapCut captions stored in memory.
         */
        const scenes =
          validateSceneRanges(
            plan.captions,
            ranges
          );

        const saveResult =
          await dialog.showSaveDialog(
            mainWindow,
            {
              title:
                "Export approved scene captions",
              defaultPath:
                "scene-captions.srt",
              filters: [
                {
                  name:
                    "Subtitle Files",
                  extensions: ["srt"],
                },
              ],
            }
          );

        if (saveResult.canceled) {
          return {
            success: false,
            canceled: true,
          };
        }

        const srtOutputPath =
          saveResult.filePath;

        const parsedPath =
          path.parse(srtOutputPath);

        const manifestPath =
          path.join(
            parsedPath.dir,
            `${parsedPath.name}.json`
          );

        await Promise.all([
          fs.promises.writeFile(
            srtOutputPath,
            scenesToSrt(scenes),
            "utf8"
          ),
          fs.promises.writeFile(
            manifestPath,
            `${JSON.stringify(
              scenesToManifest(scenes),
              null,
              2
            )}\n`,
            "utf8"
          ),
        ]);

        return {
          success: true,
          srtPath: srtOutputPath,
          manifestPath,
          sceneCount: scenes.length,
        };
      } catch (error) {
        return {
          success: false,
          message:
            error instanceof Error
              ? error.message
              : String(error),
        };
      }
    }
  );

  ipcMain.handle(
    "build-video",
    async (event, data) => {
      let renderOptions;

      try {
        renderOptions =
          createRenderOptions(data);
      } catch (error) {
        return {
          success: false,
          message:
            error instanceof Error
              ? error.message
              : String(error),
        };
      }

      const projectRoot =
        getRemotionProjectRoot();

      const scriptPath = path.join(
        projectRoot,
        "scripts",
        "buildFromElectron.js"
      );

      const nodeModulesRoot =
        getNodeModulesRoot();

      if (!fs.existsSync(projectRoot)) {
        const message =
          `Remotion project was not found:\n${projectRoot}`;

        return {
          success: false,
          message,
        };
      }

      if (!fs.existsSync(scriptPath)) {
        const message =
          `Build script was not found:\n${scriptPath}`;

        return {
          success: false,
          message,
        };
      }

      if (!fs.existsSync(nodeModulesRoot)) {
        const message =
          `Application dependencies were not found:\n${nodeModulesRoot}`;

        return {
          success: false,
          message,
        };
      }

      const fsExtraPath = path.join(
        nodeModulesRoot,
        "fs-extra",
        "package.json"
      );

      if (!fs.existsSync(fsExtraPath)) {
        const message =
          `The fs-extra dependency was not packaged:\n${fsExtraPath}`;

        return {
          success: false,
          message,
        };
      }

      return new Promise((resolve) => {
        let completed = false;
        let errorOutput = "";

        const finish = (result) => {
          if (completed) {
            return;
          }

          completed = true;
          resolve(result);
        };

        const sendProgress = (
          progressData
        ) => {
          if (
            !event.sender.isDestroyed()
          ) {
            event.sender.send(
              "build-progress",
              progressData
            );
          }
        };

        const parseOutputLine = (
          line
        ) => {
          console.log(line);

          const marker =
            "REMOTION_PROGRESS:";

          const markerPosition =
            line.indexOf(marker);

          if (markerPosition === -1) {
            return;
          }

          const jsonText = line.slice(
            markerPosition +
              marker.length
          );

          try {
            sendProgress(
              JSON.parse(jsonText)
            );
          } catch (error) {
            console.error(
              "Could not parse progress:",
              error
            );
          }
        };

        const child = spawn(
          process.execPath,
          [
            scriptPath,
            data.imagesFolder,
            data.srtFile,
            data.audioFile || "",
            data.outputFolder,
            Buffer.from(
              JSON.stringify(
                renderOptions
              ),
              "utf8"
            ).toString("base64"),
          ],
          {
            cwd: projectRoot,
            shell: false,
            env:
              createChildEnvironment(),
          }
        );

        if (child.stdout) {
          const stdoutReader =
            readline.createInterface({
              input: child.stdout,
            });

          stdoutReader.on(
            "line",
            parseOutputLine
          );
        }

        if (child.stderr) {
          const stderrReader =
            readline.createInterface({
              input: child.stderr,
            });

          stderrReader.on(
            "line",
            (line) => {
              console.error(line);

              errorOutput +=
                `${line}\n`;

              parseOutputLine(line);
            }
          );
        }

        child.on("error", (error) => {
          const message =
            error instanceof Error
              ? error.message
              : String(error);

          sendProgress({
            type: "error",
            stage:
              "Could not start build",
            message,
          });

          finish({
            success: false,
            message,
          });
        });

        child.on(
          "close",
          (exitCode) => {
            if (exitCode === 0) {
              finish({
                success: true,

                outputPath: path.join(
                  data.outputFolder,
                  "final-video.mp4"
                ),
              });

              return;
            }

            const message =
              errorOutput.trim() ||
              `Video build failed with exit code ${exitCode}.`;

            sendProgress({
              type: "error",
              stage:
                "Video build failed",
              message,
            });

            finish({
              success: false,
              message,
            });
          }
        );
      });
    }
  );

  createWindow();

  app.on("activate", () => {
    if (
      BrowserWindow.getAllWindows()
        .length === 0
    ) {
      createWindow();
    }
  });
});

app.on(
  "window-all-closed",
  () => {
    if (
      process.platform !== "darwin"
    ) {
      app.quit();
    }
  }
);
