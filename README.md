<p align="center">
  <img src="web/icon-512.png" alt="Notenmanager" width="110" style="border-radius:26px">
</p>

<h1 align="center">Notenmanager</h1>

<p align="center">
  <b>Fotos von Arbeiten, Hausaufgaben und Zeugnissen automatisch pro Fach einsortieren — lokal, ohne Cloud.</b><br>
  Ein Docker-Container auf deinem PC oder Raspberry Pi. Prüfung bequem am Handy. Deine Bilder verlassen nie dein Netzwerk.
</p>

<p align="center">
  <a href="https://github.com/fabian9876/Notenmanager/releases"><img src="https://img.shields.io/github/v/release/fabian9876/Notenmanager?color=e8710a" alt="Release"></a>
  <a href="https://github.com/fabian9876/Notenmanager/stargazers"><img src="https://img.shields.io/github/stars/fabian9876/Notenmanager?style=social" alt="Stars"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/fabian9876/Notenmanager" alt="License"></a>
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white" alt="Docker">
</p>

<p align="center">
  <img src="docs/screenshots/webapp-desktop.png" alt="Notenmanager am Desktop" width="58%">
  <img src="docs/screenshots/webapp-mobile.png" alt="Notenmanager am Handy" width="30%">
</p>

## Inhalt

- [Schnellstart](#schnellstart) · [Raspberry Pi](#raspberry-pi-als-247-server) · [Funktionen](#funktionen) · [So funktioniert's](#so-funktionierts) · [Architektur](#architektur) · [Konfiguration](#konfiguration-auszug) · [API](#api-auszug) · [FAQ](#faq) · [Troubleshooting](#troubleshooting) · [Lizenz](#lizenz)

## Pläne

| | 🏠 Lokal / Self-Host | ☁️ Notenmanager Cloud |
|---|---|---|
| Preis | **0 €** dauerhaft | monatliches Abo |
| Betrieb | selbst (Docker, PC/Pi) | verwalteter Server inkl. TLS, Backups, Updates |
| Lizenz | MIT Open Source, kein Key | signierter Lizenz-Key (⚙ Einstellungen) |

Details fürs Betreiben der Cloud: [docs/CLOUD.md](docs/CLOUD.md)

## Schnellstart

| ERR_CONNECTION_REFUSED am Handy | Pi-IP prüfen (hostname -I), Firewall: sudo ufw allow 6534/tcp, vom Pi testen: curl mit LAN-IP auf /api/status, dann http://<PI-IP>:6534/login |

| Nur über Tailscale/VPN erreichbar, soll aber lokal-only sein | `sudo ./deploy/lokal-only.sh` (blockiert Port 6534 auf tailscale0); rückgängig: `sudo ./deploy/lokal-only.sh remove`. Alternativ Modus „Cloud" in ⚙ für bewusste Fernerreichbarkeit |

| Passwort vergessen | `sudo ./deploy/reset-admin.sh` (löscht Admin aus DB) → `docker compose restart notenmanager` → `/login` → „Zugang anlegen" mit neuem Passwort. Oder `NM_ADMIN_USER`/`NM_ADMIN_PASSWORD` in `.env` setzen |
