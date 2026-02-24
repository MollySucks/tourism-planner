import logging
import os
from datetime import datetime

import firebase_admin
from firebase_admin import credentials, firestore

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# Firebase init (runs once)
# ─────────────────────────────────────────────────────────────
_db = None

def get_db():
    global _db
    if _db is None:
        if not firebase_admin._apps:
            # Path to your service account key file
            cred_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "serviceAccountKey.json")
            cred = credentials.Certificate(cred_path)
            firebase_admin.initialize_app(cred)
        _db = firestore.client()
    return _db



# ─────────────────────────────────────────────────────────────
# Save itinerary (creates new document)
# ─────────────────────────────────────────────────────────────
async def save_itinerary(user_id: str, itinerary: dict) -> str:
    """
    Save a new itinerary to Firestore.
    Returns the auto-generated document ID.
    """
    try:
        db = get_db()
        doc_data = {
            "user_id": user_id,
            "itinerary": itinerary,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }
        _, doc_ref = db.collection("itineraries").add(doc_data)
        logger.info(f"[firebase] saved itinerary: {doc_ref.id} for user: {user_id}")
        return doc_ref.id
    except Exception as e:
        logger.error(f"[firebase] save_itinerary error: {e}")
        raise


# ─────────────────────────────────────────────────────────────
# Get itinerary by ID
# ─────────────────────────────────────────────────────────────
async def get_itinerary(itinerary_id: str) -> dict | None:
    """
    Fetch a single itinerary document by its ID.
    Returns None if not found.
    """
    try:
        db = get_db()
        doc = db.collection("itineraries").document(itinerary_id).get()
        if not doc.exists:
            return None
        return {"id": doc.id, **doc.to_dict()}
    except Exception as e:
        logger.error(f"[firebase] get_itinerary error: {e}")
        raise


# ─────────────────────────────────────────────────────────────
# Update itinerary (patch existing document)
# ─────────────────────────────────────────────────────────────
async def update_itinerary(itinerary_id: str, patch: dict) -> bool:
    """
    Update an existing itinerary document in Firestore.
    Uses merge=True so only provided fields are updated.

    patch can contain:
      - itinerary          : updated stops list (after user drag/drop)
      - user_customization : metadata about the user's edits
      - meta / slot_template etc (optional)
    """
    if not itinerary_id:
        raise ValueError("itinerary_id is required")
    try:
        db = get_db()
        doc_ref = db.collection("itineraries").document(itinerary_id)
        patch_out = dict(patch or {})
        patch_out["updated_at"] = datetime.utcnow().isoformat()
        # merge=True keeps existing fields untouched
        doc_ref.set(patch_out, merge=True)
        logger.info(f"[firebase] updated itinerary: {itinerary_id}")
        return True
    except Exception as e:
        logger.error(f"[firebase] update_itinerary error: {e}")
        raise


# ─────────────────────────────────────────────────────────────
# Get all saved itineraries for a user
# ─────────────────────────────────────────────────────────────
async def get_user_itineraries(user_id: str) -> list:
    """
    Fetch all itineraries saved by a given user.
    """
    try:
        db = get_db()
        docs = (
            db.collection("itineraries")
            .where("user_id", "==", user_id)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .stream()
        )
        return [{"id": d.id, **d.to_dict()} for d in docs]
    except Exception as e:
        logger.error(f"[firebase] get_user_itineraries error: {e}")
        raise


# ─────────────────────────────────────────────────────────────
# Save place rating
# ─────────────────────────────────────────────────────────────
async def save_place_rating(
    user_id: str, place_id: str, rating: float, review: str = ""
) -> str:
    """
    Save a user's rating for a place.
    Returns the new rating document ID.
    """
    try:
        db = get_db()
        doc_data = {
            "user_id": user_id,
            "place_id": place_id,
            "rating": rating,
            "review": review,
            "created_at": datetime.utcnow().isoformat(),
        }
        _, doc_ref = db.collection("place_ratings").add(doc_data)
        logger.info(f"[firebase] saved rating: {doc_ref.id}")
        return doc_ref.id
    except Exception as e:
        logger.error(f"[firebase] save_place_rating error: {e}")
        raise
