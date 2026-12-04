import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager.webapp import create_app

tmp = Path(tempfile.mkdtemp())
pruefung = tmp / "zur_pruefung"
pruefung.mkdir(parents=True)
(pruefung / "abc123.jpg").write_bytes(b"fake-bild")
(pruefung / "abc123.json").write_text(json.dumps({
    "id": "abc123", "datei": "abc123.jpg", "fach": "Mathe", "datum": "2025-03-10",
    "typ": "Klassenarbeit", "titel": "KA Terme", "noten": ["2"]}), encoding="utf-8")

app = create_app(data_root=tmp)
client = app.test_client()

s = client.get("/api/status").get_json()
assert s["offen"] == 1, s

n = client.get("/api/naechster").get_json()
assert n["eintrag"]["fach"] == "Mathe" and n["bild_url"] == "/bilder/abc123.jpg", n

r = client.post("/api/bestaetigen", json={"id": "abc123"})
assert r.get_json()["ok"], r.get_json()
ziel = tmp / "Notenmanager" / "Mathe" / "2025"
assert list(ziel.glob("01_*.jpg")), "Datei nicht in Ablage"
assert not (pruefung / "abc123.json").exists()
assert client.get("/api/naechster").get_json()["leer"] is True

(pruefung / "def456.jpg").write_bytes(b"x")
(pruefung / "def456.json").write_text(json.dumps({
    "id": "def456", "datei": "def456.jpg", "fach": "Deutsch", "datum": "2025-05-01",
    "typ": "Hausaufgabe", "titel": "Lektuere", "noten": []}), encoding="utf-8")
r = client.post("/api/korrigieren", json={"id": "def456", "fach": "Englisch", "datum": "2025-05-02",
                                          "typ": "Hausaufgabe", "titel": "Vokabeln"})
assert r.get_json()["ok"], r.get_json()
assert list((tmp / "Notenmanager" / "Englisch" / "2025").glob("01_2025-05-02_*.jpg"))

r = client.post("/api/erneut", json={"id": "gibtsnicht"})
assert r.status_code == 404

from io import BytesIO
r = client.post("/api/upload", data={"foto": (BytesIO(b"neues-foto"), "Schule.jpg")},
                content_type="multipart/form-data")
assert r.get_json()["ok"], r.get_json()
assert list((tmp / "eingang").glob("*_Schule.jpg")), "Upload nicht in eingang/"
r = client.post("/api/upload", data={"foto": (BytesIO(b"x"), "virus.exe")},
                content_type="multipart/form-data")
assert r.status_code == 415

r = client.get("/")
assert r.status_code == 200, "Index-Seite muss auch mit getrenntem DATA_ROOT laufen (Docker-Layout)"
r = client.get("/einstellungen")
assert r.status_code == 200

r = client.post("/api/eintragen", json={"fach": "Mathe", "datum": "2025-06-01", "typ": "Notiz",
                                        "titel": "Mündliche Note", "noten": "2"})
assert r.get_json()["ok"], r.get_json()
assert list((tmp / "Notenmanager" / "Mathe" / "2025").glob("*_Notiz_*.txt"))
sensoren = json.loads((tmp / "export" / "sensoren.json").read_text(encoding="utf-8"))
assert sensoren["faecher"]["Mathe"]["durchschnitt"] == 2.0
assert (tmp / "export" / "faecher" / "Mathe.json").exists()
assert client.get("/export/sensoren.json").status_code == 200
assert client.get("/api/uebersicht").get_json()["faecher"]["Mathe"]["anzahl"] == 2

# Duplikat-Erkennung
r = client.post("/api/upload", data={"foto": (BytesIO(b"duplikat-test"), "Nochmal.jpg")},
                content_type="multipart/form-data")
assert r.get_json()["ok"]
r = client.post("/api/upload", data={"foto": (BytesIO(b"duplikat-test"), "Duplikat.jpg")},
                content_type="multipart/form-data")
assert r.status_code == 409 and r.get_json()["duplikat"]

# CSV-Export
r = client.get("/api/export.csv")
assert r.status_code == 200 and "Mathe" in r.get_data(as_text=True)

# Löschen eines Eintrags
ue = client.get("/api/uebersicht").get_json()["eintraege"]
mathe_eintrag = next(e for e in ue if e["fach"] == "Mathe")
r = client.delete("/api/loeschen", json={"dateipfad": mathe_eintrag["dateipfad"]})
assert r.get_json()["ok"]
assert client.get("/api/uebersicht").get_json()["faecher"]["Mathe"]["anzahl"] == 1

print("SMOKE OK")
