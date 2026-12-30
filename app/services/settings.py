"""
Settings - how ErgoMon behaves.

Two kinds:
- DEFAULTS: the user's settings (alerts, breaks, theme ...). They follow the user to any
  computer: Firestore keeps ONLY the ones that differ from DEFAULTS, in
  users/{uid}/settings/preferences (see app/services/database_service.py). So when a default
  changes later, users who never touched it get the new one. Saved with the Save button.
- LOCAL_DEFAULTS: settings of THIS computer (monitoring). Saved on the computer only
  (QSettings), right away when they change - load_local() / save_local().

`user_settings` is ONE object shared by the whole app (like `session`): the signed-in
user's settings while the app runs. Firestore is read only once, after login (load());
Save in Settings updates it with set_all(). Screens read user_settings.get("alert_delay")
and listen to `changed`.
"""

from PyQt5.QtCore import QObject, QSettings, pyqtSignal

from app.services.database_service import get_user_settings
from app.services.background_task import BackgroundTask

DEFAULTS = {
    # appearance
    "theme": "light",            # "light", "dark" or "auto"
    "dark_from": "20:00",        # auto: dark from this time ...
    "dark_to": "07:00",          # ... until this time
    # alerts
    "alert_delay": 30,           # seconds a bad posture must last before an alert
    "alert_type": "both",        # "sound", "popup" or "both"
    "neck_alerts": True,
    "back_alerts": True,
    "mute_alerts": False,
    # break reminders
    "breaks_on": True,
    "break_interval": 45,        # minutes
    "suggest_exercise": True,
}

LOCAL_DEFAULTS = {
    "auto_start": False,         # start monitoring when the app opens
    "minimize_to_tray": False,   # the X button hides the window instead of closing the app
    "show_skeleton": True,       # draw the skeleton on the video
}
_local = QSettings("ErgoMon", "UserApp")   # the same place as the theme and the camera


def with_defaults(saved):
    """The saved settings + DEFAULTS for every setting that was never saved
    (unknown names, e.g. from an older version, are ignored)."""
    return {name: saved.get(name, default) for name, default in DEFAULTS.items()}


def only_changes(settings):
    """Only the settings that differ from DEFAULTS (what Firestore keeps)."""
    return {name: value for name, value in settings.items() if value != DEFAULTS.get(name)}


def load_local():
    """This computer's settings (LOCAL_DEFAULTS for anything never saved)."""
    return {name: _local.value(name, default, type=type(default)) for name, default in LOCAL_DEFAULTS.items()}


def save_local(name, value):
    """Save one of this computer's settings right away."""
    _local.setValue(name, value)


# =====================================================================
# The signed-in user's settings while the app runs
# =====================================================================
class UserSettings(QObject):
    changed = pyqtSignal()          # new settings (after login or after Save)
    load_failed = pyqtSignal(str)   # a message for the user (e.g. no internet)

    def __init__(self):
        super().__init__()
        self.values = dict(DEFAULTS)
        self.loaded = False         # False until the user's settings came from Firestore
        self.worker = None

    def get(self, name):
        return self.values[name]

    def load(self, uid, id_token):
        """Read the user's settings from Firestore (in the background) - after login."""
        self.worker = BackgroundTask(lambda: get_user_settings(uid, id_token))
        self.worker.succeeded.connect(self.set_all)
        self.worker.failed.connect(self.load_failed.emit)
        self.worker.start()

    def set_all(self, settings):
        """These are the user's settings now (from Firestore, or just saved)."""
        self.values = with_defaults(settings)
        self.loaded = True
        self.changed.emit()

    def clear(self):
        """Log out / guest: back to the defaults (no signal - nothing to apply)."""
        self.values = dict(DEFAULTS)
        self.loaded = False


user_settings = UserSettings()
