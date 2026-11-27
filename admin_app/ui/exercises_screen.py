"""
Exercises (ADMIN) - choose which exercises the users see, and edit them.

The table shows ALL the exercises in Firestore (also the hidden ones):
  - "Visible" checkbox -> active True / False (saved right away)
  - double-click a row -> the edit form
  - "Delete selected"  -> deletes the exercise for good (after a confirmation)

Run this screen alone (from the project root):
    python -m admin_app.ui.exercises_screen
"""

import sys

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QFrame, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from admin_app.core.admin_service import (
    delete_exercise, list_exercises, save_exercise, set_exercise_active,
)
from admin_app.ui.exercise_form import ExerciseForm
from shared.exercises_data import GROUPS, dose_text
from user_app.ui import styles
from user_app.ui.widgets.confirm_overlay import ConfirmOverlay
from user_app.ui.widgets.glow_background import GlowBackground

COLUMNS = ["Visible", "Title", "Group", "Dose", "ID"]


# =====================================================================
# Runs one Firebase action in the background
# =====================================================================
class Task(QThread):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, action):
        super().__init__()
        self.action = action          # a function with no arguments

    def run(self):
        try:
            self.succeeded.emit(self.action())
        except Exception as error:
            self.failed.emit(str(error))


# =====================================================================
# The screen
# =====================================================================
class ExercisesAdminScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.exercises = []          # the rows of the table, in the same order
        self.tasks = []              # running background tasks (kept alive until they finish)
        self.filling = False         # True while the table is being filled (ignore checkbox changes)
        self.form = None             # the edit form, while it is open
        self._build_ui()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(0)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(QLabel("Exercises", objectName="Title"))
        titles.addWidget(QLabel("Choose which exercises the users see.", objectName="Subtitle"))
        header.addLayout(titles)
        header.addStretch()
        self.refresh_button = QPushButton("Refresh", objectName="SecondaryButton")
        self.refresh_button.setCursor(Qt.PointingHandCursor)
        self.refresh_button.setFixedWidth(140)
        self.refresh_button.clicked.connect(self.load)
        header.addWidget(self.refresh_button, 0, Qt.AlignTop)
        layout.addLayout(header)
        layout.addSpacing(18)

        self.banner = QLabel(objectName="Banner", wordWrap=True)
        self.banner.hide()
        layout.addWidget(self.banner)
        layout.addSpacing(10)

        self.table = QTableWidget(0, len(COLUMNS), objectName="DataTable")
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)   # Title takes the free space
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.table, 1)
        layout.addSpacing(16)

        footer = QHBoxLayout()
        footer.addWidget(QLabel('Double-click a row to edit it. Uncheck "Visible" to hide an exercise.',
                                objectName="Hint"))
        footer.addStretch()
        self.delete_button = QPushButton("Delete selected", objectName="DangerButton")
        self.delete_button.setCursor(Qt.PointingHandCursor)
        self.delete_button.setFixedWidth(180)
        self.delete_button.clicked.connect(self._on_delete)
        footer.addWidget(self.delete_button)
        layout.addLayout(footer)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(panel)

    # ------------------------------------------------------------ loading
    def load(self):
        """Read all the exercises from Firestore and show them in the table."""
        self.refresh_button.setEnabled(False)
        self._run(list_exercises, on_success=self._fill)

    def _fill(self, exercises):
        self.refresh_button.setEnabled(True)
        self.exercises = exercises
        self.filling = True
        self.table.setRowCount(len(exercises))
        for row, exercise in enumerate(exercises):
            visible = QTableWidgetItem()
            visible.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            visible.setCheckState(Qt.Checked if exercise.get("active") else Qt.Unchecked)
            self.table.setItem(row, 0, visible)
            texts = [exercise.get("title", ""),
                     GROUPS.get(exercise.get("group"), exercise.get("group", "")),
                     dose_text(exercise),
                     exercise["id"]]
            for column, text in enumerate(texts, start=1):
                self.table.setItem(row, column, QTableWidgetItem(text))
        self.filling = False

    # ------------------------------------------------------------ show / hide
    def _on_item_changed(self, item):
        """The "Visible" checkbox was clicked -> save it right away."""
        if self.filling or item.column() != 0:
            return
        exercise = self.exercises[item.row()]
        active = item.checkState() == Qt.Checked
        exercise["active"] = active
        state = "visible to the users" if active else "hidden from the users"
        self._run(lambda: set_exercise_active(exercise["id"], active),
                  success_text=f'"{exercise["title"]}" is now {state}.')

    # ------------------------------------------------------------ edit
    def _on_double_click(self, row, column):
        if column != 0:                                   # column 0 is the "Visible" checkbox
            self._open_form(self.exercises[row])

    def _open_form(self, exercise):
        """Open the edit form for this exercise."""
        self.banner.hide()
        self.form = ExerciseForm(self.window(), exercise)
        self.form.submitted.connect(self._save_from_form)

    def _save_from_form(self, data):
        form = self.form
        self._run(lambda: save_exercise(data),
                  success_text=f'"{data["title"]}" was saved.',
                  on_success=lambda _: (form.close_form(), self.load()),
                  on_error=lambda message: form.show_error(f"Could not save: {message}"))

    # ------------------------------------------------------------ delete
    def _on_delete(self):
        row = self.table.currentRow()
        if row < 0:
            self._show_banner("Select an exercise in the table first.", "error")
            return
        exercise = self.exercises[row]
        ConfirmOverlay.ask(
            self, "Delete this exercise?",
            f'"{exercise["title"]}" will be deleted for good. '
            'To keep it but hide it from the users, uncheck "Visible" instead.',
            "Delete",
            on_confirm=lambda *_: self._run(lambda: delete_exercise(exercise["id"]),
                                            success_text=f'"{exercise["title"]}" was deleted.',
                                            on_success=lambda _: self.load()))

    # ------------------------------------------------------------ helpers
    def _run(self, action, success_text=None, on_success=None, on_error=None):
        """Run a Firebase action in the background; show the result in the banner
        (or pass the error to on_error, e.g. the form)."""
        task = Task(action)
        self.tasks.append(task)
        task.finished.connect(lambda: self.tasks.remove(task))
        if success_text:
            task.succeeded.connect(lambda _: self._show_banner(success_text, "success"))
        if on_success:
            task.succeeded.connect(on_success)
        if on_error:
            task.failed.connect(on_error)
        else:
            task.failed.connect(lambda message: (self.refresh_button.setEnabled(True),
                                                 self._show_banner(f"Something went wrong: {message}", "error")))
        task.start()

    def _show_banner(self, text, kind):
        self.banner.setText(text)
        self.banner.setProperty("kind", kind)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner.show()


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    screen = ExercisesAdminScreen()
    screen.load()
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon Admin - Exercises")
    window.resize(1100, 760)
    window.show()
    sys.exit(app.exec_())