# Notenmanager

![Release](https://img.shields.io/badge/release-v2.1.0-6750a4)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)
![OCR](https://img.shields.io/badge/OCR-Tesseract%20%28lokal%29-green)
![License](https://img.shields.io/badge/license-MIT-blue)

Fotos von Noten, Zeugnissen und Arbeiten automatisch per **lokaler OCR/KI** erkennen,
nummeriert nach Fach/Jahr/Datum in Ordner einsortieren — und per **Swipe-App** kontrollieren
(**rechts = richtig, links = korrigieren**). Dazu eine Übersichtsseite mit Notendurchschnitt
pro Fach. Alles läuft in **einem Docker-Container** auf deinem PC. Keine Cloud.

## Betrieb auf dem Raspberry Pi (24/7-Server)

Der Container läuft arch-unabhängig auch auf dem Pi (arm64):

```bash
# 1. Docker auf dem Pi installieren (Raspberry Pi OS)
sudo apt update && sudo apt install -y docker.io docker-compose-plugin
sudo usermod -aG docker pi
newgrp docker

# 2. Repo klonen & starten
cd ~ && git clone https://github.com/fabian9876/Notenmanager.git
cd Notenmanager
docker compose up -d --build
```

- Zugriff im WLAN: `http://<PI-IP>:5000` (Pi-IP z. B. über Router oder `hostname -I`)
- **Autostart nach Reboot** (systemd):
  ```bash
  sudo cp deploy/pi-notenmanager.service /etc/systemd/system/
  sudo systemctl enable --now notenmanager
  ```
- **Performance auf dem Pi**: OCR-Maximalbreite drosseln (schneller, weniger RAM):
  in `compose.yaml` ergänzen: `NM_OCR_MAX_WIDTH: "1200"`
- **Immich auf demselben Pi**: Engine „Immich" + URL `http://host.docker.internal:2283` (oder `http://<PI-IP>:2283`)
- **Backup**: regelmäßig sichern — `tar czf notenmanager-backup.tgz data/`
  (cron: `0 3 * * * tar czf /home/pi/backups/noten-$(date +\%F).tgz -C /home/pi/Notenmanager data/`)
- Daten liegen in `./data/` — bei SD-Karte optional auf USB-Stick auslagern (symlink)

## Als App aufs Handy

Die Web-App ist eine **PWA**: Im mobilen Browser `http://<PC-IP>:5000` öffnen →
„Zum Home-Bildschirm hinzufügen" → läuft wie eine native App (Vollbild, eigenes Icon,
Bottom-Navigation). Beim **ersten Start** führt ein Setup-Assistent durch die Einrichtung
(OCR-Engine, Immich/Ollama, Fächer).

## Screenshots

**Swipe-Prüfung (Desktop):**

![Web-App Desktop](docs/screenshots/webapp-desktop.png)

**Korrektur-Panel:**

![Korrektur](docs/screenshots/webapp-korrektur.png)

**Mobile Ansicht:**

![Web-App mobil](docs/screenshots/webapp-mobile.png)

**Übersicht mit Notendurchschnitt:**

![Übersicht](docs/screenshots/webapp-uebersicht.png)

## Funktionen

- 📥 **Fotos einspeisen** per Web-Upload, Android-App (Auto-Sync aus der Galerie) oder Immich-Auto-Pull
- 🤖 **OCR komplett im Container** (Tesseract deutsch, PDF via poppler, HEIC via pillow-heif) — optional Ollama-Vision als zweite Engine
- 🗂 **Arbeiten-Organisation**: Batch-Upload aller Fotos einer Schulaufgabe, inline-Korrektur der OCR, manueller Noteneintrag, Ordner pro Fach
- 📊 **Übersicht**: alle einsortierten Arbeiten + Notendurchschnitt pro Fach, **Suche/Filter**, **Notenverlauf-Chart** pro Fach, **Löschen** einzelner Einträge, **CSV-Export**
- 🔁 **Duplikat-Erkennung** per Datei-Hash (kein doppelter Upload)
- ⌨️ **Tastatur-Shortcuts** in der Swipe-App: `→` richtig, `←` korrigieren, `E` KI erneut
- ⚙ **Einstellungsseite**: Engines, URLs, Intervall, **eigene Fachliste**, Verbindungstest
- 🐳 **Ein Container** inkl. Healthcheck; Daten persistent in `./data/`

## Kern-Pipeline (`notenmanager/core.py`)

Bewusst simpel — alles andere baut darauf auf:

```python
core.handle_upload(root, arbeit_id, dateiname, bytes)   # -> Eingang + DB (Duplikat-Check)
core.process_pending(root)                                # -> Worker/OCR, Ergebnis in Prüfung
core.confirm(root, doc_id)                                # -> Ablage: Notenmanager/<Fach>/<Jahr>/NN_...
core.manual_note(root, arbeit_id, titel, noten)           # -> manueller Eintrag, direkt abgelegt
```

Beweis: `tests/test_e2e.py` fährt den kompletten Loop durch (Upload → OCR → Korrigieren → Übernehmen → Notiz → Ablage/Übersicht/Index).

## Konzept: Arbeiten statt Swipe

Statt loser Fotos gibt es **Arbeiten** (eine KA, Hausaufgabe, ein Zeugnis = eine Einheit):
- **＋ Neue Arbeit** anlegen (Fach, Datum, Typ, Titel) oder loose Fotos hochladen (→ „Unsortiert")
- **Alle Fotos einer Arbeit auf einmal hochladen** (Batch) — landen gebündelt in der Arbeit
- Pro Foto: OCR-Vorschlag (Fach/Datum/Typ/Titel/Noten + Rohtext), **inline korrigieren**, „✔ Übernehmen"
- Später: Arbeit in der Liste wiederfinden, Fotos geordnet ansehen, **Notizen manuell eintragen**
- Ablage: **ein Ordner pro Fach** (`Notenmanager/<Fach>/<Jahr>/NN_...`), dazu `index.csv`

## Architektur

```
Fotos (Batch pro Arbeit / Immich / loose Upload)
   │
   ▼  Datei + DB-Zeile (status=eingang, arbeit_id)   ← data/noten.db (SQLite, WAL)
   │  Worker claimt atomar, 3× Retry, Run-Historie
   ▼  status=pruefung + OCR-Felder + Rohtext + JPG-Preview
   │  inline bearbeiten → „Übernehmen"
   ▼  status=ablage → Notenmanager/<Fach>/<Jahr>/NN_...  + index.csv + HA-Export
```

- **SQLite als einzige Wahrheitsquelle** (`data/noten.db`): Dokumente, Settings, Worker-Heartbeat — keine Race-Conditions mehr, Duplikat-Check per UNIQUE(hash), Legacy-Daten (`index.csv`, alte JSONs) werden beim Start migriert
- **Backend = reine JSON-API** (Flask/Waitress), **Frontend = statische SPA** (`static/`, clientseitiges Routing) — komplett entkoppelt
- **Worker** als eigener Prozess im Container; Heartbeat in der DB, im Status als „⚠ Worker" sichtbar
- **Exporte abgeleitet**: `index.csv`, `export/sensoren.json`, CSV-Download werden on-demand aus der DB generiert

## Installation (Docker, empfohlen)

```bash
git clone https://github.com/fabian9876/Notenmanager.git
cd Notenmanager
docker compose up -d --build   # liest automatisch compose.yaml
```

- Web-App: `http://localhost:5000` (Handy im selben WLAN: `http://<PC-IP>:5000`)
- Daten liegen persistent in `./data/` (Volume)
- OCR läuft ohne weitere Dienste im Container (`NM_OCR_ENGINE: tesseract`)
- Ollama nur optional: ⚙ Einstellungen → OCR-Engine „Ollama" + `NM_OLLAMA_URL` in `compose.yaml`
- Immich: ⚙ Einstellungen oder `NM_IMMICH_URL` / `NM_IMMICH_API_KEY` in `compose.yaml`

**Container-Details:** Multi-Stage-Build (schlankes Image), Non-Root-User (`UID`/`GID` in
`compose.yaml` anpassbar), gepinnte Dependencies, Healthcheck, Log-Rotation (10 MB),
 sauberes Herunterfahren per Signal-Handling.

**Container prüfen:** `docker ps` (Status „healthy") · `docker logs notenmanager` · `docker compose ps`

## Installation ohne Docker

```bash
pip install -r requirements.txt
# optional fuer lokale OCR: tesseract-ocr + tesseract-ocr-deu + poppler-utils installieren
python -m notenmanager.watcher     # wertet Fotos aus (Intervall aus Einstellungen)
python -m notenmanager.webapp      # Web-App auf http://localhost:5000
```

## Manuelle Noteneingabe & Home Assistant

**Manuell eintragen:** Auf der Prüf-Seite „＋ Note eintragen" — Fach, Datum, Typ, Titel,
Note (z. B. `2` oder `1+`) — wird als Textdatei einsortiert und in `index.csv` erfasst.

**Export für Home Assistant:** Nach jedem Eintrag landet in `./data/export/`:

```
data/export/
├── sensoren.json          ← {"gesamt": {...}, "faecher": {"Mathe": {"anzahl": 3, "durchschnitt": 2.0}, ...}}
├── alle.json              ← alle Einträge
└── faecher/<Fach>.json    ← pro Fach
```

Zugriff wahlweise per HTTP (`http://<PC-IP>:5000/export/sensoren.json`) oder als Datei
(`./data/export` in HA mounten, z. B. per Samba — dann siehst du die Noten auch im
HA-Medienbrowser als Ordner).

**HA-Beispiel (REST, ohne Mount):**

```yaml
rest:
  - resource: http://192.168.1.20:5000/api/uebersicht
    scan_interval: 60
    sensor:
      - name: "Noten gesamt Anzahl"
        value_template: "{{ value_json.eintraege | length }}"
      - name: "Noten Mathe Durchschnitt"
        unit_of_measurement: "Ø"
        value_template: "{{ value_json.faecher['Mathe'].durchschnitt }}"
```

Pro Fach jeweils einen Sensor anlegen (oder `sensoren.json` per File-Sensor einlesen und
per Template-Sensoren ausrollen).

## Android-App (`android-app/`)

Auto-Sync neuer Fotos aus der Galerie per WorkManager (alle 15 Min., nur WLAN) auf den PC;
Swipe-Prüfung direkt in der App. Build: Android Studio → `android-app/` öffnen → APK bauen.

## API (localhost:5000)

| Endpunkt | Zweck |
|---|---|
| `/api/status` | Engine, Ollama/OCR-Status, Zähler, letzte Watcher-Fehler |
| `/api/naechster` | nächste Prüf-Karte |
| `/api/upload` | POST multipart `foto` → Warteschlange |
| `/api/bestaetigen` / `/api/korrigieren` / `/api/erneut` | Swipe-Aktionen |
| `/api/uebersicht` | alle Einträge + Durchschnitt pro Fach |
| `/api/einstellungen` | GET/POST Einstellungen, `/api/einstellungen/test` Verbindungstest |

## Tests

```bash
python -m unittest discover -s tests   # Unit-Tests (Sortierer, OCR, Settings, Stats, Watcher)
python tests/smoke_webapp.py           # API-Smoke inkl. Upload
```

## Troubleshooting

| Symptom | Lösung |
|---|---|
| Container „Restarting", `no such file or directory` | `git pull` + `docker compose up -d --build` (CRLF-Fix im Repo) |
| 500er im Browser | gleicher Fix — Templates liegen jetzt im App-Ordner, nicht in `/data` |
| „wartend: 1“ bleibt hängen | rote ⚠-Meldung in der Web-App bzw. `docker logs notenmanager` zeigt den Grund |
| „Tesseract fehlt" | Image neu bauen: `docker compose up -d --build` |
| Ollama-/Immich-Fehler | ⚙ → „Verbindungen testen"; URLs in `compose.yaml` bzw. Einstellungen prüfen |

## Datenschutz

Fotos und Daten verlassen den PC nicht (alles lokal im Container). API-Keys liegen in
`settings.json` / `./data/` — beide per `.gitignore` nicht versioniert.
