from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

EINGANG = PROJECT_ROOT / "eingang"
PRUEFUNG = PROJECT_ROOT / "zur_pruefung"
ABLAGE = PROJECT_ROOT / "Notenmanager"
INDEX_CSV = ABLAGE / "index.csv"

OLLAMA_URL = "http://localhost:11434"
MODEL = "qwen2.5vl"

ERLAUBTE_ENDUNGEN = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".pdf"}

TYPEN = ["Klassenarbeit", "Hausaufgabe", "Zeugnis", "Sonstiges"]
