import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import immich_client


class TestImmichAlbumSync(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.foto = self.tmp / "foto.jpg"
        self.foto.write_bytes(b"bild-daten")
        self.calls = []
        self._get, self._post, self._mp = immich_client._get, immich_client._post, immich_client._post_multipart
        immich_client._get = lambda url, key, timeout=60.0: self._fake_get(url)
        immich_client._post = lambda url, key, payload: self._fake_post(url, payload)
        immich_client._post_multipart = lambda *a: (201, json.dumps({"id": "asset-1"}).encode())

    def tearDown(self):
        immich_client._get, immich_client._post, immich_client._post_multipart = self._get, self._post, self._mp

    def _fake_get(self, url):
        if "/api/albums?" in url or url.endswith("/api/albums"):
            return json.dumps([{"id": "album-9", "albumName": "Noten – Mathe"}]).encode()
        if "/api/assets?checksum=" in url:
            return b"[]"
        raise AssertionError(url)

    def _fake_post(self, url, payload):
        self.calls.append((url, payload))
        return 201, json.dumps({"id": "album-neu"}).encode()

    def test_sync_in_album(self):
        import urllib.request
        orig = urllib.request.urlopen
        urllib.request.urlopen = lambda req, timeout=60: type("R", (), {"read": lambda s: b"[]", "status": 200})()
        try:
            r = immich_client.sync_in_album("http://immich:2283", "key", "Mathe", self.foto)
        finally:
            urllib.request.urlopen = orig
        self.assertTrue(r["ok"])
        self.assertEqual(r["albumId"], "album-9")
        self.assertEqual(r["assetId"], "asset-1")

    def test_album_wird_angelegt_wenn_fehlend(self):
        immich_client._get = lambda url, key, timeout=60.0: b"[]"
        r = immich_client.album_fuer_fach("http://immich:2283", "key", "Englisch")
        self.assertEqual(r, "album-neu")
        self.assertIn("Noten – Englisch", self.calls[0][1]["albumName"])


if __name__ == "__main__":
    unittest.main()
