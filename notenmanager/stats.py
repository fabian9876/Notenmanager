import csv
from pathlib import Path

NOTEN_WERT = {
    "1+": 1.0, "1": 1.0, "1-": 1.3,
    "2+": 1.7, "2": 2.0, "2-": 2.3,
    "3+": 2.7, "3": 3.0, "3-": 3.3,
    "4+": 3.7, "4": 4.0, "4-": 4.3,
    "5+": 4.7, "5": 5.0, "5-": 5.3,
    "6": 6.0,
}


def lade_index(index_csv) -> list:
    p = Path(index_csv)
    if not p.exists():
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def noten_zahl(noten_str) -> list:
    werte = []
    for teil in str(noten_str or "").split(";"):
        teil = teil.strip()
        if teil in NOTEN_WERT:
            werte.append(NOTEN_WERT[teil])
    return werte


def uebersicht(index_csv) -> dict:
    eintraege = lade_index(index_csv)
    faecher = {}
    for e in eintraege:
        fach = e.get("fach") or "unbekannt"
        d = faecher.setdefault(fach, {"anzahl": 0, "noten": []})
        d["anzahl"] += 1
        d["noten"].extend(noten_zahl(e.get("noten", "")))
    for d in faecher.values():
        noten = d.pop("noten")
        d["durchschnitt"] = round(sum(noten) / len(noten), 2) if noten else None
    return {"eintraege": eintraege, "faecher": faecher}
