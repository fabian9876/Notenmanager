import csv
import hashlib
import io
import json
import tempfile
import uuid
from pathlib import Path

import config
from flask import Flask, Response, jsonify, request, send_from_directory, send_file
from werkzeug.utils import secure_filename
from notenmanager import __version__, db, immich_client, ocr_engine, ollama_client, sorter, stats


def create_app(data_root: Path = config.DATA_ROOT) -> Flask:
    data_root = Path(data_root)
    static_dir = config.PROJECT_ROOT / "static"
    app = Flask(__name__, static_folder=str(static_dir), static_url_path="/static")

    eingang = data_root / "eingang"
    pruefung = data_root / "zur_pruefung"
    ablage = data_root / "Notenmanager"
    for d in (eingang, pruefung, ablage):
        d.mkdir(parents=True, exist_ok=True)

    con = db.connect(data_root)
    db.migrate_legacy(con, data_root)

    def _write_exports():
        rows = db.alle_ablage_rows(con)
        stats.exportiere(data_root / "export", rows)

    def _doc_dict(row):
        d = dict(row)
        d["noten"] = [n for n in d["noten"].split(";") if n]
        return d

    @app.get("/")
    @app.get("/pruefen")
    @app.get("/uebersicht")
    @app.get("/einstellungen")
    def spa():
        return send_file(static_dir / "index.html")

    @app.get("/api/status")
    def status():
        s = db.load_settings(con)
        engine = s.get("ocr_engine", "ollama")
        return jsonify({
            "version": __version__,
            "engine": engine,
            "ocr_bereit": ocr_engine.ist_verfuegbar() if engine == "tesseract" else None,
            "ollama_erreichbar": ollama_client.ist_erreichbar(s["ollama_url"]),
            "worker_alive": db.worker_alive(con),
            "worker_last_run": db.last_run(con),
            "offen": db.count_status(con, "pruefung"),
            "wartend_im_eingang": db.count_status(con, "eingang"),
            "fehler_gesamt": db.count_status(con, "fehler"),
            "watcher_fehler": db.recent_fehler(con),
        })

    @app.get("/api/naechster")
    def naechster():
        row = db.naechstes_pruefung(con)
        return jsonify(_doc_dict(row) if row else {"leer": True})

    @app.get("/bilder/<datei>")
    def bilder(datei):
        return send_from_directory(pruefung, secure_filename(datei))

    @app.post("/api/upload")
    def upload():
        if "foto" not in request.files:
            return jsonify({"ok": False, "fehler": "keine Datei im Feld 'foto'"}), 400
        datei = request.files["foto"]
        name = secure_filename(datei.filename or "foto.jpg")
        if Path(name).suffix.lower() not in config.ERLAUBTE_ENDUNGEN:
            return jsonify({"ok": False, "fehler": "Dateityp nicht erlaubt"}), 415
        data = datei.read()
        h = hashlib.sha256(data).hexdigest()
        if db.hash_exists(con, h):
            return jsonify({"ok": False, "duplikat": True, "fehler": "Dieses Foto wurde schon hochgeladen"}), 409
        ziel_name = f"{uuid.uuid4().hex[:8]}_{name}"
        (eingang / ziel_name).write_bytes(data)
        db.insert_document(con, doc_id=ziel_name.split("_")[0], hash=h, dateipfad=ziel_name)
        return jsonify({"ok": True, "datei": ziel_name})

    @app.post("/api/bestaetigen")
    def bestaetigen():
        doc_id = (request.get_json(silent=True) or {}).get("id")
        row = db.get_document(con, doc_id)
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        quelle = pruefung / row["dateipfad"]
        eintrag = {"fach": row["fach"], "datum": row["datum"], "typ": row["typ"], "titel": row["titel"]}
        ziel = sorter.in_ablage(con, ablage, eintrag, quelle, doc_id)
        _write_exports()
        return jsonify({"ok": True, "ziel": str(ziel)})

    @app.post("/api/korrigieren")
    def korrigieren():
        daten = request.get_json(silent=True) or {}
        row = db.get_document(con, daten.get("id"))
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        db.update_fields(con, daten["id"], daten.get("fach", ""), daten.get("datum", ""),
                         daten.get("typ", ""), daten.get("titel", ""))
        quelle = pruefung / row["dateipfad"]
        eintrag = {"fach": daten.get("fach", ""), "datum": daten.get("datum", ""),
                   "typ": daten.get("typ", ""), "titel": daten.get("titel", "")}
        ziel = sorter.in_ablage(con, ablage, eintrag, quelle, daten["id"])
        _write_exports()
        return jsonify({"ok": True, "ziel": str(ziel)})

    @app.post("/api/erneut")
    def erneut():
        doc_id = (request.get_json(silent=True) or {}).get("id")
        row = db.get_document(con, doc_id)
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        s = db.load_settings(con)
        try:
            neu = ocr_engine.analysiere_datei(pruefung / row["dateipfad"], s, config.TYPEN)
        except Exception as e:
            return jsonify({"ok": False, "fehler": str(e)}), 503
        db.finish_document(con, doc_id, {**neu, "id": doc_id, "datei": row["dateipfad"]}, s.get("ocr_engine", ""))
        return jsonify({"ok": True, "eintrag": _doc_dict(db.get_document(con, doc_id))})

    @app.post("/api/eintragen")
    def eintragen():
        daten = request.get_json(silent=True) or {}
        noten = daten.get("noten")
        if isinstance(noten, str):
            noten = [n.strip() for n in noten.split(",") if n.strip()]
        eintrag = ollama_client.normalisiere_eintrag({**daten, "noten": noten}, config.TYPEN)
        doc_id = uuid.uuid4().hex[:12]
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, dir=data_root,
                                         encoding="utf-8") as tf:
            tf.write(f"{eintrag['titel']}\nFach: {eintrag['fach']}\nDatum: {eintrag['datum'] or 'unbekannt'}\n"
                     f"Typ: {eintrag['typ']}\nNoten: {', '.join(eintrag['noten']) or '-'}\n(manuell eingetragen)\n")
            tmp = Path(tf.name)
        db.insert_document(con, doc_id=doc_id, hash=None, dateipfad=tmp.name, status="wird_verarbeitet")
        ziel = sorter.in_ablage(con, ablage, eintrag, tmp, doc_id)
        _write_exports()
        return jsonify({"ok": True, "ziel": str(ziel)})

    @app.delete("/api/loeschen")
    def loeschen():
        doc_id = (request.get_json(silent=True) or {}).get("id")
        row = db.get_document(con, doc_id)
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        p = (data_root / row["dateipfad"]).resolve()
        if p.exists() and ablage.resolve() in p.parents:
            p.unlink()
        db.delete_document(con, doc_id)
        _write_exports()
        return jsonify({"ok": True})

    @app.get("/api/uebersicht")
    def uebersicht_api():
        return jsonify(stats.uebersicht_aus_eintraege(db.alle_ablage_rows(con)))

    @app.get("/api/export.csv")
    def export_csv():
        rows = db.alle_ablage_rows(con)
        buf = io.StringIO()
        if rows:
            felder = ["id", "fach", "datum", "typ", "titel", "noten", "dateipfad"]
            w = csv.DictWriter(buf, fieldnames=felder)
            w.writeheader()
            for r in rows:
                w.writerow({k: r[k] for k in felder})
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=noten.csv"})

    @app.get("/export/<path:pfad>")
    def export_dateien(pfad):
        _write_exports()
        return send_from_directory(data_root / "export", secure_filename(pfad) if "/" not in pfad else pfad)

    @app.get("/api/einstellungen")
    def einstellungen_get():
        return jsonify(db.masked_settings(con))

    @app.post("/api/einstellungen")
    def einstellungen_post():
        db.save_settings(con, request.get_json(silent=True) or {})
        return jsonify({"ok": True, "aktuell": db.masked_settings(con)})

    @app.get("/api/einstellungen/test")
    def einstellungen_test():
        s = db.load_settings(con)
        immich_ok = False
        if immich_client.ist_konfiguriert(s["immich_url"], s["immich_api_key"]):
            try:
                immich_client.neue_assets(s["immich_url"], s["immich_api_key"])
                immich_ok = True
            except Exception:
                immich_ok = False
        return jsonify({
            "ollama": ollama_client.ist_erreichbar(s["ollama_url"]),
            "immich": immich_ok,
        })

    return app


def main() -> None:
    from waitress import serve
    app = create_app()
    print("Notenmanager laeuft auf http://localhost:5000 (Handy: http://<PC-IP>:5000)")
    serve(app, host="0.0.0.0", port=5000)


if __name__ == "__main__":
    main()
