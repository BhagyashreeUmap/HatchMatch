import os
from unittest.mock import MagicMock
import firebase_admin
from firebase_admin import credentials, firestore

from app.config import FIREBASE_KEY_PATH


if not firebase_admin._apps:
    if os.path.exists(FIREBASE_KEY_PATH):
        credential = credentials.Certificate(FIREBASE_KEY_PATH)
        firebase_admin.initialize_app(credential)
    else:
        try:
            firebase_admin.initialize_app()
        except Exception:
            pass

try:
    db = firestore.client()
except Exception:
    db = MagicMock()
