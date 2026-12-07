import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import db


class TestDb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp)

    def tearDown(self):
        self.con.close()

    def test_insert_claim_finish(self):
        db.insert_document(self.con, doc_id="abc", hash="h1", dateipfad="a.jpg")
        self.assertTrue(db.hash_exists(self.con, "h1"))
        claimed = db.claim_eingang(self.con)
        self.assertEqual([r["id"] for r in claimed], ["abc"])
        self.assertEqual(db.count_status(self.con, "eingang"), 0)
        db.finish_document(self.con, "abc", {"fach": "Mathe", "datum": "2025-01-01",
                                             "typ": "Notiz", "titel": "T", "noten": ["2"],
                                             "datei": "abc.jpg", "rohtext": "x"}, "tesseract")
        row = db.get_document(self.con, "abc")
        self.assertEqual(row["status"], "pruefung")
        self.assertEqual(row["fach"], "Mathe")
        self.assertEqual(row["noten"], "2")
        self.assertEqual(db.naechstes_pruefung(self.con)["id"], "abc")

    def test_fail_zurueck_in_eingang(self):
        db.insert_document(self.con, doc_id="x", hash="h", dateipfad="x.jpg")
        db.claim_eingang(self.con)
        db.fail_document(self.con, "x", "kaputt")
        row = db.get_document(self.con, "x")
        self.assertEqual(row["status"], "eingang")
        self.assertEqual(row["fehler"], "kaputt")
        self.assertEqual(db.recent_fehler(self.con)[0]["fehler"], "kaputt")

    def test_settings_roundtrip(self):
        s = db.load_settings(self.con)
        self.assertEqual(s["intervall"], 10)
        db.save_settings(self.con, {"model": "llama3", "immich_api_key": "geheim", "boese": "x"})
        s = db.load_settings(self.con)
        self.assertEqual(s["model"], "llama3")
        self.assertNotIn("boese", s)
        self.assertEqual(db.masked_settings(self.con)["immich_api_key"], "••••")
        db.save_settings(self.con, {"immich_api_key": ""})
        self.assertEqual(db.load_settings(self.con)["immich_api_key"], "geheim")

    def test_retry_bis_fehler_status(self):
        db.insert_document(self.con, doc_id="r1", hash="hr", dateipfad="r.jpg")
        for i in range(3):
            db.claim_eingang(self.con)
            db.fail_document(self.con, "r1", f"versuch {i+1} kaputt")
        row = db.get_document(self.con, "r1")
        self.assertEqual(row["status"], "fehler")
        self.assertEqual(row["attempts"], 3)

    def test_heartbeat(self):
        self.assertFalse(db.worker_alive(self.con))
        db.set_heartbeat(self.con)
        self.assertTrue(db.worker_alive(self.con))


if __name__ == "__main__":
    unittest.main()
