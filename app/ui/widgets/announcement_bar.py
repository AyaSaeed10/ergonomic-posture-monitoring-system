"""
AnnouncementBar - the admins' message, at the top of the camera page for everyone (guests too):

    [megaphone]  New neck exercises were added                 30 Dec 19:05   More v   [x]
                 (after "More": the details, under the title)

    bar = AnnouncementBar()
    bar.load()          # read config/announcement from Firestore (in the background)

The admin chooses the icon (ICONS) and the color (TONES). "More" shows only when there are details.
No announcement -> the bar is hidden. [x] hides it on THIS computer until a NEW announcement
is published (the time of the dismissed one is kept in QSettings).
preview=True: the Admin page shows how it looks (no [x], never hidden by it).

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
ICONS = {"megaphone": "News", "sparkles": "New feature", "info": "Information",
         "triangle-alert": "Important", "wrench": "Maintenance"}
TONES = {"": ("LINK", "Original"), "orange": ("WARNING", "Orange"), "red": ("ERROR", "Red")}   # color of the icon


def short_date(timestamp):
    """Firestore's "2026-12-30T17:05:00.123456Z" -> "30 Dec 19:05" (this computer's time)."""
    if not timestamp:
        return ""
    plain = re.sub(r"\.\d+", "", timestamp).replace("Z", "+00:00")    # without the parts of a second
    moment = datetime.fromisoformat(plain).astimezone()
    return f"{moment.day} {moment:%b %H:%M}"


class AnnouncementBar(QFrame):
    def __init__(self, preview=False):
        super().__init__(objectName="AnnouncementBar")
        self.preview = preview
        self.setFixedWidth(780)                   # narrower than the page, on the left
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.settings = QSettings("ErgoMon", "UserApp")
        self.announcement = {}
        self.worker = None

        self.icon = QLabel()
        self.icon.setFixedSize(20, 20)
        self.title = QLabel(objectName="AnnouncementText", wordWrap=True, textFormat=Qt.PlainText)
        self.details = QLabel(objectName="AnnouncementDetails", wordWrap=True, textFormat=Qt.PlainText)
        self.details.hide()
        self.when = QLabel(objectName="AnnouncementBy")
        self.more_button = QPushButton("More", objectName="AnnouncementMore")
        self.more_button.setLayoutDirection(Qt.RightToLeft)          # the arrow after the word
        self.more_button.setCursor(Qt.PointingHandCursor)
        self.more_button.clicked.connect(lambda: self._open(self.details.isHidden()))
        self.close_button = QPushButton(objectName="AnnouncementClose")
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setFixedSize(28, 28)
        self.close_button.setToolTip("Hide this message")
        self.close_button.clicked.connect(self._on_close)
        self.close_button.setVisible(not preview)

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self.icon, 0, Qt.AlignVCenter)
        row.addWidget(self.title, 1)
        row.addWidget(self.when, 0, Qt.AlignVCenter)
        row.addWidget(self.more_button, 0, Qt.AlignVCenter)
        row.addWidget(self.close_button, 0, Qt.AlignVCenter)
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 10, 10, 10)
        column.setSpacing(6)
        column.addLayout(row)
        details_row = QHBoxLayout()                                  # under the title, not under the icon
        details_row.setContentsMargins(32, 0, 40, 4)
        details_row.addWidget(self.details)
        column.addLayout(details_row)

        self._update_icons()
        styles.theme.changed.connect(self._update_icons)   # a method -> disconnected by itself when deleted
        self.hide()

    def _update_icons(self, _theme_name=None):
        colors = styles.theme.colors
        icon = self.announcement.get("icon") if self.announcement.get("icon") in ICONS else "megaphone"
        color = colors[TONES.get(self.announcement.get("color", ""), TONES[""])[0]]
        self.icon.setPixmap(styles.load_icon(icon, color).pixmap(20, 20))
        self.close_button.setIcon(styles.load_icon("x", colors["MUTED"]))
        arrow = "chevron-down" if self.details.isHidden() else "chevron-up"
        self.more_button.setIcon(styles.load_icon(arrow, colors["LINK"], 16))

    def load(self):
        """Read the announcement again (when the app opens, and after an admin publishes one)."""
        self.worker = BackgroundTask(get_announcement)
        self.worker.succeeded.connect(self.show_announcement)
        self.worker.failed.connect(lambda message: print("Announcement:", message))   # not important enough to bother the user
        self.worker.start()

    def show_announcement(self, announcement):
        self.announcement = announcement or {}
        title = self.announcement.get("title", "")
        dismissed = not self.preview and self.settings.value(DISMISSED_KEY, "") == self.announcement.get("updated_at", "")
        if not title or dismissed:
            self.hide()
            return
        self.title.setText(title)
        self.details.setText(self.announcement.get("details", ""))
        self.details.setMinimumHeight(max(0, self.details.heightForWidth(780 - 16 - 10 - 32 - 40)))   # all lines, not cut
        self.when.setText(short_date(self.announcement.get("updated_at")))
        self.more_button.setVisible(bool(self.announcement.get("details")))
        self.setProperty("tone", self.announcement.get("color", ""))
        self.style().unpolish(self)                # re-apply the style for the new color
        self.style().polish(self)
        self._open(self.details.isVisible() and bool(self.announcement.get("details")))
        self.show()

    def _open(self, opened):
        self.details.setVisible(opened)
        self.more_button.setText("Less" if opened else "More")
        self._update_icons()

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
    bar.show_announcement({"title": "New neck exercises were added",
                           "details": "Three new neck exercises were added.\nOpen Exercises and try them - each takes about 2 minutes.",
                           "icon": "sparkles", "color": "", "updated_at": "2026-12-30T17:05:00Z"})
    toggle = QPushButton("Switch theme", objectName="SecondaryButton")
    toggle.clicked.connect(styles.theme.toggle)
    layout = QVBoxLayout(window)
    layout.setContentsMargins(32, 32, 32, 32)
    layout.addWidget(bar, 0, Qt.AlignLeft)
    layout.addStretch()
    layout.addWidget(toggle, 0, Qt.AlignCenter)
    window.setWindowTitle("ErgoMon - Announcement bar")
    window.resize(900, 300)
    window.show()
    sys.exit(app.exec_())
