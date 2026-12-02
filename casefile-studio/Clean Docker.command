#!/bin/bash
# Casefile Studio for Mac (v0.4.94): double-click to delete Docker's old copies of the app and its
# build cache. NEVER deletes volumes: your projects live in the casefile-data volume and stay.
# (The app's own cache and finished videos: use "Free up space" on the app's start page.)

cd "$(dirname "$0")" || exit 1
VOLUME=casefile-data

pause() {
  echo
  read -r -p "Press Enter to close this window." _
}

if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Open Docker Desktop, wait until it says it is running,"
  echo "then double-click this file again."
  pause
  exit 1
fi

had_volume=no
docker volume inspect "$VOLUME" >/dev/null 2>&1 && had_volume=yes

echo "Docker's space before:"
docker system df
echo

echo "1. Stopped Casefile containers (they keep old copies of the app alive)..."
for id in $(docker ps -aq --filter status=exited --filter status=created); do
  img=$(docker inspect --format '{{.Config.Image}}' "$id")
  case "$img" in
    casefile-studio*|sha256:*) docker rm "$id" >/dev/null && echo "   removed one ($img)" ;;
  esac
done

echo "2. Old builds of the app (untagged copies no container uses; the current build stays)..."
docker image prune -f

echo "3. Build cache (the next start builds a little slower once)..."
docker builder prune -f

echo
echo "Docker's space after:"
docker system df

echo
if [ "$had_volume" = yes ]; then
  if docker volume inspect "$VOLUME" >/dev/null 2>&1; then
    echo "Your projects are safe: the ${VOLUME} volume is still there."
  else
    echo "WARNING: the ${VOLUME} volume is missing. This file never deletes volumes; check Docker Desktop."
  fi
else
  echo "No ${VOLUME} volume was found (nothing to protect yet)."
fi
echo "Docker Desktop may take a few minutes to hand the space back to your Mac."
pause
