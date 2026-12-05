import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import stats

ROWS = [
    {"id": "1", "fach": "Mathe", "datum": "2025-03-10", "typ": "Klassenarbeit", "titel": "KA 3", "noten": "2", "dateipfad": "a.jpg"},
    {"id": "2", "fach": "Mathe", "datum": "2025-04-01", "typ": "Hausaufgabe", "titel": "HA", "noten": "1+;3", "dateipfad": "b.jpg"},
    {"id": "3", "fach": "Deutsch", "datum": "2025-05-01", "typ": "Zeugnis", "titel": "Zeugnis", "noten": "", "dateipfad": "c.pdf"},
]


class TestStats(unittest.TestCase):
    def test_durchschnitt_und_verlauf(self):
        u = stats.uebersicht_aus_eintraege(ROWS)
        self.assertEqual(len(u["eintraege"]), 3)
        self.assertEqual(u["faecher"]["Mathe"]["anzahl"], 2)
        self.assertAlmostEqual(u["faecher"]["Mathe"]["durchschnitt"], (2.0 + 1.0 + 3.0) / 3, places=2)
        self.assertIsNone(u["faecher"]["Deutsch"]["durchschnitt"])
        self.assertEqual([v["datum"] for v in u["faecher"]["Mathe"]["verlauf"]], ["2025-03-10", "2025-04-01"])

    def test_verbale_note(self):
        self.assertEqual(stats.noten_zahl("befriedigend"), [3.0])

    def test_export(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = stats.exportiere(Path(tmp) / "export", ROWS)
            sensoren = json.loads((d / "sensoren.json").read_text(encoding="utf-8"))
            self.assertEqual(sensoren["faecher"]["Mathe"]["durchschnitt"], 2.0)
            self.assertTrue((d / "faecher" / "Mathe.json").exists())


if __name__ == "__main__":
    unittest.main()
