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

## Schnellstart

Voraussetzung: Docker.

```bash
git clone https://github.com/fabian9876/Notenmanager.git
cd Notenmanager
docker compose up -d --build
```

Öffne **`http://localhost:6534`** — am Handy im WLAN: `http://<IP>:6534`. Einrichtungs-Assistent begrüßt dich; die **Login-URL** steht in `docker logs notenmanager` (Zeile `LOGIN-URL`) und später in den Einstellungen — einmal öffnen, dauerhaft eingeloggt.

```bash
docker compose ps          # Status: healthy
docker logs notenmanager   # Logs inkl. LOGIN-URL
```

## Raspberry Pi als 24/7-Server

Läuft arch-unabhängig auf dem Pi (arm64):

```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker pi && newgrp docker
cd ~ && git clone https://github.com/fabian9876/Notenmanager.git && cd Notenmanager
echo "DOCKER_GID=$(getent group docker | cut -d: -f3)" > .env   # für In-App-Update
docker compose up -d --build
sudo cp deploy/pi-notenmanager.service /etc/systemd/system/    # Autostart nach Reboot
sudo systemctl enable --now notenmanager
```

- **Updates komplett vom Handy:** ⚙ → „🔄 Update installieren & neu starten" (git pull + Rebuild + Neustart)
- **Performance:** `NM_OCR_MAX_WIDTH: "1200"` in `compose.yaml` (weniger RAM/CPU beim OCR)
- **Backup:** `tar czf backup.tgz -C ~/Notenmanager data/`

## Funktionen

| Bereich | Details |
|---|---|
| 🗂 **Arbeiten** | Eine KA/HA/ein Zeugnis = eine Einheit; Batch-Upload aller Fotos, Duplikat-Erkennung (SHA256) |
| 🤖 **Erkennung** | wahlweise **manuell** (Default), Tesseract lokal, Immich ML-OCR, Ollama Vision — JPG, HEIC/HEIF, PNG, WebP, TIFF, BMP, GIF, PDF |
| ✍️ **Prüfen** | pro Foto nur Bereich/Note; Noten der Arbeit als Fallback; ein „Alle speichern"-Button; „✔ Übernehmen"; Vollbild-Lightbox per Tap |
| 📁 **Ablage** | `Notenmanager/<Fach>/<Jahr>/NN_…` + `index.csv`; Immich-Alben pro Fach (`Noten – <Fach>`) |
| 📊 **Übersicht** | gruppiert pro Fach, Suche/Filter, Verlauf-Chart, Durchschnitt, CSV-Export, komplettes Löschen |
| 📱 **PWA** | installierbar aufs Handy (Vollbild, Icon, Offline-Cache, Service Worker, Dark Mode) |
| 🔒 **Sicherheit** | Login über geheime URL + HttpOnly-Cookie; ohne Login nur „404" |
| 🌍 **Zweisprachig** | Deutsch/Englisch inkl. About-Seite; Setup-Wizard mit Wahl: Sprache, Lokal-vs-Cloud, OCR-Engine, Dienste, Fächer |
| 🏠 **Home Assistant** | `export/sensoren.json` (Ø pro Fach) + REST-API |
| 🔄 **Self-Update** | ein Klick in den Einstellungen |

## So funktioniert's

```
Fotos (Upload / Android-App / Immich)
   │  Datei + DB-Zeile (status=eingang)          ← data/noten.db (SQLite, WAL)
   ▼  Worker: atomar claimen, 3× Retry, Heartbeat
   status=pruefung  (+ Felder + JPG-Preview)
   │  bearbeiten / ✔ Übernehmen
   ▼  status=ablage → Notenmanager/<Fach>/<Jahr>/… + index.csv + HA-Export
```

**Kern-Pipeline** (`notenmanager/core.py`): `handle_upload` → `process_pending` → `confirm` → `manual_note`

## Architektur

- **Backend:** Flask/Waitress, reine JSON-API, thread-lokale SQLite-Verbindungen
- **Frontend:** statische SPA (vanilla JS), clientseitiges Routing, Service Worker
- **Worker:** eigener Prozess im Container, Job-Queue über DB-Status

## Konfiguration (Auszug)

| Variable | Default | Bedeutung |
|---|---|---|
| `NM_OCR_ENGINE` | `tesseract` | `off` / `tesseract` / `immich` / `ollama` |
| `NM_OLLAMA_URL` / `NM_MODEL` | `http://host.docker.internal:11434` / `qwen2.5vl` | Ollama |
| `NM_IMMICH_URL` / `NM_IMMICH_API_KEY` | leer | Immich-Sync + ML-OCR + Alben |
| `NM_INTERVALL` | `10` | Worker-Intervall (s) |
| `NM_OCR_MAX_WIDTH` | `1600` | OCR-Auflösung (Pi: 1200) |

Alles Weitere bequem in ⚙ **Einstellungen** (Engine, URLs, Fächer als Chips, Verbindungstest, Login-URL, Abmelden, Daten löschen, Update).

## API (Auszug)

Basis `http://<IP>:6534` (Login-Cookie nötig):

| Endpunkt | Zweck |
|---|---|
| `GET /api/status` | Version, Engine, Worker, Zähler |
| `GET/POST /api/arbeiten`, `GET/DELETE /api/arbeiten/<id>` | Arbeiten |
| `POST /api/arbeiten/<id>/fotos` · `/notiz` | Fotos/Notiz hinzufügen |
| `POST /api/dokumente/<id>/uebernehmen` · `/felder` · `DELETE` | Dokument |
| `GET /api/uebersicht` · `GET /api/export.csv` | Statistik & CSV |
| `GET/POST /api/einstellungen` · `GET /api/einstellungen/test` | Settings |
| `GET /api/update/check` · `POST /api/update` | Self-Update |
| `DELETE /api/daten` | alle Daten löschen |

## FAQ

**Brauche ich OCR?** Nein — Engine „✍️ Nur manuell": Fotos sammeln, alles selbst eintragen. OCR ist optional.
**Sind meine Fotos sicher?** Ja — alles lokal im Container. Nur bei extern angebundenem Immich/Ollama verlassen Bilder dein Netzwerk.
**Geht das ohne Docker?** Prinzipiell ja: `pip install -r requirements.txt` + `python -m notenmanager.webapp` (OCR lokal braucht tesseract/poppler).
**Wie update ich?** ⚙ → „🔄 Update installieren & neu starten" — oder klassisch `git pull && docker compose up -d --build`.

## Entwicklung

```bash
pip install -r requirements.txt
python -m unittest discover -s tests   # 20 Tests
python tests/smoke_webapp.py           # API-Smoke
python tests/test_e2e.py -v            # kompletter Kern-Loop
```

## Troubleshooting

| Symptom | Lösung |
|---|---|
| Nur „🔒 404" | Login-URL aus `docker logs notenmanager` (LOGIN-URL) einmal öffnen |
| Update: Permission denied | `.env` mit `DOCKER_GID=$(getent group docker \| cut -d: -f3)`, dann `docker compose up -d --force-recreate` |
| Alte UI nach Update | `docker compose build --no-cache`; Browser `Strg+Shift+R`; Handy-App neu hinzufügen |
| Datei hängt in „wartend" | Worker retried 3× automatisch; Grund in App-⚠ oder `docker logs` |

## Datenschutz

Fotos und Noten bleiben auf deinem Gerät (gitignored `data/`). Keys liegen nur in der lokalen DB.

## Lizenz

[MIT](LICENSE)
