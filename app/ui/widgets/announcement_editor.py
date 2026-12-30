"""
AnnouncementEditor - the Announcement part of the Admin page: one short message for everyone.

    A short message at the top of the app, for everyone (guests too).
    [ New neck exercises were added - try them today!                         ]
    Shown now: "..." - Marwan Zayyad, 30 Dec 19:05          (or: No announcement is shown now.)
                                                       [Remove]  [Publish]

    editor.load()        # read the announcement now shown (in the background)

Publish / Remove write the announcement AND a line in the admin log, in one request.
`published` is sent after that (main.py then shows the new one in the bar at once).
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from app.services.background_task import BackgroundTask
from app.services.database_service import get_announcement, save_announcement
from app.services.session import session
from app.ui.widgets.announcement_bar import short_date
from app.ui.widgets.confirm_overlay import ConfirmOverlay
from app.ui.widgets.section import right_aligned, show_banner
from app.ui.widgets.text_box import TextBox

MAX_LENGTH = 200     # one or two lines in the bar


class AnnouncementEditor(QWidget):
    published = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.loaded = False
        self.current = {}                    # the announcement shown now
        self.worker = None

        self.box = TextBox("Write a short message, e.g. \"New neck exercises were added - try them today!\"")
        self.box.textChanged.connect(self._update_buttons)
        self.count = QLabel(objectName="FieldHint")
        self.now_shown = QLabel(objectName="FieldHint", wordWrap=True, textFormat=Qt.PlainText)
        self.banner = QLabel(objectName="Banner", wordWrap=True, textFormat=Qt.PlainText)
        self.banner.hide()
        self.remove_button = QPushButton("Remove", objectName="SecondaryButton")
        self.publish_button = QPushButton("Publish", objectName="PrimaryButton")
        for button in (self.remove_button, self.publish_button):
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumWidth(130)
        self.remove_button.clicked.connect(self._on_remove)
        self.publish_button.clicked.connect(lambda: self.publish())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(QLabel("A short message at the top of the app, for everyone (guests too). "
                                "Each user can close it; a new message shows again.",
                                objectName="Hint", wordWrap=True))
        layout.addSpacing(4)
        layout.addWidget(self.box)
        layout.addWidget(self.count, 0, Qt.AlignRight)
        layout.addWidget(self.now_shown)
        layout.addWidget(self.banner)
        layout.addLayout(right_aligned(self.remove_button, self.publish_button))
        layout.addStretch()
        self._update_buttons()

    # ------------------------------------------------------------ load
    def load(self):
        self.banner.hide()
        self.now_shown.setText("Loading…")
        self._lock(True)
        self.worker = BackgroundTask(get_announcement)
        self.worker.succeeded.connect(self._on_loaded)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_loaded(self, announcement):
        self.loaded = True
        self.current = announcement or {}
        self.box.set_text(self.current.get("text", ""))
        self._lock(False)
        self._show_current()

    def _show_current(self):
        text = self.current.get("text", "")
        if text:
            by = ", ".join(part for part in (self.current.get("updated_by", ""),
                                             short_date(self.current.get("updated_at"))) if part)
            self.now_shown.setText(f"Shown now - {by}." if by else "Shown now.")
        else:
            self.now_shown.setText("No announcement is shown now.")
        self._update_buttons()

    # ------------------------------------------------------------ unsaved changes (the main window asks)
    def has_unsaved_changes(self):
        return self.loaded and self.box.text() != self.current.get("text", "")

    def discard(self):
        self.box.set_text(self.current.get("text", ""))

    # ------------------------------------------------------------ publish / remove
    def publish(self, then=None):
        text = self.box.text()
        if len(text) > MAX_LENGTH:
            self.box.set_invalid(True)
            show_banner(self.banner, f"Please keep it to {MAX_LENGTH} characters.", "error")
            return
        self._send(text, "Publishing…", then)

    def _on_remove(self):
        ConfirmOverlay.ask(self, "Remove the announcement?", "Nobody will see it any more.", "Remove",
                           on_confirm=lambda _: self._send("", "Removing…", None))

    def _send(self, text, busy_text, then):
        self.banner.hide()
        self._lock(True, busy_text)
        uid, name, token = session.uid, session.full_name or session.email, session.id_token
        self.worker = BackgroundTask(lambda: save_announcement(uid, name, token, text))
        self.worker.succeeded.connect(lambda _: self._on_sent(text, then))
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_sent(self, text, then):
        self._lock(False)
        show_banner(self.banner, "The announcement was published." if text else "The announcement was removed.",
                    "success")
        self.load()                          # read it back: Firestore set the time
        self.published.emit()
        if then:
            then()

    def _on_failed(self, message):
        self._lock(False)
        self._show_current()
        show_banner(self.banner, message, "error")

    # ------------------------------------------------------------ helpers
    def _update_buttons(self):
        text = self.box.text()
        self.count.setText(f"{len(text)} / {MAX_LENGTH}")
        self.publish_button.setEnabled(self.loaded and bool(text) and text != self.current.get("text", ""))
        self.remove_button.setEnabled(self.loaded and bool(self.current.get("text")))

    def _lock(self, locked, busy_text=None):
        self.box.setReadOnly(locked)
        self.publish_button.setText(busy_text if locked and busy_text else "Publish")
        if locked:
            self.publish_button.setEnabled(False)
            self.remove_button.setEnabled(False)
        else:
            self._update_buttons()
