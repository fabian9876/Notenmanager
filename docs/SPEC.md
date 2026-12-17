# Notenmanager — Produktspezifikation (Pflichtenheft)

> Version 3.0 · Quelle der Wahrheit für alle Features. Status: **SOLL** = Kern, **KANN** = optional.

## 1. Vision

Fotos von Arbeiten, Hausaufgaben und Zeugnissen per Handy fotografieren → automatisch Fach/Datum/Note erkennen → pro Fach sortiert ablegen → Übersicht mit Durchschnitten. **100 % lokal**, Open Source (MIT), optional verwaltete Cloud (Abo).

## 2. Anmeldung & Sicherheit (SOLL)

| # | Anforderung | Status |
|---|---|---|
| 2.1 | **Login mit Benutzername + Passwort** (nicht Link!) | umgebaut in v3.0 |
| 2.2 | Passwort als PBKDF2-Hash gespeichert, nie im Klartext | ✔ |
| 2.3 | Session-Cookie: HttpOnly, SameSite=Strict, 30 Tage, Secure bei HTTPS | ✔ |
| 2.4 | Rate-Limit am Login (5/Min/IP → 429) | ✔ |
| 2.5 | Ohne Login: Login-Seite, API → 401 | ✔ |
| 2.6 | Passwort änderbar in Einstellungen | ✔ |
| 2.7 | Secrets (Immich-Key) verschlüsselt at rest (Fernet) | ✔ |
| 2.8 | Healthcheck (`/api/status`) ohne Login | ✔ |

## 3. Kern-Workflow (SOLL)

1. Fotos hochladen (Web-Upload, Dropzone, `/data/eingang`, Android-App, Immich-Sync)
2. Worker claimt atomar, 3× Retry, Heartbeat, Duplikat-Erkennung (SHA256)
3. OCR: Engine wählbar — **manuell (Default)**, Tesseract (optional nachladbar), Immich ML, Ollama
4. Prüfung am Handy: Felder pro Foto, Noten-Fallback der Arbeit, „✔ Übernehmen", „Alle speichern", Lightbox
5. Ablage: `Notenmanager/<Fach>/<Jahr>/NN_…` + `index.csv` + `export/` (CSV, sensoren.json für HA)
6. Immich-Alben pro Fach (`Noten – <Fach>`)

Formate: JPG, HEIC/HEIF, PNG, WebP, TIFF, BMP, GIF, PDF.

## 4. Ansichten (SOLL)

- **Arbeiten:** Fach-Ordner, Karten mit Thumbnail/Ø, 🗑 löscht komplett (Dateien + DB)
- **Arbeit-Detail:** Header-Card, ＋-Popup (Fotos/Notiz/Bearbeiten), Dropzone, sticky Save-Bar
- **Übersicht:** Fachgruppen, Suche/Filter, Verlauf-Chart, CSV-Export, Löschen
- **Einstellungen:** Sprache (DE/EN), Modus lokal/cloud, Engine, Dienste, Fächer-Chips, Intervall, Update, Abmelden, Passwort ändern, Alle Daten löschen, Tesseract nachladen, Lizenz-Key
- **About:** bilingual, Version, Pläne (Lokal gratis vs Cloud-Abo), Sicherheit, Lizenz
- **Setup-Wizard:** 6 Schritte (Sprache, Modus, Engine, Dienste, Fächer, Fertig) + **Erst-Anmeldung (Benutzername/Passwort anlegen)**

## 5. Business-Modell (KANN)

- Self-Host gratis (MIT) · Cloud = monatliches Abo mit signiertem Lizenz-Key (`notenmanager/license.py`, `docs/CLOUD.md`)
- Zahlung extern (Stripe o.ä.), Key bei Zahlung generieren

## 6. Technik (SOLL)

- Python 3.12, Flask/Waitress, SQLite (WAL), eigener Worker-Prozess im Container
- Frontend: statische SPA (vanilla JS), PWA (Manifest, SW, Icons), Dark Mode, HIG-Design
- Docker: `INSTALL_TESSERACT=0` default, Healthcheck, non-root (uid 1000) + DOCKER_GID für Self-Update
- Tests: 20 Unit + Smoke + E2E (`make test`)

## 7. Nicht-Ziele

Keine Mehrbenutzer-Verwaltung, keine Cloud-Speicher der Fotos, kein KI-Training auf Nutzerdaten.
