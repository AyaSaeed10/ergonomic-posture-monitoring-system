"""
Admin log - writes one line in Firestore (admin_log/) for every change an admin makes:

    admin_log.record("blocked", "Dana Levi (dana@example.com)")

It runs in the background and never stops the action: the change itself already worked,
so if the line can't be written, it is only printed (e.g. no internet at that moment).
The Activity tab of the Admin page shows the lines (see app/ui/widgets/activity_log.py).
"""

import threading

from app.services.database_service import add_admin_log
from app.services.session import session


def record(action, target=""):
    uid, name, token = session.uid, session.full_name or session.email, session.id_token

    def send():
        try:
            add_admin_log(uid, name, token, action, target)
        except Exception as error:
            print(f"Admin log: could not write \"{action} {target}\": {error}")

    threading.Thread(target=send, daemon=True).start()
