"""Kern-Pipeline des Notenmanagers — bewusst simpel:

    upload -> eingang (DB) -> worker/OCR -> pruefung -> bearbeiten -> uebernehmen -> ablage

Alles andere (Übersicht, Settings, Setup, Exporte, HA) baut auf diesen Funktionen auf.
"""
import hashlib
import uuid
from pathlib import Path

from notenmanager import config
from notenmanager import db, ocr_engine, sorter


def handle_upload(root: Path, arbeit_id: str, filename: str, data: bytes) -> dict:
    """Speichert eine Datei im Eingang und legt den DB-Eintrag an. Duplikate per Hash."""
    root = Path(root)
    suffix = Path(filename).suffix.lower()
    if suffix not in config.ERLAUBTE_ENDUNGEN:
        return {"ok": False, "fehler": "Dateityp nicht erlaubt"}
    h = hashlib.sha256(data).hexdigest()
    con = db.connect(root)
    if db.hash_exists(con, h):
        return {"ok": False, "duplikat": True, "fehler": "schon hochgeladen"}
    name = f"{uuid.uuid4().hex[:8]}_{Path(filename).name}"
    eingang = root / "eingang"
    eingang.mkdir(parents=True, exist_ok=True)
    (eingang / name).write_bytes(data)
    doc_id = name.split("_")[0]
    db.insert_document(con, doc_id=doc_id, hash=h, dateipfad=name, arbeit_id=arbeit_id)
    return {"ok": True, "datei": name, "doc_id": doc_id}


def process_pending(root: Path) -> dict:
    """Worker-Schritt: alle wartenden Eingänge per OCR analysieren und zur Prüfung legen."""
    root = Path(root)
    con = db.connect(root)
    s = db.load_settings(con)
    processed, errors = 0, []
    for doc in db.claim_eingang(con):
        datei = root / "eingang" / doc["dateipfad"]
        try:
            if not datei.exists():
                raise FileNotFoundError("Datei nicht mehr im Eingang")
            if s.get("ocr_engine") == "off":
                arbeit = db.get_arbeit(con, doc["arbeit_id"])
                eintrag = {"fach": arbeit["fach"] if arbeit else "", "datum": arbeit["datum"] if arbeit else "",
                           "typ": arbeit["typ"] if arbeit else "", "titel": arbeit["titel"] if arbeit else "",
                           "noten": [], "rohtext": ""}
            else:
                eintrag = ocr_engine.analysiere_datei(datei, s, config.TYPEN)
            eintrag["id"] = doc["id"]
            eintrag["datei"] = f"{doc['id']}.jpg"
            pruefung = root / "zur_pruefung"
            pruefung.mkdir(parents=True, exist_ok=True)
            if datei.suffix.lower() == ".jpg":
                datei.rename(pruefung / eintrag["datei"])
            else:
                ocr_engine.preview_jpg(datei, pruefung / eintrag["datei"])
                datei.unlink()
            db.finish_document(con, doc["id"], eintrag, s.get("ocr_engine", ""))
            processed += 1
        except Exception as e:
            db.fail_document(con, doc["id"], str(e))
            errors.append({"datei": doc["dateipfad"], "fehler": str(e)})
    return {"verarbeitet": processed, "fehler": errors}


def confirm(root: Path, doc_id: str) -> Path:
    """Übernimmt ein geprüftes Dokument in die Ablage (Ordner pro Fach/Jahr)."""
    root = Path(root)
    con = db.connect(root)
    row = db.get_document(con, doc_id)
    if not row or row["status"] != "pruefung":
        raise ValueError("Dokument nicht in Prüfung")
    quelle = root / "zur_pruefung" / row["dateipfad"]
    noten = [n for n in row["noten"].split(";") if n]
    if not noten and row["arbeit_id"]:
        arbeit = db.get_arbeit(con, row["arbeit_id"])
        if arbeit and arbeit["noten"]:
            noten = [n for n in arbeit["noten"].split(";") if n]
    eintrag = {"fach": row["fach"], "datum": row["datum"], "typ": row["typ"], "titel": row["titel"],
               "noten": noten}
    return sorter.in_ablage(con, root / "Notenmanager", eintrag, quelle, doc_id)


def manual_note(root: Path, arbeit_id: str, titel: str, noten, fach="", datum="") -> Path:
    """Trägt eine Notiz manuell ein und sortiert sie sofort in die Ablage."""
    import tempfile
    from notenmanager import ollama_client
    root = Path(root)
    con = db.connect(root)
    a = db.get_arbeit(con, arbeit_id)
    if not a:
        raise ValueError("Arbeit nicht gefunden")
    if isinstance(noten, str):
        noten = [n.strip() for n in noten.split(",") if n.strip()]
    eintrag = ollama_client.normalisiere_eintrag(
        {"fach": fach or a["fach"], "datum": datum or a["datum"], "typ": a["typ"] or "Notiz",
         "titel": titel or "Notiz", "noten": noten}, config.TYPEN)
    eintrag["datum"] = ollama_client.normalisiere_datum(eintrag["datum"])
    doc_id = uuid.uuid4().hex[:12]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, dir=root, encoding="utf-8") as tf:
        tf.write(f"{eintrag['titel']}\nFach: {eintrag['fach']}\nDatum: {eintrag['datum'] or 'unbekannt'}\n"
                 f"Typ: {eintrag['typ']}\nNoten: {', '.join(eintrag['noten']) or '-'}\n(manuell eingetragen)\n")
        tmp = Path(tf.name)
    db.insert_document(con, doc_id=doc_id, hash=None, dateipfad=tmp.name,
                       status="wird_verarbeitet", arbeit_id=arbeit_id)
    return sorter.in_ablage(con, root / "Notenmanager", eintrag, tmp, doc_id)
