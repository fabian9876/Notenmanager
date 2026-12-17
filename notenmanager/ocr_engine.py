import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from notenmanager import immich_client, ollama_client
from notenmanager.ollama_client import normalisiere_eintrag

FACH_VORSCHLAEGE = [
    "Mathematik", "Mathe", "Deutsch", "Englisch", "Französisch", "Latein", "Spanisch",
    "Biologie", "Chemie", "Physik", "Informatik", "Geschichte", "Geografie", "Erdkunde",
    "Politik", "Gemeinschaftskunde", "Ethik", "Religion", "Kunst", "Musik", "Sport",
    "Wirtschaft", "Technik", "Hauswirtschaft",
]

NOTEN_WORT = {
    "sehr gut": "1", "gut": "2", "befriedigend": "3",
    "ausreichend": "4", "mangelhaft": "5", "ungenuegend": "6", "ungenügend": "6",
}

_TYP_KEYWORDS = [
    ("zeugnis", "Zeugnis"),
    ("klassenarbeit", "Klassenarbeit"),
    ("klausur", "Klassenarbeit"),
    ("test", "Klassenarbeit"),
    ("hausaufgabe", "Hausaufgabe"),
    ("referat", "Sonstiges"),
]


def ist_verfuegbar() -> bool:
    return shutil.which("tesseract") is not None


def _max_breite() -> int:
    import os
    try:
        return max(800, int(os.environ.get("NM_OCR_MAX_WIDTH", "1600")))
    except ValueError:
        return 1600


def _vorverarbeite(bild_pfad):
    from PIL import Image, ImageOps
    im = Image.open(bild_pfad).convert("L")
    im = ImageOps.autocontrast(im)
    ziel = _max_breite()
    if im.width < ziel:
        faktor = ziel / im.width
        im = im.resize((ziel, int(im.height * faktor)), Image.LANCZOS)
    return im


def bild_text(bild_pfad, sprache: str = "deu") -> str:
    im = _vorverarbeite(bild_pfad)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "ocr.jpg"
        im.save(tmp, quality=90)
        r = subprocess.run(
            ["tesseract", str(tmp), "stdout", "-l", sprache, "--psm", "6"],
            capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        if "not found" in r.stderr or r.returncode == 127:
            raise RuntimeError("Tesseract nicht installiert (Image ohne tesseract gebaut). "
                               "Engine wechseln (manuell/Immich/Ollama) oder Tesseract nachladen: "
                               "docker exec -u root notenmanager sh -c 'apt-get update && apt-get install -y tesseract-ocr tesseract-ocr-deu'")
        raise RuntimeError(f"tesseract-Fehler: {r.stderr.strip()}")
    return r.stdout


def tesseract_verfuegbar() -> bool:
    import shutil
    return shutil.which("tesseract") is not None


def preview_jpg(pfad, ziel) -> Path:
    from PIL import Image
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()  # HEIC/HEIF ohne Extra-Schritt lesbar
    except ImportError:
        pass
    p, z = Path(pfad), Path(ziel)
    if p.suffix.lower() == ".pdf":
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(
                ["pdftoppm", "-png", "-r", "150", "-f", "1", "-l", "1", str(p), f"{td}/s"],
                check=True, timeout=120)
            seite = sorted(Path(td).glob("s*.png"))[0]
            Image.open(seite).convert("RGB").save(z, quality=88)
    else:
        try:
            Image.open(p).convert("RGB").save(z, quality=88)
        except Exception:
            import hashlib as _hl
            farbe = "#%02x%02x%02x" % tuple(int(_hl.md5(p.name.encode()).hexdigest()[i:i+2], 16) for i in (0, 2, 4))
            from PIL import ImageDraw, ImageFont
            im = Image.new("RGB", (900, 1200), farbe)
            dr = ImageDraw.Draw(im)
            dr.rectangle([60, 480, 840, 720], outline="#ffffff", width=4)
            dr.text((90, 520), "nicht anzeigbar", fill="#ffffff", font=ImageFont.load_default(size=36))
            dr.text((90, 580), p.name[:40], fill="#ffffff", font=ImageFont.load_default(size=24))
            im.save(z, quality=88)
    return z


def pdf_text(pdf_pfad, sprache: str = "deu") -> str:
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(
            ["pdftoppm", "-png", "-r", "200", "-f", "1", "-l", "1", str(pdf_pfad), f"{td}/seite"],
            check=True, timeout=180)
        seiten = sorted(Path(td).glob("seite*.png"))
        if not seiten:
            raise RuntimeError("PDF enthält keine Seite")
        return bild_text(seiten[0], sprache)


def datei_text(pfad, sprache: str = "deu") -> str:
    p = Path(pfad)
    if p.suffix.lower() == ".pdf":
        return pdf_text(p, sprache)
    if p.suffix.lower() in (".heic", ".heif"):
        import pillow_heif
        from PIL import Image
        pillow_heif.register_heif_opener()
        with tempfile.TemporaryDirectory() as td:
            jpg = Path(td) / "bild.jpg"
            Image.open(p).convert("RGB").save(jpg, quality=90)
            return bild_text(jpg, sprache)
    return bild_text(p, sprache)


def extrahiere_eintrag(text: str, erlaubte_typen, faecher=None) -> dict:
    faecher = faecher or FACH_VORSCHLAEGE
    zeilen = [z.strip() for z in text.splitlines() if z.strip()]
    niedrig = text.lower()

    datum = ""
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if m:
        datum = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    else:
        m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
        if m:
            datum = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    typ = "Sonstiges"
    for keyword, t in _TYP_KEYWORDS:
        if keyword in niedrig:
            typ = t
            break

    fach = "unbekannt"
    norm = niedrig.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    for f in faecher:
        if f.lower() in niedrig or f.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue") in norm:
            fach = "Mathe" if f == "Mathematik" else f
            break

    noten = re.findall(
        r"(?:Note|Bewertung|Leistung)[:;\s]*([1-6][+-]?|sehr gut|gut|befriedigend|ausreichend|mangelhaft|ungenüg\w*)",
        text, flags=re.IGNORECASE)
    noten = [NOTEN_WORT.get(n.lower(), n) for n in noten]
    titel = zeilen[0] if zeilen else "unbekannt"

    return normalisiere_eintrag(
        {"fach": fach, "datum": datum, "typ": typ, "titel": titel, "noten": noten,
         "rohtext": text[:2000]},
        erlaubte_typen)


def analysiere_datei(pfad, s: dict, erlaubte_typen) -> dict:
    engine = s.get("ocr_engine", "tesseract")
    faecher = s.get("faecher")
    if engine == "immich":
        text = immich_client.ocr_fuer_datei(s.get("immich_url", ""), s.get("immich_api_key", ""), Path(pfad).name)
        if text is None:
            text = datei_text(pfad)
        return extrahiere_eintrag(text, erlaubte_typen, faecher=faecher)
    if engine == "ollama":
        if Path(pfad).suffix.lower() == ".pdf":
            raise RuntimeError("PDF wird nur mit OCR-Engine 'tesseract' oder 'immich' unterstützt")
        roh = ollama_client.bild_auswerten(pfad, s["ollama_url"], s["model"])
        return ollama_client.normalisiere_eintrag(roh, erlaubte_typen)
    return extrahiere_eintrag(datei_text(pfad), erlaubte_typen, faecher=faecher)
