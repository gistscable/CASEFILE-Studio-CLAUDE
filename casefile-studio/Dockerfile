FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core gosu && rm -rf /var/lib/apt/lists/*
# v0.4.19 "Fetch from guide": yt-dlp needs a JavaScript runtime for YouTube.
# Deno (>= 2.3) is the one yt-dlp recommends and enables by default; Debian's
# Node is too old. The official deno:bin image is just the binary.
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno
RUN deno --version
WORKDIR /app
COPY requirements.txt requirements-whisper.txt ./
RUN pip install --no-cache-dir -r requirements.txt && yt-dlp --version
# v0.4.21 "Make the timing from the audio": Whisper on this computer. Optional:
# if it cannot be installed on this machine the build still succeeds and the
# app says so; CapCut SRT/JSON upload keeps working.
# faster-whisper 1.2.1 passes `metadata_errors` to av.open(); PyAV 19.0.2
# rejects it, while PyAV 18.1.1 accepts it. Pin until the decoder APIs agree.
RUN pip install --no-cache-dir -r requirements-whisper.txt \
    && python -c "import av, faster_whisper, ctranslate2; print('Whisper ready:', faster_whisper.__version__, 'PyAV', av.__version__, 'ctranslate2', ctranslate2.__version__)" \
    || echo "WARNING: Whisper was not installed; timing from audio is unavailable. The lines above say why."
# v0.4.96 Finding faces in the footage, so a motion graphic is not placed over one (models/face-rfb320.onnx,
# ~1.3 MB, runs on the CPU). Optional like Whisper: without it the graphics are placed as before and the app says so.
RUN pip install --no-cache-dir "onnxruntime>=1.20" \
    && python -c "import onnxruntime; print('Face finder ready: onnxruntime', onnxruntime.__version__)" \
    || echo "WARNING: onnxruntime was not installed; faces are not checked when graphics are placed."
# v0.6.3 NyRA AutoCut, a sub-app that renders with Remotion (React + headless Chrome), as the desktop
# app does. It needs Node 20+ (Debian's is too old), the libraries Chrome loads, and the app's pinned
# runtime packages. These live in /opt, outside /app, so the chown below does not copy them again.
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-bookworm-slim /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && echo "Node $(node --version), npm $(npm --version)"
# Debian trixie renamed some of these (…t64); take whichever name this base image has.
RUN apt-get update \
    && t64() { if apt-cache show "$1t64" >/dev/null 2>&1; then echo "$1t64"; else echo "$1"; fi; } \
    && apt-get install -y --no-install-recommends \
       libnss3 libnspr4 libdbus-1-3 libdrm2 libgbm1 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 \
       libxrandr2 libxext6 libx11-6 libxcb1 libpango-1.0-0 libcairo2 libexpat1 libstdc++6 fonts-liberation \
       "$(t64 libasound2)" "$(t64 libatk1.0-0)" "$(t64 libatk-bridge2.0-0)" "$(t64 libcups2)" "$(t64 libglib2.0-0)" \
    && rm -rf /var/lib/apt/lists/*
ENV NYRA_NODE_MODULES=/opt/autocut-runtime/node_modules
COPY autocut/runtime-resources/package.json autocut/runtime-resources/package-lock.json autocut/server/check-browser.mjs /opt/autocut-runtime/
# --ignore-scripts: the only install script is ffmpeg-static's download, which AutoCut does not use here
# (Remotion brings its own FFmpeg; the caption engine uses the system's). Then Remotion's headless Chrome for
# this machine (amd64 or arm64) is downloaded once, started and checked; the line says which.
RUN cd /opt/autocut-runtime \
    && npm ci --omit=dev --ignore-scripts --no-audit --no-fund \
    && npm cache clean --force \
    && (node check-browser.mjs /opt/autocut-runtime/node_modules \
        || echo "WARNING: AutoCut's headless Chrome could not start on $(dpkg --print-architecture); AutoCut cannot build videos. The lines above say why.")
# v0.6.3 AutoCut's caption engine: the desktop app's stable-ts forced alignment (caption-engine/align_engine.py).
# stable-ts needs PyTorch, so it gets its own environment (Casefile's packages are untouched) with the CPU-only
# build; Whisper's triton is GPU-only and skipped. Optional like Whisper: without it the Captions tab says so
# and CapCut SRT keeps working. The Whisper model downloads on first use into the data folder.
# `--build-arg AUTOCUT_CAPTIONS=0` leaves it out (about 1 GB smaller image).
ARG AUTOCUT_CAPTIONS=1
ENV NYRA_CAPTION_PYTHON=/opt/autocut-captions/bin/python
RUN if [ "$AUTOCUT_CAPTIONS" != "1" ]; then echo "AutoCut caption engine skipped (AUTOCUT_CAPTIONS=$AUTOCUT_CAPTIONS)"; exit 0; fi; \
    arch="$(dpkg --print-architecture)"; \
    if [ "$arch" = "amd64" ]; then torch_index="--index-url https://download.pytorch.org/whl/cpu"; else torch_index=""; fi; \
    ( python -m venv /opt/autocut-captions \
      && /opt/autocut-captions/bin/pip install --no-cache-dir $torch_index "torch==2.8.0" "torchaudio==2.8.0" \
      && /opt/autocut-captions/bin/pip install --no-cache-dir "numpy<2.4" "numba>=0.61" "tiktoken>=0.8" more-itertools tqdm \
      && /opt/autocut-captions/bin/pip install --no-cache-dir --no-deps "openai-whisper==20250625" "stable-ts==2.19.1" \
      && /opt/autocut-captions/bin/python -c "import stable_whisper, torch; print('AutoCut captions ready: stable-ts', stable_whisper.__version__, 'torch', torch.__version__)" ) \
    || { rm -rf /opt/autocut-captions; echo "WARNING: AutoCut's caption engine was not installed; the Captions tab says so and CapCut SRT keeps working. The lines above say why."; }
RUN useradd --create-home --uid 10001 studio
COPY --chown=studio:studio . /app
# The entrypoint starts as root only to hand a mounted data disk (Render mounts
# it root-owned) to `studio`, then drops privileges before the server starts.
# With no mounted disk it runs as `studio` from the start.
# Keep the entrypoint executable even if the checkout loses the file mode.
RUN mkdir -p /app/data && chown -R studio:studio /app \
    && chmod 755 /app/docker-entrypoint.sh
ENTRYPOINT ["/app/docker-entrypoint.sh"]
# Bind to $PORT (Render's routing port, default 10000). One worker only: the app
# keeps in-flight jobs and AI sessions in process memory.
CMD ["sh", "-c", "exec python -m uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips=*"]
EXPOSE 10000
