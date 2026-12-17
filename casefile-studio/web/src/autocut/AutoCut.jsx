// v0.6.3 NyRA AutoCut as a Casefile sub-app.
//
// The desktop app's React interface (autocut/src, unchanged apart from the
// 9:16 option) runs inside a shadow root, styled by its own App.css and
// index.css scoped under .nyra-autocut: Casefile's styles cannot reach in and
// AutoCut's cannot reach out. `window.electronAPI` is the browser shim in
// electronApi.js. The page stays mounted when you go elsewhere in Casefile,
// so a running build and the chosen files are still there when you return,
// as in the desktop window.

import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import AutoCutApp from "../../../autocut/src/App.jsx";
import styles from "autocut-styles";
import { download, electronAPI, onUpload, setErrorReporter, setInterfaceSizer } from "./electronApi.js";

const ZOOM = { standard: 1, comfortable: 1.15, large: 1.3 };

function Notices({ register }) {
  const [upload, setUpload] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    register(setError);
    return onUpload(setUpload);
  }, []);
  return (
    <>
      {upload ? (
        <div className="cf-autocut-toast" role="status" aria-live="polite">
          <span>
            {upload.label}
            {upload.percent != null ? ` · ${upload.percent}%` : "…"}
          </span>
          <div className="cf-autocut-bar">
            <span style={{ width: `${upload.percent ?? 100}%` }} />
          </div>
        </div>
      ) : null}
      {error && !upload ? (
        <div className="cf-autocut-toast cf-autocut-toast-error" role="alert">
          <span>{error}</span>
          <button type="button" onClick={() => setError("")}>
            OK
          </button>
        </div>
      ) : null}
    </>
  );
}

export default function AutoCut({ visible }) {
  const host = useRef(null);
  const container = useRef(null);
  const savedTitle = useRef("");

  useEffect(() => {
    window.electronAPI = electronAPI;
    const shadow = host.current.shadowRoot || host.current.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = styles;
    const root = document.createElement("div");
    root.className = "nyra-autocut";
    root.id = "nyra-autocut-root";
    root.dataset.theme = "dark";
    shadow.replaceChildren(style, root);
    container.current = root;

    setInterfaceSizer((size) => {
      const zoom = ZOOM[size] || 1;
      root.style.zoom = zoom === 1 ? "" : String(zoom);
      root.style.setProperty("--nyra-zoom", String(zoom));
    });

    // AutoCut sets its theme on <html> (the desktop window is all AutoCut). Here
    // it moves onto AutoCut's own root at once, so Casefile's page never has it.
    const html = document.documentElement;
    const moveTheme = () => {
      const theme = html.getAttribute("data-theme");
      if (theme) {
        root.dataset.theme = theme;
        html.removeAttribute("data-theme");
      }
    };
    const observer = new MutationObserver(moveTheme);
    observer.observe(html, { attributes: true, attributeFilter: ["data-theme"] });

    // The file names shown for finished files are downloads in the browser.
    const onClick = (e) => {
      const path = e.composedPath ? e.composedPath() : [];
      const el = path.find((n) => n instanceof Element && n.matches?.(".output-path strong, .caption-result strong[title]"));
      if (!el) return;
      const file = el.matches(".output-path strong") ? el.textContent.trim() : el.getAttribute("title");
      if (file) download(file);
    };
    root.addEventListener("click", onClick);

    // Typing in AutoCut must never reach Casefile's keyboard shortcuts (which
    // see the shadow host, not the input, as the target).
    const stop = (e) => e.stopPropagation();
    const keys = ["keydown", "keyup", "keypress"];
    keys.forEach((k) => host.current.addEventListener(k, stop));

    let setError = () => {};
    setErrorReporter((message) => setError(message));
    const reactRoot = createRoot(root);
    reactRoot.render(
      <React.StrictMode>
        <AutoCutApp />
        <Notices register={(fn) => (setError = fn)} />
      </React.StrictMode>
    );
    const hostEl = host.current;
    return () => {
      observer.disconnect();
      root.removeEventListener("click", onClick);
      keys.forEach((k) => hostEl.removeEventListener(k, stop));
      setTimeout(() => reactRoot.unmount(), 0);
    };
  }, []);

  // While AutoCut is in front, keys pressed outside it (nothing focused) do not
  // reach the hidden Casefile pages either: no stray undo or play/pause.
  useEffect(() => {
    if (!visible) return undefined;
    const guard = (e) => {
      const path = e.composedPath ? e.composedPath() : [];
      if (!path.includes(host.current)) e.stopImmediatePropagation();
    };
    const keys = ["keydown", "keyup", "keypress"];
    keys.forEach((k) => window.addEventListener(k, guard, true));
    return () => keys.forEach((k) => window.removeEventListener(k, guard, true));
  }, [visible]);

  // AutoCut's window title while it is in front; Casefile's again afterwards.
  useEffect(() => {
    if (visible) {
      savedTitle.current = document.title;
      document.title = "NyRA AutoCut";
      return () => {
        document.title = savedTitle.current || "Casefile Studio — Documentary workspace";
      };
    }
    return undefined;
  }, [visible]);

  return <div ref={host} className="autocut-host" hidden={!visible} aria-label="NyRA AutoCut" role="main" />;
}
