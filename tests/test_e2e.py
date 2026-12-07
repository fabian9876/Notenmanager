"""End-to-End-Test des Kerns: Upload -> OCR -> Bearbeiten -> Uebernehmen -> Ablage -> Uebersicht."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import core, db, ocr_engine, stats


class TestCoreEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp)
        self._alt = ocr_engine.analysiere_datei
        ocr_engine.analysiere_datei = lambda p, s, t: {
            "fach": "Mathe", "datum": "2025-03-10", "typ": "Klassenarbeit",
            "titel": "KA Nr. 3", "noten": ["2"], "rohtext": "KA Mathe 10.03.2025 Note: 2"}

    def tearDown(self):
        ocr_engine.analysiere_datei = self._alt

    def test_kompletter_kern_loop(self):
        # 1. Arbeit anlegen
        arbeit = db.create_arbeit(self.con, fach="Mathe", datum="2025-03-10",
                                  typ="Klassenarbeit", titel="KA Nr. 3")
        aid = arbeit["id"]

        # 2. Zwei Fotos hochladen (eins Duplikat)
        r1 = core.handle_upload(self.tmp, aid, "Seite1.jpg", b"foto-eins")
        r2 = core.handle_upload(self.tmp, aid, "Seite2.jpg", b"foto-zwei")
        r3 = core.handle_upload(self.tmp, aid, "Seite1b.jpg", b"foto-eins")
        self.assertTrue(r1["ok"] and r2["ok"])
        self.assertTrue(r3.get("duplikat"))

        # 3. Worker verarbeitet
        res = core.process_pending(self.tmp)
        self.assertEqual(res["verarbeitet"], 2)
        self.assertEqual(res["fehler"], [])

        # 4. Beide Dokumente sind in Prüfung mit OCR-Feldern
        docs = db.dokumente_der_arbeit(self.con, aid)
        self.assertEqual(len(docs), 2)
        self.assertTrue(all(d["status"] == "pruefung" for d in docs))
        self.assertTrue(all(d["fach"] == "Mathe" for d in docs))
        for d in docs:
            self.assertTrue((self.tmp / "zur_pruefung" / d["dateipfad"]).exists())

        # 5. Felder korrigieren + uebernehmen
        db.update_fields(self.con, docs[0]["id"], "Mathe", "2025-03-10", "Klassenarbeit", "KA Nr. 3 korrigiert")
        ziel = core.confirm(self.tmp, docs[0]["id"])
        self.assertIn("Notenmanager/Mathe/2025/", str(ziel))
        self.assertTrue(ziel.exists())

        # 6. Manuelle Notiz
        core.manual_note(self.tmp, aid, "Mündliche Note", "1+")

        # 7. Ablage + Uebersicht stimmen
        rows = db.alle_ablage_rows(self.con)
        self.assertEqual(len(rows), 2)
        u = stats.uebersicht_aus_eintraege(rows)
        self.assertEqual(u["faecher"]["Mathe"]["anzahl"], 2)
        self.assertAlmostEqual(u["faecher"]["Mathe"]["durchschnitt"], (2.0 + 1.0) / 2, places=2)
        self.assertTrue((self.tmp / "Notenmanager" / "index.csv").exists())

    def test_engine_off_kein_ocr(self):
        con2 = db.connect(self.tmp)
        db.save_settings(con2, {"ocr_engine": "off"})
        arbeit = db.create_arbeit(con2, fach="Deutsch", datum="2025-05-01", typ="Zeugnis", titel="Halbjahr")
        core.handle_upload(self.tmp, arbeit["id"], "Z.jpg", b"foto-zeugnis")
        res = core.process_pending(self.tmp)
        self.assertEqual(res["verarbeitet"], 1)
        doc = db.dokumente_der_arbeit(con2, arbeit["id"])[0]
        self.assertEqual(doc["fach"], "Deutsch")
        self.assertEqual(doc["noten"], "")
        self.assertEqual(doc["status"], "pruefung")


if __name__ == "__main__":
    unittest.main()
