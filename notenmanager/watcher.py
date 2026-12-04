import argparse
import json
import threading
import time
import uuid
from pathlib import Path

import config
from notenmanager import immich_client, ocr_engine, ollama_client, settings_store


def _neue_id() -> str:
    return uuid.uuid4().hex[:12]


_lock = threading.Lock()


def verarbeite_eingang(root: Path = config.DATA_ROOT) -> dict:
    with _lock:
        return _verarbeite_eingang(root)


def _verarbeite_eingang(root: Path) -> dict:
    s = settings_store.load()
    ollama_url, model = s["ollama_url"], s["model"]
    eingang = root / "eingang"
    pruefung = root / "zur_pruefung"
    eingang.mkdir(parents=True, exist_ok=True)
    pruefung.mkdir(parents=True, exist_ok=True)

    try:
        immich = immich_client.sync(s["immich_url"], s["immich_api_key"],
                                    root / "immich_state.json", eingang, config.ERLAUBTE_ENDUNGEN)
    except Exception as e:
        immich = {"aktiv": False, "neu": 0, "fehler": f"Immich-Sync fehlgeschlagen: {e}"}

    engine = s.get("ocr_engine", "ollama")
    ollama_ok = ollama_client.ist_erreichbar(ollama_url)

    def _warteliste():
        return [p.name for p in sorted(eingang.iterdir()) if p.suffix.lower() in config.ERLAUBTE_ENDUNGEN]

    if engine == "ollama" and not ollama_ok:
        return {"ollama_erreichbar": False, "engine": engine, "verarbeitet": 0,
                "wartend": _warteliste(), "fehler": [], "immich": immich}

    if engine == "tesseract" and not ocr_engine.ist_verfuegbar():
        return {"ollama_erreichbar": ollama_ok, "engine": engine, "verarbeitet": 0,
                "wartend": _warteliste(),
                "fehler": [{"datei": "-", "fehler": "tesseract nicht im Container installiert (Image neu bauen)"}],
                "immich": immich}

    verarbeitet, fehler, wartend = 0, [], []
    for datei in sorted(eingang.iterdir()):
        if datei.suffix.lower() not in config.ERLAUBTE_ENDUNGEN or not datei.exists():
            continue
        try:
            if engine == "tesseract":
                eintrag = ocr_engine.extrahiere_eintrag(ocr_engine.datei_text(datei), config.TYPEN,
                                                        faecher=s.get("faecher"))
            elif datei.suffix.lower() == ".pdf":
                raise RuntimeError("PDF wird nur mit OCR-Engine 'tesseract' unterstützt")
            else:
                roh = ollama_client.bild_auswerten(datei, ollama_url, model)
                eintrag = ollama_client.normalisiere_eintrag(roh, config.TYPEN)
            eintrag["id"] = _neue_id()
            eintrag["datei"] = f"{eintrag['id']}.jpg"
            if datei.suffix.lower() == ".jpg":
                datei.rename(pruefung / eintrag["datei"])
            else:
                ocr_engine.preview_jpg(datei, pruefung / eintrag["datei"])
                datei.unlink()
            (pruefung / f"{eintrag['id']}.json").write_text(
                json.dumps(eintrag, ensure_ascii=False, indent=2), encoding="utf-8")
            verarbeitet += 1
        except Exception as e:
            fehler.append({"datei": datei.name, "fehler": str(e)})
            wartend.append(datei.name)
    return {"ollama_erreichbar": ollama_ok, "engine": engine, "verarbeitet": verarbeitet,
            "wartend": wartend, "fehler": fehler, "immich": immich}


def watch(interval: float | None = None, root: Path = config.DATA_ROOT) -> None:
    print(f"Watcher laeuft. Fotos in '{root / 'eingang'}' ablegen. Strg+C zum Beenden.")
    while True:
        iv = interval if interval is not None else settings_store.load().get("intervall", 10)
        try:
            ergebnis = verarbeite_eingang(root)
            (root / "watcher_status.json").write_text(
                json.dumps(ergebnis, ensure_ascii=False), encoding="utf-8")
            print(f"engine={ergebnis.get('engine')} verarbeitet={ergebnis['verarbeitet']} "
                  f"fehler={len(ergebnis['fehler'])} wartend={len(ergebnis['wartend'])}")
        except Exception as e:
            print(f"Watcher-Fehler (laeuft weiter): {e}")
        time.sleep(iv)


def main() -> None:
    parser = argparse.ArgumentParser(description="Notenmanager Watcher")
    parser.add_argument("--einmal", action="store_true", help="Eingangsordner einmalig verarbeiten")
    parser.add_argument("--intervall", type=float, default=None, help="Polling-Intervall in Sekunden (Standard: aus Einstellungen)")
    args = parser.parse_args()
    if args.einmal:
        print(json.dumps(verarbeite_eingang(), ensure_ascii=False, indent=2))
    else:
        watch(args.intervall)


if __name__ == "__main__":
    main()
