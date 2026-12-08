"""Set the narration's speed in words per minute (v0.4.98).

Words per minute is the plain one: the words of the narration divided by the length
of the narration file (pauses included), the same as the Case desk's "Words a minute".
To reach it, only the speaking is sped up or slowed down (FFmpeg atempo: the pitch
stays your voice). Every pause - quieter than PAUSE_DB for at least PAUSE_MIN - keeps
its exact length and place.

Standard library and ffmpeg/ffprobe only, no __future__ import: the Colab notebook
carries this same file (colabvoice.notebook embeds it), so Colab and Casefile measure
and pace in exactly the same way. A paced MP3 is tagged `casefile_wpm=<target>`; when
Casefile sees that tag on import it leaves the file alone.
"""
import json
import os
import re
import shutil
import subprocess

PAUSE_DB = -40  # quieter than this ...
PAUSE_MIN = 0.35  # ... for at least this long (seconds) is a pause, kept as it is
WPM_MIN, WPM_MAX = 90, 240
FACTOR_MIN, FACTOR_MAX = 0.5, 2.0  # one atempo stage
CLOSE = 0.01  # within 1% of the target: leave the audio as it is
STRONG = 0.25  # speaking more than 25% faster or slower can start to sound processed
BATCH = 40  # pieces per FFmpeg run (memory stays small on a long narration)
TAG = "casefile_wpm="


def _run(args, timeout=3600):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout)


def clean_wpm(value):
    """A target the app accepts: a whole number between WPM_MIN and WPM_MAX, or None (off)."""
    if value in (None, "", False, 0, "0"):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if v != v:  # NaN
        return None
    return int(round(min(WPM_MAX, max(WPM_MIN, v))))


def seconds(path):
    r = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], 300)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def pauses(path):
    """(length, [(start, end), ...]): the file's length and every pause in it, in seconds."""
    total = seconds(path)
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
              f"silencedetect=noise={PAUSE_DB}dB:d={PAUSE_MIN}", "-f", "null", "-"])
    found, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
            continue
        m = re.search(r"silence_end: (-?[\d.]+)", line)
        if m and start is not None:
            found.append((start, min(total, float(m.group(1)))))
            start = None
    if start is not None and total > start:
        found.append((start, total))
    return total, [(a, b) for a, b in found if b > a]


def measure(path, words):
    """How fast the narration is: words a minute of the whole file, and while speaking."""
    total, ps = pauses(path)
    paused = sum(b - a for a, b in ps)
    speech = max(0.0, total - paused)
    words = int(words or 0)
    return {"words": words, "seconds": round(total, 3), "speech": round(speech, 3), "pauses": round(paused, 3),
            "pause_count": len(ps), "wpm": round(words * 60 / total, 1) if total > 0 and words else 0.0,
            "speaking_wpm": round(words * 60 / speech, 1) if speech > 0 and words else 0.0}


def tag_of(path):
    """The target a file was already paced to (its casefile_wpm tag), or None."""
    r = _run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", path], 120)
    try:
        tags = json.loads(r.stdout or "{}").get("format", {}).get("tags", {}) or {}
    except ValueError:
        return None
    for key, value in tags.items():
        if key.lower() == "comment":
            m = re.search(re.escape(TAG) + r"(\d+)", str(value))
            if m:
                return int(m.group(1))
    return None


def plan(m, target):
    """The speaking speed change that brings the whole file to `target`: (factor, limited)."""
    need = m["words"] * 60.0 / target - m["pauses"]  # seconds of speaking at the target
    if m["speech"] <= 0 or not m["words"]:
        raise ValueError("No speaking was found in the narration.")
    if need <= 0:
        return FACTOR_MAX, True
    factor = m["speech"] / need  # atempo: above 1 is faster
    limited = not (FACTOR_MIN <= factor <= FACTOR_MAX)
    return min(FACTOR_MAX, max(FACTOR_MIN, factor)), limited


