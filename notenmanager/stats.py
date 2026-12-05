import csv
import json
import re
from pathlib import Path

NOTEN_WERT = {
    "1+": 1.0, "1": 1.0, "1-": 1.3,
    "2+": 1.7, "2": 2.0, "2-": 2.3,
    "3+": 2.7, "3": 3.0, "3-": 3.3,
    "4+": 3.7, "4": 4.0, "4-": 4.3,
    "5+": 4.7, "5": 5.0, "5-": 5.3,
    "6": 6.0,
    "sehr gut": 1.0, "gut": 2.0, "befriedigend": 3.0,
    "ausreichend": 4.0, "mangelhaft": 5.0, "ungenügend": 6.0,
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


def uebersicht_aus_eintraege(eintraege: list) -> dict:
    faecher = {}
    for e in eintraege:
        fach = e.get("fach") or "unbekannt"
        d = faecher.setdefault(fach, {"anzahl": 0, "noten": [], "verlauf": []})
        d["anzahl"] += 1
        werte = noten_zahl(e.get("noten", ""))
        d["noten"].extend(werte)
        if e.get("datum") and werte:
            d["verlauf"].append({"datum": e["datum"], "wert": werte[0]})
    for d in faecher.values():
        noten = d.pop("noten")
        d["durchschnitt"] = round(sum(noten) / len(noten), 2) if noten else None
        d["verlauf"].sort(key=lambda x: x["datum"])
    return {"eintraege": eintraege, "faecher": faecher}


def _datei_sicher(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9äöüÄÖÜß_.-]+", "_", name).strip("_") or "unbekannt"


def uebersicht(index_csv) -> dict:
    return uebersicht_aus_eintraege(lade_index(index_csv))


def exportiere(export_dir, eintraege: list) -> Path:
    u = uebersicht_aus_eintraege(eintraege)
    d = Path(export_dir)
    (d / "faecher").mkdir(parents=True, exist_ok=True)
    gesamt_noten = []
    for e in u["eintraege"]:
        gesamt_noten.extend(noten_zahl(e.get("noten", "")))
    sensoren = {
        "gesamt": {
            "anzahl": len(u["eintraege"]),
            "durchschnitt": round(sum(gesamt_noten) / len(gesamt_noten), 2) if gesamt_noten else None,
        },
        "faecher": {
            fach: {"anzahl": info["anzahl"], "durchschnitt": info["durchschnitt"]}
            for fach, info in sorted(u["faecher"].items())
        },
    }
    (d / "sensoren.json").write_text(json.dumps(sensoren, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "alle.json").write_text(json.dumps(u["eintraege"], ensure_ascii=False, indent=2), encoding="utf-8")
    for fach, info in u["faecher"].items():
        (d / "faecher" / f"{_datei_sicher(fach)}.json").write_text(
            json.dumps({"fach": fach, **info}, ensure_ascii=False, indent=2), encoding="utf-8")
    return d
