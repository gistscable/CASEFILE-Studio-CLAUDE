import React, { useEffect, useRef, useState } from "react";
import { KeyRound, CheckCircle2, Trash2, Upload } from "lucide-react";
import { looksLikeCookies } from "./ytblock.js";

// v0.4.91 Your YouTube sign-in for downloads: a cookies.txt exported from your browser.
// When YouTube says "Sign in to confirm you're not a bot", yt-dlp sends these with each
// request, as if you were watching signed in. Kept on this computer only.
export default function YouTubeSignIn({ api, disabled, onError, onNotify, open: startOpen = false }) {
  const [state, setState] = useState(null);
  const [busy, setBusy] = useState(false);
  const input = useRef(null);
  useEffect(() => {
    api("/api/fetch/cookies").then(setState).catch(() => setState(null));
  }, []);

  async function pick(ev) {
    const file = ev.target.files?.[0];
    ev.target.value = "";
    if (!file) return;
    const text = await file.text();
    if (!looksLikeCookies(text)) {
      onError(new Error("That file isn't a YouTube cookies.txt. Export it from youtube.com while signed in (steps below)."));
      return;
    }
    setBusy(true);
    try {
      const r = await api("/api/fetch/cookies", "POST", { text });
      setState(r);
      onNotify(r.message + " Press Retry to download again.", "success");
    } catch (err) {
      onError(err);
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    try {
      setState(await api("/api/fetch/cookies", "DELETE"));
      onNotify("Removed your YouTube sign-in from this computer.", "info");
    } catch (err) {
      onError(err);
    } finally {
      setBusy(false);
    }
  }

  const saved = !!state?.saved;
  return (
    <div className={`yt-signin ${saved ? "is-saved" : ""}`} aria-label="YouTube sign-in for downloads">
      <div className="yt-signin-row">
        {saved ? <CheckCircle2 size={14} /> : <KeyRound size={14} />}
        <span>
          <b>YouTube sign-in</b>{" "}
          {saved ? `· added ${state.saved_at}. Downloads use it.` : state?.from_env ? "· from CASEFILE_YTDLP_COOKIES" : "· not added"}
        </span>
        <input ref={input} type="file" accept=".txt,text/plain" hidden aria-label="Choose cookies.txt" onChange={pick} />
        <button className="btn" disabled={disabled || busy} onClick={() => input.current?.click()}>
          <Upload size={12} /> {saved ? "Replace cookies.txt" : "Add cookies.txt"}
        </button>
        {saved && (
          <button className="btn" aria-label="Remove YouTube sign-in" disabled={disabled || busy} onClick={remove}>
            <Trash2 size={12} /> Remove
          </button>
        )}
      </div>
      <details className="yt-signin-how" open={startOpen}>
        <summary>How do I get cookies.txt? (2 minutes, once)</summary>
        <ol>
          <li>
            In Chrome, add the free extension <b>Get cookies.txt LOCALLY</b> from the Chrome Web Store.
          </li>
          <li>
            Open <b>youtube.com</b> and make sure you're signed in (a spare Google account is safest).
          </li>
          <li>
            Click the extension, choose <b>Export</b>. A file like <code>www.youtube.com_cookies.txt</code> downloads.
          </li>
          <li>
            Press <b>Add cookies.txt</b> here and pick that file. Then press <b>Retry</b>.
          </li>
        </ol>
        <small>
          The file is like a key to that YouTube account: it stays on this computer (in the app's data folder, never in git) and is only
          sent to YouTube. If downloads get blocked again in a few weeks, export a fresh one. Going slower also helps: fetch fewer files at once.
        </small>
      </details>
    </div>
  );
}
