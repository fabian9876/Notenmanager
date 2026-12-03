import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from notenmanager.ollama_client import normalisiere_eintrag

FACH_VORSCHLAEGE = [
    "Mathematik", "Mathe", "Deutsch", "Englisch", "Französisch", "Latein", "Spanisch",
    "Biologie", "Chemie", "Physik", "Informatik", "Geschichte", "Geografie", "Erdkunde",
    "Politik", "Gemeinschaftskunde", "Ethik", "Religion", "Kunst", "Musik", "Sport",
    "Wirtschaft", "Technik", "Hauswirtschaft",
]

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


def bild_text(bild_pfad, sprache: str = "deu") -> str:
    r = subprocess.run(
        ["tesseract", str(bild_pfad), "stdout", "-l", sprache],
        capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(f"tesseract-Fehler: {r.stderr.strip()}")
    return r.stdout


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
    for f in faecher:
        if f.lower() in niedrig:
            fach = "Mathe" if f == "Mathematik" else f
            break

    noten = re.findall(r"(?:Note|Bewertung)[:\s]*([1-6][+-]?)", text, flags=re.IGNORECASE)
    titel = zeilen[0] if zeilen else "unbekannt"

    return normalisiere_eintrag(
        {"fach": fach, "datum": datum, "typ": typ, "titel": titel, "noten": noten},
        erlaubte_typen)
