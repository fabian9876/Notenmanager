# 📚 Notenmanager

![Release](https://img.shields.io/badge/release-v2.2.1-e8710a)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)
![ARM](https://img.shields.io/badge/Raspberry%20Pi-arm64-success)
![License](https://img.shields.io/badge/license-MIT-blue)

**Fotos von Klassenarbeiten, Hausaufgaben und Zeugnissen sammeln, pro Fach in Ordner ablegen — und alles bequem am Handy prüfen.**
OCR optional (lokal im Container oder Immich), manuelle Eingabe jederzeit möglich, Export für Home Assistant inklusive. Läuft in **einem Docker-Container** auf PC **oder Raspberry Pi** — komplett lokal, keine Cloud.

![Desktop](docs/screenshots/webapp-desktop.png)
![Mobil](docs/screenshots/webapp-mobile.png)

---

## Inhalt

- [Schnellstart](#schnellstart)
- [Raspberry Pi als 24/7-Server](#raspberry-pi-als-247-server)
- [Als App aufs Handy (PWA)](#als-app-aufs-handy-pwa)
- [So funktioniert's](#so-funktioniert's)
- [Funktionen](#funktionen)
- [Architektur](#architektur)
- [Konfiguration](#konfiguration)
- [Home Assistant](#home-assistant)
- [API](#api)
- [Android-App](#android-app)
- [Entwicklung & Tests](#entwicklung--tests)
- [Troubleshooting](#troubleshooting)
- [Datenschutz](#datenschutz)

---

## Schnellstart

```bash
git clone https://github.com/fabian9876/Notenmanager.git
cd Notenmanager
docker compose up -d --build
```

Dann im Browser öffnen: **`http://localhost:6534`** — im WLAN am Handy: `http://<PC-IP>:6534`.

Beim ersten Start begrüßt dich ein **Einrichtungs-Assistent** (Engine wählen, Dienste verbinden, Fächer).

**Container checken:** `docker compose ps` (Status sollte `healthy` sein) · `docker logs notenmanager`

> Windows-Hinweis: immer `git pull` + `docker compose up -d --build` nach Updates, Browser mit `Strg+Shift+R` hart neu laden.

## Raspberry Pi als 24/7-Server

Der Container läuft arch-unabhängig auf dem Pi (arm64):

```bash
# Docker auf dem Pi (Raspberry Pi OS)
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker pi && newgrp docker

cd ~ && git clone https://github.com/fabian9876/Notenmanager.git && cd Notenmanager
docker compose up -d --build
```

- **Autostart nach Reboot** (systemd):
  ```bash
  sudo cp deploy/pi-notenmanager.service /etc/systemd/system/
  sudo systemctl enable --now notenmanager
  ```
- **Performance-Tuning**: in `compose.yaml` ergänzen → `NM_OCR_MAX_WIDTH: "1200"` (weniger RAM/CPU beim OCR)
- **Immich auf demselben Pi**: Engine „Immich" + `http://host.docker.internal:2283`
- **Backup** (z. B. täglich per cron): `tar czf /home/pi/backups/noten-$(date +%F).tgz -C ~/Notenmanager data/`
- Daten liegen in `./data/` — bei SD-Karte optional auf USB-Stick auslagern

## Als App aufs Handy (PWA)

`http://<PC-IP>:6534` im mobilen Browser öffnen → **„Zum Home-Bildschirm hinzufügen"** →
läuft wie eine native App (Vollbild, eigenes Icon, Bottom-Navigation, Offline-Cache via Service Worker).

## So funktioniert's

Statt loser Fotos gibt es **Arbeiten** — eine KA, Hausaufgabe oder ein Zeugnis ist eine Einheit:

1. **＋ Neue Arbeit** anlegen (Fach, Datum, Typ, Titel) — oder lose Fotos hochladen (→ „Unsortiert")
2. **Alle Fotos der Arbeit auf einmal hochladen** (Batch, Duplikate werden automatisch erkannt)
3. Pro Foto: Vorschau + Felder — entweder **OCR-Vorschlag** (Fach/Datum/Typ/Titel/Note + Rohtext)
   oder **alles selbst eintragen** — inline bearbeiten, dann **✔ Übernehmen**
4. Ablage: **ein Ordner pro Fach** → `Notenmanager/<Fach>/<Jahr>/NN_Datum_Typ_Titel.jpg` + `index.csv`
5. Später in der **Übersicht** wiederfinden: Suche/Filter, Verlauf-Chart pro Fach, CSV-Export

```
Fotos (Batch pro Arbeit / Immich / Android-App)
   │
   ▼  Datei + DB-Zeile (status=eingang)          ← data/noten.db (SQLite, WAL)
   │  Worker: atomar claimen, 3× Retry, Run-Historie, Heartbeat
   ▼  status=pruefung + Felder + JPG-Preview
   │  inline bearbeiten / ✔ Übernehmen
   ▼  status=ablage → Notenmanager/<Fach>/<Jahr>/NN_... + index.csv + HA-Export
```

## Funktionen

- 🗂 **Arbeiten-Organisation**: Batch-Upload pro Schulaufgabe, Fotos bleiben gebündelt, manueller Noteneintrag, Ordner pro Fach
- 🤖 **OCR wahlweise**: aus (**manuell**, Default-Empfehlung), Tesseract lokal im Container (DE, PDF, HEIC), Immich ML-OCR, Ollama Vision
- 📊 **Übersicht**: alle Einträge, Durchschnitt & Verlauf-Chart pro Fach, Suche/Filter, CSV-Export, Löschen
- 📱 **PWA** fürs Handy + Setup-Assistent + Bottom-Navigation im App-Look
- 🔁 **Duplikat-Erkennung** per SHA256-Hash
- 🗄 **SQLite als einzige Datenquelle** — thread-sicher, Retry-Logik, Heartbeat, automatische Migration alter Daten
- 🐳 **Ein Container**: Multi-Stage-Build, Non-Root, Healthcheck, Log-Rotation, sauberes Shutdown
- 🏠 **Home-Assistant-Export** (`sensoren.json` pro Fach mit Durchschnitt, CSV, HTTP-API)
- 🤖 **Android-App** (`android-app/`): Auto-Sync neuer Galerie-Fotos per WorkManager

## Architektur

| Komponente | Technologie |
|---|---|
| Web-App | Statische SPA (`static/`, vanilla JS, clientseitiges Routing) |
| API | Flask + Waitress, reine JSON-API, thread-lokale SQLite-Verbindungen |
| Datenbank | SQLite (`data/noten.db`, WAL): `documents`, `arbeiten`, `settings`, `worker_runs`, `worker_heartbeat` |
| Worker | eigener Prozess im Container, Job-Queue über DB-Status, 3× Retry → Status `fehler` |
| OCR | Tesseract (apt) / pillow-heif / poppler — oder extern (Immich/Ollama) |
| Kern | `notenmanager/core.py`: `handle_upload` → `process_pending` → `confirm` → `manual_note` |

**Kern-Pipeline (alles andere baut darauf auf):**

```python
core.handle_upload(root, arbeit_id, dateiname, bytes)   # Eingang + DB (Duplikat-Check)
core.process_pending(root)                                # Worker/OCR → Prüfung
core.confirm(root, doc_id)                                # Übernehmen → Fach-Ordner
core.manual_note(root, arbeit_id, titel, noten)           # manuell eintragen → direkt abgelegt
```

## Konfiguration

Alles bequem in der Web-App unter **⚙ Einstellungen** (gespeichert in der DB) oder per Umgebungsvariablen in `compose.yaml`:

| Variable | Bedeutung | Default |
|---|---|---|
| `NM_OCR_ENGINE` | `off` / `tesseract` / `immich` / `ollama` | `tesseract` |
| `NM_OLLAMA_URL` / `NM_MODEL` | Ollama-Endpunkt & Modell | `http://host.docker.internal:11434` / `qwen2.5vl` |
| `NM_IMMICH_URL` / `NM_IMMICH_API_KEY` | Immich-Server & API-Key (Sync + ML-OCR) | leer |
| `NM_INTERVALL` | Worker-Intervall in s | `10` |
| `NM_OCR_MAX_WIDTH` | max. OCR-Breite in px (Pi-Tuning) | `1600` |
| `NM_DATA_DIR` | Datenverzeichnis | `/data` im Container |

## Immich-Integration (Alben pro Fach)

Sobald Immich in den Einstellungen konfiguriert ist, landet jedes **übernommene Foto automatisch in einem Immich-Album** `Noten – <Fach>` (wird automatisch angelegt) — in Immich siehst du also pro Fach einen eigenen Ordner/Alben-Eintrag. Duplikate werden per Checksum erkannt.

## In-App-Update

⚙ Einstellungen → **„🔄 Update installieren & neu starten"**: macht **git pull im Repo + Image-Rebuild + Container-Neustart** komplett vom Handy aus (Helper-Container über `docker.sock`; braucht die Mounts aus `compose.yaml`).

## Home Assistant

Nach jedem Eintrag wird `./data/export/` aktualisiert:

```
data/export/
├── sensoren.json        ← {"gesamt": {...}, "faecher": {"Mathe": {"anzahl": 3, "durchschnitt": 2.0}}}
├── alle.json            ← alle Einträge
└── faecher/<Fach>.json  ← pro Fach
```

Zugriff per HTTP (`http://<IP>:6534/export/sensoren.json`) oder `./data/export` in HA mounten (z. B. Samba → Noten auch im HA-Medienbrowser).

**Beispiel (REST-Sensoren):**

```yaml
rest:
  - resource: http://192.168.1.20:6534/api/uebersicht
    scan_interval: 60
    sensor:
      - name: "Noten gesamt Anzahl"
        value_template: "{{ value_json.eintraege | length }}"
      - name: "Noten Mathe Ø"
        value_template: "{{ value_json.faecher['Mathe'].durchschnitt }}"
```

## API

Basis: `http://<IP>:6534`

| Endpunkt | Zweck |
|---|---|
| `GET /api/status` | Version, Engine, Worker-Alive/Letzter Run, Zähler, Fehler |
| `GET/POST /api/arbeiten` · `GET/POST/DELETE /api/arbeiten/<id>` | Arbeiten verwalten |
| `POST /api/arbeiten/<id>/fotos` | Batch-Upload (multipart `fotos`) |
| `POST /api/arbeiten/<id>/notiz` | manuelle Notiz |
| `GET /api/arbeiten/<id>` | Arbeit + alle Dokumente |
| `POST /api/dokumente/<id>/felder` · `/uebernehmen` · `/erneut` · `DELETE` | Dokument bearbeiten |
| `GET /api/uebersicht` · `GET /api/export.csv` | Statistik & CSV |
| `GET/POST /api/einstellungen` · `GET /api/einstellungen/test` | Settings & Verbindungstest |
| `GET /export/sensoren.json` | HA-Export |

## Android-App

`android-app/`: Auto-Sync neuer Fotos aus der Galerie per WorkManager (alle 15 Min., nur WLAN) auf den Server.
Build: Android Studio öffnen → Projekt `android-app/` → APK bauen.

## Entwicklung & Tests

```bash
pip install -r requirements.txt   # plus: tesseract-ocr tesseract-ocr-deu poppler-utils (für lokales OCR)
python -m unittest discover -s tests   # 18 Unit-Tests (DB, Core, OCR, Sorter, Stats)
python tests/smoke_webapp.py           # API-Smoke (voller Arbeits-Flow)
python tests/test_e2e.py -v            # End-to-End: Upload→OCR→Korrigieren→Ablage→Übersicht
python -m notenmanager.worker          # Worker lokal
python -m notenmanager.webapp          # Web-App lokal auf :6534
```

## Troubleshooting

| Symptom | Lösung |
|---|---|
| Container „Restarting“ / `no such file or directory` | `git pull` + `docker compose up -d --build` (CRLF-Fix im Repo) |
| `exec ... not found` im Log | gleicher Fix — Entrypoint nutzt `setpriv` direkt |
| `Permission denied: /data/...` | Entrypoint chownt automatisch; sonst `docker compose down && docker compose up -d --build` |
| API antwortet 500 mit SQLite-Thread-Fehler | Version ≥ `ca0b191` enthält den Thread-Fix — `git pull` + neu bauen |
| Buttons reagieren nicht / Setup startet nicht | Browser-Cache: `Strg+Shift+R`; Handy-App neu zum Home-Bildschirm hinzufügen (SW v2.1.0) |
| Datei hängt in „wartend“ | rote ⚠-Meldung in der App bzw. `docker logs notenmanager` zeigt den Grund; Worker retried 3× automatisch |
| OCR erkennt nichts | Engine wechseln (⚙) oder Foto besser machen (Licht, flach, scharf); Rohtext in der Karte aufklappen |
| Update-Button: `Permission denied` am Docker-Socket | `.env` anlegen: `echo "DOCKER_GID=$(getent group docker | cut -d: -f3)" > .env` (siehe `.env.example`), dann `docker compose up -d` neu |
| Nur Lock-404 sichtbar | Login-URL aus `docker logs notenmanager` (Zeile LOGIN-URL) einmal oeffnen, dauerhaft in Settings |
| Ollama/Immich nicht erreichbar | ⚙ → „Verbindungen testen"; URLs in `compose.yaml` / Einstellungen prüfen |

## Datenschutz

Fotos und Daten verlassen das Gerät nicht — alles läuft lokal im Container. API-Keys liegen in der
SQLite-DB unter `./data/` (per `.gitignore` nicht versioniert). Nur wenn du Immich/Ollama extern
anbindest, verlassen Fotos das Heimnetz an diesen Dienst.

## Lizenz

MIT
