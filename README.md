# Notenmanager

Fotos von Noten, Zeugnissen und Arbeiten automatisch per KI (Ollama, lokal) erkennen,
nummeriert nach Fach/Jahr/Datum in Ordner einsortieren — und per Swipe-App (Tinder-Stil)
kontrollieren: rechts = richtig, links = korrigieren.

## Aufbau

```
eingang/          ← Fotos hier reinwerfen (Warteschlange, auch wenn Ollama aus ist)
zur_pruefung/     ← von der KI ausgewertete Karten, warten auf deinen Swipe
Notenmanager/     ← finale Ablage: <Fach>/<Jahr>/NN_Datum_Typ_Titel.ext + index.csv
```

## Voraussetzungen

- Python 3.10+
- `pip install -r requirements.txt`
- Ollama mit Vision-Modell, z. B. `ollama pull qwen2.5vl` (Modellname in `config.py` anpassbar)

## Nutzung

1. **Watcher starten** (verarbeitet den Eingang, sobald Ollama erreichbar ist):
   ```bash
   python -m notenmanager.watcher            # dauerhaft laufen lassen
   python -m notenmanager.watcher --einmal   # einmalig durchlaufen
   ```
   Ist Ollama gerade aus, bleiben die Fotos in `eingang/` liegen und werden beim
   nächsten Lauf automatisch abgeholt.

2. **Swipe-App starten**:
   ```bash
   python -m notenmanager.webapp
   ```
   Dann im Browser öffnen: `http://localhost:5000` — am Handy im selben WLAN über
   die IP deines PCs, z. B. `http://192.168.1.20:5000`.

3. **Prüfen**: Karte nach rechts swipen (oder Button) = richtig einsortieren.
   Links swipen = Fach/Datum/Typ/Titel korrigieren und dann einsortieren.
   "KI erneut" wertet das Foto noch einmal aus (braucht laufendes Ollama).

## Fotos einspeisen

Drei Wege, Fotos in die Warteschlange (`eingang/`) zu bekommen:

1. **Web-App:** oben „Fotos hochladen" — mehrere Bilder/PDFs auf einmal (POST `/api/upload`)
2. **Android-App:** Auto-Sync aus der Galerie (siehe unten)
3. **Immich:** in `config.py` `IMMICH_URL` (z. B. `http://192.168.1.20:2283`) und
   `IMMICH_API_KEY` eintragen (Immich → Einstellungen → API-Schlüssel). Der Watcher
   zieht dann bei jedem Lauf neue Bilder automatisch von Immich in `eingang/`
   (Fortschritt wird in `immich_state.json` gespeichert).

## Android-App (`android-app/`)

Die App holt neue Fotos automatisch aus der Galerie (Kamera) und lädt sie im WLAN
auf den PC hoch (`POST /api/upload` → landet in `eingang/`). Prüfung per Swipe direkt
in der App: rechts = richtig, links = korrigieren.

- **Server-IP** in der App eintragen (PC im selben WLAN, z. B. `http://192.168.1.20:5000`)
- Auto-Sync: WorkManager alle 15 Min., nur im WLAN; erster Lauf sichert Fotos der letzten 24 h
- Build: Android Studio öffnen → `android-app/` als Projekt → Run (APK/Sideload)

Hinweise: `usesCleartextTraffic` ist an, weil die Verbindung lokal per HTTP läuft.
Hintergrund-Sync hängt von den Android-Energiespar-Einstellungen ab (App ggf. von
 der Optimierung ausnehmen).

## Tests

```bash
python -m unittest discover -s tests
python tests/smoke_webapp.py
```

## Datenschutz

Alles läuft lokal auf deinem PC. Es werden keine Daten an externe Dienste gesendet
(außer du änderst `OLLAMA_URL` in `config.py` auf einen entfernten Server).
