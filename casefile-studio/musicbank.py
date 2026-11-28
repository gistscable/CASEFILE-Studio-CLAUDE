"""v0.4.80 The music library: original studio scores plus free CC0 tracks downloaded from public libraries.

Two kinds of track:

  studio   original scores made by musicgen.py (and the sports score). Always there, offline, no credit needed.
  cc0      tracks from public no-copyright libraries, downloaded on request into the data folder. Only works the
           library itself dedicates to the public domain (CC0 1.0) are listed - nothing that needs a credit line
           (CC-BY), nothing non-commercial, nothing with vocals where the index says so.

Each CC0 source publishes an index (a JSON file with titles, licences and checksums). "Load the catalogue" fetches
it and keeps a copy; "Download" fetches the audio, checks it against the published checksum (and size), then keeps
the file with its title, artist, source page, licence and SHA-256 in music/library.json. A track that fails the
check is never kept. Nothing is uploaded and nothing is fetched until you ask.

Sources (all CC0 1.0):
  freepd   FreePD.com - "100% free music, Creative Commons 0" - the site's whole catalogue as preserved on the
           Internet Archive (archive.org/details/freepd), in FreePD's own categories (Upbeat, Epic, Horror,
           Romantic, Comedy, World, Scoring, Electronic, Misc). Checked against the Archive's SHA-1 of each file.
  oga      CC0 tracks from OpenGameArt.org and Kenney's music jingles, as mirrored with SHA-256 checksums in
           github.com/AlienOmen/ufo-cut-assets (entries marked CC0-1.0 only).
  cc0lib   118 CC0 loops and pieces (isaiah658, Igor Gundarev, yd, DJ CrisP, Abstraction / Tallbeard Studios)
           from github.com/jfpx/cc0-media-library, SHA-256 per track. The audio is in one 252 MB zip; a single
           track is read out of it with HTTP range requests (only that track is downloaded).
  ccmixter CC0 instrumentals from ccMixter, as indexed in github.com/zuizui46/gbm (CC0-1.0 entries only; that
           index's CC-BY tracks are left out because they need a credit line).
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import quote

import musicgen

CC0 = "CC0-1.0"
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
MAX_TRACK_BYTES = 80 * 1024 * 1024
_LOCK = threading.RLock()

MOODS = ["sad", "emotional", "calm", "ambient", "inspiring", "triumphant", "epic", "dramatic", "action", "tense",
         "dark", "mysterious", "upbeat", "playful", "romantic", "world", "electronic", "lofi", "chill", "jazz", "retro",
         "minimal", "stinger"]

# what each niche reaches for first (and what it should not get)
NICHE_MOODS = {
    "truecrime": (("dark", "tense", "mysterious", "sad", "ambient", "minimal", "dramatic"), ("playful", "retro", "upbeat")),
    "football": (("triumphant", "epic", "inspiring", "emotional", "action", "upbeat"), ("dark", "retro")),
    "boxing": (("action", "tense", "epic", "dramatic", "triumphant"), ("playful", "retro", "romantic")),
    "wrestling": (("action", "epic", "dramatic", "upbeat", "triumphant"), ("romantic", "minimal")),
    "entertainment": (("upbeat", "playful", "lofi", "chill", "electronic", "dramatic"), ()),
    "history": (("epic", "dramatic", "world", "emotional", "calm", "sad"), ("electronic", "retro", "lofi")),
    "business": (("inspiring", "upbeat", "electronic", "tense", "calm"), ("dark", "retro")),
    "psychology": (("calm", "ambient", "mysterious", "emotional", "minimal", "tense"), ("playful", "retro")),
    "faith": (("calm", "emotional", "inspiring", "romantic", "ambient"), ("dark", "retro", "action")),
    "general": (("emotional", "calm", "inspiring", "dramatic", "ambient"), ("retro",)),
}

_WORDS = [  # title words -> moods (adds to a source's own category)
    (r"\b(sad|lonely|tears?|sorrow|grief|goodbye|lost|vigil|requiem|lament|alone|farewell|melanchol)", "sad"),
    (r"\b(dark|evil|death|murder|blood|horror|shadow|grave|haunt|creep|sinister|doom|nightmare)", "dark"),
    (r"(myster|secret|enigma|riddle|unknown|investig|unsolved)", "mysterious"),
    (r"\b(hero|victory|triumph|glory|champion|titan|legend|honou?r|kings?)\b", "triumphant"),
    (r"\b(calm|meditat|relax|peace|river|dream|gentle|serene|lullaby|still)", "calm"),
    (r"\b(happy|fun|celebrat|sunny|joy|party|bright)", "upbeat"),
    (r"\b(battle|fight|war|attack|chase|brawl|action|storm|run)\b", "action"),
    (r"\b(tension|suspense|danger|insistent|enemy|conflict|threat)", "tense"),
    (r"\b(epic|empire|rise|overture|ancient)", "epic"),
    (r"\b(love|romantic|heart|tender)", "romantic"),
    (r"\bjazz", "jazz"),
    (r"\blo-?fi", "lofi"),
    (r"\b(inspir|hope|journey|dawn|new day|uplift)", "inspiring"),
]


def title_moods(title: str) -> list:
    t = (title or "").lower()
    return [m for rx, m in _WORDS if re.search(rx, t)]


def _uniq(xs):
    out = []
    for x in xs:
        if x and x not in out:
            out.append(x)
    return out


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:60] or "track"


# ------------------------------------------------------------------ http
class FetchError(RuntimeError):
    pass


def _client():
    import httpx
    return httpx.Client(timeout=httpx.Timeout(60, connect=20), follow_redirects=True,
                        headers={"User-Agent": "CasefileStudio/0.4.80 (music library; CC0 tracks)"})


def _github_mirrors(owner_repo: str, ref: str, path: str):
    """The same file from GitHub: raw, the jsDelivr CDN, the API (whichever the network allows)."""
    q = quote(path)
    return [f"https://raw.githubusercontent.com/{owner_repo}/{ref}/{q}",
            f"https://cdn.jsdelivr.net/gh/{owner_repo}@{ref}/{q}",
            f"api:https://api.github.com/repos/{owner_repo}/contents/{q}?ref={ref}"]


def fetch(urls, max_bytes=MAX_TRACK_BYTES, cancelled=None) -> bytes:
    """GET the first of `urls` that answers (an 'api:' url asks GitHub's API for the raw file)."""
    return fetch_from(urls, max_bytes, cancelled)[0]


def fetch_from(urls, max_bytes=MAX_TRACK_BYTES, cancelled=None):
    """(the bytes, the url that answered)."""
    errors = []
    with _client() as c:
        for url in ([urls] if isinstance(urls, str) else urls):
            headers = {}
            used = url
            if url.startswith("api:"):
                url = url[4:]
                headers["Accept"] = "application/vnd.github.raw"
            try:
                with c.stream("GET", url, headers=headers) as r:
                    if r.status_code != 200:
                        errors.append(f"{url.split('/')[2]}: HTTP {r.status_code}")
                        continue
                    buf = io.BytesIO()
                    for chunk in r.iter_bytes(1 << 16):
                        buf.write(chunk)
                        if buf.tell() > max_bytes:
                            raise FetchError("The file is larger than a background track should be; it was not kept.")
                        if cancelled and cancelled():
                            raise FetchError("Cancelled by you.")
                    return buf.getvalue(), used.removeprefix("api:")
            except FetchError:
                raise
            except Exception as e:  # network refused, DNS, TLS...
                errors.append(f"{url.split('/')[2]}: {type(e).__name__}")
    raise FetchError("Could not reach the library (" + "; ".join(errors) + "). Check the internet connection.")


class RangeFile(io.RawIOBase):
    """A remote file read with HTTP range requests, so zipfile can take one member out of a big zip."""

    def __init__(self, url, client):
        self.origin, self.c, self.pos = url, client, 0
        self._resolve()

    def _resolve(self):
        url, client = self.origin, self.c
        # a one-byte ranged GET (not HEAD: release storage URLs are signed for GET) gives the size and the
        # redirect target, which the following reads use directly
        try:
            r = client.get(url, headers={"Range": "bytes=0-0"})
        except Exception as e:
            raise FetchError(f"Could not reach the pack ({type(e).__name__}). Check the internet connection.")
        if r.status_code != 206:
            raise FetchError(f"The pack does not allow reading one track out of it (HTTP {r.status_code}).")
        self.url = str(r.url)
        m = re.search(r"/(\d+)$", r.headers.get("content-range", ""))
        self.size = int(m.group(1)) if m else 0
        if not self.size:
            raise FetchError("The pack did not say how big it is.")

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        if n <= 0 or self.pos >= self.size:
            return b""
        end = min(self.size, self.pos + n) - 1
        for attempt in (0, 1):
            try:
                r = self.c.get(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
            except Exception as e:
                raise FetchError(f"The pack stopped answering ({type(e).__name__}).")
            if r.status_code in (401, 403) and attempt == 0:   # the signed storage link expired: ask again
                self._resolve()
                continue
            break
        if r.status_code not in (200, 206):
            raise FetchError(f"The pack stopped answering (HTTP {r.status_code}).")
        data = r.content if r.status_code == 206 else r.content[self.pos:end + 1]
        self.pos += len(data)
        return data

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)


# ------------------------------------------------------------------ the sources
def _freepd(raw: bytes):
    items = json.loads(raw)
    items = items.get("result", items) if isinstance(items, dict) else items
    cats = {"upbeat": ["upbeat", "inspiring"], "epic": ["epic", "dramatic", "action"],
            "horror": ["dark", "tense", "mysterious"], "romantic": ["emotional", "romantic", "calm"],
            "comedy": ["playful", "upbeat"], "world": ["world"], "scoring": ["tense", "dramatic", "mysterious"],
            "electronic": ["electronic"], "misc": ["calm", "ambient"]}
    out = []
    for f in items:
        name = str(f.get("name") or "")
        m = re.fullmatch(r"(upbeat|epic|horror|romantic|comedy|world|scoring|electronic|misc)/([^/]+)\.mp3", name)
        if not m or f.get("source") != "original" or not f.get("sha1"):
            continue
        cat, title = m.group(1), m.group(2)
        out.append({
            "id": f"freepd:{_slug(cat + '-' + title)}", "title": title, "artist": f.get("artist") or f.get("creator") or "",
            "moods": _uniq(cats[cat] + title_moods(title)), "category": cat.title(), "duration": float(f.get("length") or 0),
            "bytes": int(f.get("size") or 0), "sha1": f["sha1"], "ext": "mp3",
            "url": "https://archive.org/download/freepd/" + quote(name),
            "page": "https://freepd.com/" + cat + ".php", "license": CC0,
        })
    return out


_OGA_MOODS = {
    "music-chill-lofi": ["lofi", "chill", "calm"], "music-next-to-you": ["emotional", "romantic", "calm"],
    "music-snowfall": ["calm", "sad", "ambient"], "music-town-theme": ["calm", "world", "playful"],
    "music-happy-lullaby": ["calm", "playful"], "music-eye-of-the-storm": ["epic", "action", "tense"],
    "music-insistent-loop": ["tense", "action"], "music-8bit-bossa": ["retro", "playful"],
    "music-menu-theme": ["upbeat", "retro"],
}


def _oga(raw: bytes):
    out = []
    for s in json.loads(raw).get("sounds", []):
        if s.get("license") != CC0 or s.get("category") != "Music" or not s.get("sha256"):
            continue
        sid = s["id"]
        short = float(s.get("duration") or 0) < 6
        out.append({
            "id": f"oga:{_slug(sid)}", "title": s.get("name") or sid, "artist": s.get("author") or "",
            "moods": ["stinger"] + (["retro"] if "nes" in sid else []) if short else _OGA_MOODS.get(sid, title_moods(s.get("name"))),
            "category": "Jingle" if short else "Music", "duration": float(s.get("duration") or 0),
            "bytes": int(s.get("bytes") or 0), "sha256": s["sha256"], "ext": s["file"].rsplit(".", 1)[-1],
            "url": _github_mirrors("AlienOmen/ufo-cut-assets", "main", "audio/" + s["file"]),
            "page": s.get("source") or "", "license": CC0,
        })
    return out


_JFPX_STYLE = {"ambient": ["ambient", "calm"], "electronic": ["electronic"], "jazz": ["jazz", "calm"],
               "chiptune": ["retro", "playful"], "spooky": ["dark", "mysterious"], "silly": ["playful"],
               "funk": ["upbeat"], "dnb": ["action", "electronic"], "lofi": ["lofi", "chill"], "desert": ["world"],
               "dynamic": ["action", "dramatic"], "synth composition": ["electronic", "upbeat"],
               "rpg composition": ["epic", "inspiring"], "synth ambience": ["ambient", "mysterious"],
               "action chiptune": ["retro", "action"], "oscillator synth": ["electronic", "inspiring"]}
_JFPX_MOOD = {"dreamy": ["calm", "ambient"], "suspense": ["tense", "mysterious"], "calm": ["calm"],
              "underwater": ["ambient"], "upbeat": ["upbeat"], "cinematic": ["epic", "dramatic"],
              "mysterious": ["mysterious"], "energetic": ["action", "upbeat"], "adventure": ["epic", "inspiring"]}
JFPX_PACK = "https://github.com/jfpx/cc0-media-library/releases/download/music-v1/music-cc0.zip"


def _cc0lib(raw: bytes):
    out = []
    for t in json.loads(raw).get("tracks", []):
        if t.get("license") != CC0 or not t.get("sha256"):
            continue
        style, mood = str(t.get("style") or "").lower(), str(t.get("mood") or "").lower()
        moods = _uniq(_JFPX_MOOD.get(mood, []) + _JFPX_STYLE.get(style, []) + title_moods(t.get("title")))
        out.append({
            "id": f"cc0lib:{_slug(t['id'])}", "title": t.get("title") or t["id"], "artist": t.get("author") or "",
            "moods": moods or ["ambient"], "category": (t.get("style") or "").replace("Unspecified", "Loop") or "Loop",
            "duration": round(float(t.get("durationMs") or 0) / 1000, 2), "bytes": int(t.get("bytes") or 0),
            "sha256": t["sha256"], "ext": t["path"].rsplit(".", 1)[-1], "zip": {"url": JFPX_PACK, "member": t["path"]},
            "url": None, "page": t.get("source") or "", "license": CC0,
            "note": ("The creator asks not to be associated with AI, ML or NFT projects (not a licence condition)."
                     if "Tallbeard" in str(t.get("author")) else ""),
        })
    return out


_GBM_MOOD = {"chill": ["chill", "calm"], "film": ["dramatic", "emotional"], "piano": ["calm", "emotional"],
             "orchestral": ["epic", "dramatic"], "ambient": ["ambient"], "hip-hop": ["lofi"], "jazz": ["jazz"],
             "electronica": ["electronic"], "experimental": ["electronic", "mysterious"], "guitar": ["calm"],
             "acoustic": ["calm"], "sad": ["sad"], "dark": ["dark"], "epic": ["epic"], "upbeat": ["upbeat"]}


def _ccmixter(raw: bytes):
    out = []
    data = json.loads(raw)
    for t in (data.get("tracks") if isinstance(data, dict) else data) or []:
        if t.get("license") != CC0 or t.get("vocals") or not t.get("sha256"):
            continue
        moods = _uniq([m for k in t.get("moods") or [] for m in _GBM_MOOD.get(k, [])] + title_moods(t.get("title")))
        out.append({
            "id": f"ccmixter:{_slug(t['id'])}", "title": t.get("title") or t["id"], "artist": t.get("artist") or "",
            "moods": moods or ["calm"], "category": ", ".join(t.get("genres") or t.get("moods") or [])[:40],
            "duration": float(t.get("duration") or 0), "bytes": int(t.get("bytes") or 0), "sha256": t["sha256"],
            "ext": t["file"].rsplit(".", 1)[-1], "url": _github_mirrors("zuizui46/gbm", "main", t["file"]),
            "page": t.get("sourcePage") or "", "license": CC0,
        })
    return out


SOURCES = {
    "freepd": {"label": "FreePD", "about": "FreePD.com's whole catalogue (CC0), as preserved on the Internet Archive: "
               "cinematic, emotional, epic, horror, world, comedy, electronic.", "home": "https://archive.org/details/freepd",
               "index": ["https://archive.org/metadata/freepd/files"], "parse": _freepd},
    "oga": {"label": "OpenGameArt + Kenney", "about": "CC0 pieces from OpenGameArt.org and Kenney's jingles (good intro "
            "and outro stingers).", "home": "https://github.com/AlienOmen/ufo-cut-assets",
            "index": _github_mirrors("AlienOmen/ufo-cut-assets", "main", "audio/manifest.json"), "parse": _oga},
    "cc0lib": {"label": "CC0 media library", "about": "118 CC0 loops and pieces: ambient, electronic, jazz, lo-fi, "
               "spooky, funk.", "home": "https://github.com/jfpx/cc0-media-library",
               "index": _github_mirrors("jfpx/cc0-media-library", "music-v1", "music/v1/catalog.json"), "parse": _cc0lib},
    "ccmixter": {"label": "ccMixter (CC0 only)", "about": "CC0 instrumentals from ccMixter: acoustic guitar, piano, "
                 "film, chill.", "home": "https://github.com/zuizui46/gbm",
                 "index": _github_mirrors("zuizui46/gbm", "main", "tracks.json"), "parse": _ccmixter},
}


# ------------------------------------------------------------------ storage
def root(data_dir) -> Path:
    return Path(data_dir) / "music"


def _read(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def _write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1))
    tmp.replace(path)


