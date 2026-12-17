# Notenmanager Cloud — Betreiber-Doku

Zwei Modelle, ein Code (MIT Open Source):

| | 🏠 Lokal / Self-Host | ☁️ Notenmanager Cloud |
|---|---|---|
| Preis | 0 € dauerhaft | monatliches Abo |
| Betrieb | du selbst (Docker, PC/Pi) | wir (verwalteter Server) |
| TLS/Backups/Updates | selbst | inklusive |
| Lizenz | keine nötig | signierter Key |

## Self-Host (gratis)

Siehe README „Schnellstart". Default-Plan im Produkt: `selfhosted`.

## Cloud betreiben (Abo-Kunden)

1. Server mit Docker + Reverse Proxy (Caddy/Nginx) mit TLS (Let's Encrypt)
2. Container starten wie im README, zusätzlich:
   ```bash
   export LICENSE_SECRET=<langes-zufälliges-secret>   # HMAC-Secret für Lizenz-Keys
   docker compose up -d
   ```
3. Lizenz-Keys signieren (z. B. nach Zahlungseingang):
   ```python
   from notenmanager import license
   print(license.make_cloud_license("kunde-42", days=31))
   ```
   Key an den Kunden geben — der trägt ihn in ⚙ Einstellungen unter „Lizenz-Key" ein.
4. Produkt prüft den Key gegen `LICENSE_SECRET` (HMAC-SHA256, Ablaufdatum im Token), Plan
   erscheint in `/api/status` und auf der About-Seite.

## Zahlung

Stripe o. ä. extern anbinden; bei Zahlungseingang Key generieren (siehe oben),
bei Kündigung Key ablaufen lassen (`exp` im Token).
