#!/bin/sh
set -e

python -m notenmanager.watcher &
WATCHER_PID=$!

trap 'kill "$WATCHER_PID" 2>/dev/null' TERM INT

exec python -m notenmanager.webapp
