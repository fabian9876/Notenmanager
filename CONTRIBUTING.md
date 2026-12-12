# Contributing to Notenmanager

Danke fürs Mitmachen! So läuft's:

## Entwicklung

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v   # alle Tests
python tests/smoke_webapp.py             # API-Smoke
python -m notenmanager.webapp             # lokal auf :6534
```

## Pull Requests

1. Fork → Branch `vibe/<thema>-<kurz>` (oder `fix/…`, `feat/…`)
2. Kleine, fokussierte Commits mit klarer Message
3. Tests grün (`python -m unittest discover -s tests`)
4. PR beschreiben: Was? Warum? Wie getestet?

## Stil

- Python: PEP 8, Typ-Hints wo sinnvoll
- Frontend: vanilla JS/CSS, keine Build-Tools nötig
- Neue Endpunkte: immer in die API-Tabelle in der README eintragen
