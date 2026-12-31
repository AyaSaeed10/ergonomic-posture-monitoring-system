"""
AnnouncementEditor - the Announcement part of the Admin page: one message for everyone.

    A message at the top of the camera page, for everyone (guests too). ...
    [icon v] [ New neck exercises were added              ]  (o) (o) (o)    <- icon menu, title, color
                                                                  29 / 80
    [ More details (optional), can have more lines ...               ]
                                                                 0 / 200
    Preview - how users will see it:                (only when there is a title)
              [ the same bar the users see ]
    Published by Dana Levi, 30 Dec 19:05.         (or, bigger, when nothing is written: No announcement is shown now.)
                                                       [Empty]  [Publish]

    editor.load()        # read the announcement now shown (in the background)

Publish / Remove write the announcement AND a line in the admin log, in one request.
`published` is sent after that (main.py then shows the new one in the bar at once).
"""

from PyQt5.QtCore import QPoint, Qt, pyqtSignal
from PyQt5.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.services.background_task import BackgroundTask
from app.services.database_service import get_announcement, save_announcement
from app.services.session import session
from app.ui import styles
from app.ui.widgets.announcement_bar import ICONS, TONES, AnnouncementBar, short_date
from app.ui.widgets.confirm_overlay import ConfirmOverlay
from app.ui.widgets.section import right_aligned, show_banner
from app.ui.widgets.text_box import TextBox

MAX_TITLE = 80        # one line in the bar
MAX_DETAILS = 200     # shown after "More" (new lines are kept)


class IconMenu(QFrame):
    """A small window under the icon button with the 5 icons; a click chooses one."""
    def __init__(self, parent, chosen, on_choose):
        super().__init__(parent, Qt.Popup)
        self.setObjectName("IconMenu")
        self.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(6)
        for name, meaning in ICONS.items():
            button = QPushButton(objectName="IconPick", toolTip=meaning)
            button.setCursor(Qt.PointingHandCursor)
            button.setFixedSize(40, 40)
            button.setIcon(styles.load_icon(name, styles.theme.colors["LINK"], 20))
            button.setProperty("active", name == chosen)            # the icon chosen now
            button.clicked.connect(lambda _, name=name: (on_choose(name), self.close()))
            row.addWidget(button)


