import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent  # Repo-Root
WEB_DIR = PROJECT_ROOT / "web"
DATA_ROOT = Path(os.environ.get("NM_DATA_DIR", str(PROJECT_ROOT)))

EINGANG = DATA_ROOT / "eingang"
PRUEFUNG = DATA_ROOT / "zur_pruefung"
ABLAGE = DATA_ROOT / "Notenmanager"
INDEX_CSV = ABLAGE / "index.csv"

OLLAMA_URL = "http://localhost:11434"
MODEL = "qwen2.5vl"

IMMICH_URL = ""
IMMICH_API_KEY = ""

OCR_ENGINE = "ollama"
IMMICH_STATE = DATA_ROOT / "immich_state.json"

ERLAUBTE_ENDUNGEN = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".pdf",
                      ".tif", ".tiff", ".bmp", ".gif"}

TYPEN = ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Notiz", "Sonstiges"]
