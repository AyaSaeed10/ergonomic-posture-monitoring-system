"""
Database service - reads and writes Firestore through its REST API (requests).

- users/{uid}: the user's profile (name, email, photo), sent with the user's ID token
- users/{uid}/settings/preferences: the user's settings (only those that differ from the defaults)
- exercises/:  the exercise catalog (only read here; the admin app edits it)
"""

import requests
from datetime import datetime, timezone
from shared.firebase_config import PROJECT_ID

# The Firestore address of our database
FIRESTORE_URL = f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents"


def create_user_profile(uid, id_token, first_name, last_name, email):
    """Create the profile users/{uid} in Firestore (on the user's first verified login)."""
    # 1. Where to save: collection "users", document named by the user's ID
    url = f"{FIRESTORE_URL}/users?documentId={uid}"

    # 2. Who is asking: the user's "login certificate" (id_token)
    headers = {"Authorization": f"Bearer {id_token}"}

    # 3. What to save (Firestore needs the type of every field)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = {
        "fields": {
            "first_name": {"stringValue": first_name},   # kept separate - never split a full name
            "last_name": {"stringValue": last_name},
            "email": {"stringValue": email},
            "role": {"stringValue": "user"},
            "created_at": {"timestampValue": now},
        }
    }

    # 4. Send the request
    response = requests.post(url, json=data, headers=headers)
    result = response.json()

    # 5. Check if it succeeded
    if response.ok:
        return result
    else:
        raise Exception(result["error"]["status"])

 
def get_user_profile(uid, id_token):
    """Read the document users/{uid} and return it as a normal dictionary."""
    url = f"{FIRESTORE_URL}/users/{uid}"
    headers = {"Authorization": f"Bearer {id_token}"}

    response = requests.get(url, headers=headers)
    result = response.json()

    if response.status_code == 404:      # no profile yet (first login)
        return {}
    if not response.ok:
        raise Exception(result["error"]["status"])

    # Firestore format {"name": {"stringValue": "John"}}  ->  {"name": "John"}
    profile = {}
    for field_name, typed_value in result.get("fields", {}).items():
        profile[field_name] = list(typed_value.values())[0]
    return profile


# =====================================================================
# Profile page
# =====================================================================
def update_user_profile(uid, id_token, first_name, last_name):
    """Change the user's first and last name in Firestore (other fields stay as they are)."""
    # updateMask = "change ONLY these fields" (without it, Firestore would replace the whole document)
    url = (f"{FIRESTORE_URL}/users/{uid}"
           "?updateMask.fieldPaths=first_name&updateMask.fieldPaths=last_name")
    headers = {"Authorization": f"Bearer {id_token}"}
    data = {
        "fields": {
            "first_name": {"stringValue": first_name},
            "last_name": {"stringValue": last_name},
        }
    }
    response = requests.patch(url, json=data, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


def delete_user_profile(uid, id_token):
    """Delete the user's document users/{uid} from Firestore."""
    url = f"{FIRESTORE_URL}/users/{uid}"
    headers = {"Authorization": f"Bearer {id_token}"}
    response = requests.delete(url, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


def save_user_photo(uid, id_token, photo_base64):
    """Save the profile photo (a small JPEG) in users/{uid}.photo as Firestore Bytes.
    The REST API sends Bytes as Base64 text - Firestore stores them as real binary data."""
    url = f"{FIRESTORE_URL}/users/{uid}?updateMask.fieldPaths=photo"
    headers = {"Authorization": f"Bearer {id_token}"}
    data = {"fields": {"photo": {"bytesValue": photo_base64}}}
    response = requests.patch(url, json=data, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


def remove_user_photo(uid, id_token):
    """Delete the photo field -> the app shows the initials again."""
    # "photo" is in the updateMask but NOT in the data -> Firestore deletes the field
    url = f"{FIRESTORE_URL}/users/{uid}?updateMask.fieldPaths=photo"
    headers = {"Authorization": f"Bearer {id_token}"}
    response = requests.patch(url, json={"fields": {}}, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


# =====================================================================
# Settings page
# =====================================================================
def get_user_settings(uid, id_token):
    """The user's saved settings as a dictionary ({} if they never saved any)."""
    url = f"{FIRESTORE_URL}/users/{uid}/settings/preferences"
    headers = {"Authorization": f"Bearer {id_token}"}

    response = requests.get(url, headers=headers)
    result = response.json()

    if response.status_code == 404:      # never saved -> the app uses the defaults
        return {}
    if not response.ok:
        raise Exception(result["error"]["status"])
    return {name: _read_value(value) for name, value in result.get("fields", {}).items()}


def save_user_settings(uid, id_token, settings):
    """Save the settings as users/{uid}/settings/preferences.
    The whole document is replaced (no updateMask), so a setting that is no longer
    in `settings` is removed. The first save creates the document."""
    url = f"{FIRESTORE_URL}/users/{uid}/settings/preferences"
    headers = {"Authorization": f"Bearer {id_token}"}
    data = {"fields": {name: _write_value(value) for name, value in settings.items()}}
    response = requests.patch(url, json=data, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


def _write_value(value):
    """A normal Python value -> Firestore's typed value (the opposite of _read_value)."""
    if isinstance(value, bool):          # before int: in Python, True is also an int
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    return {"stringValue": str(value)}


# =====================================================================
# Exercises (the catalog the admin manages in admin_app)
# =====================================================================
def _read_value(value):
    """One Firestore value -> a normal Python value.
    Firestore sends every value with its type, e.g. {"integerValue": "5"} or
    {"arrayValue": {"values": [...]}} - this turns it into 5 or [...]."""
    if "integerValue" in value:
        return int(value["integerValue"])          # Firestore sends numbers as text
    if "arrayValue" in value:
        return [_read_value(item) for item in value["arrayValue"].get("values", [])]
    if "mapValue" in value:
        return {key: _read_value(item) for key, item in value["mapValue"].get("fields", {}).items()}
    if "nullValue" in value:
        return None
    return next(iter(value.values()))              # stringValue, booleanValue, doubleValue...


def get_exercises():
    """The exercises the admin made visible (active == True), in their order.
    No login needed - the Firestore rules let everyone read them (guests too)."""
    response = requests.get(f"{FIRESTORE_URL}/exercises", params={"pageSize": 300})
    result = response.json()
    if "error" in result:
        raise Exception(result["error"]["status"])

    exercises = []
    for document in result.get("documents", []):
        exercise = {name: _read_value(value) for name, value in document.get("fields", {}).items()}
        if exercise.get("active", False):
            exercises.append(exercise)
    return sorted(exercises, key=lambda exercise: exercise.get("order", 0))        