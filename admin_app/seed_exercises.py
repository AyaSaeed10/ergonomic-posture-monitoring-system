"""
Upload the exercises from shared/exercises_data.py to Firestore (exercises/{id}).

Only exercises that are NOT in Firestore yet are uploaded, so running it again
never overwrites what the admin changed (hidden exercises, edited text...).

Run from the project root:
    python -m admin_app.seed_exercises
"""

from firebase_admin import firestore

import admin_app.core.admin_service  # noqa: F401  (starts Firebase Admin with the key)
from shared.exercises_data import EXERCISES

db = firestore.client()

for order, exercise in enumerate(EXERCISES):
    document = db.collection("exercises").document(exercise["id"])
    if document.get().exists:
        print(f"skip      {exercise['id']} (already in Firestore)")
        continue
    document.set({**exercise, "order": order, "active": True})
    print(f"uploaded  {exercise['id']}")