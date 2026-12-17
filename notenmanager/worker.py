import argparse
import time
import uuid
from pathlib import Path

from notenmanager import config
from notenmanager import db, ocr_engine


def verarbeite_eingang(root: Path) -> dict:
    con = db.connect(root)
    s = db.load_settings(con)
    engine = s.get("ocr_engine", "tesseract")
    import hashlib
    eingang = root / "eingang"
    eingang.mkdir(parents=True, exist_ok=True)
    for f in sorted(eingang.iterdir()):
        if not f.is_file():
            continue
        if not con.execute("SELECT 1 FROM documents WHERE dateipfad=?", (f.name,)).fetchone():
            db.insert_document(con, doc_id=f.name.split("_")[0], hash=hashlib.sha256(f.read_bytes()).hexdigest(),
                               dateipfad=f.name)
    from notenmanager import core
    res = core.process_pending(root)
    return {"engine": engine, "verarbeitet": res["verarbeitet"], "fehler": res["fehler"],
            "wartend": db.count_status(db.connect(root), "eingang")}


def run(root: Path = config.DATA_ROOT, interval: float | None = None) -> None:
    root = Path(root)
    (root / "eingang").mkdir(parents=True, exist_ok=True)
    (root / "zur_pruefung").mkdir(parents=True, exist_ok=True)
    con = db.connect(root)
    db.migrate_legacy(con, root)
    print(f"Worker laeuft. Fotos in '{root / 'eingang'}' ablegen. Strg+C zum Beenden.")
    while True:
        try:
            con = db.connect(root)
            s = db.load_settings(con)
            iv = interval if interval is not None else s["intervall"]
            db.set_heartbeat(con)
            ergebnis = verarbeite_eingang(root)
            db.log_run(con, ergebnis["verarbeitet"], len(ergebnis["fehler"]), ergebnis["wartend"])
            print(f"engine={ergebnis['engine']} verarbeitet={ergebnis['verarbeitet']} "
                  f"fehler={len(ergebnis['fehler'])} wartend={ergebnis['wartend']}")

        except Exception as e:
            print(f"Worker-Fehler (laeuft weiter): {e}")
        time.sleep(iv if interval is None else interval)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--intervall", type=float, default=None)
    args = parser.parse_args()
    run(interval=args.intervall)


if __name__ == "__main__":
    main()
