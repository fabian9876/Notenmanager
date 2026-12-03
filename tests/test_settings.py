import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import settings_store


class TestSettingsStore(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.datei = self.tmp / "settings.json"

    def test_defaults_ohne_datei(self):
        s = settings_store.load(self.datei)
        self.assertEqual(s["ollama_url"], "http://localhost:11434")
        self.assertEqual(s["intervall"], 10)

    def test_speichern_und_laden(self):
        settings_store.save({"model": "llama3.2-vision", "intervall": 30}, self.datei)
        s = settings_store.load(self.datei)
        self.assertEqual(s["model"], "llama3.2-vision")
        self.assertEqual(s["intervall"], 30)
        self.assertEqual(s["ollama_url"], "http://localhost:11434")

    def test_api_key_maskiert_und_bleibt_bei_leer(self):
        settings_store.save({"immich_api_key": "geheim123"}, self.datei)
        self.assertEqual(settings_store.masked(self.datei)["immich_api_key"], "••••")
        settings_store.save({"immich_api_key": ""}, self.datei)
        self.assertEqual(settings_store.load(self.datei)["immich_api_key"], "geheim123")

    def test_env_ueberschreibt_defaults(self):
        os.environ["NM_MODEL"] = "env-model"
        try:
            s = settings_store.load(self.datei)
        finally:
            del os.environ["NM_MODEL"]
        self.assertEqual(s["model"], "env-model")

    def test_unbekannte_keys_werden_ignoriert(self):
        settings_store.save({"boese": "x"}, self.datei)
        self.assertNotIn("boese", json.loads(self.datei.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
