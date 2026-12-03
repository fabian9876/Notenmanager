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

## Tests

```bash
python -m unittest discover -s tests
python tests/smoke_webapp.py
```

## Datenschutz

Alles läuft lokal auf deinem PC. Es werden keine Daten an externe Dienste gesendet
(außer du änderst `OLLAMA_URL` in `config.py` auf einen entfernten Server).
