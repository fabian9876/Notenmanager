import csv
import re
import shutil
from pathlib import Path

from notenmanager import db


def _sauber(text: str) -> str:
    text = re.sub(r"[^A-Za-z0-9äöüÄÖÜß_.-]+", "_", text or "unbekannt")
    return text.strip("_") or "unbekannt"


def naechste_nummer(con, fach: str, jahr: str) -> int:
    row = con.execute(
        "SELECT COUNT(*) c FROM documents WHERE status='ablage' AND fach=? AND dateipfad LIKE ?",
        (fach, f"%/{jahr}/%")).fetchone()
    return row["c"] + 1


def dateiname(eintrag: dict, nummer: int, suffix: str) -> str:
    datum = eintrag.get("datum") or "unbekannt"
    return f"{nummer:02d}_{datum}_{_sauber(eintrag.get('typ'))}_{_sauber(eintrag.get('titel'))}{suffix}"


def in_ablage(con, ablage: Path, eintrag: dict, quelle: Path, doc_id: str) -> Path:
    ablage = Path(ablage)
    ablage.mkdir(parents=True, exist_ok=True)
    fach = eintrag.get("fach") or "unbekannt"
    jahr = (eintrag.get("datum") or "")[:4] or "unbekannt"
    nummer = naechste_nummer(con, fach, jahr)
    ziel = ablage / _sauber(fach) / jahr / dateiname(eintrag, nummer, Path(quelle).suffix.lower())
    ziel.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(quelle), str(ziel))
    db.mark_ablage(con, doc_id, str(ziel.relative_to(ablage.parent)), eintrag)
    export_index_csv(con, ablage / "index.csv")
    return ziel


INDEX_HEADER = ["nummer", "fach", "jahr", "datum", "typ", "titel", "noten", "dateipfad", "status"]


def export_index_csv(con, path: Path) -> None:
    rows = db.alle_ablage_rows(con)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(INDEX_HEADER)
        for i, r in enumerate(rows, 1):
            jahr = (r["datum"] or "")[:4] or "unbekannt"
            w.writerow([i, r["fach"], jahr, r["datum"], r["typ"], r["titel"],
                        r["noten"], r["dateipfad"], "eingetragen"])
