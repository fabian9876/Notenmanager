import json
import urllib.error
import urllib.request
from pathlib import Path


def ist_konfiguriert(immich_url: str, api_key: str) -> bool:
    return bool(immich_url and api_key)


def _post_multipart(immich_url: str, api_key: str, path: str, felder: dict, datei_feld: str, datei_name: str, data: bytes):
    import uuid as _uuid
    boundary = _uuid.uuid4().hex
    body = b""
    for k, v in felder.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{datei_feld}\"; filename=\"{datei_name}\"\r\nContent-Type: application/octet-stream\r\n\r\n".encode() + data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{immich_url.rstrip('/')}{path}", data=body, method="POST",
        headers={"x-api-key": api_key, "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.read()


def album_fuer_fach(immich_url: str, api_key: str, fach: str) -> str:
    """Album-ID fürs Fach — wird angelegt, falls es nicht existiert."""
    name = f"Noten – {fach}"
    for a in json.loads(_get(f"{immich_url.rstrip('/')}/api/albums", api_key)):
        if a.get("albumName") == name:
            return a["id"]
    _, raw = _post(f"{immich_url.rstrip('/')}/api/albums", api_key,
                   {"albumName": name, "description": "Vom Notenmanager einsortiert"})
    return json.loads(raw)["id"]


def asset_hochladen(immich_url: str, api_key: str, dateipfad, ziel_name: str):
    """Lädt eine Datei nach Immich hoch (oder findet Duplikat per Checksum). Rückgabe: assetId."""
    import base64, hashlib
    from datetime import datetime, timezone
    data = Path(dateipfad).read_bytes()
    checksum = base64.b64encode(hashlib.sha1(data).digest()).decode()
    try:
        gef = json.loads(_get(f"{immich_url.rstrip('/')}/api/assets?checksum={checksum}", api_key))
        if gef:
            return gef[0]["id"]
    except Exception:
        pass
    now = datetime.now(timezone.utc).isoformat()
    _, raw = _post_multipart(
        immich_url, api_key, "/api/assets",
        {"deviceAssetId": f"notenmanager-{checksum[:16]}", "deviceId": "notenmanager",
         "assetType": "IMAGE", "fileCreatedAt": now, "fileModifiedAt": now, "isFavorite": "false"},
        "assetData", ziel_name, data)
    return json.loads(raw)["id"]


def asset_zu_album(immich_url: str, api_key: str, album_id: str, asset_id: str) -> None:
    req = urllib.request.Request(
        f"{immich_url.rstrip('/')}/api/albums/{album_id}/assets",
        data=json.dumps({"ids": [asset_id]}).encode(), method="PUT",
        headers={"x-api-key": api_key, "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=60).read()


def sync_in_album(immich_url: str, api_key: str, fach: str, dateipfad) -> dict:
    """Foto in das Fach-Album in Immich legen. Liefert {ok, assetId, albumId}."""
    if not ist_konfiguriert(immich_url, api_key):
        return {"ok": False, "fehler": "Immich nicht konfiguriert"}
    fach = fach or "Sonstiges"
    album_id = album_fuer_fach(immich_url, api_key, fach)
    asset_id = asset_hochladen(immich_url, api_key, dateipfad, Path(dateipfad).name)
    asset_zu_album(immich_url, api_key, album_id, asset_id)
    return {"ok": True, "assetId": asset_id, "albumId": album_id}


def _post(url: str, api_key: str, payload: dict, timeout: float = 60.0):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"x-api-key": api_key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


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
