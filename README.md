# Notenmanager

Fotos von Noten, Zeugnissen und Arbeiten automatisch per lokaler KI (Ollama) erkennen,
nummeriert nach Fach/Jahr/Datum in Ordner einsortieren — und per Swipe-App (Tinder-Stil)
kontrollieren: **rechts = richtig, links = korrigieren**.

Alles läuft lokal auf deinem PC. Keine Cloud, keine externen Dienste.

## Screenshots

**Web-App – Karte prüfen (Desktop):**

![Web-App Desktop](docs/screenshots/webapp-desktop.png)

**Korrektur-Panel (links swipen):**

![Korrektur](docs/screenshots/webapp-korrektur.png)

**Mobile Ansicht (Handy im selben WLAN):**

![Web-App mobil](docs/screenshots/webapp-mobile.png)

## Ablauf

```
Fotos (Upload / Android-App / Immich)
        │
        ▼
eingang/            ← Warteschlange (wartet, wenn Ollama aus ist)
        │  Watcher + Ollama (Vision-Modell) liest Fach, Datum, Typ, Titel, Noten
        ▼
zur_pruefung/       ← Swipe-Karten in Web-App / Android-App
        │  rechts = bestätigen · links = korrigieren
        ▼
Notenmanager/<Fach>/<Jahr>/NN_Datum_Typ_Titel.ext  +  index.csv
```

## Voraussetzungen

- Python 3.10+, `pip install -r requirements.txt`
- Ollama mit Vision-Modell, z. B. `ollama pull qwen2.5vl` (Modellname in `config.py` anpassbar)
- optional: Immich-Server (Auto-Pull der Fotos), Android-App siehe unten

## Docker (empfohlene Installation)

Alles in einem Container — kein Python nötig:

```bash
git clone https://github.com/fabian9876/Notenmanager.git
cd Notenmanager
docker compose up -d --build
```

- Web-App: `http://localhost:5000` (Handy: `http://<PC-IP>:5000`)
- Daten liegen im Ordner `./data/` (bleiben beim Container-Neubau erhalten)
- **OCR läuft komplett im Container**: Tesseract (deutsch) ist fest installiert
  (`NM_OCR_ENGINE: tesseract`) — Ollama auf dem PC ist dafür **nicht nötig**
- Ollama wird nur noch optional als Vision-Engine gebraucht (Einstellungen → OCR-Engine
  auf „Ollama" stellen, `NM_OLLAMA_URL` in `docker-compose.yml` anpassen, z. B. `http://192.168.1.20:11434`)
- PDFs (z. B. Zeugnisse) werden über `pdftoppm` in Bilder umgewandelt und dann per OCR gelesen
- Immich-Zugang und Modell in `docker-compose.yml` eintragen oder später in der **Einstellungsseite** (`⚙` oben rechts)

## Einstellungen

In der Web-App oben rechts auf **⚙** — Ollama-URL, Modell, Watcher-Intervall,
Immich-URL und API-Key (wird maskiert angezeigt, bleibt bei leerem Feld unverändert).
„Verbindungen testen" prüft Ollama/Immich. Gespeichert wird in `settings.json`
(bzw. `./data/settings.json` im Docker-Betrieb, per `.gitignore` nicht versioniert).

## Quickstart (ohne Docker)

```bash
pip install -r requirements.txt
python -m notenmanager.watcher            # dauerhaft laufen lassen (Fotos auswerten)
python -m notenmanager.webapp             # Swipe-App: http://localhost:5000
```

Am Handy im selben WLAN: `http://<PC-IP>:5000` im Browser öffnen.

`python -m notenmanager.watcher --einmal` verarbeitet den Eingang einmalig.

## Fotos einspeisen

1. **Web-App:** oben „Fotos hochladen" — mehrere Bilder/PDFs auf einmal (`POST /api/upload`)
2. **Android-App:** Auto-Sync aus der Galerie (siehe unten)
3. **Immich:** in `config.py` `IMMICH_URL` (z. B. `http://192.168.1.20:2283`) und
   `IMMICH_API_KEY` eintragen (Immich → Einstellungen → API-Schlüssel). Der Watcher
   zieht dann bei jedem Lauf neue Bilder automatisch in `eingang/`
   (Fortschritt in `immich_state.json`, per `.gitignore` nicht versioniert).

## Android-App (`android-app/`)

Holt neue Fotos automatisch aus der Galerie und lädt sie im WLAN auf den PC hoch.
Prüfung per Swipe direkt in der App (rechts = richtig, links = korrigieren).

- **Server-IP** in der App eintragen (PC im selben WLAN)
- Auto-Sync: WorkManager alle 15 Min., nur im WLAN; erster Lauf: letzte 24 h
- Build: Android Studio → `android-app/` öffnen → `Build → Build APK(s)`
  (APK unter `app/build/outputs/apk/debug/`), dann aufs Handy sideloaden
- Hinweis: App in den Android-Akku-Einstellungen von der Optimierung ausnehmen

## API (localhost:5000)

| Endpunkt | Methode | Zweck |
|---|---|---|
| `/` | GET | Swipe-Web-App |
| `/api/status` | GET | Ollama-Status, offene/wartende Zähler |
| `/api/naechster` | GET | nächste Prüf-Karte inkl. Bild-URL |
| `/api/upload` | POST | Foto hochladen (multipart, Feld `foto`) |
| `/api/bestaetigen` | POST | `{id}` → einsortieren |
| `/api/korrigieren` | POST | `{id, fach, datum, typ, titel}` → korrigiert einsortieren |
| `/api/erneut` | POST | `{id}` → Foto mit Ollama neu auswerten (503 wenn Ollama aus) |
| `/bilder/<datei>` | GET | Prüf-Bild ausliefern |

## Konfiguration (`config.py`)

`OLLAMA_URL`, `MODEL`, `IMMICH_URL`, `IMMICH_API_KEY`, erlaubte Dateiendungen.

## Tests

```bash
python -m unittest discover -s tests   # 9 Unit-Tests
python tests/smoke_webapp.py           # API-Smoke inkl. Upload
```

## Datenschutz

Fotos und erkannte Daten verlassen den PC nicht. Der Immich-API-Key liegt in
`config.py` — Repo privat halten.
