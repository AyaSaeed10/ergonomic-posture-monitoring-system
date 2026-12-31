"""
Exercise editor - FRONTEND: an admin edits ONE exercise (opened from a card on the Admin page).

It looks like the exercise player, so the admin sees the exercise the way the users see it,
but the texts are in boxes and the numbers are in the place of the timer.

- open_exercise(): reads the exercise from Firestore again (always the newest text), then shows it.
- Save: sends only what was changed to Firestore, then `exercise_saved` and back to the cards.
- has_unsaved_changes() / discard(): the main window asks "Save your changes?" before leaving.

Run this screen alone (from the project root):
    python -m app.ui.exercise_editor
"""

import sys

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from app.services import admin_log
from app.services.background_task import BackgroundTask
from app.services.database_service import get_exercise, update_exercise
from app.services.exercises_data import GROUPS, dose_text
from app.services.session import session
from app.ui import styles
from app.ui.widgets.dropdown import Dropdown
from app.ui.widgets.exercise_art import ExerciseArt
from app.ui.widgets.glow_background import GlowBackground
from app.ui.widgets.load_message import LoadMessage
from app.ui.widgets.section import show_banner
from app.ui.widgets.text_box import TextBox
from app.ui.widgets.visibility_button import VisibilityButton


class StepRow(QWidget):
    """One instruction: (number) [text] [x]"""
    remove_clicked = pyqtSignal(object)      # sends this row

    def __init__(self, text):
        super().__init__()
        self.circle = QLabel(objectName="StepNumber", alignment=Qt.AlignCenter)
        self.circle.setFixedSize(28, 28)
        self.box = TextBox("Write the instruction")
        self.box.set_text(text)
        self.remove_button = QPushButton(objectName="LinkButton", toolTip="Remove this instruction")
        self.remove_button.setCursor(Qt.PointingHandCursor)
        self.remove_button.setFixedSize(24, 28)
        self.remove_button.clicked.connect(lambda: self.remove_clicked.emit(self))
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.circle, 0, Qt.AlignTop)
        row.addWidget(self.box, 1, Qt.AlignTop)
        row.addWidget(self.remove_button, 0, Qt.AlignTop)


