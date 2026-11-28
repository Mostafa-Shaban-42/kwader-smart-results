"""Firebase initialization. Supports Railway via GOOGLE_APPLICATION_CREDENTIALS_JSON env."""
import os, json
import firebase_admin
from firebase_admin import credentials, firestore
from backend.core.config import settings

_db = None

def get_db():
    global _db
    if _db is not None:
        return _db

    if not firebase_admin._apps:
        # 1. Railway - له الأولوية، زي ما هو
        cred_json = os.getenv("GOOGLE_APPLICATION_CREDENTIALS_JSON")
        if cred_json:
            cred = credentials.Certificate(json.loads(cred_json))
            firebase_admin.initialize_app(cred, {"projectId": settings.FIREBASE_PROJECT_ID})
        else:
            # 2. Local - بيدور في كل الأماكن اللي ممكن تكون حاطط فيها الملف
            here = os.path.dirname(os.path.abspath(__file__))  # backend/database/
            backend_dir = os.path.dirname(here)                 # backend/
            project_root = os.path.dirname(backend_dir)         # kwader smart results/ <- انت حاطه هنا
            cwd = os.getcwd()

            local_key = None
            for p in [
                os.path.join(project_root, "serviceAccountKey.json"),  # بره جنب backend و frontend ✅
                os.path.join(cwd, "serviceAccountKey.json"),           # نفس المكان لو شغلت من الرووت
                os.path.join(backend_dir, "serviceAccountKey.json"),   # جوه backend/
                os.path.join(here, "serviceAccountKey.json"),          # جوه backend/database/
            ]:
                if os.path.exists(p):
                    local_key = p
                    print(f"✅ Firebase key found: {p}")
                    break

            if local_key:
                cred = credentials.Certificate(local_key)
                firebase_admin.initialize_app(cred, {"projectId": settings.FIREBASE_PROJECT_ID})
            else:
                # 3. زي ما كان
                cred = credentials.ApplicationDefault()
                firebase_admin.initialize_app(cred, {"projectId": settings.FIREBASE_PROJECT_ID})

    _db = firestore.client()
    return _db