import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import db, sorter


class TestSorterDb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp)
        self.ablage = self.tmp / "Notenmanager"

    def tearDown(self):
        self.con.close()

    def test_in_ablage_nummeriert_und_schreibt_csv(self):
        db.insert_document(self.con, doc_id="d1", hash=None, dateipfad="d1.jpg", status="pruefung")
        quelle = self.tmp / "d1.jpg"
        quelle.write_bytes(b"bild")
        eintrag = {"fach": "Mathe", "datum": "2025-03-10", "typ": "Klassenarbeit", "titel": "KA Terme"}
        ziel = sorter.in_ablage(self.con, self.ablage, eintrag, quelle, "d1")
        self.assertTrue(str(ziel).endswith("Mathe/2025/01_2025-03-10_Klassenarbeit_KA_Terme.jpg"))
        self.assertEqual(db.get_document(self.con, "d1")["status"], "ablage")
        csv_text = (self.ablage / "index.csv").read_text(encoding="utf-8")
        self.assertIn("Mathe", csv_text)

    def test_naechste_nummer(self):
        eintrag = {"fach": "Mathe", "datum": "2025-03-10", "typ": "Notiz", "titel": "A"}
        quelle = self.tmp / "a.jpg"; quelle.write_bytes(b"x")
        db.insert_document(self.con, doc_id="d1", hash=None, dateipfad="a.jpg", status="pruefung")
        sorter.in_ablage(self.con, self.ablage, eintrag, quelle, "d1")
        self.assertEqual(sorter.naechste_nummer(self.con, "Mathe", "2025"), 2)


if __name__ == "__main__":
    unittest.main()
