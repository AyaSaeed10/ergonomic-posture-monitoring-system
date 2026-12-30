"""
ExerciseCard - one exercise in the library: picture, tags, title and a short text.
Clicking the card sends `clicked` with the exercise (a dict).
AdminExerciseCard (Admin page) is a shorter card - picture, group and title - with a
"Visible" / "Hidden" button.

Run alone (from the project root):
    python -m app.ui.widgets.exercise_card
"""

import sys

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.services.exercises_data import GROUPS, dose_text
from app.ui import styles
from app.ui.widgets.exercise_art import ExerciseArt
from app.ui.widgets.visibility_button import VisibilityButton


class ExerciseCard(QFrame):
    clicked = pyqtSignal(dict)          # sends the exercise -> the screen opens it

    def __init__(self, exercise, short=False):
        """short=True -> only the picture, the group and the title."""
        super().__init__(objectName="ExerciseCard")
        self.exercise = exercise
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_Hover, True)            # lets QSS use :hover on a QFrame
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(250)

        self.art = ExerciseArt(exercise.get("art"))
        self.art.setFixedHeight(150)

        tags = QHBoxLayout()
        tags.setSpacing(6)
        tags.addWidget(QLabel(GROUPS.get(exercise["group"], exercise["group"]), objectName="Tag"))
        if not short:
            tags.addWidget(QLabel(dose_text(exercise), objectName="TagMuted"))
        tags.addStretch()

        title = QLabel(exercise["title"], objectName="ExerciseTitle", wordWrap=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 16)
        layout.setSpacing(0)
        layout.addWidget(self.art)
        layout.addSpacing(12)
        layout.addLayout(tags)
        layout.addSpacing(8)
        layout.addWidget(title)
        if not short:
            layout.addSpacing(2)
            layout.addWidget(QLabel(exercise["summary"], objectName="ExerciseText", wordWrap=True))
        layout.addStretch()

    def mouseReleaseEvent(self, event):
        """A click = the mouse was pressed AND released on the card."""
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self.exercise)
        super().mouseReleaseEvent(event)


class AdminExerciseCard(ExerciseCard):
    """The short card on the Admin page: a button in the top right corner says if the users see it."""
    visibility_clicked = pyqtSignal(object)   # sends this card -> the screen shows / hides the exercise

    def __init__(self, exercise):
        super().__init__(exercise, short=True)
        self.visibility_button = VisibilityButton()
        self.visibility_button.setAttribute(Qt.WA_NoMousePropagation)   # "Saving…" is not a click on the card
        self.visibility_button.clicked.connect(lambda: self.visibility_clicked.emit(self))
        corner = QVBoxLayout(self.art)
        corner.setContentsMargins(8, 8, 8, 8)
        corner.addWidget(self.visibility_button, 0, Qt.AlignTop | Qt.AlignRight)
        self.set_active(exercise.get("active", False))

    def set_active(self, active):
        self.exercise["active"] = active
        self.visibility_button.set_active(active)
        self.visibility_button.setEnabled(True)

    def set_saving(self):
        """While the change is being saved."""
        self.visibility_button.setText("Saving…")
        self.visibility_button.setEnabled(False)


# =====================================================================
# Run alone for testing: three cards (from the local list, no internet needed)
# =====================================================================
if __name__ == "__main__":
    from app.services.exercises_data import EXERCISES_BY_ID
    from app.ui.widgets.glow_background import GlowBackground

    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    cards = QHBoxLayout()
    cards.setSpacing(16)
    for exercise_id in ("neck_tilt", "eyes_relax", "stand_breathe"):
        card = ExerciseCard(EXERCISES_BY_ID[exercise_id])
        card.clicked.connect(lambda exercise: print("clicked:", exercise["id"]))
        cards.addWidget(card, 0, Qt.AlignTop)
    toggle = QPushButton("Switch theme", objectName="SecondaryButton")
    toggle.clicked.connect(styles.theme.toggle)
    layout = QVBoxLayout(window)
    layout.setContentsMargins(32, 32, 32, 32)
    layout.addLayout(cards)
    layout.addWidget(toggle, 0, Qt.AlignCenter)
    window.setWindowTitle("ErgoMon - Exercise card")
    window.show()
    sys.exit(app.exec_())