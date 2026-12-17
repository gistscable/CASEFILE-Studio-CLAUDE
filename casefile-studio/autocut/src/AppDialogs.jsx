import {
  useEffect,
  useState,
} from "react";

const getNameFromPath = (
  filePath
) =>
  filePath
    ?.split(/[\\/]/)
    .filter(Boolean)
    .at(-1) || "Not selected";

const Modal = ({
  title,
  eyebrow,
  children,
  onClose,
}) => {
  useEffect(() => {
    const closeOnEscape = (event) => {
      if (event.key === "Escape") {
        onClose();
      }
    };

    window.addEventListener(
      "keydown",
      closeOnEscape
    );

    return () =>
      window.removeEventListener(
        "keydown",
        closeOnEscape
      );
  }, [onClose]);

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (
          event.target ===
          event.currentTarget
        ) {
          onClose();
        }
      }}
    >
      <section
        className="app-modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <header className="modal-heading">
          <div>
            <span className="eyebrow">
              {eyebrow}
            </span>
            <h2>{title}</h2>
          </div>

          <button
            type="button"
            className="modal-close"
            aria-label="Close"
            onClick={onClose}
          >
            ×
          </button>
        </header>

        {children}
      </section>
    </div>
  );
};

export const AboutDialog = ({
  appInfo,
  onClose,
}) => (
  <Modal
    eyebrow="ABOUT"
    title="NyRA AutoCut"
    onClose={onClose}
  >
    <div className="about-content">
      <div className="about-mark">
        N
      </div>

      <p>
        Local automated scene planning
        and Remotion-powered video
        production.
      </p>

      <dl className="about-details">
        <div>
          <dt>Version</dt>
          <dd>
            {appInfo?.version ||
              "Loading…"}
          </dd>
        </div>
        <div>
          <dt>Platform</dt>
          <dd>
            {appInfo
              ? `${appInfo.platform} · ${appInfo.architecture}`
              : "Loading…"}
          </dd>
        </div>
        <div>
          <dt>Engine</dt>
          <dd>
            {appInfo?.host
              ? `Remotion · ${appInfo.host}`
              : `Remotion · Electron ${
                  appInfo?.electronVersion ||
                  ""
                }`}
          </dd>
        </div>
      </dl>

      <small className="about-copyright">
        © 2026 NyRA. All rights
        reserved.
      </small>
    </div>
  </Modal>
);

export const SettingsDialog = ({
  initialSettings,
  onSave,
  onClose,
}) => {
  const [settings, setSettings] =
    useState(initialSettings);

  const [saving, setSaving] =
    useState(false);

  const [error, setError] =
    useState("");

  const save = async () => {
    setSaving(true);
    setError("");

    try {
      await onSave(settings);
      onClose();
    } catch (saveError) {
      setError(
        saveError instanceof Error
          ? saveError.message
          : String(saveError)
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      eyebrow="PREFERENCES"
      title="Settings"
      onClose={onClose}
    >
      <div className="settings-content">
        <label className="settings-field">
          <span>
            Workspace shown at startup
          </span>
          <select
            value={
              settings.startupWorkspace
            }
            onChange={(event) =>
              setSettings(
                (previous) => ({
                  ...previous,
                  startupWorkspace:
                    event.target.value,
                })
              )
            }
          >
            <option value="captions">
              Captions
            </option>
            <option value="build">
              Build video
            </option>
            <option value="prepare">
              Prepare scenes
            </option>
          </select>
        </label>

        <label className="settings-field">
          <span>Appearance</span>
          <select
            value={
              settings.appearanceTheme ||
              "dark"
            }
            onChange={(event) =>
              setSettings(
                (previous) => ({
                  ...previous,
                  appearanceTheme:
                    event.target.value,
                })
              )
            }
          >
            <option value="dark">
              Dark mode
            </option>
            <option value="light">
              Light mode
            </option>
          </select>
        </label>

        <label className="settings-field">
          <span>
            Interface and text size
          </span>
          <select
            value={
              settings.interfaceSize ||
              "standard"
            }
            onChange={(event) =>
              setSettings(
                (previous) => ({
                  ...previous,
                  interfaceSize:
                    event.target.value,
                })
              )
            }
          >
            <option value="standard">
              Standard — 100%
            </option>
            <option value="comfortable">
              Comfortable — 115%
            </option>
            <option value="large">
              Large — 130%
            </option>
          </select>
        </label>

        <div className="settings-field">
          <span>
            Default video export folder
          </span>

          <div className="settings-folder">
            <div
              title={
                settings.defaultExportFolder ||
                undefined
              }
            >
              <strong>
                {getNameFromPath(
                  settings.defaultExportFolder
                )}
              </strong>

              {settings.defaultExportFolder ? (
                <small>
                  {
                    settings.defaultExportFolder
                  }
                </small>
              ) : null}
            </div>

            {settings.defaultExportFolder ? (
              <button
                type="button"
                className="text-button"
                onClick={() =>
                  setSettings(
                    (previous) => ({
                      ...previous,
                      defaultExportFolder:
                        "",
                    })
                  )
                }
              >
                Clear
              </button>
            ) : null}

            <button
              type="button"
              className="choose-button"
              onClick={async () => {
                const selected =
                  await window
                    .electronAPI
                    .chooseDefaultExportFolder();

                if (selected) {
                  setSettings(
                    (previous) => ({
                      ...previous,
                      defaultExportFolder:
                        selected,
                    })
                  );
                }
              }}
            >
              Choose
            </button>
          </div>
        </div>

        <p className="settings-note">
          Settings are stored only on
          this computer. They do not
          affect scene timestamps or
          rendering accuracy. Larger
          interface sizes increase both
          controls and text.
        </p>

        {error ? (
          <div className="settings-error">
            {error}
          </div>
        ) : null}

        <footer className="modal-actions">
          <button
            type="button"
            className="text-button"
            disabled={saving}
            onClick={onClose}
          >
            Cancel
          </button>

          <button
            type="button"
            className="choose-button"
            disabled={saving}
            onClick={save}
          >
            {saving
              ? "Saving…"
              : "Save settings"}
          </button>
        </footer>
      </div>
    </Modal>
  );
};
