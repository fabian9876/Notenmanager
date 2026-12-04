import json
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


class TestImmichOcrEngine(unittest.TestCase):
    def test_ocr_fuer_datei_per_id(self):
        from notenmanager import immich_client
        aufrufe = []
        alt = immich_client._get
        def fake_get(url, key, timeout=60.0):
            aufrufe.append(url)
            if url.endswith("/ocr"):
                return json.dumps([{"text": "Klassenarbeit Mathe 10.03.2025 Note: 2"}]).encode()
            return b"[]"
        immich_client._get = fake_get
        try:
            text = immich_client.ocr_fuer_datei("http://immich:2283", "key", "immich_abc-123_IMG_0075.HEIC")
        finally:
            immich_client._get = alt
        self.assertIn("Klassenarbeit", text)
        self.assertTrue(aufrufe[0].endswith("/api/assets/abc-123/ocr"))

    def test_analysiere_datei_immich_fallback(self):
        from notenmanager import immich_client
        alt_ocr = immich_client.ocr_fuer_datei
        alt_datei = ocr_engine.datei_text
        immich_client.ocr_fuer_datei = lambda *a, **k: None
        ocr_engine.datei_text = lambda *a, **k: "Hausaufgabe Deutsch 2025-05-01 Note: 3"
        try:
            e = ocr_engine.analysiere_datei("foto.jpg",
                                           {"ocr_engine": "immich", "immich_url": "", "immich_api_key": ""},
                                           TYPEN)
        finally:
            immich_client.ocr_fuer_datei = alt_ocr
            ocr_engine.datei_text = alt_datei
        self.assertEqual(e["fach"], "Deutsch")
        self.assertEqual(e["typ"], "Hausaufgabe")


if __name__ == "__main__":
    unittest.main()
