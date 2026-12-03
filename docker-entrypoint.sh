#!/bin/sh
python -m notenmanager.watcher &
exec python -m notenmanager.webapp
