import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import ocr_engine

TYPEN = ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Sonstiges"]


class TestExtrahiere(unittest.TestCase):
    def test_klassenarbeit_deutsch(self):
        text = "Klassenarbeit Nr. 3\nMathematik, Klasse 9b\n10.03.2025\nBearbeitungszeit 45 Minuten\nNote: 2"
        e = ocr_engine.extrahiere_eintrag(text, TYPEN)
        self.assertEqual(e["fach"], "Mathe")
        self.assertEqual(e["datum"], "2025-03-10")
        self.assertEqual(e["typ"], "Klassenarbeit")
        self.assertEqual(e["titel"], "Klassenarbeit Nr. 3")
        self.assertEqual(e["noten"], ["2"])

    def test_zeugnis_mit_iso_datum(self):
        text = "Zeugnis\nDeutsch\n2025-07-25\nNote: 1+"
        e = ocr_engine.extrahiere_eintrag(text, TYPEN)
        self.assertEqual(e["typ"], "Zeugnis")
        self.assertEqual(e["fach"], "Deutsch")
        self.assertEqual(e["datum"], "2025-07-25")
        self.assertEqual(e["noten"], ["1+"])

    def test_leer_und_unbekannt(self):
        e = ocr_engine.extrahiere_eintrag("", TYPEN)
        self.assertEqual(e["fach"], "unbekannt")
        self.assertEqual(e["datum"], "")
        self.assertEqual(e["typ"], "Sonstiges")
        self.assertEqual(e["noten"], [])


class TestPreview(unittest.TestCase):
    def test_preview_jpg_aus_png(self):
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "foto.png"
            Image.new("RGB", (100, 140), "white").save(src)
            ziel = ocr_engine.preview_jpg(src, Path(tmp) / "preview.jpg")
            self.assertTrue(ziel.exists())
            with Image.open(ziel) as im:
                self.assertEqual(im.format, "JPEG")


if __name__ == "__main__":
    unittest.main()
