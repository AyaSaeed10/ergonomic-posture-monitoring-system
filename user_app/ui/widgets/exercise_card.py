"""
ExerciseCard - one exercise in the library: drawing, tags, title and a short text.
Clicking the card sends `clicked` with the exercise (a dict).

Run alone (from the project root):
    python -m user_app.ui.widgets.exercise_card
"""

import sys

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from shared.exercises_data import GROUPS, dose_text
from user_app.ui import styles
from user_app.ui.widgets.exercise_art import ExerciseArt


class ExerciseCard(QFrame):
    clicked = pyqtSignal(dict)          # sends the exercise -> the screen opens it

    def __init__(self, exercise):
        super().__init__(objectName="ExerciseCard")
        self.exercise = exercise
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_Hover, True)            # lets QSS use :hover on a QFrame
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(250)

        art = ExerciseArt(exercise.get("art"))
        art.setFixedHeight(150)

        tags = QHBoxLayout()
        tags.setSpacing(6)
        tags.addWidget(QLabel(GROUPS.get(exercise["group"], exercise["group"]), objectName="Tag"))
        tags.addWidget(QLabel(dose_text(exercise), objectName="TagMuted"))
        tags.addStretch()

        title = QLabel(exercise["title"], objectName="ExerciseTitle", wordWrap=True)
        text = QLabel(exercise["summary"], objectName="ExerciseText", wordWrap=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 16)
        layout.setSpacing(0)
        layout.addWidget(art)
        layout.addSpacing(12)
        layout.addLayout(tags)
        layout.addSpacing(8)
        layout.addWidget(title)
        layout.addSpacing(2)
        layout.addWidget(text)
        layout.addStretch()

    def mouseReleaseEvent(self, event):
        """A click = the mouse was pressed AND released on the card."""
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self.exercise)
        super().mouseReleaseEvent(event)


# =====================================================================
# Run alone for testing: three cards (from the local list, no internet needed)
# =====================================================================
if __name__ == "__main__":
    from PyQt5.QtWidgets import QPushButton

    from shared.exercises_data import EXERCISES_BY_ID
    from user_app.ui.widgets.glow_background import GlowBackground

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