class ExerciseEditor(QWidget):
    back_requested = pyqtSignal()            # "Back to Admin", Cancel, or saved -> back to the cards
    exercise_saved = pyqtSignal(dict)        # the exercise with the new values

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.exercise_id = None              # the exercise that was opened
        self.exercise = None                 # its values from Firestore (None while loading)
        self.saved = {}                      # what is saved (to find unsaved changes)
        self.rows = []                       # one StepRow per instruction
        self.worker = None
        self._build_ui()
        styles.theme.changed.connect(lambda _: self._update_icons())
        self._update_icons()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        self.back_button = QPushButton("  Back to Admin", objectName="BackButton")
        self.back_button.setCursor(Qt.PointingHandCursor)
        self.back_button.setIconSize(QSize(16, 16))
        self.back_button.clicked.connect(self.back_requested.emit)

        self.message = LoadMessage()         # while loading / after an error
        self.message.retry.connect(self._load)

        self.content = QWidget()
        panels = QHBoxLayout(self.content)
        panels.setContentsMargins(0, 0, 0, 0)
        panels.setSpacing(20)
        panels.addWidget(self._build_text_panel(), 1)
        panels.addWidget(self._build_numbers_panel())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        root.addWidget(self.back_button, 0, Qt.AlignLeft)
        root.addWidget(self.message, 1)
        root.addWidget(self.content, 1)

    def _build_text_panel(self):
        """Left: group, name, video and instructions - in the same places as in the player."""
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(0)

        self.group_list = Dropdown()
        self.group_list.setFixedSize(190, 36)
        for group, label in GROUPS.items():
            self.group_list.addItem(label, group)
        self.group_list.currentIndexChanged.connect(self._on_changed)
        self.dose_tag = QLabel(objectName="TagMuted")        # follows the numbers on the right
        tags = QHBoxLayout()
        tags.setSpacing(10)
        tags.addWidget(self.group_list)
        tags.addWidget(self.dose_tag, 0, Qt.AlignVCenter)
        tags.addStretch()
        self.visibility_button = VisibilityButton()          # saved with the other changes, by Save
        self.visibility_button.clicked.connect(self._on_visibility_clicked)
        corner = QVBoxLayout()
        corner.setSpacing(3)
        corner.addWidget(self.visibility_button, 0, Qt.AlignHCenter)
        corner.addWidget(QLabel("Click to change", objectName="VisibilityHint"), 0, Qt.AlignHCenter)
        tags.addLayout(corner)
        layout.addLayout(tags)
        layout.addSpacing(12)
        self.title_box = TextBox("Name", name="TextBoxTitle")
        self.title_box.textChanged.connect(self._on_changed)
        layout.addWidget(self.title_box)
        layout.addSpacing(18)

        self.art = ExerciseArt(play=True)
        self.art.setMinimumSize(200, 240)
        policy = self.art.sizePolicy()
        policy.setHeightForWidth(True)                       # as high as the video -> the button is right under it
        self.art.setSizePolicy(policy)
        self.play_button = QPushButton(objectName="PlayButton")
        self.play_button.setCursor(Qt.PointingHandCursor)
        self.play_button.setFixedSize(36, 36)
        self.play_button.clicked.connect(self._on_play_clicked)
        video_column = QVBoxLayout()
        video_column.setSpacing(0)
        video_column.addWidget(self.art)
        video_column.addWidget(self.play_button, 0, Qt.AlignHCenter)
        video_column.addStretch()
        self.steps_box = QVBoxLayout()
        self.steps_box.setSpacing(12)
        self.add_button = QPushButton("+  Add an instruction", objectName="LinkButton")
        self.add_button.setCursor(Qt.PointingHandCursor)
        self.add_button.clicked.connect(self._on_add_step)

        page = QWidget(objectName="ExercisePage")
        steps_column = QVBoxLayout(page)
        steps_column.setSpacing(12)
        steps_column.setContentsMargins(0, 0, 12, 0)         # room for the scroll bar
        steps_column.addWidget(QLabel("Your physiotherapist's instructions", objectName="FieldLabel"))
        steps_column.addLayout(self.steps_box)
        steps_column.addWidget(self.add_button, 0, Qt.AlignLeft)
        steps_column.addStretch()
        scroll = QScrollArea(objectName="ExerciseScroll")
        scroll.setWidget(page)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        body = QHBoxLayout()
        body.setSpacing(20)
        body.addLayout(video_column, 2)
        body.addWidget(scroll, 3)
        layout.addLayout(body, 1)
        return panel

    def _build_numbers_panel(self):
        """Right (the player's timer is here): the numbers, the text on the card, and the buttons."""
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        panel.setFixedWidth(300)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 26, 26, 26)
        layout.setSpacing(12)

        self.reps_input = QSpinBox(minimum=1, maximum=50)
        self.seconds_input = QSpinBox(minimum=1, maximum=600, suffix=" s")
        for text, field in (("Repetitions", self.reps_input), ("Seconds", self.seconds_input)):
            field.setButtonSymbols(QSpinBox.NoButtons)
            field.setAlignment(Qt.AlignCenter)
            field.setFixedWidth(72)
            field.valueChanged.connect(self._on_changed)
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addWidget(QLabel(text, objectName="FieldLabel"), 1)
            row.addWidget(self._step_button("−", field.stepDown))
            row.addWidget(field)
            row.addWidget(self._step_button("+", field.stepUp))
            layout.addLayout(row)
        self.hold_input = QCheckBox("Hold the position")
        self.sides_input = QCheckBox("Both sides")
        for box in (self.hold_input, self.sides_input):
            box.toggled.connect(self._on_changed)
            layout.addWidget(box)

        layout.addSpacing(12)
        layout.addWidget(QLabel("Short text on the card", objectName="FieldLabel"))
        self.summary_box = TextBox("Short text")
        self.summary_box.textChanged.connect(self._on_changed)
        layout.addWidget(self.summary_box)
        layout.addStretch()

        self.banner = QLabel(objectName="Banner", wordWrap=True)
        self.banner.hide()
        layout.addWidget(self.banner)
        self.save_button = QPushButton("Save", objectName="PrimaryButton")
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.clicked.connect(lambda: self.save())
        layout.addWidget(self.save_button)
        cancel_button = QPushButton("Cancel", objectName="SecondaryButton")
        cancel_button.setCursor(Qt.PointingHandCursor)
        cancel_button.clicked.connect(lambda: (self.discard(), self.back_requested.emit()))
        layout.addWidget(cancel_button)
        return panel

    @staticmethod
    def _step_button(text, on_click):
        """The − and + next to a number."""
        button = QPushButton(text, objectName="StepButton")
        button.setCursor(Qt.PointingHandCursor)
        button.setFixedSize(34, 34)
        button.setAutoRepeat(True)                   # keep it pressed -> keeps counting
        button.clicked.connect(on_click)
        return button

    def _update_icons(self):
        colors = styles.theme.colors
        self.back_button.setIcon(styles.load_icon("arrow-left", colors["LINK"]))
        for row in self.rows:
            row.remove_button.setIcon(styles.load_icon("x", colors["MUTED"]))
        self.play_button.setIcon(styles.load_icon("play" if self.art.paused else "pause", colors["LINK"]))

    # ------------------------------------------------------------ open an exercise
    def open_exercise(self, exercise):
        self.exercise_id = exercise["id"]
        self._load()

    def _load(self):
        self.exercise = None
        self.content.hide()
        self.message.show_text("Loading exercise…")
        exercise_id = self.exercise_id
        self.worker = BackgroundTask(lambda: get_exercise(exercise_id))
        self.worker.succeeded.connect(self._on_loaded)
        self.worker.failed.connect(self.message.show_error)
        self.worker.start()

    def _on_loaded(self, exercise):
        if exercise["id"] != self.exercise_id:       # another exercise was opened meanwhile
            return
        self._show(exercise)
        self.message.hide()
        self.content.show()

    def _show(self, exercise):
        """Put the exercise's saved values in the fields."""
        self.exercise = None                         # filling the fields is not a change by the admin
        self.banner.hide()
        self.art.set_art(exercise.get("art"))
        self.play_button.setVisible(self.art.clip is not None)
        self.group_list.setCurrentIndex(self.group_list.findData(exercise["group"]))
        self.title_box.set_text(exercise["title"])
        self.summary_box.set_text(exercise["summary"])
        self.reps_input.setValue(exercise["reps"])
        self.seconds_input.setValue(exercise["seconds"])
        self.hold_input.setChecked(exercise["hold"])
        self.sides_input.setChecked(exercise["both_sides"])
        self.visibility_button.set_active(exercise.get("active", False))
        for row in list(self.rows):
            self._remove_row(row)
        for text in exercise["steps"] or [""]:
            self._add_row(text)
        self.exercise = exercise
        self.saved = self.values()
        self._on_changed()

    def _on_visibility_clicked(self):
        self.visibility_button.set_active(not self.visibility_button.active)
        self._on_changed()

    def _on_play_clicked(self):
        self.art.set_paused(not self.art.paused)
        self._update_icons()

    # ------------------------------------------------------------ instructions
    def _add_row(self, text=""):
        row = StepRow(text)
        row.box.textChanged.connect(self._on_changed)
        row.remove_clicked.connect(self._remove_row)
        self.rows.append(row)
        self.steps_box.addWidget(row)
        self._number_rows()
        return row

    def _remove_row(self, row):
        self.rows.remove(row)
        self.steps_box.removeWidget(row)
        row.hide()
        row.deleteLater()
        self._number_rows()

    def _number_rows(self):
        for number, row in enumerate(self.rows, start=1):
            row.circle.setText(str(number))
            row.remove_button.setVisible(len(self.rows) > 1)   # at least one instruction stays
        self._update_icons()
        self._on_changed()

    def _on_add_step(self):
        self._add_row().box.setFocus()

    # ------------------------------------------------------------ unsaved changes
    def values(self):
        """What the page shows now, with the field names of Firestore."""
        return {
            "group": self.group_list.currentData(),
            "title": self.title_box.text(),
            "summary": self.summary_box.text(),
            "steps": [row.box.text() for row in self.rows if row.box.text()],
            "reps": self.reps_input.value(),
            "seconds": self.seconds_input.value(),
            "hold": self.hold_input.isChecked(),
            "both_sides": self.sides_input.isChecked(),
            "active": self.visibility_button.active,
        }

    def _on_changed(self, *_):
        if self.exercise:
            self.dose_tag.setText(dose_text(self.values()))
            self.save_button.setEnabled(self.has_unsaved_changes())

    def has_unsaved_changes(self):
        return self.exercise is not None and self.values() != self.saved

    def discard(self):
        """Forget the unsaved changes: show the saved values again."""
        if self.exercise:
            self._show(self.exercise)

    # ------------------------------------------------------------ save
    def save(self, then=None):
        """Send the changes to Firestore; on success run `then` (default: back to the cards)."""
        self.banner.hide()
        values = self.values()
        if not values["steps"]:
            self.rows[0].box.set_invalid(True)
        for name, box in (("title", self.title_box), ("summary", self.summary_box)):
            box.set_invalid(not values[name])
        if not (values["title"] and values["summary"] and values["steps"]):
            show_banner(self.banner, "Please fill in the red boxes.", "error")
            return

        changes = {name: value for name, value in values.items() if value != self.saved[name]}
        exercise_id, token = self.exercise_id, session.id_token
        self._set_saving(True)
        self.worker = BackgroundTask(lambda: update_exercise(exercise_id, token, changes))
        self.worker.succeeded.connect(lambda _: self._on_saved(changes, then or self.back_requested.emit))
        self.worker.failed.connect(self._on_save_failed)
        self.worker.start()

    def _on_saved(self, changes, then):
        self._set_saving(False)
        self._show({**self.exercise, **changes})
        admin_log.record(f"edited the exercise ({', '.join(changes)})", self.exercise.get("title", ""))
        self.exercise_saved.emit(self.exercise)
        then()

    def _on_save_failed(self, text):
        self._set_saving(False)
        show_banner(self.banner, text, "error")

    def _set_saving(self, saving):
        """Lock the page while the changes are being saved."""
        self.setEnabled(not saving)
        self.save_button.setText("Saving…" if saving else "Save")


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    screen = ExerciseEditor()
    screen.open_exercise({"id": "neck_tilt"})   # nobody is signed in here -> Save is refused (only admins can)
    screen.back_requested.connect(lambda: print("back_requested"))
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Exercise editor")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())
