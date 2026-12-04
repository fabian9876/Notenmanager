import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import stats


class TestStats(unittest.TestCase):
    def _schreibe_index(self, zeilen):
        tmp = Path(tempfile.mkdtemp())
        p = tmp / "index.csv"
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["nummer", "fach", "jahr", "datum", "typ", "titel", "noten", "dateipfad", "status"])
            w.writerows(zeilen)
        return p

    def test_durchschnitt_pro_fach(self):
        p = self._schreibe_index([
            [1, "Mathe", "2025", "2025-03-10", "Klassenarbeit", "KA 3", "2", "x.jpg", "bestaetigt"],
            [2, "Mathe", "2025", "2025-04-01", "Hausaufgabe", "HA", "1+; 3", "y.jpg", "korrigiert"],
            [1, "Deutsch", "2025", "2025-05-01", "Zeugnis", "Zeugnis", "", "z.pdf", "bestaetigt"],
        ])
        u = stats.uebersicht(p)
        self.assertEqual(len(u["eintraege"]), 3)
        self.assertEqual(u["faecher"]["Mathe"]["anzahl"], 2)
        self.assertAlmostEqual(u["faecher"]["Mathe"]["durchschnitt"], (2.0 + 1.0 + 3.0) / 3, places=2)
        self.assertIsNone(u["faecher"]["Deutsch"]["durchschnitt"])
        self.assertEqual([v["datum"] for v in u["faecher"]["Mathe"]["verlauf"]], ["2025-03-10", "2025-04-01"])

    def test_leere_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            u = stats.uebersicht(Path(tmp) / "index.csv")
        self.assertEqual(u, {"eintraege": [], "faecher": {}})

    def test_export_schreibt_dateien(self):
        import json
        p = self._schreibe_index([
            [1, "Mathe", "2025", "2025-03-10", "Klassenarbeit", "KA 3", "2", "x.jpg", "bestaetigt"],
        ])
        with tempfile.TemporaryDirectory() as tmp:
            d = stats.exportiere(Path(tmp) / "export", p)
            sensoren = json.loads((d / "sensoren.json").read_text(encoding="utf-8"))
            assert sensoren["faecher"]["Mathe"]["durchschnitt"] == 2.0
            assert (d / "faecher" / "Mathe.json").exists()
            assert (d / "alle.json").exists()


if __name__ == "__main__":
    unittest.main()
