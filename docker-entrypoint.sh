#!/bin/sh
set -e

chown -R 1000:1000 /data 2>/dev/null || true

setpriv --reuid=1000 --regid=1000 --groups="${DOCKER_GID:-999}" python -m notenmanager.worker &

# Login-URL reliably ins Log (unabhaengig vom Webapp-Start)
( sleep 4; python -c "
import config
from notenmanager import db
s = db.load_settings(db.connect(config.DATA_ROOT))
if s.get('gate_path'):
    print('LOGIN-URL: http://<PI-IP>:6534/' + s['gate_path'] + '  (einmalig oeffnen)', flush=True)
" ) &

WATCHER_PID=$!

trap 'kill "$WATCHER_PID" 2>/dev/null' TERM INT

exec setpriv --reuid=1000 --regid=1000 --groups="${DOCKER_GID:-999}" python -m notenmanager.webapp
