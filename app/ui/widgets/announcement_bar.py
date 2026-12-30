"""
AnnouncementBar - the admins' message, at the top of the app for everyone (guests too):

    [megaphone]  New neck exercises were added - try them today!      Marwan · 30 Dec   [x]

    bar = AnnouncementBar()
    bar.load()          # read config/announcement from Firestore (in the background)

No announcement -> the bar is hidden. [x] hides it on THIS computer until a NEW announcement
is published (the time of the dismissed one is kept in QSettings).

Run alone (from the project root):
    python -m app.ui.widgets.announcement_bar
"""

import re
import sys
from datetime import datetime

from PyQt5.QtCore import QSettings, Qt
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.services.background_task import BackgroundTask
from app.services.database_service import get_announcement
from app.ui import styles

DISMISSED_KEY = "announcement/dismissed"     # the updated_at of the announcement the user closed


def short_date(timestamp):
    """Firestore's "2026-12-30T17:05:00.123456Z" -> "30 Dec 19:05" (this computer's time)."""
    if not timestamp:
        return ""
    plain = re.sub(r"\.\d+", "", timestamp).replace("Z", "+00:00")    # without the parts of a second
    moment = datetime.fromisoformat(plain).astimezone()
    return f"{moment.day} {moment:%b %H:%M}"


class AnnouncementBar(QFrame):
    def __init__(self):
        super().__init__(objectName="AnnouncementBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.settings = QSettings("ErgoMon", "UserApp")
        self.announcement = {}
        self.worker = None

        self.icon = QLabel()
        self.icon.setFixedSize(20, 20)
        self.text = QLabel(objectName="AnnouncementText", wordWrap=True, textFormat=Qt.PlainText)
        self.by = QLabel(objectName="AnnouncementBy")
        self.close_button = QPushButton(objectName="AnnouncementClose")
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setFixedSize(28, 28)
        self.close_button.setToolTip("Hide this message")
        self.close_button.clicked.connect(self._on_close)

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 10, 10, 10)
        row.setSpacing(12)
        row.addWidget(self.icon, 0, Qt.AlignVCenter)
        row.addWidget(self.text, 1)
        row.addWidget(self.by, 0, Qt.AlignVCenter)
        row.addWidget(self.close_button, 0, Qt.AlignVCenter)

        self._update_icons()
        styles.theme.changed.connect(self._update_icons)   # a method -> disconnected by itself when deleted
        self.hide()

    def _update_icons(self, _theme_name=None):
        colors = styles.theme.colors
        self.icon.setPixmap(styles.load_icon("megaphone", colors["LINK"]).pixmap(20, 20))
        self.close_button.setIcon(styles.load_icon("x", colors["MUTED"]))

    def load(self):
        """Read the announcement again (when the app opens, and after an admin publishes one)."""
        self.worker = BackgroundTask(get_announcement)
        self.worker.succeeded.connect(self.show_announcement)
        self.worker.failed.connect(lambda message: print("Announcement:", message))   # not important enough to bother the user
        self.worker.start()

    def show_announcement(self, announcement):
        self.announcement = announcement or {}
        text = self.announcement.get("text", "")
        dismissed = self.settings.value(DISMISSED_KEY, "") == self.announcement.get("updated_at", "")
        if not text or dismissed:
            self.hide()
            return
        self.text.setText(text)
        when = short_date(self.announcement.get("updated_at"))
        self.by.setText(" · ".join(part for part in (self.announcement.get("updated_by", ""), when) if part))
        self.show()

    def _on_close(self):
        self.settings.setValue(DISMISSED_KEY, self.announcement.get("updated_at", ""))
        self.hide()


# =====================================================================
# Run alone for testing (an example, nothing is read from Firestore)
# =====================================================================
if __name__ == "__main__":
    from app.ui.widgets.glow_background import GlowBackground

    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    bar = AnnouncementBar()
    bar.settings.remove(DISMISSED_KEY)
    bar.show_announcement({"text": "New neck exercises were added - try them today!",
                           "updated_by": "Marwan Zayyad", "updated_at": "2026-12-30T17:05:00Z"})
    toggle = QPushButton("Switch theme", objectName="SecondaryButton")
    toggle.clicked.connect(styles.theme.toggle)
    layout = QVBoxLayout(window)
    layout.setContentsMargins(32, 32, 32, 32)
    layout.addWidget(bar)
    layout.addStretch()
    layout.addWidget(toggle, 0, Qt.AlignCenter)
    window.setWindowTitle("ErgoMon - Announcement bar")
    window.resize(900, 300)
    window.show()
    sys.exit(app.exec_())
