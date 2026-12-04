#!/bin/sh
set -e

chown -R 1000:1000 /data 2>/dev/null || true

run_as_app() { setpriv --reuid=1000 --regid=1000 --clear-groups "$@"; }

run_as_app python -m notenmanager.watcher &
WATCHER_PID=$!

trap 'kill "$WATCHER_PID" 2>/dev/null' TERM INT

exec run_as_app python -m notenmanager.webapp
