import csv
import hashlib
import io
import tempfile
import uuid
import os
from pathlib import Path

from notenmanager import config
from flask import Flask, Response, jsonify, redirect, request, send_from_directory, send_file
from werkzeug.utils import secure_filename
from notenmanager import __version__, db, immich_client, ocr_engine, ollama_client, sorter, stats


def create_app(data_root: Path = config.DATA_ROOT, gate: bool = True) -> Flask:
    data_root = Path(data_root)
    static_dir = config.WEB_DIR
    app = Flask(__name__, static_folder=str(static_dir), static_url_path="/static")

    eingang = data_root / "eingang"
    pruefung = data_root / "zur_pruefung"
    ablage = data_root / "Notenmanager"
    for d in (eingang, pruefung, ablage):
        d.mkdir(parents=True, exist_ok=True)

    con = db.ConProxy(data_root)
    if gate:
        s0 = db.load_settings(con)
        import secrets
        if not s0.get("session_token"):
            db.save_settings(con, {"session_token": secrets.token_urlsafe(32)})
        # Admin wird NICHT automatisch angelegt — ohne Zugang zeigt /login "Zugang anlegen"
        if os.environ.get("NM_ADMIN_USER") and os.environ.get("NM_ADMIN_PASSWORD"):
            import os as _os
            db.set_admin(con, _os.environ["NM_ADMIN_USER"], _os.environ["NM_ADMIN_PASSWORD"])
    db.migrate_legacy(con, data_root)

    def _write_exports():
        stats.exportiere(data_root / "export", db.alle_ablage_rows(con))

    def _doc_dict(row):
        d = dict(row)
        d["noten"] = [n for n in d["noten"].split(";") if n]
        if d["status"] == "pruefung":
            d["bild"] = f"/bilder/{d['dateipfad']}"
        elif d["dateipfad"]:
            d["bild"] = f"/media/{d['dateipfad']}"
        return d

    SESSION_COOKIE = "nm_session"
    _login_hits = {}  # ip -> [timestamps]

    LOGIN_PAGE = """<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Notenmanager — Login</title>
<style>
body{font-family:-apple-system,system-ui,sans-serif;background:#f2f2f7;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0}
.card{background:#fff;border-radius:20px;padding:28px;width:100%;max-width:340px;box-shadow:0 8px 28px rgba(0,0,0,.1)}
h1{font-size:22px;margin:0 0 4px;text-align:center}
p{color:#8e8e93;font-size:13px;text-align:center;margin:0 0 18px}
input{width:100%;box-sizing:border-box;min-height:46px;margin-bottom:12px;padding:12px 14px;border-radius:12px;border:1px solid #d1d1d6;font-size:17px}
button{width:100%;min-height:48px;border:none;border-radius:12px;background:#e8710a;color:#fff;font-size:17px;font-weight:600;cursor:pointer}
.err{color:#ff3b30;font-size:13px;text-align:center;min-height:18px}
</style></head><body><form class="card" onsubmit="return false">
<h1>🗂️ Notenmanager</h1><p id="sub">Anmelden</p>
<input id="u" placeholder="Benutzername" autocomplete="username" autofocus>
<input id="p" type="password" placeholder="Passwort" autocomplete="current-password">
<div class="err" id="e"></div>
<button id="b">Anmelden</button></form>
<script>
fetch('/api/status').then(r=>r.json()).then(s=>{
  if (!s.admin_set) {
    document.getElementById('sub').textContent = 'Erstes Mal? Zugang anlegen';
    document.getElementById('b').textContent = 'Zugang anlegen';
  }
});
document.getElementById('b').onclick = async () => {
  if (!window.adminSet) { /* wird unten gesetzt */ }
  const isFirst = document.getElementById('b').textContent === 'Zugang anlegen';
  const url = isFirst ? '/api/setup/zugang' : '/api/login';
  const r = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({user: u.value, pass: p.value})});
  if (r.ok) location.href = '/';
  else document.getElementById('e').textContent = isFirst ? 'Angaben ungültig (min. 3 / 8 Zeichen)' : 'Benutzername oder Passwort falsch';
};
</script></body></html>"""

    @app.before_request
    def login_gate():
        if not gate:
            return None
        p = request.path
        if p.startswith("/static/") or p in ("/manifest.webmanifest", "/favicon.ico", "/login", "/api/status", "/api/login", "/api/setup/zugang"):
            return None
        s = db.load_settings(con)
        import hmac
        if hmac.compare_digest(request.cookies.get(SESSION_COOKIE, ""), s.get("session_token", "")):
            return None
        if p.startswith("/api/"):
            return jsonify({"ok": False, "fehler": "nicht angemeldet"}), 401
        return redirect("/login")

    @app.get("/login")
    def login_page():
        return LOGIN_PAGE

    @app.post("/api/login")
    def login():
        import time
        now = time.time()
        ip = request.remote_addr
        hits = [t for t in _login_hits.get(ip, []) if now - t < 60]
        if len(hits) >= 5:
            return jsonify({"ok": False, "fehler": "zu viele Versuche — 1 Minute warten"}), 429
        _login_hits[ip] = hits + [now]
        d = request.get_json(force=True) or {}
        if db.verify_admin(con, d.get("user", ""), d.get("pass", "")):
            resp = jsonify({"ok": True})
            resp.set_cookie(SESSION_COOKIE, db.load_settings(con)["session_token"],
                            httponly=True, samesite="Strict", max_age=30 * 24 * 3600, secure=request.is_secure)
            return resp
        return jsonify({"ok": False, "fehler": "falsch"}), 401

    @app.post("/api/passwort")
    def passwort():
        d = request.get_json(force=True) or {}
        if not db.verify_admin(con, d.get("user", ""), d.get("alt", "")):
            return jsonify({"ok": False, "fehler": "altes Passwort falsch"}), 400
        db.set_admin(con, d.get("user", ""), d.get("neu", ""))
        # Session invalidieren: neues Token -> alle Sessions raus
        import secrets
        db.save_settings(con, {"session_token": secrets.token_urlsafe(32)})
        resp = jsonify({"ok": True})
        resp.delete_cookie(SESSION_COOKIE)
        return resp

    @app.get("/api/logout")
    def logout():
        resp = redirect("/")
        resp.delete_cookie(SESSION_COOKIE)
        return resp

    @app.delete("/api/daten")
    def daten_loeschen():
        import shutil
        con.execute("DELETE FROM documents")
        con.execute("DELETE FROM arbeiten")
        con.commit()
        for sub in ("Notenmanager", "zur_pruefung", "eingang"):
            d = data_root / sub
            if d.exists():
                shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)
        _write_exports()
        return jsonify({"ok": True})

    @app.get("/api/lizenz")
    def lizenz_get():
        from notenmanager import license
        s = db.load_settings(con)
        key = s.get("license_key", "")
        if key:
            v = license.verify(key)
            if v and v.get("ok"):
                p = v["payload"]
                return jsonify({"plan": p["plan"], "kunde": p.get("sub", ""),
                                "gueltig_bis": p.get("exp", 0), "cloud": True})
            return jsonify({"plan": "selfhosted", "lizenz_fehler": v.get("fehler", "ungueltig") if v else "ungueltig"})
        return jsonify({"plan": "selfhosted", "cloud": False})

    @app.post("/api/lizenz")
    def lizenz_post():
        from notenmanager import license
        key = (request.get_json(force=True) or {}).get("key", "").strip()
        v = license.verify(key)
        if not v or not v.get("ok"):
            return jsonify({"ok": False, "fehler": "Lizenz ungültig oder abgelaufen"}), 400
        db.save_settings(con, {"license_key": key})
        return jsonify({"ok": True, "plan": v["payload"]["plan"]})

    @app.post("/api/tesseract/install")
    def tesseract_install():
        """Tesseract nachladen — klappt nur wenn Container als root läuft, sonst Anleitung."""
        import os, shutil, subprocess
        if os.geteuid() == 0:
            r = subprocess.run(["sh", "-c", "apt-get update -qq && apt-get install -y -qq tesseract-ocr tesseract-ocr-deu"],
                               capture_output=True, text=True, timeout=300)
            return jsonify({"ok": r.returncode == 0, "installiert": ocr_engine.tesseract_verfuegbar(),
                            "log": (r.stdout + r.stderr)[-800:]})
        return jsonify({"ok": False, "installiert": False,
                        "anleitung": "docker exec -u root notenmanager sh -c 'apt-get update && apt-get install -y tesseract-ocr tesseract-ocr-deu'"}), 200

    @app.post("/api/setup/zugang")
    def setup_zugang():
        """Während der Einführung: Benutzername/Passwort festlegen (Session nötig)."""
        d = request.get_json(force=True) or {}
        user = (d.get("user") or "").strip()
        pw = d.get("pass") or ""
        import hmac
        s = db.load_settings(con)
        if s.get("admin_user"):
            # Admin existiert -> Endpoint nur mit gültiger Session nutzbar
            if not hmac.compare_digest(request.cookies.get(SESSION_COOKIE, ""), s.get("session_token", "")):
                return jsonify({"ok": False, "fehler": "nicht angemeldet"}), 401
        if len(user) < 3 or len(pw) < 8:
            return jsonify({"ok": False, "fehler": "Benutzername ≥ 3 Zeichen, Passwort ≥ 8 Zeichen"}), 400
        db.set_admin(con, user, pw)
        import secrets
        db.save_settings(con, {"session_token": secrets.token_urlsafe(32)})
        resp = jsonify({"ok": True})
        resp.delete_cookie(SESSION_COOKIE)  # neu anmelden mit neuem Zugang
        return resp

    @app.post("/api/reset")
    def werkseinstellungen():
        """Alles zurücksetzen (Dokumente, Dateien, Settings) — Zugang bleibt. Danach: Setup."""
        import shutil
        con.execute("DELETE FROM documents")
        con.execute("DELETE FROM arbeiten")
        con.execute("DELETE FROM worker_heartbeat")
        con.execute("DELETE FROM settings WHERE key NOT IN ('admin_user','admin_hash','session_token')")
        con.commit()
        for sub in ("Notenmanager", "zur_pruefung", "eingang", "export"):
            d = data_root / sub
            if d.exists():
                shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)
        # onboarding + last_seen_version zurücksetzen -> Einführung erscheint
        db.save_settings(con, {"onboarding_done": "0", "last_seen_version": ""})
        return jsonify({"ok": True})

    @app.errorhandler(404)
    def nicht_gefunden(e):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        return e

    @app.errorhandler(500)
    def server_fehler(e):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "fehler": "Serverfehler"}), 500
        return e

    @app.after_request
    def no_cache_static(resp):
        if request.path.startswith(("/static/", "/bilder/", "/media/")):
            resp.headers["Cache-Control"] = "no-cache, must-revalidate"
        return resp

    @app.get("/")
    @app.get("/arbeiten")
    @app.get("/arbeiten/<arbeit_id>")
    @app.get("/uebersicht")
    @app.get("/einstellungen")
    def spa(**kwargs):
        return send_file(static_dir / "index.html")

    @app.get("/manifest.webmanifest")
    def manifest():
        resp = send_from_directory(static_dir, "manifest.webmanifest")
        resp.headers["Content-Type"] = "application/manifest+json"
        return resp

    @app.get("/media/<path:pfad>")
    def media(pfad):
        p = (data_root / pfad).resolve()
        if data_root.resolve() not in p.parents:
            return "forbidden", 403
        return send_from_directory(p.parent, p.name)

    @app.get("/bilder/<datei>")
    def bilder(datei):
        return send_from_directory(pruefung, secure_filename(datei))

    @app.get("/api/status")
    def status():
        s = db.load_settings(con)
        engine = s.get("ocr_engine", "ollama")
        return jsonify({
            "version": __version__,
        "plan": db.load_settings(con).get("license_key") and "cloud" or "selfhosted",
        "admin_set": bool(db.load_settings(con).get("admin_user")),
            "engine": engine,
            "ocr_bereit": (db.load_settings(con).get("ocr_engine") != "tesseract") or ocr_engine.tesseract_verfuegbar(),
            "ollama_erreichbar": ollama_client.ist_erreichbar(s["ollama_url"]),
            "worker_alive": db.worker_alive(con),
            "worker_last_run": db.last_run(con),
            "offen": db.count_status(con, "pruefung"),
            "wartend_im_eingang": db.count_status(con, "eingang"),
            "fehler_gesamt": db.count_status(con, "fehler"),
            "watcher_fehler": db.recent_fehler(con),
        })

    # --- Arbeiten ---

    @app.get("/api/arbeiten")
    def arbeiten_list():
        return jsonify(db.list_arbeiten(con))

    @app.post("/api/arbeiten")
    def arbeit_create():
        d = request.get_json(silent=True) or {}
        a = db.create_arbeit(con, d.get("fach", ""), ollama_client.normalisiere_datum(d.get("datum", "")),
                              d.get("typ", ""), d.get("titel", ""))
        return jsonify({"ok": True, "arbeit": dict(a)})

    @app.get("/api/arbeiten/<arbeit_id>")
    def arbeit_detail(arbeit_id):
        a = db.get_arbeit(con, arbeit_id)
        if not a:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        return jsonify({"arbeit": dict(a), "dokumente": [_doc_dict(r) for r in db.dokumente_der_arbeit(con, arbeit_id)]})

    @app.post("/api/arbeiten/<arbeit_id>")
    def arbeit_update(arbeit_id):
        d = request.get_json(silent=True) or {}
        db.update_arbeit(con, arbeit_id, d.get("fach", ""), ollama_client.normalisiere_datum(d.get("datum", "")),
                          d.get("typ", ""), d.get("titel", ""), noten=d.get("noten") or None)
        return jsonify({"ok": True})

    def _dateien_loeschen(row):
        """Löscht alle Dateien eines Dokuments (Prüfung, Ablage, Eingang) von der Platte."""
        name = row["dateipfad"]
        root = data_root.resolve()
        for cand in [data_root / "zur_pruefung" / name, data_root / "eingang" / name, data_root / name]:
            p = cand.resolve()
            if p.exists() and root in p.parents:
                p.unlink()
        for p in (data_root / "Notenmanager").rglob(name):
            if root in p.resolve().parents:
                p.unlink()

    @app.delete("/api/arbeiten/<arbeit_id>")
    def arbeit_delete(arbeit_id):
        for r in db.dokumente_der_arbeit(con, arbeit_id):
            _dateien_loeschen(r)
        db.delete_arbeit(con, arbeit_id)
        _write_exports()
        return jsonify({"ok": True})

    @app.post("/api/arbeiten/<arbeit_id>/fotos")
    def arbeit_fotos(arbeit_id):
        if not db.get_arbeit(con, arbeit_id):
            return jsonify({"ok": False, "fehler": "Arbeit nicht gefunden"}), 404
        files = request.files.getlist("fotos")
        if not files:
            return jsonify({"ok": False, "fehler": "keine Dateien"}), 400
        from notenmanager import core
        hochgeladen, dup = 0, 0
        for f in files:
            r = core.handle_upload(data_root, arbeit_id, f.filename or "foto.jpg", f.read())
            if r.get("ok"):
                hochgeladen += 1
            elif r.get("duplikat"):
                dup += 1
        return jsonify({"ok": True, "hochgeladen": hochgeladen, "duplikate": dup})

    @app.post("/api/arbeiten/<arbeit_id>/notiz")
    def arbeit_notiz(arbeit_id):
        from notenmanager import core
        d = request.get_json(silent=True) or {}
        try:
            ziel = core.manual_note(data_root, arbeit_id, d.get("titel") or "Notiz",
                                    d.get("noten"), d.get("fach", ""), d.get("datum", ""))
        except ValueError as e:
            return jsonify({"ok": False, "fehler": str(e)}), 404
        _write_exports()
        return jsonify({"ok": True, "ziel": str(ziel)})

    # --- Dokumente ---

    @app.post("/api/dokumente/<doc_id>/felder")
    def dokument_felder(doc_id):
        d = request.get_json(silent=True) or {}
        row = db.get_document(con, doc_id)
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        noten = d.get("noten", row["noten"])
        if isinstance(noten, list):
            noten = ";".join(noten)
        con.execute(
            "UPDATE documents SET fach=?, datum=?, typ=?, titel=?, noten=?, updated_at=? WHERE id=?",
            (d.get("fach", row["fach"]), ollama_client.normalisiere_datum(d.get("datum", row["datum"])),
             d.get("typ", row["typ"]), d.get("titel", row["titel"]), noten, db._now(), doc_id))
        con.commit()
        return jsonify({"ok": True, "dokument": _doc_dict(db.get_document(con, doc_id))})

    @app.post("/api/dokumente/<doc_id>/uebernehmen")
    def dokument_uebernehmen(doc_id):
        from notenmanager import core
        try:
            ziel = core.confirm(data_root, doc_id)
        except ValueError as e:
            return jsonify({"ok": False, "fehler": str(e)}), 404
        immich_res = None
        s = db.load_settings(con)
        if immich_client.ist_konfiguriert(s["immich_url"], s["immich_api_key"]) and ziel.suffix.lower() != ".txt":
            try:
                immich_res = immich_client.sync_in_album(s["immich_url"], s["immich_api_key"],
                                                        db.get_document(con, doc_id)["fach"], ziel)
            except Exception as e:
                immich_res = {"ok": False, "fehler": str(e)}
        _write_exports()
        return jsonify({"ok": True, "ziel": str(ziel), "immich": immich_res})

    @app.post("/api/dokumente/<doc_id>/erneut")
    def dokument_erneut(doc_id):
        row = db.get_document(con, doc_id)
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        s = db.load_settings(con)
        try:
            neu = ocr_engine.analysiere_datei(pruefung / row["dateipfad"], s, config.TYPEN)
        except Exception as e:
            return jsonify({"ok": False, "fehler": str(e)}), 503
        con.execute("UPDATE documents SET fach=?, datum=?, typ=?, titel=?, noten=?, rohtext=?, updated_at=? WHERE id=?",
                    (neu.get("fach", ""), neu.get("datum", ""), neu.get("typ", ""), neu.get("titel", ""),
                     ";".join(neu.get("noten", [])), str(neu.get("rohtext", ""))[:4000], db._now(), doc_id))
        con.commit()
        return jsonify({"ok": True, "dokument": _doc_dict(db.get_document(con, doc_id))})

    @app.delete("/api/dokumente/<doc_id>")
    def dokument_delete(doc_id):
        row = db.get_document(con, doc_id)
        if not row:
            return jsonify({"ok": False, "fehler": "nicht gefunden"}), 404
        _dateien_loeschen(row)
        arbeit_id = row["arbeit_id"]
        db.delete_document(con, doc_id)
        # leere Arbeit komplett mit entfernen
        if arbeit_id and not db.dokumente_der_arbeit(con, arbeit_id):
            db.delete_arbeit(con, arbeit_id)
        _write_exports()
        return jsonify({"ok": True})

    # --- Loose upload (legt Arbeit "Unsortiert" an) ---

    @app.post("/api/upload")
    def upload():
        if "foto" not in request.files:
            return jsonify({"ok": False, "fehler": "keine Datei im Feld 'foto'"}), 400
        datei = request.files["foto"]
        name = secure_filename(datei.filename or "foto.jpg")
        if Path(name).suffix.lower() not in config.ERLAUBTE_ENDUNGEN:
            return jsonify({"ok": False, "fehler": "Dateityp nicht erlaubt"}), 415
        from notenmanager import core
        arbeit = next((a for a in con.execute("SELECT * FROM arbeiten WHERE titel='Unsortiert'").fetchall()), None)
        aid = arbeit["id"] if arbeit else db.create_arbeit(con, titel="Unsortiert", typ="Sonstiges")["id"]
        r = core.handle_upload(data_root, aid, name, datei.read())
        if r.get("duplikat"):
            return jsonify({"ok": False, "duplikat": True, "fehler": "schon hochgeladen"}), 409
        return jsonify({"ok": r["ok"], "datei": r.get("datei"), "arbeit_id": aid, "fehler": r.get("fehler")})

    # --- Übersicht / Exporte / Settings ---

    @app.get("/api/uebersicht")
    def uebersicht_api():
        rows = []
        for r in db.alle_ablage_rows(con):
            r = dict(r)
            r["noten"] = [n for n in r["noten"].split(";") if n]
            rows.append(r)
        return jsonify(stats.uebersicht_aus_eintraege(rows))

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
        return send_from_directory(data_root / "export", pfad)

    @app.get("/api/einstellungen")
    def einstellungen_get():
        s = db.masked_settings(con)
        s["admin_user"] = s.get("admin_user", "")
        return jsonify(s)

    @app.post("/api/einstellungen")
    def einstellungen_post():
        db.save_settings(con, request.get_json(silent=True) or {})
        return jsonify({"ok": True, "aktuell": db.masked_settings(con)})

    def _docker_client():
        import os
        try:
            import docker as docker_sdk
        except ModuleNotFoundError:
            return None, None, "docker-Modul fehlt im Image — Rebuild nötig"
        if not os.path.exists("/var/run/docker.sock") or not os.path.isdir("/host"):
            return None, None, "docker.sock oder /host-Mount fehlt (compose.yaml prüfen)"
        try:
            client = docker_sdk.from_env()
        except Exception as e:
            return None, None, (f"Docker-Socket nicht erreichbar: {e}. "
                                "Fix: .env mit DOCKER_GID=$(getent group docker | cut -d: -f3), dann docker compose up -d --force-recreate")
        src = None
        try:
            for mt in client.containers.get(os.environ.get("HOSTNAME", "")).attrs["Mounts"]:
                if mt.get("Destination") == "/host":
                    src = mt["Source"]
        except Exception:
            src = None
        if not src:
            return None, None, "Projekt-Mount /host nicht als Volume erkannt"
        return client, src, None

    def _git(client, src, *args):
        out = client.containers.run(
            "alpine/git:latest", ["-C", "/host", *args],
            volumes={src: {"bind": "/host", "mode": "rw"}}, remove=True, timeout=120)
        return out.decode(errors="replace")

    @app.get("/api/update/check")
    def update_check():
        client, src, fehler = _docker_client()
        if fehler:
            return jsonify({"ok": False, "update_verfuegbar": False, "fehler": fehler})
        try:
            _git(client, src, "fetch", "origin")
            local = _git(client, src, "rev-parse", "HEAD").strip()
            remote = _git(client, src, "rev-parse", "origin/main").strip()
            return jsonify({"ok": True, "update_verfuegbar": local != remote,
                            "lokal": local[:8], "remote": remote[:8]})
        except Exception as e:
            return jsonify({"ok": False, "update_verfuegbar": False, "fehler": str(e)[:200]}), 200

    @app.post("/api/update")
    def update():
        client, src, fehler = _docker_client()
        if fehler:
            return jsonify({"ok": False, "fehler": fehler + " — Host-seitig: git pull && docker compose up -d --build"}), 503
        log = []
        try:
            log.append(_git(client, src, "fetch", "origin"))
            log.append(_git(client, src, "reset", "--hard", "origin/main"))
            out = client.containers.run(
                "docker:compose",
                ["compose", "--project-directory", "/host", "up", "-d", "--build"],
                volumes={"/var/run/docker.sock": {"bind": "/var/run/docker.sock", "mode": "rw"},
                         src: {"bind": "/host", "mode": "ro"}},
                remove=True, timeout=900)
            log.append(out.decode(errors="replace"))
            return jsonify({"ok": True, "log": "\n".join(log)[-3000:]})
        except Exception as e:
            return jsonify({"ok": False, "fehler": str(e), "log": "\n".join(log)[-2000:]}), 200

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
        return jsonify({"ollama": ollama_client.ist_erreichbar(s["ollama_url"]), "immich": immich_ok})

    return app


def main() -> None:
    from waitress import serve
    app = create_app()
    s = db.load_settings(db.connect(config.DATA_ROOT))
    print("Notenmanager laeuft auf http://localhost:6534 (Handy: http://<PC-IP>:6534)", flush=True)
    print("Login: http://<PI-IP>:6534/login  (beim ersten Mal: Zugang direkt anlegen)", flush=True)
    import os
    host = os.environ.get("NM_BIND_HOST", "0.0.0.0")
    serve(app, host=host, port=6534)


if __name__ == "__main__":
    main()
