import base64
import json
import re
import urllib.error
import urllib.request

PROMPT = """Du bekommst ein Foto eines schulischen Dokuments (Klassenarbeit, Hausaufgabe, Zeugnis oder Sonstiges).
Lies alle erkennbaren Informationen und gib AUSSCHLIESSLICH ein JSON-Objekt zurueck mit genau diesen Feldern:
{
  "fach": "Name des Schulfachs, z.B. Mathe, Deutsch, Englisch",
  "datum": "Datum des Dokuments im Format YYYY-MM-DD",
  "typ": "einer von: Klassenarbeit, Hausaufgabe, Zeugnis, Sonstiges",
  "titel": "kurzer beschreibender Titel, z.B. 'Klassenarbeit Terme'",
  "noten": ["alle erkannten Noten als Liste von Strings"]
}
Wenn ein Feld nicht erkennbar ist, nutze "Sonstiges" (typ), "unbekannt" (fach/titel) oder "" (datum/noten)."""


def ist_erreichbar(ollama_url: str, timeout: float = 2.0) -> bool:
    if not ollama_url or "://" not in ollama_url:
        return False
    try:
        with urllib.request.urlopen(f"{ollama_url.rstrip('/')}/api/tags", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def bild_auswerten(bild_pfad, ollama_url: str, model: str, timeout: float = 180.0) -> dict:
    with open(bild_pfad, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": PROMPT, "images": [b64]}],
        "format": "json",
        "stream": False,
    }
    req = urllib.request.Request(
        f"{ollama_url}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return json.loads(data["message"]["content"])


_DATUM_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
_DATUM_DE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


def _datum_parsen(text: str) -> str:
    m = _DATUM_ISO.search(text)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = _DATUM_DE.search(text)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return ""


def normalisiere_datum(wert) -> str:
    """Akzeptiert ISO (YYYY-MM-DD) und deutsch (TT.MM.JJJJ) — gibt ISO zurück."""
    return _datum_parsen(str(wert or ""))


def normalisiere_eintrag(rohdaten: dict, erlaubte_typen) -> dict:
    rohdaten = rohdaten if isinstance(rohdaten, dict) else {}

    fach = str(rohdaten.get("fach") or "").strip() or "unbekannt"
    fach = re.sub(r"[/\\]", "-", fach)

    datum = _datum_parsen(str(rohdaten.get("datum") or "").strip())

    typ = str(rohdaten.get("typ") or "").strip()
    if typ not in erlaubte_typen:
        for erlaubt in erlaubte_typen:
            if erlaubt.lower() in typ.lower():
                typ = erlaubt
                break
        else:
            typ = "Sonstiges"

    titel = str(rohdaten.get("titel") or "").strip() or "unbekannt"

    noten = rohdaten.get("noten")
    if not isinstance(noten, list):
        noten = [str(noten)] if noten else []
    noten = [str(n).strip() for n in noten if str(n).strip()]

    eintrag = {"fach": fach, "datum": datum, "typ": typ, "titel": titel, "noten": noten}
    if rohdaten.get("rohtext"):
        eintrag["rohtext"] = str(rohdaten["rohtext"])
    return eintrag
