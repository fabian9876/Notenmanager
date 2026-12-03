import argparse
import json
import time
import uuid
from pathlib import Path

import config
from notenmanager import immich_client, ollama_client, sorter


def _neue_id() -> str:
    return uuid.uuid4().hex[:12]


def verarbeite_eingang(root: Path = config.PROJECT_ROOT,
                        ollama_url: str = config.OLLAMA_URL,
                        model: str = config.MODEL) -> dict:
    eingang = root / "eingang"
    pruefung = root / "zur_pruefung"
    eingang.mkdir(parents=True, exist_ok=True)
    pruefung.mkdir(parents=True, exist_ok=True)

    immich = immich_client.sync(config.IMMICH_URL, config.IMMICH_API_KEY,
                                root / "immich_state.json", eingang, config.ERLAUBTE_ENDUNGEN)

    if not ollama_client.ist_erreichbar(ollama_url):
        verbleibend = [p.name for p in sorted(eingang.iterdir()) if p.suffix.lower() in config.ERLAUBTE_ENDUNGEN]
        return {"ollama_erreichbar": False, "verarbeitet": 0, "wartend": verbleibend, "fehler": [], "immich": immich}

    verarbeitet, fehler, wartend = 0, [], []
    for datei in sorted(eingang.iterdir()):
        if datei.suffix.lower() not in config.ERLAUBTE_ENDUNGEN:
            continue
        try:
            roh = ollama_client.bild_auswerten(datei, ollama_url, model)
            eintrag = ollama_client.normalisiere_eintrag(roh, config.TYPEN)
            eintrag["id"] = _neue_id()
            eintrag["datei"] = f"{eintrag['id']}{datei.suffix.lower()}"
            (pruefung / f"{eintrag['id']}.json").write_text(
                json.dumps(eintrag, ensure_ascii=False, indent=2), encoding="utf-8")
            datei.rename(pruefung / eintrag["datei"])
            verarbeitet += 1
        except Exception as e:
            fehler.append({"datei": datei.name, "fehler": str(e)})
            wartend.append(datei.name)
    return {"ollama_erreichbar": True, "verarbeitet": verarbeitet, "wartend": wartend, "fehler": fehler, "immich": immich}


def watch(interval: float = 10.0, root: Path = config.PROJECT_ROOT) -> None:
    print(f"Watcher laeuft (Intervall {interval}s). Fotos in '{root / 'eingang'}' ablegen. Strg+C zum Beenden.")
    while True:
        ergebnis = verarbeite_eingang(root)
        if ergebnis["ollama_erreichbar"]:
            print(f"verarbeitet={ergebnis['verarbeitet']} fehler={len(ergebnis['fehler'])} wartend={len(ergebnis['wartend'])}")
        else:
            print(f"Ollama nicht erreichbar - {len(ergebnis['wartend'])} Foto(s) warten in der Eingangsbox.")
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Notenmanager Watcher")
    parser.add_argument("--einmal", action="store_true", help="Eingangsordner einmalig verarbeiten")
    parser.add_argument("--intervall", type=float, default=10.0, help="Polling-Intervall in Sekunden")
    args = parser.parse_args()
    if args.einmal:
        print(json.dumps(verarbeite_eingang(), ensure_ascii=False, indent=2))
    else:
        watch(args.intervall)


if __name__ == "__main__":
    main()
