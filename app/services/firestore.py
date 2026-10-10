
import firebase_admin
from firebase_admin import credentials, firestore

from app.config import FIREBASE_KEY_PATH


if not firebase_admin._apps:
    credential = credentials.Certificate(FIREBASE_KEY_PATH)
    firebase_admin.initialize_app(credential)


db = firestore.client()