def library(data_dir) -> dict:
    """{track id: the stored track} for the downloaded CC0 tracks."""
    return _read(root(data_dir) / "library.json", {})


def cached_catalog(data_dir, key) -> dict | None:
    return _read(root(data_dir) / "catalog" / f"{key}.json", None)


def refresh(data_dir, key, cancelled=None) -> dict:
    """Fetch a source's published index, keep only CC0 entries, store it. Returns {"tracks", "fetched_at"}."""
    if key not in SOURCES:
        raise KeyError(key)
    src = SOURCES[key]
    raw = fetch(src["index"], max_bytes=64 * 1024 * 1024, cancelled=cancelled)
    try:
        tracks = [t for t in src["parse"](raw) if licence_ok(t)]
    except (ValueError, KeyError, TypeError) as e:
        raise FetchError(f"{src['label']}'s index could not be read ({type(e).__name__}).")
    out = {"source": key, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tracks": tracks}
    with _LOCK:
        _write(root(data_dir) / "catalog" / f"{key}.json", out)
    return out


def licence_ok(t) -> bool:
    return t.get("license") == CC0


def all_tracks(data_dir) -> list:
    """Studio scores first, then every CC0 track of every loaded catalogue, with its download state."""
    lib = library(data_dir)
    out = []
    for t in musicgen.catalog():
        out.append({**t, "downloaded": True, "preview": f"/api/musiclib/audio/{quote(t['id'])}"})
    for key in SOURCES:
        cat = cached_catalog(data_dir, key) or {}
        for t in cat.get("tracks", []):
            have = t["id"] in lib
            url = t.get("url")
            remote = url if isinstance(url, str) else (url[0] if url else None)
            out.append({**{k: v for k, v in t.items() if k not in ("zip",)}, "kind": "cc0", "source": key,
                        "url": remote, "downloaded": have,
                        "preview": f"/api/musiclib/audio/{quote(t['id'])}" if have else remote})
    return out


def picks(tracks, niche: str, n: int = 12) -> list:
    """The ids that suit a niche best (studio scores written for it first, then by mood match)."""
    want, avoid = NICHE_MOODS.get(niche or "general", NICHE_MOODS["general"])

    def score(t):
        moods = t.get("moods") or []
        if "stinger" in moods or any(m in avoid for m in moods):
            return -1
        s = sum(len(want) - want.index(m) for m in moods if m in want)
        if niche in (t.get("niches") or []):
            s += 20
        if t.get("downloaded"):
            s += 2
        return s
    ranked = sorted((t for t in tracks if score(t) > 0), key=lambda t: -score(t))
    return [t["id"] for t in ranked[:n]]


def _find(data_dir, track_id):
    src = track_id.split(":", 1)[0]
    cat = cached_catalog(data_dir, src) or {}
    for t in cat.get("tracks", []):
        if t["id"] == track_id:
            return src, t
    raise KeyError(track_id)


def _verify(data: bytes, t) -> str:
    if t.get("bytes") and len(data) != int(t["bytes"]):
        raise FetchError(f"'{t['title']}' arrived with the wrong size; it was not kept.")
    for algo in ("sha256", "sha1"):
        if t.get(algo):
            got = hashlib.new(algo, data).hexdigest()
            if got.lower() != str(t[algo]).lower():
                raise FetchError(f"'{t['title']}' did not match the library's checksum; it was not kept.")
            break
    else:
        raise FetchError(f"'{t['title']}' has no published checksum; it was not kept.")
    return hashlib.sha256(data).hexdigest()


def download(data_dir, track_ids, progress=None, cancelled=None) -> dict:
    """Download, verify and keep these CC0 tracks. Returns {"added": [...], "skipped": [...], "failed": [(id, why)]}."""
    added, skipped, failed = [], [], []
    zips = {}
    client = None
    try:
        for i, tid in enumerate(track_ids):
            if cancelled and cancelled():
                break
            if tid in library(data_dir):
                skipped.append(tid)
                continue
            try:
                src, t = _find(data_dir, tid)
            except KeyError:
                failed.append((tid, "not in a loaded catalogue"))
                continue
            if progress:
                progress(i / max(1, len(track_ids)), t["title"])
            try:
                used = t["zip"]["url"] if t.get("zip") else None
                if t.get("zip"):
                    if client is None:
                        client = _client()
                    z = zips.get(t["zip"]["url"])
                    if z is None:
                        z = zips[t["zip"]["url"]] = zipfile.ZipFile(io.BufferedReader(RangeFile(t["zip"]["url"], client), 1 << 20))
                    names = z.namelist()
                    member = t["zip"]["member"]
                    if member not in names:  # the zip may have a top folder
                        member = next((n for n in names if n.endswith("/" + member) or n.endswith(member)), None)
                    if not member:
                        raise FetchError(f"'{t['title']}' is not in the pack.")
                    data = z.read(member)
                else:
                    data, used = fetch_from(t["url"], cancelled=cancelled)
                digest = _verify(data, t)
            except (FetchError, zipfile.BadZipFile, OSError) as e:
                failed.append((tid, str(e)))
                if "Cancelled" in str(e):
                    break
                continue
            d = root(data_dir) / "files" / src
            d.mkdir(parents=True, exist_ok=True)
            path = d / f"{_slug(tid.split(':', 1)[1])}.{t['ext']}"
            path.write_bytes(data)
            rec = {k: v for k, v in t.items() if k not in ("url", "zip")}
            rec.update({"source": src, "file": str(path.relative_to(root(data_dir))), "sha256_file": digest,
                        "bytes": len(data), "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "origin": used})
            with _LOCK:
                lib = library(data_dir)
                lib[tid] = rec
                _write(root(data_dir) / "library.json", lib)
            added.append(tid)
    finally:
        if client is not None:
            client.close()
    if progress:
        progress(1.0, "Done")
    return {"added": added, "skipped": skipped, "failed": failed}


def remove(data_dir, track_id) -> bool:
    with _LOCK:
        lib = library(data_dir)
        rec = lib.pop(track_id, None)
        if not rec:
            return False
        (root(data_dir) / rec["file"]).unlink(missing_ok=True)
        _write(root(data_dir) / "library.json", lib)
    return True


def file_for(data_dir, track_id) -> Path:
    """The audio of a track: a downloaded CC0 file, or a studio score's preview (made once, 45 seconds)."""
    if track_id.startswith("studio:"):
        key = track_id.split(":", 1)[1]
        musicgen.find(key)
        path = root(data_dir) / "previews" / f"{key}-v1.wav"
        if not path.exists():
            with _LOCK:
                if not path.exists():
                    musicgen.render(key, path.with_suffix(".part.wav"), 45.0)
                    path.with_suffix(".part.wav").replace(path)
        return path
    rec = library(data_dir).get(track_id)
    if not rec:
        raise KeyError(track_id)
    path = (root(data_dir) / rec["file"]).resolve()
    if not path.is_relative_to(root(data_dir).resolve()) or not path.exists():
        raise KeyError(track_id)
    return path


def licence_text(rec) -> str:
    who = f" by {rec['artist']}" if rec.get("artist") else ""
    src = SOURCES.get(rec.get("source"), {}).get("label", rec.get("source"))
    return (f"\"{rec['title']}\"{who} - CC0 1.0 public domain dedication ({CC0_URL}), from {src}"
            f"{' (' + rec['page'] + ')' if rec.get('page') else ''}. No credit required. SHA-256 {rec.get('sha256_file', '')}.")


def to_project(data_dir, project, track_id) -> dict:
    """Copy a downloaded CC0 track into the project's media; returns the asset (the caller adds it)."""
    import storage
    rec = library(data_dir).get(track_id)
    if not rec:
        raise KeyError(track_id)
    src = file_for(data_dir, track_id)
    d = Path(data_dir) / "media" / project["id"]
    d.mkdir(parents=True, exist_ok=True)
    name = storage.uid() + "." + rec["ext"]
    shutil.copyfile(src, d / name)
    return {"id": storage.uid(), "name": f"{rec['title']}.{rec['ext']}", "path": storage.asset_reference(d / name),
            "url": f"/media/{project['id']}/{name}", "size": (d / name).stat().st_size, "thumbnail": None,
            "kind": "audio", "duration": rec.get("duration") or None, "has_audio": True, "has_video": False,
            "audio_role": "music", "license": licence_text(rec),
            "library_track": {"id": track_id, "source": rec["source"], "title": rec["title"], "artist": rec.get("artist", ""),
                              "license": CC0, "page": rec.get("page", ""), "sha256": rec.get("sha256_file", "")}}


def studio_to_project(data_dir, project, key, duration, progress=None, cancelled=None) -> dict:
    """Render a studio score to the project's length, into its media; returns the asset."""
    import storage
    style = musicgen.find(key)
    d = Path(data_dir) / "media" / project["id"]
    d.mkdir(parents=True, exist_ok=True)
    name = storage.uid() + ".wav"
    musicgen.render(key, d / name, duration, progress=progress, cancelled=cancelled)
    return {"id": storage.uid(), "name": f"Studio score - {style.title}.wav", "path": storage.asset_reference(d / name),
            "url": f"/media/{project['id']}/{name}", "size": (d / name).stat().st_size, "generated": True,
            "thumbnail": None, "kind": "audio", "duration": round(float(duration), 3), "has_audio": True,
            "has_video": False, "audio_role": "music",
            "license": "Original music made by Casefile Studio for this project (synthesised, no samples).",
            "library_track": {"id": f"studio:{key}", "source": "studio", "title": style.title, "license": "original"}}


def select(tracks, source=None, niche=None, mood=None) -> list:
    """The not-yet-downloaded CC0 tracks of a source / suiting a niche / with a mood (for 'download all')."""
    out = [t for t in tracks if t.get("kind") == "cc0" and not t.get("downloaded")]
    if source:
        out = [t for t in out if t.get("source") == source]
    if mood:
        out = [t for t in out if mood in (t.get("moods") or [])]
    if niche:
        keep = set(picks(out, niche, n=10_000))
        out = [t for t in out if t["id"] in keep]
    return [t["id"] for t in out]


def project_length(project) -> float:
    import motion
    scenes = project.get("scenes") or []
    return float(motion.scene_offsets(scenes)[1]) if scenes else 0.0