class AnnouncementEditor(QWidget):
    published = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.loaded = False
        self.current = {}                    # the announcement shown now
        self.icon = "megaphone"
        self.worker = None

        self.icon_button = QPushButton(objectName="IconPick", toolTip="Choose the icon")
        self.icon_button.setCursor(Qt.PointingHandCursor)
        self.icon_button.setFixedSize(44, 44)
        self.icon_button.clicked.connect(self._open_icon_menu)
        self.title_box = TextBox("Title, e.g. \"New neck exercises were added\"")
        self.details_box = TextBox("More details (optional) - users see them after clicking \"More\"")
        self.title_count = QLabel(objectName="FieldHint")
        self.details_count = QLabel(objectName="FieldHint")
        self.colors = QButtonGroup(self)
        dots = QHBoxLayout()
        dots.setSpacing(6)
        for tone, (_color, name) in TONES.items():
            dot = QPushButton(objectName="ColorDot", toolTip=name, checkable=True)
            dot.setProperty("tone", tone)
            dot.setCursor(Qt.PointingHandCursor)
            dot.setFixedSize(26, 26)
            self.colors.addButton(dot)
            dots.addWidget(dot)
        self.colors.buttons()[0].setChecked(True)
        for signal in (self.title_box.textChanged, self.details_box.textChanged, self.colors.buttonClicked):
            signal.connect(self._update)
        self.preview_title = QLabel("Preview - how users will see it:", objectName="FieldHint")
        self.preview = AnnouncementBar(preview=True)
        self.now_shown = QLabel(objectName="FieldHint", wordWrap=True, textFormat=Qt.PlainText)
        self.nothing_shown = QLabel("No announcement is shown now.", objectName="Subtitle")
        self.banner = QLabel(objectName="Banner", wordWrap=True, textFormat=Qt.PlainText)
        self.banner.hide()
        self.remove_button = QPushButton("Empty", objectName="SecondaryButton")
        self.publish_button = QPushButton("Publish", objectName="PrimaryButton")
        for button in (self.remove_button, self.publish_button):
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumWidth(130)
        self.remove_button.clicked.connect(self._on_remove)
        self.publish_button.clicked.connect(lambda: self.publish())

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.addWidget(self.icon_button, 0, Qt.AlignTop)
        title_row.addWidget(self.title_box, 1, Qt.AlignTop)
        title_row.addSpacing(6)
        title_row.addLayout(dots)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(QLabel("A message at the top of the camera page, for everyone (guests too). Users see the title; "
                                "\"More\" shows the details. Each user can close it; a new message shows again.",
                                objectName="Hint", wordWrap=True))
        layout.addSpacing(4)
        layout.addLayout(title_row)
        layout.addWidget(self.title_count, 0, Qt.AlignRight)
        layout.addWidget(self.details_box)
        layout.addWidget(self.details_count, 0, Qt.AlignRight)
        layout.addWidget(self.preview_title)
        layout.addWidget(self.preview, 0, Qt.AlignLeft)
        layout.addWidget(self.now_shown)
        layout.addWidget(self.nothing_shown)
        layout.addWidget(self.banner)
        layout.addLayout(right_aligned(self.remove_button, self.publish_button))
        layout.addStretch()
        styles.theme.changed.connect(self._update)
        self._update()

    # ------------------------------------------------------------ the message being written
    def _draft(self):
        return {"title": self.title_box.text(), "details": self.details_box.toPlainText().strip(), "icon": self.icon,
                "color": self.colors.checkedButton().property("tone")}

    def _set_draft(self, announcement):
        self.title_box.set_text(announcement.get("title", ""))
        self.details_box.set_text(announcement.get("details", ""))
        self.icon = announcement.get("icon") if announcement.get("icon") in ICONS else "megaphone"
        for dot in self.colors.buttons():
            dot.setChecked(dot.property("tone") == announcement.get("color", ""))
        self._update()

    def _open_icon_menu(self):
        menu = IconMenu(self, self.icon, self._choose_icon)
        menu.move(self.icon_button.mapToGlobal(QPoint(0, self.icon_button.height() + 6)))
        menu.show()

    def _choose_icon(self, name):
        self.icon = name
        self._update()

    # ------------------------------------------------------------ load
    def load(self):
        self.banner.hide()
        self.now_shown.setText("Loading…")
        self.now_shown.show()
        self.nothing_shown.hide()
        self._lock(True)
        self.worker = BackgroundTask(get_announcement)
        self.worker.succeeded.connect(self._on_loaded)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_loaded(self, announcement):
        self.loaded = True
        self.current = announcement or {}
        self._lock(False)
        self._set_draft(self.current)

    # ------------------------------------------------------------ unsaved changes (the main window asks)
    def has_unsaved_changes(self):
        return self.loaded and self._changed()

    def discard(self):
        self._set_draft(self.current)

    def _changed(self):
        draft = self._draft()
        return any(draft[key] != (self.current.get(key) or ("megaphone" if key == "icon" else ""))
                   for key in draft)

    # ------------------------------------------------------------ publish / remove
    def publish(self, then=None):
        draft = self._draft()
        if len(draft["title"]) > MAX_TITLE or len(draft["details"]) > MAX_DETAILS:
            self.title_box.set_invalid(len(draft["title"]) > MAX_TITLE)
            self.details_box.set_invalid(len(draft["details"]) > MAX_DETAILS)
            show_banner(self.banner, f"Please keep the title to {MAX_TITLE} and the details to {MAX_DETAILS} "
                                     "characters.", "error")
            return
        self._send(draft, "Publishing…", then)

    def _on_remove(self):
        ConfirmOverlay.ask(self, "Empty the announcement?", "Nobody will see it any more.", "Empty",
                           on_confirm=lambda _: self._send({}, "Emptying…", None))

    def _send(self, announcement, busy_text, then):
        self.banner.hide()
        self._lock(True, busy_text)
        uid, name, token = session.uid, session.full_name or session.email, session.id_token
        self.worker = BackgroundTask(lambda: save_announcement(uid, name, token, announcement))
        self.worker.succeeded.connect(lambda _: self._on_sent(announcement, then))
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_sent(self, announcement, then):
        self.load()                          # read it back: Firestore set the time (the page shows the result)
        self.published.emit()
        if then:
            then()

    def _on_failed(self, message):
        self._lock(False)
        self._update()
        show_banner(self.banner, message, "error")

    # ------------------------------------------------------------ helpers
    def _update(self, *_):
        draft = self._draft()
        colors = styles.theme.colors
        tone_color = colors[TONES[draft["color"]][0]]
        self.icon_button.setIcon(styles.load_icon(self.icon, tone_color, 22))
        self.title_count.setText(f"{len(draft['title'])} / {MAX_TITLE}")
        self.details_count.setText(f"{len(draft['details'])} / {MAX_DETAILS}")
        published_at = "" if self._changed() else self.current.get("updated_at", "")   # a new one has no date yet
        self.preview.show_announcement({**draft, "updated_at": published_at})
        self.preview_title.setVisible(bool(draft["title"]))
        self.preview.setVisible(bool(draft["title"]))
        published = bool(self.current.get("title"))
        if published:
            by = ", ".join(part for part in (self.current.get("updated_by", ""),
                                             short_date(self.current.get("updated_at"))) if part)
            changed = " Your changes are not published yet." if self._changed() else ""
            self.now_shown.setText(f"Published by {by}.{changed}")
        self.now_shown.setVisible(published or not self.loaded)      # "Loading…" before the first load
        self.nothing_shown.setVisible(self.loaded and not published and not draft["title"])   # not under a preview
        self.publish_button.setEnabled(self.loaded and bool(draft["title"]) and self._changed())
        self.remove_button.setEnabled(self.loaded and bool(self.current.get("title")))

    def _lock(self, locked, busy_text=None):
        for box in (self.title_box, self.details_box):
            box.setReadOnly(locked)
        self.publish_button.setText(busy_text if locked and busy_text else "Publish")
        if locked:
            self.publish_button.setEnabled(False)
            self.remove_button.setEnabled(False)
        else:
            self._update()
