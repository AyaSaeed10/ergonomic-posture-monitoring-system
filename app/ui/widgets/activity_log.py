"""
ActivityLog - the Activity part of the Admin page: who changed what, newest first.

    The last 100 changes made on the Admin page.                         [Refresh]
    30 Dec 19:05   Marwan Zayyad   blocked  Noa Cohen (noa@example.com)
    30 Dec 18:40   Aya Saeed       edited the exercise (steps)  Bend your head forward

    log.load()       # read the lines from Firestore (in the background) - only admins can

The lines are written by app/services/admin_log.py. Nobody can change or delete them
(Firestore rules), so the list is a true record. Changes made in the Firebase console are not in it.
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from app.services.background_task import BackgroundTask
from app.services.database_service import get_admin_log
from app.services.session import session
from app.ui.widgets.announcement_bar import short_date
from app.ui.widgets.load_message import LoadMessage


class ActivityLog(QWidget):
    def __init__(self):
        super().__init__()
        self.loaded = False
        self.worker = None

        self.refresh_button = QPushButton("Refresh", objectName="SecondaryButton")
        self.refresh_button.setCursor(Qt.PointingHandCursor)
        self.refresh_button.clicked.connect(self.load)
        self.refresh_button.setMinimumWidth(130)
        top = QHBoxLayout()
        top.addWidget(QLabel("The last 100 changes made on the Admin page.", objectName="Hint"), 1)
        top.addWidget(self.refresh_button)

        self.message = LoadMessage()
        self.message.retry.connect(self.load)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        page = QWidget(objectName="ExercisePage")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 12, 0)          # room for the scroll bar
        page_layout.addLayout(self.rows)
        page_layout.addStretch()
        self.scroll = QScrollArea(objectName="ExerciseScroll")
        self.scroll.setWidget(page)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addLayout(top)
        layout.addWidget(self.message, 1)
        layout.addWidget(self.scroll, 1)

    def load(self):
        if self.worker and self.worker.isRunning():
            return
        self.scroll.hide()
        self.message.show_text("Loading the activity…")
        token = session.id_token
        self.worker = BackgroundTask(lambda: get_admin_log(token))
        self.worker.succeeded.connect(self._show_lines)
        self.worker.failed.connect(self.message.show_error)
        self.worker.start()

    def _show_lines(self, lines):
        self.loaded = True
        while self.rows.count():                             # remove the old rows
            self.rows.takeAt(0).widget().deleteLater()
        for line in lines:
            self.rows.addWidget(self._new_row(line))
        if lines:
            self.message.hide()
            self.scroll.show()
        else:
            self.message.show_text("Nothing was changed yet.")

    @staticmethod
    def _new_row(line):
        row = QFrame(objectName="LogRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(14, 9, 14, 9)
        layout.setSpacing(14)
        when = QLabel(short_date(line.get("at")), objectName="LogTime")
        when.setFixedWidth(96)
        who = QLabel(line.get("admin_name", ""), objectName="LogWho", textFormat=Qt.PlainText)
        who.setFixedWidth(150)
        what = QLabel(f"{line.get('action', '')}  {line.get('target', '')}".strip(),
                      objectName="LogWhat", wordWrap=True, textFormat=Qt.PlainText)
        layout.addWidget(when)
        layout.addWidget(who)
        layout.addWidget(what, 1)
        return row
