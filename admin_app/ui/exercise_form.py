"""
Exercise form (ADMIN) - edit an existing exercise.

Opens INSIDE the admin window (like ConfirmOverlay), so it looks right in Light and Dark.
The form only collects and checks the fields and sends them (`submitted`).
The screen that opened it saves them, then calls close_form() - or show_error().
"""

from PyQt5.QtCore import QEvent, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from shared.exercises_data import GROUPS
from user_app.ui.widgets.exercise_art import ART_DIR, ExerciseArt
from user_app.ui.widgets.floating_field import FloatingField


class ExerciseForm(QWidget):
    submitted = pyqtSignal(dict)          # the checked fields -> the screen saves them

    def __init__(self, host, exercise):
        """host = the window to cover; exercise = the exercise to edit (a dict)."""
        super().__init__(host, objectName="Overlay")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.exercise = dict(exercise)
        self.group = exercise.get("group", "neck")
        self.drawings = [None] + sorted(path.stem for path in ART_DIR.glob("*.png"))   # None = no drawing
        art = exercise.get("art")
        self.art_index = self.drawings.index(art) if art in self.drawings else 0

        self._build_ui()
        self._fill()
        host.installEventFilter(self)          # follow the window when it is resized
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        self.title_input.setFocus()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        card = QFrame(objectName="OverlayCard")
        card.setFixedWidth(820)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 30, 36, 28)
        layout.setSpacing(0)

        layout.addWidget(QLabel("Edit exercise", objectName="PanelTitle"))
        layout.addSpacing(4)
        layout.addWidget(QLabel("The users see the changes the next time they open the exercises.",
                                objectName="PanelSubtitle", wordWrap=True))
        layout.addSpacing(16)
        self.banner = QLabel(objectName="Banner", wordWrap=True)
        self.banner.setProperty("kind", "error")
        self.banner.hide()
        layout.addWidget(self.banner)
        layout.addSpacing(8)

        columns = QHBoxLayout()
        columns.setSpacing(28)
        columns.addLayout(self._build_fields(), 1)
        columns.addLayout(self._build_drawing_picker())
        layout.addLayout(columns)
        layout.addSpacing(22)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel_button = QPushButton("Cancel", objectName="TextButton")
        cancel_button.setCursor(Qt.PointingHandCursor)
        cancel_button.clicked.connect(self.close_form)
        self.save_button = QPushButton("Save", objectName="PrimaryButton")
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.setFixedWidth(160)
        self.save_button.clicked.connect(self._on_save)
        buttons.addWidget(cancel_button)
        buttons.addSpacing(8)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

        # the card in the middle of the dark overlay
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(card)
        row.addStretch()
        outer = QVBoxLayout(self)
        outer.addStretch()
        outer.addLayout(row)
        outer.addStretch()

    def _build_fields(self):
        fields = QVBoxLayout()
        fields.setSpacing(12)
        self.title_input = FloatingField("Title")
        self.summary_input = FloatingField("Short text (shown on the card)")
        fields.addWidget(self.title_input)
        fields.addWidget(self.summary_input)
        for field in (self.title_input, self.summary_input):
            field.textChanged.connect(lambda _, f=field: self._set_invalid(f, False))

        fields.addWidget(QLabel("Group", objectName="FieldLabel"))
        chips = QHBoxLayout()
        chips.setSpacing(8)
        self.chips = {}
        for group, label in GROUPS.items():
            chip = QPushButton(label.replace("&", "&&"), objectName="Chip")   # && shows a real "&"
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _, g=group: self._set_group(g))
            self.chips[group] = chip
            chips.addWidget(chip)
        chips.addStretch()
        fields.addLayout(chips)

        fields.addWidget(QLabel("Instructions - one step per line", objectName="FieldLabel"))
        self.steps_input = QPlainTextEdit(objectName="FormText")
        self.steps_input.setFixedHeight(110)
        fields.addWidget(self.steps_input)

        numbers = QHBoxLayout()
        numbers.setSpacing(10)
        numbers.addWidget(QLabel("Reps", objectName="FieldLabel"))
        self.reps_input = QSpinBox(minimum=1, maximum=50)
        self.reps_input.setFixedWidth(90)
        numbers.addWidget(self.reps_input)
        numbers.addSpacing(12)
        numbers.addWidget(QLabel("Seconds", objectName="FieldLabel"))
        self.seconds_input = QSpinBox(minimum=1, maximum=600, suffix=" s")
        self.seconds_input.setFixedWidth(100)
        numbers.addWidget(self.seconds_input)
        numbers.addSpacing(18)
        self.hold_input = QCheckBox("Hold the position")
        self.sides_input = QCheckBox("Both sides")
        numbers.addWidget(self.hold_input)
        numbers.addSpacing(12)
        numbers.addWidget(self.sides_input)
        numbers.addStretch()
        fields.addLayout(numbers)
        return fields

    def _build_drawing_picker(self):
        """The drawing, with Previous / Next to go through the drawings in the folder."""
        picker = QVBoxLayout()
        picker.setSpacing(10)
        picker.addWidget(QLabel("Drawing", objectName="FieldLabel"))
        self.art = ExerciseArt()
        self.art.setFixedSize(230, 200)
        picker.addWidget(self.art)
        nav = QHBoxLayout()
        previous_button = QPushButton("Previous", objectName="LinkButton")
        next_button = QPushButton("Next", objectName="LinkButton")
        for button, step in ((previous_button, -1), (next_button, 1)):
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _, s=step: self._change_drawing(s))
        self.art_name = QLabel(objectName="Hint", alignment=Qt.AlignCenter)
        nav.addWidget(previous_button)
        nav.addWidget(self.art_name, 1)
        nav.addWidget(next_button)
        picker.addLayout(nav)
        picker.addStretch()
        return picker

    # ------------------------------------------------------------ values
    def _fill(self):
        """Put the exercise's current values in the fields."""
        self.title_input.setText(self.exercise.get("title", ""))
        self.summary_input.setText(self.exercise.get("summary", ""))
        self.steps_input.setPlainText("\n".join(self.exercise.get("steps", [])))
        self.reps_input.setValue(self.exercise.get("reps", 1))
        self.seconds_input.setValue(self.exercise.get("seconds", 5))
        self.hold_input.setChecked(self.exercise.get("hold", False))
        self.sides_input.setChecked(self.exercise.get("both_sides", False))
        self._set_group(self.group)
        self._show_drawing()

    def _set_group(self, group):
        self.group = group
        for name, chip in self.chips.items():
            chip.setProperty("active", name == group)
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def _change_drawing(self, step):
        self.art_index = (self.art_index + step) % len(self.drawings)
        self._show_drawing()

    def _show_drawing(self):
        name = self.drawings[self.art_index]
        self.art.set_art(name)
        self.art_name.setText(name or "No drawing")

    # ------------------------------------------------------------ save
    def _on_save(self):
        self.banner.hide()
        title = self.title_input.text().strip()
        summary = self.summary_input.text().strip()
        steps = [line.strip() for line in self.steps_input.toPlainText().splitlines() if line.strip()]
        if not title:
            self._set_invalid(self.title_input, True)
            self.show_error("Please enter a title.")
            return
        if not summary:
            self._set_invalid(self.summary_input, True)
            self.show_error("Please enter a short text for the card.")
            return
        if not steps:
            self.show_error("Please write at least one instruction.")
            return

        data = dict(self.exercise)              # keeps id, order, active, instructions_he
        data.update({
            "title": title,
            "summary": summary,
            "group": self.group,
            "steps": steps,
            "reps": self.reps_input.value(),
            "seconds": self.seconds_input.value(),
            "hold": self.hold_input.isChecked(),
            "both_sides": self.sides_input.isChecked(),
            "art": self.drawings[self.art_index],
        })
        self.save_button.setEnabled(False)
        self.save_button.setText("Saving...")
        self.submitted.emit(data)

    # ------------------------------------------------------------ called by the screen
    def show_error(self, text):
        self.banner.setText(text)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner.show()
        self.save_button.setEnabled(True)
        self.save_button.setText("Save")

    def close_form(self):
        self.parent().removeEventFilter(self)
        self.hide()
        self.deleteLater()

    # ------------------------------------------------------------ helpers
    def eventFilter(self, watched, event):
        if watched is self.parent() and event.type() == QEvent.Resize:
            self.setGeometry(self.parent().rect())
        return False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:            # Esc = Cancel
            self.close_form()
        else:
            super().keyPressEvent(event)

    @staticmethod
    def _set_invalid(field, invalid):
        field.setProperty("invalid", invalid)
        field.style().unpolish(field)
        field.style().polish(field)