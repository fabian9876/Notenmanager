# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| 2.4.x | ✅ |
| < 2.4 | ❌ |

## Reporting a Vulnerability

Bitte **nicht** öffentlich als Issue melden. Schreib stattdessen eine E-Mail an den Maintainer (siehe GitHub-Profil) oder nutze GitHubs "Report a vulnerability" (Private Vulnerability Reporting) für dieses Repo.

Du bekommst innerhalb von 72 h eine Rückmeldung.

## Bekannte Architektur-Entscheidungen

- Login über geheime URL + HttpOnly/SameSite=Strict-Cookie (konstant-zeitlicher Vergleich)
- Ohne gültiges Cookie: API → 401, Seiten → getarnte 404
- Alle Daten bleiben lokal im Container (`data/`, gitignored); Secrets nie im Repo
- Datei-Uploads: Hash-basierte Duplikaterkennung, Pfade werden gegen Directory-Traversal geprüft
