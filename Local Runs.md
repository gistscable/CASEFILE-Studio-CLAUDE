# Local runs

## Without Docker (macOS) — recommended for day-to-day use

One-time setup (Homebrew):

```bash
brew install python@3.12 ffmpeg
cd casefile-studio
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Check FFmpeg has subtitle support (captions need it): `ffmpeg -hide_banner -filters | grep subtitles`
should print a line. Fonts are bundled with the app, so nothing else is needed. The web
interface is prebuilt; Node is only needed if you change `web/src/`.

Start it (each time):

```bash
cd casefile-studio
PATH="$PWD/.venv/bin:$PATH" ./run.sh              # http://127.0.0.1:8000
PORT=8001 PATH="$PWD/.venv/bin:$PATH" ./run.sh    # another port
```

Stop with Ctrl+C. After `git pull`, just stop and start it again; there is no build step.
Data lives in `casefile-studio/data/`.

### Faster exports on a Mac (optional, v0.4.62)

Use Apple's hardware H.264 encoder for the scene clips:

```bash
CASEFILE_VIDEO_ENCODER=videotoolbox PATH="$PWD/.venv/bin:$PATH" ./run.sh
```

- **How it works:** the app first makes a tiny test encode. If VideoToolbox is not available (for example in Docker, which is Linux), the export uses
  libx264 as before and its warnings say so. The render report shows which encoder was used.
- **Trade-off:** VideoToolbox is faster and lighter on the CPU. It encodes at a fixed, generous bitrate (12 Mb/s at 1080p), not
  libx264's constant quality (CRF 20), so the files are usually larger. Leave the variable unset to keep libx264, the default everywhere.
- **Cinematic graphics** draw their frames on every core but one (at most 6). Set `CASEFILE_CINEMATIC_WORKERS=N` to change that.

### Bring over projects made in Docker (once)

Docker kept its data in the `casefile-data` volume, which the native app cannot see. Copy it
into `casefile-studio/data/` (stored file paths are relative to that folder, so it must go
there, not to a separate folder):

```bash
cd casefile-studio
cp -a data ../data-backup-before-docker-copy        # safety copy of the in-repo data
docker run --rm -v casefile-data:/app/data -v "$PWD/data":/out --entrypoint sh casefile-studio \
  -c 'cp -a /app/data/. /out/'
```

Then start the app as above. Uploaded media (`data/media/`) is git-ignored; changed project
files under `data/projects/` will show up in `git status` — commit them or not, as you prefer.

## With Docker

On a Mac, double-click `casefile-studio/Start Casefile.command`: it builds from that folder and
starts the app with your `casefile-data` projects, so it always shows that folder's version.
`Clean Docker.command` (same folder) removes old builds and the build cache, never volumes. By hand:

```bash
docker build -t casefile-studio . && docker run --rm -p 127.0.0.1:8000:8000 -v casefile-data:/app/data --entrypoint python casefile-studio -m uvicorn app:app --host 0.0.0.0 --port 8000
```

Run from `casefile-studio/`. The image must be rebuilt after every code change.

### If renders are slow in Docker on a Mac

On an Apple-silicon Mac (M1–M4) the image must be the **arm64** build. An amd64 (Intel) image
still runs, but every FFmpeg instruction is translated (Rosetta or QEMU), which makes the
Export and the Re-cut several times slower. Check both of these:

```bash
docker image inspect casefile-studio --format '{{.Os}}/{{.Architecture}}'   # want: linux/arm64
docker run --rm --entrypoint sh casefile-studio -c 'uname -m; nproc'      # want: aarch64, and your CPU count
```

If it says `amd64` / `x86_64`, rebuild it for the Mac (and check `echo $DOCKER_DEFAULT_PLATFORM`
is empty, since that variable forces amd64):

```bash
docker build --platform linux/arm64 -t casefile-studio .
```

If `nproc` is small (1–2), raise the CPUs in Docker Desktop → Settings → Resources. Since
v0.4.48 the export renders several scenes at once (about one per two CPUs, at most 6;
`-e CASEFILE_RENDER_JOBS=1` brings back one at a time), and the progress message says when the app
is running as translated Intel code or with only 1–2 CPUs.

Since v0.4.86 the export is faster without changing the picture: a still photo's look (colour grade) is
applied once instead of on every frame (the crime, cold and warm looks were the slowest part of a scene),
the title card and other layers are blended without turning each frame into RGB and back, each scene's
filters use its share of the cores, and the progress line says about how long is left. Docker Desktop's
memory also limits how many scenes render at once (about one per GB): with 8 GB in the Mac, give Docker
4–6 GB in Settings → Resources. After an export, `data/exports/<project id>/render-report.txt` lists the
slowest scenes and what they contain.

## Motion check on your MacBook Air M1 (v0.4.65)

One command runs the cinematic graphics engine automatically on one of your real projects and times every step.
It works on a copy in memory and never changes the project. Run it from `casefile-studio/` with the app's own Python,
with the project's footage and narration in `data/media/` so the review clips show them:

```bash
cd casefile-studio
.venv/bin/python qa/motion_check.py --list                          # your projects and their ids
.venv/bin/python qa/motion_check.py --project <id> --apply          # suggest, present (applied), draw, review clips
open qa/motion-check/<id>/report.md                                 # every decision and timing
```

`--no-mp4` times the engine only. `--workers N` sets how many cores draw the frames (default: cores − 1, at most 6).
Send me `report.md`: it has the machine, every graphic's placement, words, presentation and sound cues, and each step's seconds.
