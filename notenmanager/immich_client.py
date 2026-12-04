import json
import urllib.error
import urllib.request
from pathlib import Path


def ist_konfiguriert(immich_url: str, api_key: str) -> bool:
    return bool(immich_url and api_key)


def _get(url: str, api_key: str, timeout: float = 60.0) -> bytes:
    req = urllib.request.Request(url, headers={"x-api-key": api_key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def neue_assets(immich_url: str, api_key: str, seit: str | None = None) -> list:
    url = f"{immich_url.rstrip('/')}/api/assets?type=IMAGE"
    if seit:
        url += f"&takenAfter={seit}"
    data = json.loads(_get(url, api_key))
    assets = []
    for a in data if isinstance(data, list) else []:
        assets.append({
            "id": str(a.get("id", "")),
            "name": a.get("originalFileName") or "foto.jpg",
            "taken": a.get("fileCreatedAt") or a.get("localDateTime") or "",
        })
    assets.sort(key=lambda x: x["taken"])
    return assets


def asset_herunterladen(immich_url: str, api_key: str, asset_id: str, ziel: Path) -> None:
    data = _get(f"{immich_url.rstrip('/')}/api/assets/{asset_id}/original", api_key)
    Path(ziel).write_bytes(data)


def asset_ocr_text(immich_url: str, api_key: str, asset_id: str) -> str:
    data = json.loads(_get(f"{immich_url.rstrip('/')}/api/assets/{asset_id}/ocr", api_key))
    if isinstance(data, list):
        return "\n".join(str(x.get("text", "")) for x in data if isinstance(x, dict))
    if isinstance(data, dict):
        return str(data.get("text", ""))
    return ""


def ocr_fuer_datei(immich_url: str, api_key: str, dateiname: str) -> str | None:
    if not ist_konfiguriert(immich_url, api_key):
        return None
    name = Path(dateiname).name
    asset_id = None
    if name.startswith("immich_"):
        teile = name.split("_", 2)
        if len(teile) == 3 and teile[1]:
            asset_id = teile[1]
    if asset_id is None:
        for a in neue_assets(immich_url, api_key):
            if Path(a["name"]).name == name:
                asset_id = a["id"]
                break
    if asset_id is None:
        return None
    text = asset_ocr_text(immich_url, api_key, asset_id)
    return text or None


def sync(immich_url: str, api_key: str, state_file: Path, eingang: Path, erlaubte_endungen) -> dict:
    if not ist_konfiguriert(immich_url, api_key):
        return {"aktiv": False, "neu": 0}
    eingang.mkdir(parents=True, exist_ok=True)
    state = {}
    if Path(state_file).exists():
        try:
            state = json.loads(Path(state_file).read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            state = {}
    seit = state.get("lastTaken")
    assets = neue_assets(immich_url, api_key, seit)
    neu, newest = 0, seit
    for a in assets:
        if not a["id"] or Path(a["name"]).suffix.lower() not in erlaubte_endungen:
            continue
        ziel = eingang / f"immich_{a['id']}_{Path(a['name']).name}"
        if ziel.exists():
            continue
        asset_herunterladen(immich_url, api_key, a["id"], ziel)
        neu += 1
        if a["taken"] and (newest is None or a["taken"] > newest):
            newest = a["taken"]
    Path(state_file).write_text(json.dumps({"lastTaken": newest}), encoding="utf-8")
    return {"aktiv": True, "neu": neu, "lastTaken": newest}