def _pieces(total, ps):
    """The file cut into speaking and pauses, in order: (start, end, is_pause)."""
    out, at = [], 0.0
    for a, b in ps:
        if a > at + 1e-6:
            out.append((at, a, False))
        out.append((max(a, at), b, True))
        at = b
    if total > at + 1e-6:
        out.append((at, total, False))
    return out


def _codec(dst):
    ext = os.path.splitext(str(dst))[1].lower()
    if ext == ".mp3":
        return ["-c:a", "libmp3lame", "-b:a", "192k"]
    if ext == ".m4a":
        return ["-c:a", "aac", "-b:a", "192k"]
    return ["-c:a", "pcm_s16le"]


def retime(src, dst, words, target, extra=()):
    """Write `src` to `dst` at `target` words a minute; pauses unchanged. A report of what it did.

    `extra` are FFmpeg output options for the final file (the notebook adds its loudness step).
    """
    target = clean_wpm(target)
    if not target:
        raise ValueError(f"Choose a speed between {WPM_MIN} and {WPM_MAX} words a minute.")
    before = measure(src, words)
    factor, limited = plan(before, target)
    report = {"target": target, "before": before["wpm"], "speaking_before": before["speaking_wpm"], "factor": round(factor, 4),
              "limited": limited, "strong": abs(factor - 1) > STRONG, "pauses": before["pauses"], "words": before["words"]}
    work = str(dst) + ".pace"
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    try:
        tag = ["-metadata", f"comment={TAG}{target}"]
        if abs(factor - 1) <= CLOSE:
            r = _run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", *extra, *_codec(dst), *tag, dst])
            if r.returncode:
                raise ValueError("The narration could not be written: " + r.stderr.strip()[-300:])
            after = measure(dst, words)
            return {**report, "changed": False, "after": after["wpm"], "speaking_after": after["speaking_wpm"], "seconds": after["seconds"]}
        whole = os.path.join(work, "in.wav")
        r = _run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-c:a", "pcm_s16le", whole])
        if r.returncode:
            raise ValueError("That file could not be read as audio.")
        total, ps = pauses(whole)
        pieces = _pieces(total, ps)
        parts = []
        for n in range(0, len(pieces), BATCH):
            batch = pieces[n:n + BATCH]
            t0, t1 = batch[0][0], batch[-1][1]
            k = len(batch)
            graph = [f"[0:a]asplit={k}" + "".join(f"[i{j}]" for j in range(k))]
            for j, (a, b, is_pause) in enumerate(batch):
                tempo = "" if is_pause else f",atempo={factor:.6f}"
                graph.append(f"[i{j}]atrim=start={a - t0:.6f}:end={b - t0:.6f},asetpts=PTS-STARTPTS{tempo}[o{j}]")
            graph.append("".join(f"[o{j}]" for j in range(k)) + f"concat=n={k}:v=0:a=1[out]")
            part = os.path.join(work, f"b{n // BATCH:04d}.wav")
            r = _run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.6f}", "-to", f"{t1:.6f}", "-i", whole,
                      "-filter_complex", ";".join(graph), "-map", "[out]", "-c:a", "pcm_s16le", part])
            if r.returncode:
                raise ValueError("Pacing the narration failed: " + r.stderr.strip()[-300:])
            parts.append(part)
        listing = os.path.join(work, "list.txt")
        with open(listing, "w") as f:
            f.write("\n".join(f"file '{os.path.basename(p)}'" for p in parts))
        r = _run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", listing, *extra, *_codec(dst), *tag, dst])
        if r.returncode:
            raise ValueError("The paced narration could not be written: " + r.stderr.strip()[-300:])
        after = measure(dst, words)
        return {**report, "changed": True, "after": after["wpm"], "speaking_after": after["speaking_wpm"], "seconds": after["seconds"]}
    finally:
        shutil.rmtree(work, ignore_errors=True)
