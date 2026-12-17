#!/bin/sh
# Notenmanager nur lokal (LAN) erreichbar machen — Tailscale/VPN wird blockiert.
# Auf dem Pi ausführen (root). Rückgängig: deploy/lokal-only.sh remove
set -e
RULE="-i tailscale0 -p tcp --dport 6534 -j DROP"
if [ "$1" = "remove" ]; then
  iptables -D DOCKER-USER $RULE 2>/dev/null || true
  echo "Regel entfernt."
else
  iptables -C DOCKER-USER $RULE 2>/dev/null || iptables -I DOCKER-USER 1 $RULE
  echo "OK: Port 6534 über tailscale0 blockiert (nur LAN erreichbar)."
  echo "Test: curl http://100.73.13.119:6534/api/status  -> sollte fehlschlagen"
  echo "      curl http://192.168.171.146:6534/api/status -> 200"
fi
