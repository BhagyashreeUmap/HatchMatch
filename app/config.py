
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

FIREBASE_KEY_PATH = os.getenv(
    "FIREBASE_KEY_PATH",
    str(BASE_DIR / "secrets" / "firebase-key.json"),
)
