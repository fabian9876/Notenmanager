import csv
import re
import shutil
from pathlib import Path

INDEX_HEADER = ["nummer", "fach", "jahr", "datum", "typ", "titel", "noten", "dateipfad", "status"]


def jahr_aus_datum(datum: str) -> str:
    return datum[:4] if re.match(r"^\d{4}", datum) else "unbekannt"


def naechste_nummer(ablage: Path, fach: str, jahr: str) -> int:
    fach_dir = Path(ablage) / fach / jahr
    if not fach_dir.is_dir():
        return 1
    nummern = []
    for p in fach_dir.iterdir():
        m = re.match(r"^(\d+)_", p.name)
        if m:
            nummern.append(int(m.group(1)))
    return max(nummern, default=0) + 1


def _sauber(text: str, fallback: str) -> str:
    text = re.sub(r"[^A-Za-z0-9äöüÄÖÜß_.-]+", "_", text).strip("_")
    return text or fallback


def dateiname(nummer: int, datum: str, typ: str, titel: str, suffix: str) -> str:
    datum_teil = _sauber(datum, "kein_datum")
    typ_teil = _sauber(typ, "Sonstiges")
    titel_teil = _sauber(titel, "titel")
    return f"{nummer:02d}_{datum_teil}_{typ_teil}_{titel_teil}{suffix}"


def index_aktualisieren(index_csv: Path, eintrag: dict, nummer: int, dateipfad: Path, status: str) -> None:
    index_csv = Path(index_csv)
    index_csv.parent.mkdir(parents=True, exist_ok=True)
    neu = not index_csv.exists()
    with open(index_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if neu:
            w.writerow(INDEX_HEADER)
        w.writerow([
            nummer,
            eintrag["fach"],
            jahr_aus_datum(eintrag["datum"]),
            eintrag["datum"],
            eintrag["typ"],
            eintrag["titel"],
            "; ".join(eintrag.get("noten", [])),
            str(dateipfad),
            status,
        ])


def entferne_aus_index(index_csv: Path, dateipfad: str) -> bool:
    index_csv = Path(index_csv)
    if not index_csv.exists():
        return False
    with open(index_csv, encoding="utf-8") as f:
        zeilen = list(csv.reader(f))
    if len(zeilen) < 2:
        return False
    header, rest = zeilen[0], zeilen[1:]
    geaendert = False
    neu = []
    for z in rest:
        if len(z) >= 8 and z[7] == dateipfad:
            geaendert = True
        else:
            neu.append(z)
    if geaendert:
        with open(index_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(neu)
    return geaendert


def in_ablage(ablage: Path, index_csv: Path, eintrag: dict, quelle: Path, status: str = "bestaetigt") -> Path:
    jahr = jahr_aus_datum(eintrag["datum"])
    ziel_dir = Path(ablage) / eintrag["fach"] / jahr
    ziel_dir.mkdir(parents=True, exist_ok=True)
    nummer = naechste_nummer(ablage, eintrag["fach"], jahr)
    ziel = ziel_dir / dateiname(nummer, eintrag["datum"], eintrag["typ"], eintrag["titel"], Path(quelle).suffix.lower())
    shutil.move(str(quelle), str(ziel))
    index_aktualisieren(index_csv, eintrag, nummer, ziel, status)
    return ziel
