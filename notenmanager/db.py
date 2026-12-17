import hmac
import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from notenmanager import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  hash TEXT UNIQUE,
  status TEXT NOT NULL DEFAULT 'eingang',
  fach TEXT NOT NULL DEFAULT '',
  datum TEXT NOT NULL DEFAULT '',
  typ TEXT NOT NULL DEFAULT '',
  titel TEXT NOT NULL DEFAULT '',
  noten TEXT NOT NULL DEFAULT '',
  rohtext TEXT NOT NULL DEFAULT '',
  dateipfad TEXT NOT NULL DEFAULT '',
  engine TEXT NOT NULL DEFAULT '',
  fehler TEXT NOT NULL DEFAULT '',
  attempts INTEGER NOT NULL DEFAULT 0,
  arbeit_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS worker_heartbeat (id INTEGER PRIMARY KEY CHECK (id = 1), ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS arbeiten (
  id TEXT PRIMARY KEY,
  fach TEXT NOT NULL DEFAULT '',
  datum TEXT NOT NULL DEFAULT '',
  typ TEXT NOT NULL DEFAULT '',
  titel TEXT NOT NULL DEFAULT '',
  noten TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS worker_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL, verarbeitet INTEGER NOT NULL, fehler INTEGER NOT NULL, wartend INTEGER NOT NULL
);
"""

ENV_MAP = {
    "ollama_url": "NM_OLLAMA_URL",
    "model": "NM_MODEL",
    "immich_url": "NM_IMMICH_URL",
    "immich_api_key": "NM_IMMICH_API_KEY",
    "ocr_engine": "NM_OCR_ENGINE",
    "intervall": "NM_INTERVALL",
}

MASK = "••••"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db_path(root=None) -> Path:
    return Path(root or config.DATA_ROOT) / "noten.db"


_tls = threading.local()


def connect(root=None) -> sqlite3.Connection:
    key = str(db_path(root).resolve())
    con = getattr(_tls, "con", None)
    if con is not None and getattr(_tls, "root", None) == key:
        return con
    p = db_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(documents)")}
    for col, decl in [("attempts", "INTEGER NOT NULL DEFAULT 0"), ("arbeit_id", "TEXT NOT NULL DEFAULT ''")]:
        if col not in cols:
            con.execute(f"ALTER TABLE documents ADD COLUMN {col} {decl}")
    acols = {r["name"] for r in con.execute("PRAGMA table_info(arbeiten)")}
    if "noten" not in acols:
        con.execute("ALTER TABLE arbeiten ADD COLUMN noten TEXT NOT NULL DEFAULT ''")
    con.commit()
    _tls.con = con
    _tls.root = key
    return con


class ConProxy:
    """Leitet jeden Zugriff auf die Thread-lokale Verbindung um (Waitress ist multi-threaded)."""
    def __init__(self, root=None):
        self._root = root

    def __getattr__(self, name):
        return getattr(connect(self._root), name)


def default_settings() -> dict:
    from notenmanager.ocr_engine import FACH_VORSCHLAEGE
    return {
        "ollama_url": config.OLLAMA_URL,
        "model": config.MODEL,
        "immich_url": config.IMMICH_URL,
        "immich_api_key": config.IMMICH_API_KEY,
        "ocr_engine": config.OCR_ENGINE,
        "intervall": "10",
        "faecher": json.dumps(list(FACH_VORSCHLAEGE), ensure_ascii=False),
        "onboarding_done": "0",
        "admin_user": "",
        "admin_hash": "",
        "session_token": "",
        "mode": "lokal",
        "language": "de",
        "license_key": "",
        "last_seen_version": "",
        "setup_immer": "1",
    }


def load_settings(con: sqlite3.Connection) -> dict:
    s = default_settings()
    for key, env in ENV_MAP.items():
        if os.environ.get(env):
            s[key] = os.environ[env]
    for row in con.execute("SELECT key, value FROM settings"):
        s[row["key"]] = row["value"]
    if s.get("immich_api_key"):
        s["immich_api_key"] = decrypt_secret(con, s["immich_api_key"])
    try:
        s["faecher"] = json.loads(s["faecher"])
        if not isinstance(s["faecher"], list) or not s["faecher"]:
            raise ValueError
    except (ValueError, TypeError, json.JSONDecodeError):
        s["faecher"] = json.loads(default_settings()["faecher"])
    try:
        s["intervall"] = int(s.get("intervall") or 10)
    except (TypeError, ValueError):
        s["intervall"] = 10
    return s


def save_settings(con: sqlite3.Connection, partial: dict) -> dict:
    for key, value in partial.items():
        if key not in default_settings():
            continue
        if key == "immich_api_key":
            if value in ("", None, MASK):
                continue
            value = encrypt_secret(con, str(value))
        if key == "faecher" and isinstance(value, list):
            value = json.dumps(value, ensure_ascii=False)
        con.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)))
    con.commit()
    return load_settings(con)


def _fernet(con: sqlite3.Connection):
    """Schlüssel aus gate_token abgeleitet — Token roh aus DB (kein Rekursion)."""
    import base64, hashlib
    from cryptography.fernet import Fernet
    row = con.execute("SELECT value FROM settings WHERE key='session_token'").fetchone()
    token = row["value"] if row else ""
    if not token:
        return None
    digest = hashlib.pbkdf2_hmac("sha256", token.encode(), b"notenmanager-salt", 100000)
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(con: sqlite3.Connection, value: str) -> str:
    f = _fernet(con)
    if not f or not value:
        return value
    return "enc:" + f.encrypt(value.encode()).decode()


def decrypt_secret(con: sqlite3.Connection, value: str) -> str:
    if not value or not value.startswith("enc:"):
        return value
    f = _fernet(con)
    if not f:
        return value
    try:
        return f.decrypt(value[4:].encode()).decode()
    except Exception:
        return ""


def hash_password(password: str, salt: str | None = None) -> str:
    import hashlib, secrets
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    import hashlib, hmac
    try:
        salt, digest = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200000).hex()
        return hmac.compare_digest(calc, digest)
    except Exception:
        return False


def set_admin(con: sqlite3.Connection, user: str, password: str):
    con.execute("INSERT INTO settings(key, value) VALUES('admin_user', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (user,))
    con.execute("INSERT INTO settings(key, value) VALUES('admin_hash', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (hash_password(password),))
    con.commit()


def verify_admin(con: sqlite3.Connection, user: str, password: str) -> bool:
    s = load_settings(con)
    return bool(s.get("admin_user")) and hmac.compare_digest(user, s["admin_user"]) and verify_password(password, s.get("admin_hash", ""))


def masked_settings(con: sqlite3.Connection) -> dict:
    s = load_settings(con)
    if s.get("immich_api_key"):
        s["immich_api_key"] = MASK
    s.pop("admin_hash", None)   # nie ausliefern
    s.pop("session_token", None)
    s.pop("license_key", None)
    return s


def insert_document(con, *, doc_id, hash, dateipfad, status="eingang", arbeit_id="") -> None:
    now = _now()
    con.execute(
        "INSERT INTO documents(id, hash, status, dateipfad, arbeit_id, created_at, updated_at) "
        "VALUES(?, ?, ?, ?, ?, ?, ?)",
        (doc_id, hash, status, dateipfad, arbeit_id, now, now))
    con.commit()


def hash_exists(con, hash_value) -> bool:
    return con.execute("SELECT 1 FROM documents WHERE hash = ?", (hash_value,)).fetchone() is not None


def claim_eingang(con, limit=5) -> list:
    now = _now()
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat(timespec="seconds")
    con.execute(
        "UPDATE documents SET status='wird_verarbeitet', updated_at=? WHERE id IN "
        "(SELECT id FROM documents WHERE status='eingang' OR "
        " (status='wird_verarbeitet' AND updated_at < ?) ORDER BY created_at LIMIT ?)",
        (now, cutoff, limit))
    con.commit()
    return con.execute(
        "SELECT * FROM documents WHERE status='wird_verarbeitet' ORDER BY created_at"
    ).fetchall()


def finish_document(con, doc_id: str, eintrag: dict, engine: str) -> None:
    now = _now()
    con.execute(
        "UPDATE documents SET status='pruefung', fach=?, datum=?, typ=?, titel=?, noten=?, "
        "rohtext=?, dateipfad=?, engine=?, fehler='', updated_at=? WHERE id=?",
        (eintrag.get("fach", ""), eintrag.get("datum", ""), eintrag.get("typ", ""),
         eintrag.get("titel", ""), ";".join(eintrag.get("noten", [])),
         str(eintrag.get("rohtext", ""))[:4000], eintrag.get("datei", ""), engine, now, doc_id))
    con.commit()


def update_fields(con, doc_id: str, fach, datum, typ, titel) -> None:
    con.execute(
        "UPDATE documents SET fach=?, datum=?, typ=?, titel=?, updated_at=? WHERE id=?",
        (fach, datum, typ, titel, _now(), doc_id))
    con.commit()


MAX_ATTEMPTS = 3


def fail_document(con, doc_id: str, fehler: str) -> None:
    row = con.execute("SELECT attempts FROM documents WHERE id=?", (doc_id,)).fetchone()
    attempts = (row["attempts"] if row else 0) + 1
    status = "eingang" if attempts < MAX_ATTEMPTS else "fehler"
    con.execute(
        "UPDATE documents SET status=?, fehler=?, attempts=?, updated_at=? WHERE id=?",
        (status, fehler[:500], attempts, _now(), doc_id))
    con.commit()


def get_document(con, doc_id: str):
    return con.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()


def list_status(con, status: str) -> list:
    return con.execute(
        "SELECT * FROM documents WHERE status = ? ORDER BY created_at", (status,)
    ).fetchall()


def naechstes_pruefung(con):
    return con.execute(
        "SELECT * FROM documents WHERE status='pruefung' ORDER BY created_at LIMIT 1"
    ).fetchone()


def count_status(con, status: str) -> int:
    return con.execute(
        "SELECT COUNT(*) c FROM documents WHERE status=?", (status,)
    ).fetchone()["c"]


def recent_fehler(con, limit=3) -> list:
    return [{"datei": r["dateipfad"], "fehler": r["fehler"]} for r in con.execute(
        "SELECT dateipfad, fehler FROM documents WHERE fehler != '' ORDER BY updated_at DESC LIMIT ?",
        (limit,))]


def mark_ablage(con, doc_id: str, dateipfad: str, eintrag: dict | None = None) -> None:
    if eintrag is not None:
        con.execute(
            "UPDATE documents SET status='ablage', dateipfad=?, fach=?, datum=?, typ=?, titel=?, "
            "noten=?, fehler='', updated_at=? WHERE id=?",
            (dateipfad, eintrag.get("fach", ""), eintrag.get("datum", ""), eintrag.get("typ", ""),
             eintrag.get("titel", ""), ";".join(eintrag.get("noten", [])), _now(), doc_id))
    else:
        con.execute(
            "UPDATE documents SET status='ablage', dateipfad=?, fehler='', updated_at=? WHERE id=?",
            (dateipfad, _now(), doc_id))
    con.commit()


def delete_document(con, doc_id: str) -> bool:
    cur = con.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    con.commit()
    return cur.rowcount > 0


def create_arbeit(con, fach="", datum="", typ="", titel="") -> dict:
    import uuid
    aid = uuid.uuid4().hex[:12]
    now = _now()
    con.execute(
        "INSERT INTO arbeiten(id, fach, datum, typ, titel, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (aid, fach, datum, typ, titel, now, now))
    con.commit()
    return get_arbeit(con, aid)


def get_arbeit(con, arbeit_id: str):
    return con.execute("SELECT * FROM arbeiten WHERE id=?", (arbeit_id,)).fetchone()


def update_arbeit(con, arbeit_id: str, fach, datum, typ, titel, noten=None) -> None:
    con.execute("UPDATE arbeiten SET fach=?, datum=?, typ=?, titel=?, noten=COALESCE(?, noten), updated_at=? WHERE id=?",
                (fach, datum, typ, titel, noten, _now(), arbeit_id))
    if noten:
        con.execute("UPDATE documents SET noten=?, updated_at=? WHERE arbeit_id=? AND status='pruefung'",
                    (noten, _now(), arbeit_id))
    con.commit()


def list_arbeiten(con) -> list:
    from notenmanager import stats
    out = []
    for a in con.execute("SELECT * FROM arbeiten ORDER BY created_at DESC").fetchall():
        docs = con.execute("SELECT * FROM documents WHERE arbeit_id=? ORDER BY created_at", (a["id"],)).fetchall()
        noten = []
        for d in docs:
            noten.extend(stats.noten_zahl(d["noten"]))
        thumb = next((d for d in docs if d["dateipfad"]), None)
        out.append({**dict(a), "anzahl": len(docs),
                    "durchschnitt": round(sum(noten) / len(noten), 2) if noten else None,
                    "thumb": f"/media/{thumb['dateipfad']}" if thumb else None,
                    "offen": sum(1 for d in docs if d["status"] == "pruefung")})
    return out


def delete_arbeit(con, arbeit_id: str) -> int:
    cur = con.execute("DELETE FROM documents WHERE arbeit_id=?", (arbeit_id,))
    n = cur.rowcount
    con.execute("DELETE FROM arbeiten WHERE id=?", (arbeit_id,))
    con.commit()
    return n


def dokumente_der_arbeit(con, arbeit_id: str) -> list:
    return [dict(r) for r in con.execute(
        "SELECT * FROM documents WHERE arbeit_id=? ORDER BY created_at", (arbeit_id,))]


def log_run(con, verarbeitet: int, fehler: int, wartend: int) -> None:
    con.execute("INSERT INTO worker_runs(ts, verarbeitet, fehler, wartend) VALUES(?, ?, ?, ?)",
                (_now(), verarbeitet, fehler, wartend))
    con.execute("DELETE FROM worker_runs WHERE id NOT IN (SELECT id FROM worker_runs ORDER BY id DESC LIMIT 20)")
    con.commit()


def last_run(con):
    row = con.execute("SELECT * FROM worker_runs ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def set_heartbeat(con) -> None:
    con.execute("INSERT INTO worker_heartbeat(id, ts) VALUES(1, ?) "
                "ON CONFLICT(id) DO UPDATE SET ts=excluded.ts", (_now(),))
    con.commit()


def worker_alive(con, max_age_seconds=60) -> bool:
    row = con.execute("SELECT ts FROM worker_heartbeat WHERE id=1").fetchone()
    if not row:
        return False
    try:
        ts = datetime.fromisoformat(row["ts"])
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - ts).total_seconds() < max_age_seconds


def alle_ablage_rows(con) -> list:
    return [dict(r) for r in con.execute(
        "SELECT * FROM documents WHERE status='ablage' ORDER BY created_at")]


def migrate_legacy(con, root) -> None:
    root = Path(root)
    import csv
    index_csv = root / "Notenmanager" / "index.csv"
    if index_csv.exists():
        with open(index_csv, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if not row.get("dateipfad"):
                    continue
                exists = con.execute(
                    "SELECT 1 FROM documents WHERE dateipfad=?", (row["dateipfad"],)).fetchone()
                if exists:
                    continue
                now = _now()
                con.execute(
                    "INSERT INTO documents(id, hash, status, fach, datum, typ, titel, noten, dateipfad, created_at, updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (f"legacy_{row.get('nummer', '')}_{row['dateipfad'].split('/')[-1][:8]}", None, "ablage",
                     row.get("fach", ""), row.get("datum", ""), row.get("typ", ""), row.get("titel", ""),
                     row.get("noten", ""), row["dateipfad"], now, now))
        con.commit()
    pruefung = root / "zur_pruefung"
    if pruefung.exists():
        for meta in pruefung.glob("*.json"):
            try:
                d = json.loads(meta.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if con.execute("SELECT 1 FROM documents WHERE id=?", (d.get("id", ""),)).fetchone():
                continue
            now = _now()
            con.execute(
                "INSERT INTO documents(id, hash, status, fach, datum, typ, titel, noten, rohtext, dateipfad, engine, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (d.get("id", meta.stem), None, "pruefung", d.get("fach", ""), d.get("datum", ""),
                 d.get("typ", ""), d.get("titel", ""), ";".join(d.get("noten", [])),
                 str(d.get("rohtext", "")), d.get("datei", ""), "legacy", now, now))
        con.commit()
