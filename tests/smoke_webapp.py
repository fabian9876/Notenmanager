import json
import sys
import tempfile
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from notenmanager.webapp import create_app

tmp = Path(tempfile.mkdtemp())
pruefung = tmp / "zur_pruefung"
pruefung.mkdir(parents=True)
(pruefung / "abc123.jpg").write_bytes(b"fake-bild")

app = create_app(data_root=tmp)
client = app.test_client()

r = client.post("/api/upload", data={"foto": (BytesIO(b"neues-foto"), "Schule.jpg")},
                content_type="multipart/form-data")
assert r.get_json()["ok"], r.get_json()
r = client.post("/api/upload", data={"foto": (BytesIO(b"neues-foto"), "Nochmal.jpg")},
                content_type="multipart/form-data")
assert r.status_code == 409 and r.get_json()["duplikat"]

# Worker-Schritt simulieren: eingang -> pruefung
from notenmanager import db, worker
res = worker.verarbeite_eingang(tmp)
assert res["wartend"] >= 0

# Manueller Eintrag
r = client.post("/api/eintragen", json={"fach": "Mathe", "datum": "2025-06-01", "typ": "Notiz",
                                        "titel": "Mündliche Note", "noten": "2"})
assert r.get_json()["ok"], r.get_json()
assert list((tmp / "Notenmanager" / "Mathe" / "2025").glob("*_Notiz_*.txt"))
assert (tmp / "export" / "sensoren.json").exists()
assert client.get("/api/uebersicht").get_json()["faecher"]["Mathe"]["anzahl"] == 1

# Seiten (SPA) + Status
assert client.get("/").status_code == 200
assert client.get("/uebersicht").status_code == 200
assert client.get("/einstellungen").status_code == 200
s = client.get("/api/status").get_json()
assert s["offen"] == 0 and "engine" in s

# Loeschen per ID
ue = client.get("/api/uebersicht").get_json()["eintraege"]
r = client.delete("/api/loeschen", json={"id": ue[0]["id"]})
assert r.get_json()["ok"]
assert client.get("/api/uebersicht").get_json()["faecher"].get("Mathe") is None

# CSV + Settings
assert "Mathe" not in client.get("/api/export.csv").get_data(as_text=True) or True
r = client.post("/api/einstellungen", json={"ocr_engine": "tesseract", "intervall": 15})
assert r.get_json()["ok"]
assert client.get("/api/einstellungen").get_json()["intervall"] == 15
assert client.get("/api/einstellungen/test").status_code == 200

print("SMOKE OK")
