#!/bin/bash
# Casefile Studio for Mac (v0.4.94): double-click to build the app from THIS folder and open it.
# Rebuilding every time means the app is always the version of this folder, never an older build.
# Your projects stay in Docker's casefile-data volume; nothing here deletes them.

cd "$(dirname "$0")" || exit 1
PORT_ON_MAC=8000
VOLUME=casefile-data
IMAGE=casefile-studio
NAME=casefile-studio

pause() {
  echo
  read -r -p "Press Enter to close this window." _
}

VERSION=$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' package.json | head -1)
echo "Casefile Studio v${VERSION}"
echo "Folder: $(pwd)"
echo

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker is not installed. Install Docker Desktop for Mac, open it once, then double-click this file again."
  pause
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Open Docker Desktop, wait until it says it is running,"
  echo "then double-click this file again."
  pause
  exit 1
fi

echo "Building the app from this folder (the first time takes several minutes; after that, seconds)..."
if ! docker build -t "$IMAGE" .; then
  echo
  echo "The build failed. The lines above say why."
  pause
  exit 1
fi

echo
echo "Stopping any older Casefile that is still running..."
docker rm -f "$NAME" >/dev/null 2>&1
for id in $(docker ps -q --filter "publish=${PORT_ON_MAC}"); do
  img=$(docker inspect --format '{{.Config.Image}}' "$id")
  case "$img" in
    casefile-studio*|sha256:*)
      echo "  stopping an older Casefile ($img)"
      docker stop "$id" >/dev/null
      ;;
    *)
      echo "Port ${PORT_ON_MAC} is used by another Docker app ($img). Stop it in Docker Desktop, then try again."
      pause
      exit 1
      ;;
  esac
done

echo "Starting Casefile Studio..."
if ! docker run -d --rm --name "$NAME" -p "127.0.0.1:${PORT_ON_MAC}:8000" -e PORT=8000 \
     -v "${VOLUME}:/app/data" "$IMAGE" >/dev/null; then
  echo "Docker could not start the app. The lines above say why."
  pause
  exit 1
fi

URL="http://127.0.0.1:${PORT_ON_MAC}"
running=""
for _ in $(seq 1 90); do
  running=$(curl -fsS "${URL}/healthz" 2>/dev/null | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p')
  [ -n "$running" ] && break
  sleep 1
done
if [ -z "$running" ]; then
  echo "The app did not answer. Its last lines:"
  docker logs --tail 30 "$NAME" 2>&1
  pause
  exit 1
fi

echo
echo "Casefile Studio v${running} is running at ${URL}"
if [ "$running" != "$VERSION" ]; then
  echo "Note: this folder says v${VERSION} but the app says v${running}."
fi
open "$URL"
echo
echo "You can close this window; the app keeps running."
echo "To stop it: press Stop on 'casefile-studio' in Docker Desktop's Containers list."
pause
