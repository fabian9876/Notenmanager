# Notenmanager — Produktspezifikation (Pflichtenheft, vollständig)

> Version 3.0 · Dies ist die alleinige Quelle der Wahrheit. Alles im Code muss hier stehen; alles hier muss im Code sein.
> Status: **SOLL** = Kern-Feature, **KANN** = optional.

---

## 1. Vision & Werte

Fotos von Arbeiten, Hausaufgaben und Zeugnissen per Handy aufnehmen → automatisch Fach/Datum/Note erkennen → pro Fach/Jahr ablegen → Übersicht mit Durchschnitten.

**Leitwerte:** 100 % lokal (Fotos verlassen nie das eigene Netzwerk außer bei selbst angebundenem Immich/Ollama), Open Source (MIT), Self-Host gratis, verwaltete Cloud als Abo, Apple-HIG-UI, DE/EN.

---

## 2. Anmeldung & Sicherheit (SOLL)

| # | Anforderung | Umsetzung |
|---|---|---|
| 2.1 | Login mit **Benutzername + Passwort** (kein Link) | `GET /login` + `POST /api/login` |
| 2.2 | Passwort nur als **PBKDF2-Hash** (200k Runden, Salt) | `db.hash_password/verify_password` |
| 2.3 | Session-Cookie `nm_session`: HttpOnly, SameSite=Strict, 30 Tage, `Secure` bei HTTPS | webapp |
| 2.4 | Rate-Limit Login: 5 Versuche/Min/IP → 429 | webapp `_login_hits` |
| 2.5 | Ohne Login: Seiten → Redirect `/login`, API → 401; `/api/status` + `/api/login` + statische Assets frei (Healthcheck) | Gate-Middleware |
| 2.6 | Passwort änderbar in Einstellungen; rotiert Session-Token (alle Sessions ungültig) | `POST /api/passwort` |
| 2.7 | Kein Admin vorhanden → /login zeigt „Zugang anlegen" (öffentlich bis erster Admin existiert, danach nur mit Session); alternativ NM_ADMIN_USER/NM_ADMIN_PASSWORD in .env | create_app |
| 2.8 | Secrets (Immich-Key) **verschlüsselt at rest** (Fernet, Key aus session_token via PBKDF2) | `db.encrypt_secret` |
| 2.9 | `admin_hash`/`session_token` nie per API ausliefern | `masked_settings` |
| 2.11 | Lokal-Modus hostseitig hart: `deploy/lokal-only.sh` blockiert Port auf tailscale0 (Docker publisht hostseitig) |
| 2.10 | Pfade gegen Directory-Traversal geschützt; Uploads per SHA256 dedupliziert | webapp `_dateien_loeschen`, core |

---

## 3. Datenmodell (SOLL)

SQLite (`data/noten.db`, WAL), Tabellen:

- **documents**: id, hash, dateipfad, status (`eingang`/`pruefung`/`ablage`/`fehler`), fach, datum (ISO), typ, titel, noten, rohtext, engine, fehler, attempts, arbeit_id, created_at, updated_at
- **arbeiten**: id, fach, datum, typ, titel, noten, created_at
- **settings**: key/value (engine, urls, faecher, admin_user, admin_hash, session_token, mode, language, license_key, onboarding_done …)
- **worker_heartbeat**: id=1, ts

Dateisystem: `data/eingang/` (Roh), `data/zur_pruefung/` (Preview-JPGs), `data/Notenmanager/<Fach>/<Jahr>/NN_…` (Ablage), `data/export/` (index.csv, export.csv, sensoren.json), `data/immich_state.json`.

---

## 4. Kern-Workflow (SOLL)

1. **Upload:** Web (Button/Dropzone/Multi), `/data/eingang` (Watcher), Android-App, Immich-Sync → `core.handle_upload` (atomar, Duplikat-Skip)
2. **Worker:** eigener Prozess, Intervall aus Settings, claimt `eingang` atomar, 3× Retry, Heartbeat, Status-Log ins Terminal
3. **OCR-Engines (wählbar):** `off` (manuell, Default), `tesseract` (optional, nicht im Default-Image, nachladbar via ⚙), `immich` (ML-OCR), `ollama` (Vision)
4. **Formate:** JPG, HEIC/HEIF, PNG, WebP, TIFF, BMP, GIF, PDF; HEIC via pillow-heif; Platzhalter mit Dateiname+Farbe wenn nicht konvertierbar
5. **Prüfung:** pro Foto Felder (Fach/Datum/Typ/Titel/Note) editierbar, Noten-Fallback der Arbeit, „✔ Übernehmen“ einzeln, „💾 Alle speichern" (sticky), „↻ Neu erkennen“, 🗑 (löscht Datei+DB+leere Arbeit), Lightbox per Tap
6. **Ablage:** `Notenmanager/<Fach>/<Jahr>/NN_<datum>_<typ>_<titel>.<ext>` + `index.csv`; Immich-Alben `Noten – <Fach>`
7. **Exporte:** `export/export.csv`, `export/sensoren.json` (Ø pro Fach für Home Assistant)

