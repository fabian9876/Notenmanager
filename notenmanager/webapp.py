import csv
import hashlib
import io
import json
import tempfile
import threading
import uuid
from pathlib import Path

import config
from flask import Flask, Response, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename
from notenmanager import immich_client, ocr_engine, ollama_client, settings_store, sorter, stats, watcher


def _lade_pruefungen(pruefung: Path):
    items = []
    for meta_pfad in sorted(pruefung.glob("*.json")):
        try:
            eintrag = json.loads(meta_pfad.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        bild = pruefung / eintrag.get("datei", "")
        if not bild.exists():
            continue
        items.append(eintrag)
    return items


def create_app(data_root: Path = config.DATA_ROOT) -> Flask:
    app = Flask(__name__, template_folder=str(config.PROJECT_ROOT / "templates"),
                static_folder=str(config.PROJECT_ROOT / "static"))
    pruefung = data_root / "zur_pruefung"
    eingang = data_root / "eingang"
    ablage = data_root / "Notenmanager"
    index_csv = ablage / "index.csv"
    for d in (pruefung, eingang, ablage):
        d.mkdir(parents=True, exist_ok=True)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        s = settings_store.load()
        engine = s.get("ocr_engine", "ollama")
        out = {
            "engine": engine,
            "ocr_bereit": ocr_engine.ist_verfuegbar() if engine == "tesseract" else None,
            "ollama_erreichbar": ollama_client.ist_erreichbar(s["ollama_url"]),
            "offen": len(_lade_pruefungen(pruefung)),
            "wartend_im_eingang": len([p for p in eingang.iterdir()
                                       if p.suffix.lower() in config.ERLAUBTE_ENDUNGEN]) if eingang.exists() else 0,
        }
        try:
            ws = json.loads((pruefung.parent / "watcher_status.json").read_text(encoding="utf-8"))
            out["watcher_fehler"] = ws.get("fehler", [])[-3:]
        except (OSError, json.JSONDecodeError):
            out["watcher_fehler"] = []
        return jsonify(out)

    @app.get("/api/naechster")
    def naechster():
        items = _lade_pruefungen(pruefung)
        if not items:
            return jsonify({"leer": True})
        eintrag = items[0]
        return jsonify({"leer": False, "eintrag": eintrag,
                        "bild_url": f"/bilder/{eintrag['datei']}"})

    @app.get("/bilder/<dateiname>")
    def bilder(dateiname):
        return send_from_directory(pruefung, dateiname)

    def _eintrag_finden(eid: str):
        meta_pfad = pruefung / f"{eid}.json"
        if not meta_pfad.exists():
            return None, None
        eintrag = json.loads(meta_pfad.read_text(encoding="utf-8"))
        return eintrag, meta_pfad

    def _abschliessen(eintrag, meta_pfad, status):
        bild = pruefung / eintrag["datei"]
        ziel = sorter.in_ablage(ablage, index_csv, eintrag, bild, status=status)
        meta_pfad.unlink()
        stats.exportiere(data_root / "export", index_csv)
        return ziel

    hashes_file = data_root / "hashes.json"

    def _hash_gesehen(data: bytes) -> bool:
        h = hashlib.sha256(data).hexdigest()
        try:
            seen = set(json.loads(hashes_file.read_text(encoding="utf-8")).get("hashes", []))
        except (OSError, json.JSONDecodeError):
            seen = set()
        if h in seen:
            return True
        seen.add(h)
        hashes_file.write_text(json.dumps({"hashes": sorted(seen)}), encoding="utf-8")
        return False

    @app.post("/api/upload")
    def upload():
        if "foto" not in request.files:
            return jsonify({"ok": False, "fehler": "keine Datei im Feld 'foto'"}), 400
        datei = request.files["foto"]
        name = secure_filename(datei.filename or "foto.jpg")
        if Path(name).suffix.lower() not in config.ERLAUBTE_ENDUNGEN:
            return jsonify({"ok": False, "fehler": "Dateityp nicht erlaubt"}), 415
        data = datei.read()
        if _hash_gesehen(data):
            return jsonify({"ok": False, "duplikat": True, "fehler": "Dieses Foto wurde schon hochgeladen"}), 409
        ziel = eingang / f"{uuid.uuid4().hex[:8]}_{name}"
        ziel.write_bytes(data)
        threading.Thread(target=watcher.verarbeite_eingang, args=(data_root,), daemon=True).start()
        return jsonify({"ok": True, "datei": ziel.name, "warteschlange": str(eingang)})

    @app.delete("/api/loeschen")
    def loeschen():
        daten = request.get_json(silent=True) or {}
        pfad = Path(daten.get("dateipfad", "")).resolve()
        if not pfad.is_relative_to(ablage.resolve()):
            return jsonify({"ok": False, "fehler": "Pfad liegt nicht in der Ablage"}), 400
        if pfad.exists():
            pfad.unlink()
        sorter.entferne_aus_index(index_csv, str(pfad))
        stats.exportiere(data_root / "export", index_csv)
        return jsonify({"ok": True})

    @app.get("/api/export.csv")
    def export_csv():
        zeilen = stats.lade_index(index_csv)
        buf = io.StringIO()
        if zeilen:
            w = csv.DictWriter(buf, fieldnames=list(zeilen[0].keys()))
            w.writeheader()
            w.writerows(zeilen)
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=noten.csv"})

    @app.post("/api/bestaetigen")
    def bestaetigen():
        eid = (request.get_json(silent=True) or {}).get("id", "")
        eintrag, meta_pfad = _eintrag_finden(eid)
        if eintrag is None:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        ziel = _abschliessen(eintrag, meta_pfad, "bestaetigt")
        return jsonify({"ok": True, "ziel": str(ziel)})

    @app.post("/api/korrigieren")
    def korrigieren():
        daten = request.get_json(silent=True) or {}
        eintrag, meta_pfad = _eintrag_finden(daten.get("id", ""))
        if eintrag is None:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        gemischt = {**eintrag, **{k: daten.get(k, eintrag.get(k)) for k in ("fach", "datum", "typ", "titel")}}
        eintrag = {**eintrag, **ollama_client.normalisiere_eintrag(gemischt, config.TYPEN)}
        ziel = _abschliessen(eintrag, meta_pfad, "korrigiert")
        return jsonify({"ok": True, "ziel": str(ziel)})

    @app.post("/api/erneut")
    def erneut():
        eid = (request.get_json(silent=True) or {}).get("id", "")
        eintrag, meta_pfad = _eintrag_finden(eid)
        if eintrag is None:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        s = settings_store.load()
        if s.get("ocr_engine", "ollama") == "tesseract":
            if not ocr_engine.ist_verfuegbar():
                return jsonify({"ok": False, "fehler": "tesseract nicht installiert"}), 503
            neu = ocr_engine.extrahiere_eintrag(ocr_engine.datei_text(pruefung / eintrag["datei"]), config.TYPEN)
        else:
            if not ollama_client.ist_erreichbar(s["ollama_url"]):
                return jsonify({"ok": False, "fehler": "Ollama ist gerade nicht erreichbar"}), 503
            roh = ollama_client.bild_auswerten(pruefung / eintrag["datei"], s["ollama_url"], s["model"])
            neu = ollama_client.normalisiere_eintrag(roh, config.TYPEN)
        eintrag.update(neu)
        meta_pfad.write_text(json.dumps(eintrag, ensure_ascii=False, indent=2), encoding="utf-8")
        return jsonify({"ok": True, "eintrag": eintrag})

    @app.post("/api/eintragen")
    def eintragen():
        daten = request.get_json(silent=True) or {}
        noten = daten.get("noten")
        if isinstance(noten, str):
            noten = [n.strip() for n in noten.split(",") if n.strip()]
        eintrag = ollama_client.normalisiere_eintrag({**daten, "noten": noten}, config.TYPEN)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         dir=data_root, encoding="utf-8") as tf:
            tf.write(f"{eintrag['titel']}\nFach: {eintrag['fach']}\nDatum: {eintrag['datum'] or 'unbekannt'}\n"
                     f"Typ: {eintrag['typ']}\nNoten: {', '.join(eintrag['noten']) or '-'}\n(manuell eingetragen)\n")
            tmp = Path(tf.name)
        ziel = sorter.in_ablage(ablage, index_csv, eintrag, tmp, status="manuell")
        stats.exportiere(data_root / "export", index_csv)
        return jsonify({"ok": True, "ziel": str(ziel), "eintrag": eintrag})

    @app.get("/export/<path:pfad>")
    def export_dateien(pfad):
        return send_from_directory(data_root / "export", pfad)

    @app.get("/uebersicht")
    def uebersicht_page():
        return render_template("uebersicht.html")

    @app.get("/api/uebersicht")
    def uebersicht_api():
        return jsonify(stats.uebersicht(index_csv))

    @app.get("/einstellungen")
    def einstellungen_page():
        return render_template("einstellungen.html")

    @app.get("/api/einstellungen")
    def einstellungen_get():
        return jsonify(settings_store.masked())

    @app.post("/api/einstellungen")
    def einstellungen_post():
        daten = request.get_json(silent=True) or {}
        settings_store.save(daten)
        return jsonify({"ok": True, "aktuell": settings_store.masked()})

    @app.get("/api/einstellungen/test")
    def einstellungen_test():
        s = settings_store.load()
        return jsonify({
            "ollama": ollama_client.ist_erreichbar(s["ollama_url"]),
            "immich_konfiguriert": immich_client.ist_konfiguriert(s["immich_url"], s["immich_api_key"]),
        })

    return app


def main() -> None:
    from waitress import serve
    app = create_app()
    print("Notenmanager laeuft auf http://localhost:5000 (Handy: http://<PC-IP>:5000)")
    serve(app, host="0.0.0.0", port=5000)


if __name__ == "__main__":
    main()
