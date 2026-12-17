#!/bin/sh
# Admin-Passwort zurücksetzen: löscht admin_user/admin_hash aus der DB.
# Danach auf /login "Zugang anlegen" → neues Passwort setzen.
# Container stoppen nicht nötig, aber danach neu starten empfohlen.
set -e
DB="${1:-data/noten.db}"
if [ ! -f "$DB" ]; then echo "DB nicht gefunden: $DB"; exit 1; fi
sqlite3 "$DB" "DELETE FROM settings WHERE key IN ('admin_user','admin_hash');"
echo "OK — Admin entfernt. Jetzt /login öffnen und neuen Zugang anlegen."
echo "Container neu starten: docker compose restart notenmanager"
