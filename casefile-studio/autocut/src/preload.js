const {
  contextBridge,
  ipcRenderer,
} = require("electron");

contextBridge.exposeInMainWorld(
  "electronAPI",
  {
    getAppInfo: () =>
      ipcRenderer.invoke(
        "get-app-info"
      ),

    getSettings: () =>
      ipcRenderer.invoke(
        "get-settings"
      ),

    chooseDefaultExportFolder: () =>
      ipcRenderer.invoke(
        "choose-default-export-folder"
      ),

    saveSettings: (settings) =>
      ipcRenderer.invoke(
        "save-settings",
        settings
      ),

    applyInterfaceSize: (
      interfaceSize
    ) =>
      ipcRenderer.invoke(
        "apply-interface-size",
        interfaceSize
      ),

    selectImagesFolder: () =>
      ipcRenderer.invoke(
        "select-images-folder"
      ),

    selectSrtFile: () =>
      ipcRenderer.invoke(
        "select-srt-file"
      ),

    selectScriptFile: () =>
      ipcRenderer.invoke(
        "select-script-file"
      ),

    selectAudioFile: () =>
      ipcRenderer.invoke(
        "select-audio-file"
      ),

    selectBackgroundAudioFiles: () =>
      ipcRenderer.invoke(
        "select-background-audio-files"
      ),

    selectSubtitleFontFile: () =>
      ipcRenderer.invoke(
        "select-subtitle-font-file"
      ),

    selectOutputFolder: () =>
      ipcRenderer.invoke(
        "select-output-folder"
      ),

    buildVideo: (data) =>
      ipcRenderer.invoke(
        "build-video",
        data
      ),

    prepareScenes: (data) =>
      ipcRenderer.invoke(
        "prepare-scenes",
        data
      ),

    exportScenePlan: (data) =>
      ipcRenderer.invoke(
        "export-scene-plan",
        data
      ),

    generateCaptions: (data) =>
      ipcRenderer.invoke(
        "generate-captions",
        data
      ),

    onCaptionProgress: (callback) => {
      if (typeof callback !== "function") {
        return () => {};
      }

      const listener = (
        _event,
        progressData
      ) => {
        callback(progressData);
      };

      ipcRenderer.on(
        "caption-progress",
        listener
      );

      return () => {
        ipcRenderer.removeListener(
          "caption-progress",
          listener
        );
      };
    },

    onBuildProgress: (callback) => {
      if (typeof callback !== "function") {
        return () => {};
      }

      const listener = (
        _event,
        progressData
      ) => {
        callback(progressData);
      };

      ipcRenderer.on(
        "build-progress",
        listener
      );

      return () => {
        ipcRenderer.removeListener(
          "build-progress",
          listener
        );
      };
    },
  }
);
