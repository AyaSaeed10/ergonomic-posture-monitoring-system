"""
Database service - reads and writes Firestore through its REST API (requests).

- users/{uid}: the user's profile (name, email, photo), sent with the user's ID token
- users/{uid}/settings/preferences: the user's settings (only those that differ from the defaults)
- exercises/:  the exercise catalog (everyone reads it, only admins change it)
- deleted/{uid}: accounts deleted by an admin whose login still has to be deleted (empty documents)
- config/announcement: a message the admins show to everyone (everyone reads it, only admins write it)
- admin_log/: one document for every change an admin made (only admins add and read; nobody changes them)
"""

import uuid

import requests
from datetime import datetime, timezone
from app.services.firebase_config import PROJECT_ID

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
    _update_document(f"users/{uid}", id_token, {"first_name": first_name, "last_name": last_name})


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
    _update_document(f"users/{uid}", id_token, {"photo": None})


# =====================================================================
# Delete an account (Profile page and Admin page)
# =====================================================================
# Every document inside a profile. If the app saves a new one, add it here, so it is deleted too.
# (New FIELDS need nothing: they are deleted together with their document.)
USER_DOCUMENTS = ["settings/preferences"]


def delete_user(uid, id_token, by_admin=False):
    """Delete the profile users/{uid} and everything inside it, in ONE request: all of it or nothing.
    by_admin: also write the uid on the "deleted" list. Firebase lets only the user delete their own
    login, so the app does that when this person logs in the next time (see LoginWorker)."""
    documents = FIRESTORE_URL.split("/v1/")[1]            # projects/.../documents
    profile = f"{documents}/users/{uid}"
    writes = [{"delete": f"{profile}/{path}"} for path in USER_DOCUMENTS] + [{"delete": profile}]
    if by_admin:
        writes.append({"update": {"name": f"{documents}/deleted/{uid}", "fields": {}}})
    headers = {"Authorization": f"Bearer {id_token}"}
    response = requests.post(f"{FIRESTORE_URL}:commit", json={"writes": writes}, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


def is_deleted(uid, id_token):
    """True if an admin deleted this account (its uid is on the "deleted" list)."""
    headers = {"Authorization": f"Bearer {id_token}"}
    response = requests.get(f"{FIRESTORE_URL}/deleted/{uid}", headers=headers)
    if response.status_code == 404:
        return False
    if not response.ok:
        raise Exception(response.json()["error"]["status"])
    return True


def remove_from_deleted(uid, id_token):
    """The login is deleted too -> the uid is not needed on the "deleted" list any more."""
    requests.delete(f"{FIRESTORE_URL}/deleted/{uid}", headers={"Authorization": f"Bearer {id_token}"})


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
    return _read_fields(result)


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


def _read_fields(document):
    """All the fields of a Firestore document -> a normal dictionary."""
    return {name: _read_value(value) for name, value in document.get("fields", {}).items()}


def _update_document(path, id_token, changes):
    """Change ONLY these fields of a document (the others stay as they are). A value None deletes the field."""
    url = f"{FIRESTORE_URL}/{path}"
    headers = {"Authorization": f"Bearer {id_token}"}
    data = {"fields": {name: _write_value(value) for name, value in changes.items() if value is not None}}
    # updateMask = "only these fields" (without it, Firestore would replace the whole document)
    response = requests.patch(url, params={"updateMask.fieldPaths": list(changes)}, json=data, headers=headers)
    if not response.ok:
        raise Exception(response.json()["error"]["status"])


def _write_value(value):
    """A normal Python value -> Firestore's typed value (the opposite of _read_value)."""
    if isinstance(value, bool):          # before int: in Python, True is also an int
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if isinstance(value, list):
        return {"arrayValue": {"values": [_write_value(item) for item in value]}}
    return {"stringValue": str(value)}


# =====================================================================
# Exercises (the catalog that admins manage in the Admin page)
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


def get_exercises(include_hidden=False):
    """The exercises the admin made visible (active == True), in their order.
    include_hidden=True -> all of them (for the Admin page).
    No login needed - the Firestore rules let everyone read them (guests too)."""
    response = requests.get(f"{FIRESTORE_URL}/exercises", params={"pageSize": 300})
    result = response.json()
    if "error" in result:
        raise Exception(result["error"]["status"])

    exercises = [_read_fields(document) for document in result.get("documents", [])]
    if not include_hidden:
        exercises = [exercise for exercise in exercises if exercise.get("active", False)]
    return sorted(exercises, key=lambda exercise: exercise.get("order", 0))


def get_exercise(exercise_id):
    """One exercise, as it is in Firestore right now."""
    response = requests.get(f"{FIRESTORE_URL}/exercises/{exercise_id}")
    if not response.ok:
        raise Exception(response.json()["error"]["status"])
    return _read_fields(response.json())


def update_exercise(exercise_id, id_token, changes):
    """Change some fields of an exercise for all users, e.g. {"active": False} hides it
    (the other fields stay as they are). Only admins can (Firestore rules)."""
    _update_document(f"exercises/{exercise_id}", id_token, changes)


# =====================================================================
# Users (the Users part of the Admin page)
# =====================================================================
def get_users(id_token):
    """The profiles of all the users, sorted by name. Only admins can (Firestore rules)."""
    headers = {"Authorization": f"Bearer {id_token}"}
    users, page = [], None
    while True:                                     # Firestore sends them in pages
        response = requests.get(f"{FIRESTORE_URL}/users", params={"pageSize": 300, "pageToken": page}, headers=headers)
        result = response.json()
        if not response.ok:
            raise Exception(result["error"]["status"])
        for document in result.get("documents", []):
            users.append({**_read_fields(document), "uid": document["name"].split("/")[-1]})
        page = result.get("nextPageToken")
        if not page:
            break
    return sorted(users, key=lambda user: f"{user.get('first_name', '')} {user.get('last_name', '')}".lower())


def update_user(uid, id_token, changes):
    """Change some fields of another user, e.g. {"role": "admin"} or {"photo": None}.
    Only admins can, and not their own role (Firestore rules)."""
    _update_document(f"users/{uid}", id_token, changes)


# =====================================================================
# Announcement (Admin page -> a message at the top of the app for everyone)
# =====================================================================
def get_announcement():
    """The announcement: {"title", "details", "icon", "color", "updated_by", "updated_at"}, or {} when there is none.
    No login needed - guests see it too."""
    response = requests.get(f"{FIRESTORE_URL}/config/announcement")
    if response.status_code == 404:
        return {}
    if not response.ok:
        raise Exception(response.json()["error"]["status"])
    return _read_fields(response.json())


def save_announcement(admin_uid, admin_name, id_token, announcement):
    """Publish this announcement for everyone ({"title", "details", "icon", "color"}; {} -> no announcement),
    and write it in the admin log, in ONE request: both or nothing. Only admins can (Firestore rules)."""
    documents = FIRESTORE_URL.split("/v1/")[1]            # projects/.../documents
    title = announcement.get("title", "")
    fields = {"title": title, "details": announcement.get("details", ""),
              "icon": announcement.get("icon", "megaphone"), "color": announcement.get("color", ""),
              "updated_by": admin_name}
    writes = [
        {"update": {"name": f"{documents}/config/announcement",
                    "fields": {name: _write_value(value) for name, value in fields.items()}},
         # the time is set by Firestore itself, so it is always right
         "updateTransforms": [{"fieldPath": "updated_at", "setToServerValue": "REQUEST_TIME"}]},
        _log_write(admin_uid, admin_name, "published an announcement" if title else "emptied the announcement",
                   title),
    ]
    _commit(writes, id_token)


# =====================================================================
# Admin log (Admin page -> Activity): who changed what, and when
# =====================================================================
def add_admin_log(admin_uid, admin_name, id_token, action, target=""):
    """Write one line, e.g. action "blocked", target "Dana Levi (dana@example.com)"."""
    _commit([_log_write(admin_uid, admin_name, action, target)], id_token)


def get_admin_log(id_token, limit=100):
    """The newest lines first. Only admins can (Firestore rules)."""
    query = {"structuredQuery": {
        "from": [{"collectionId": "admin_log"}],
        "orderBy": [{"field": {"fieldPath": "at"}, "direction": "DESCENDING"}],
        "limit": limit,
    }}
    response = requests.post(f"{FIRESTORE_URL}:runQuery", json=query,
                             headers={"Authorization": f"Bearer {id_token}"})
    result = response.json()
    if not response.ok:
        error = result[0]["error"] if isinstance(result, list) else result["error"]
        raise Exception(error["status"])
    return [_read_fields(row["document"]) for row in result if "document" in row]


def _log_write(admin_uid, admin_name, action, target):
    """A NEW log document (a random name; "exists: False" = it may only be created, never replaced)."""
    documents = FIRESTORE_URL.split("/v1/")[1]
    fields = {"admin_uid": admin_uid, "admin_name": admin_name, "action": action, "target": target}
    return {
        "update": {"name": f"{documents}/admin_log/{uuid.uuid4().hex}",
                   "fields": {name: _write_value(value) for name, value in fields.items()}},
        "updateTransforms": [{"fieldPath": "at", "setToServerValue": "REQUEST_TIME"}],
        "currentDocument": {"exists": False},
    }


def _commit(writes, id_token):
    """Send several writes in one request (Firestore does all of them or none)."""
    response = requests.post(f"{FIRESTORE_URL}:commit", json={"writes": writes},
                             headers={"Authorization": f"Bearer {id_token}"})
    if not response.ok:
        raise Exception(response.json()["error"]["status"])
