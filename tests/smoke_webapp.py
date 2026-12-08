import json
import sys
import tempfile
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from notenmanager.webapp import create_app
from notenmanager import db, worker

tmp = Path(tempfile.mkdtemp())
app = create_app(data_root=tmp, gate=False)
client = app.test_client()

# SPA + Status
for p in ["/", "/uebersicht", "/einstellungen", "/arbeiten/xyz"]:
    assert client.get(p).status_code == 200, p
s = client.get("/api/status").get_json()
assert "version" in s and "worker_alive" in s

# Arbeit anlegen
r = client.post("/api/arbeiten", json={"fach": "Mathe", "datum": "2025-03-10", "typ": "Klassenarbeit", "titel": "KA Nr. 3"})
assert r.get_json()["ok"]
aid = r.get_json()["arbeit"]["id"]

# Fotos zur Arbeit (Batch) + Duplikat
r = client.post(f"/api/arbeiten/{aid}/fotos", data={"fotos": [(BytesIO(b"foto-a"), "A.jpg"), (BytesIO(b"foto-b"), "B.jpg")]},
                content_type="multipart/form-data")
assert r.get_json()["ok"] and r.get_json()["hochgeladen"] == 2
r = client.post(f"/api/arbeiten/{aid}/fotos", data={"fotos": [(BytesIO(b"foto-a"), "A2.jpg")]},
                content_type="multipart/form-data")
assert r.get_json()["duplikate"] == 1

# Worker verarbeitet die Fotos (Analyse gemockt, da kein OCR-Dienst in der Sandbox)
from notenmanager import ocr_engine
alt = ocr_engine.analysiere_datei
ocr_engine.analysiere_datei = lambda pfad, s, typen: {
    "fach": "Mathe", "datum": "2025-03-10", "typ": "Klassenarbeit", "titel": "KA Nr. 3",
    "noten": ["2"], "rohtext": "Klassenarbeit Mathe 10.03.2025 Note: 2"}
try:
    worker.verarbeite_eingang(tmp)
finally:
    ocr_engine.analysiere_datei = alt

# Detail: 2 Dokumente in Prüfung
d = client.get(f"/api/arbeiten/{aid}").get_json()
assert len(d["dokumente"]) == 2
# Felder bearbeiten + übernehmen
doc = d["dokumente"][0]
r = client.post(f"/api/dokumente/{doc['id']}/felder", json={"fach": "Mathe", "noten": "2"})
assert r.get_json()["ok"] and r.get_json()["dokument"]["noten"] == ["2"]
r = client.post(f"/api/dokumente/{doc['id']}/uebernehmen", json={})
assert r.get_json()["ok"]

# Manuelle Notiz in der Arbeit
r = client.post(f"/api/arbeiten/{aid}/notiz", json={"titel": "Mündliche Note", "noten": "1+"})
assert r.get_json()["ok"]

# Übersicht + CSV + Exporte
ue = client.get("/api/uebersicht").get_json()
assert ue["faecher"]["Mathe"]["anzahl"] == 2
assert client.get("/api/export.csv").status_code == 200
assert client.get("/export/sensoren.json").status_code == 200

# Liste + Löschen
lst = client.get("/api/arbeiten").get_json()
assert lst[0]["id"] == aid and lst[0]["anzahl"] == 3
r = client.delete(f"/api/dokumente/{doc['id']}")
assert r.get_json()["ok"]
r = client.delete(f"/api/arbeiten/{aid}")
assert r.get_json()["ok"]
assert client.get("/api/arbeiten").get_json() == []

# Settings
r = client.post("/api/einstellungen", json={"ocr_engine": "tesseract", "intervall": 15})
assert client.get("/api/einstellungen").get_json()["intervall"] == 15

print("SMOKE OK")
