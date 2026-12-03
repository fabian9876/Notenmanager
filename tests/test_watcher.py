import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import settings_store, watcher


class TestWatcherRobustheit(unittest.TestCase):
    def test_immich_fehler_bricht_lauf_nicht_ab(self):
        alt = settings_store.load
        settings_store.load = lambda path=None: {
            "ollama_url": "http://127.0.0.1:1", "model": "x",
            "immich_url": "http://127.0.0.1:1", "immich_api_key": "k",
            "ocr_engine": "tesseract", "intervall": 10,
        }
        try:
            with tempfile.TemporaryDirectory() as tmp:
                r = watcher.verarbeite_eingang(Path(tmp))
        finally:
            settings_store.load = alt
        self.assertIn("fehler", r)
        self.assertTrue(any("Immich" in f.get("fehler", "") for f in [r.get("immich", {})] if isinstance(f, dict)) or r["fehler"])


if __name__ == "__main__":
    unittest.main()
