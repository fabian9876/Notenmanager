#!/bin/sh
set -e

chown -R 1000:1000 /data 2>/dev/null || true

setpriv --reuid=1000 --regid=1000 --groups="${DOCKER_GID:-999}" python -m notenmanager.worker &

WATCHER_PID=$!

trap 'kill "$WATCHER_PID" 2>/dev/null' TERM INT

exec setpriv --reuid=1000 --regid=1000 --groups="${DOCKER_GID:-999}" python -m notenmanager.webapp
