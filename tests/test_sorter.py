import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notenmanager import immich_client, ollama_client, sorter


class TestSorter(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ablage = self.tmp / "Notenmanager"
        self.index = self.ablage / "index.csv"

    def _eintrag(self, **kw):
        basis = {"fach": "Mathe", "datum": "2025-03-10", "typ": "Klassenarbeit",
                 "titel": "Klassenarbeit Terme", "noten": ["2"]}
        basis.update(kw)
        return basis

    def test_naechste_nummer_leer(self):
        self.assertEqual(sorter.naechste_nummer(self.ablage, "Mathe", "2025"), 1)

    def test_naechste_nummer_fortlaufend(self):
        ziel_dir = self.ablage / "Mathe" / "2025"
        ziel_dir.mkdir(parents=True)
        (ziel_dir / "01_2025-01-05_Hausaufgabe_a.pdf").touch()
        (ziel_dir / "03_2025-02-01_Klassenarbeit_b.pdf").touch()
        self.assertEqual(sorter.naechste_nummer(self.ablage, "Mathe", "2025"), 4)
        self.assertEqual(sorter.naechste_nummer(self.ablage, "Deutsch", "2025"), 1)

    def test_dateiname_sanitisierung(self):
        name = sorter.dateiname(2, "2025-03-10", "Klassenarbeit", "KA: Terme & Co!", ".jpg")
        self.assertEqual(name, "02_2025-03-10_Klassenarbeit_KA_Terme_Co.jpg")

    def test_in_ablage_verschiebt_und_schreibt_index(self):
        quelle = self.tmp / "foto.jpg"
        quelle.write_bytes(b"fake")
        ziel = sorter.in_ablage(self.ablage, self.index, self._eintrag(), quelle)
        self.assertTrue(ziel.exists())
        self.assertFalse(quelle.exists())
        self.assertEqual(ziel.name, "01_2025-03-10_Klassenarbeit_Klassenarbeit_Terme.jpg")
        with open(self.index, encoding="utf-8") as f:
            zeilen = list(csv.reader(f))
        self.assertEqual(zeilen[0], sorter.INDEX_HEADER)
        self.assertEqual(zeilen[1][0], "1")
        self.assertEqual(zeilen[1][1], "Mathe")
        self.assertEqual(zeilen[1][8], "bestaetigt")
        zweite = sorter.in_ablage(self.ablage, self.index, self._eintrag(datum="2025-04-01"), self.tmp / "b.jpg" if (self.tmp / "b.jpg").write_bytes(b"x") or True else None)
        self.assertTrue(zweite.name.startswith("02_"))

    def test_jahr_aus_datum(self):
        self.assertEqual(sorter.jahr_aus_datum("2025-03-10"), "2025")
        self.assertEqual(sorter.jahr_aus_datum(""), "unbekannt")


class TestNormalisierung(unittest.TestCase):
    def test_normalisiere_faengt_muelltyp_ab(self):
        e = ollama_client.normalisiere_eintrag(
            {"fach": "Mathe/2", "datum": "10.3.2025", "typ": "Klausur", "titel": "", "noten": "2"},
            ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Sonstiges"])
        self.assertEqual(e["fach"], "Mathe-2")
        self.assertEqual(e["datum"], "2025-03-10")
        self.assertEqual(e["typ"], "Sonstiges")
        self.assertEqual(e["titel"], "unbekannt")
        self.assertEqual(e["noten"], ["2"])

    def test_normalisiere_leer(self):
        e = ollama_client.normalisiere_eintrag({}, ["Sonstiges"])
        self.assertEqual(e["fach"], "unbekannt")
        self.assertEqual(e["datum"], "")
        self.assertEqual(e["typ"], "Sonstiges")
        self.assertEqual(e["noten"], [])


class TestImmich(unittest.TestCase):
    def test_neue_assets_sortiert_und_parst(self):
        roh = [
            {"id": "b", "originalFileName": "b.jpg", "fileCreatedAt": "2025-05-02T10:00:00Z"},
            {"id": "a", "originalFileName": "a.jpg", "localDateTime": "2025-05-01T09:00:00Z"},
        ]
        urls = []
        alt = immich_client._get
        def fake_get(url, key, timeout=60.0):
            urls.append(url)
            return json.dumps(roh).encode()
        immich_client._get = fake_get
        try:
            assets = immich_client.neue_assets("http://immich:2283", "key", seit="2025-05-01T00:00:00Z")
        finally:
            immich_client._get = alt
        self.assertEqual([a["id"] for a in assets], ["a", "b"])
        self.assertIn("takenAfter=2025-05-01", urls[0])

    def test_sync_ohne_konfiguration_inaktiv(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = immich_client.sync("", "", Path(tmp) / "state.json", Path(tmp) / "eingang", {".jpg"})
        self.assertEqual(r, {"aktiv": False, "neu": 0})


if __name__ == "__main__":
    unittest.main()