---

## 5. Ansichten (SOLL)

| Ansicht | Inhalt |
|---|---|
| **Arbeiten** (`/`) | Upload-Karte, Fach-Ordner mit Karten (Thumbnail/Datum/Typ/Fotoanzahl/Ø), 🗑 pro Karte, ＋-Popup (neue Arbeit) |
| **Arbeit-Detail** (`/arbeiten/<id>`) | Header-Card + ✏️, Dropzone, Foto-Karten mit Feldern + Aktionen, ＋-Popup (Fotos/Notiz/Bearbeiten), sticky Save-Bar |
| **Übersicht** (`/uebersicht`) | Fach-Chips-Filter, Suche, Typ-Filter, Verlauf-Chart, Tabelle pro Fach, CSV-Download, 🗑 pro Eintrag |
| **Einstellungen** (`/einstellungen`) | Sprache (DE/EN), Modus (lokal/cloud + Warnung), Engine + Tesseract-Nachladen, Ollama/Immich, Intervall, Fächer-Chips, Verbindungstest, Lizenz-Key, Update + Verfügbarkeits-Punkt, „Angemeldet als“, Passwort ändern, Abmelden, Alle Daten löschen |
| **About** (`/about`) | bilingual: Beschreibung, Version/Plan, Features, Sicherheit, Pläne-Vergleich (Lokal gratis vs Cloud-Abo), Lizenz |
| **Setup-Wizard** | 6 Schritte: Willkommen+Sprache, Modus lokal/cloud, Engine, Dienste, Fächer, Fertig |
| **Login** (`/login`) | Benutzername/Passwort-Kachel |

UI-Prinzipien (Apple HIG): transluzente Blur-Nav mit Large Title, Inset-Grouped-Karten, 44-pt-Controls, schwebende iOS-Tab-Bar, Bottom-Sheet-Modals, FAB, Dark Mode (`prefers-color-scheme`), Feder-Animationen, `prefers-reduced-motion`, Focus-Ringe, PWA installierbar.

---

## 6. API (SOLL, Auszug)

`GET /api/status` · `GET/POST /api/arbeiten`, `GET/DELETE /api/arbeiten/<id>` · `POST /api/arbeiten/<id>/fotos` · `POST /api/arbeiten/<id>/notiz` · `POST /api/upload` · `GET /api/uebersicht` · `POST /api/dokumente/<id>/uebernehmen|erneut|felder` · `DELETE /api/dokumente/<id>` · `GET /api/export.csv` · `GET/POST /api/einstellungen` · `GET /api/einstellungen/test` · `POST /api/login` · `POST /api/passwort` · `GET /api/logout` · `GET/POST /api/lizenz` · `GET /api/update/check` · `POST /api/update` · `POST /api/tesseract/install` · `DELETE /api/daten` · Medien: `/bilder/<f>`, `/media/<f>` (nie gecacht)

---

## 7. Business-Modell (KANN)

- **Lokal/Self-Host:** 0 €, MIT, kein Key (Default-Plan `selfhosted`)
- **Cloud:** monatliches Abo, verwalteter Server (TLS/Backups/Updates), signierter Lizenz-Key (HMAC, `notenmanager/license.py`), Key in ⚙ eintragen → Plan `cloud`; Betreiber-Doku: `docs/CLOUD.md`; Zahlung extern (Stripe o.ä.)

---

## 8. Betrieb & Deployment (SOLL)

- Docker Compose, Image **ohne Tesseract** default (`ARG INSTALL_TESSERACT=0`), non-root uid 1000, `DOCKER_GID` für Self-Update via docker.sock, Healthcheck auf `/api/status`, `NM_DATA_DIR=/data` Volume
- Pi: systemd-Unit (`deploy/pi-notenmanager.service`), Autostart, `.env` mit DOCKER_GID
- Self-Update im Container: `git fetch` + `reset --hard origin/main` + compose up (mit Log), Verfügbarkeits-Check alle 60 s
- Android-App (`android-app/`): Auto-Upload/Sync via WorkManager + BootReceiver
- Tests: `make test` (20 Unit) + Smoke + E2E; CI: `.github/workflows/ci.yml`

---

## 9. Roadmap (KANN)

Mehrere Benutzer/Rollen · verschlüsselte Backups (age) · iOS-App · Mehrsprachigkeit (weitere Sprachen) · Tagging · geteilte Alben

---

## 10. Nicht-Ziele

Keine Mehrbenutzer-Verwaltung, kein Cloud-Speicher der Fotos, kein Training auf Nutzerdaten, kein SaaS-Account-System im Self-Host.
