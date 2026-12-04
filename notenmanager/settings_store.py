import json
import os
from pathlib import Path

import config
from notenmanager.ocr_engine import FACH_VORSCHLAEGE

SETTINGS_FILE = Path(os.environ.get("NM_SETTINGS_FILE", str(config.DATA_ROOT / "settings.json")))

DEFAULTS = {
    "faecher": list(FACH_VORSCHLAEGE),
    "ollama_url": config.OLLAMA_URL,
    "model": config.MODEL,
    "immich_url": config.IMMICH_URL,
    "immich_api_key": config.IMMICH_API_KEY,
    "ocr_engine": config.OCR_ENGINE,
    "intervall": 10,
}

ENV_MAP = {
    "ollama_url": "NM_OLLAMA_URL",
    "model": "NM_MODEL",
    "immich_url": "NM_IMMICH_URL",
    "immich_api_key": "NM_IMMICH_API_KEY",
    "ocr_engine": "NM_OCR_ENGINE",
    "intervall": "NM_INTERVALL",
}

MASK = "••••"


def load(path=None) -> dict:
    p = Path(path) if path else SETTINGS_FILE
    data = dict(DEFAULTS)
    for key, env in ENV_MAP.items():
        if os.environ.get(env):
            data[key] = os.environ[env]
    if p.exists():
        try:
            stored = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                data.update(stored)
        except (json.JSONDecodeError, OSError):
            pass
    if isinstance(data.get("intervall"), str):
        try:
            data["intervall"] = int(data["intervall"])
        except ValueError:
            data["intervall"] = DEFAULTS["intervall"]
    if isinstance(data.get("faecher"), str):
        data["faecher"] = [f.strip() for f in data["faecher"].split(",") if f.strip()]
    if not isinstance(data.get("faecher"), list) or not data["faecher"]:
        data["faecher"] = list(DEFAULTS["faecher"])
    return data


def save(partial: dict, path=None) -> dict:
    p = Path(path) if path else SETTINGS_FILE
    current = {}
    if p.exists():
        try:
            current = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            current = {}
    for key, value in partial.items():
        if key not in DEFAULTS:
            continue
        if key == "immich_api_key" and value in ("", None, MASK):
            continue
        current[key] = value
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    return load(p)


def masked(path=None) -> dict:
    data = load(path)
    if data.get("immich_api_key"):
        data["immich_api_key"] = MASK
    return data
