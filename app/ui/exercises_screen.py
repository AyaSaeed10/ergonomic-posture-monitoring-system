"""
Exercises screen - FRONTEND: the library of the physiotherapist's exercises.

The exercises come from Firestore (exercises/, managed by the admins) and are shown as
cards with filters (ExerciseLibrary). Clicking a card sends `exercise_selected`;
"Back to monitoring" sends `back_requested`.

Run this screen alone (from the project root):
    python -m app.ui.exercises_screen
"""

import sys

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from app.services.database_service import get_exercises
from app.ui import styles
from app.ui.widgets.exercise_library import ExerciseLibrary
from app.ui.widgets.glow_background import GlowBackground


class ExercisesScreen(QWidget):
    exercise_selected = pyqtSignal(dict)     # a card was clicked -> open this exercise
    back_requested = pyqtSignal()            # "Back to monitoring"

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build_ui()

    def _build_ui(self):
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(32, 28, 20, 24)
        layout.setSpacing(0)

        layout.addWidget(QLabel("Exercises", objectName="Title"))
        layout.addWidget(QLabel("Exercises at the computer, recommended by a physiotherapist.",
                                objectName="Subtitle"))
        layout.addSpacing(18)
        self.library = ExerciseLibrary(get_exercises)
        self.library.exercise_selected.connect(self.exercise_selected.emit)
        layout.addWidget(self.library, 1)

        # "Back to monitoring" above the panel
        self.back_button = QPushButton("  Back to monitoring", objectName="TextButton")
        self.back_button.setCursor(Qt.PointingHandCursor)
        self.back_button.setIconSize(QSize(16, 16))
        self.back_button.clicked.connect(self.back_requested.emit)
        self._update_icons()
        styles.theme.changed.connect(lambda _: self._update_icons())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        root.addWidget(self.back_button, 0, Qt.AlignLeft)
        root.addWidget(panel, 1)

    def _update_icons(self):
        """The arrow on "Back to monitoring", in the theme's text color."""
        self.back_button.setIcon(styles.load_icon("arrow-left", styles.theme.colors["TEXT"]))


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    screen = ExercisesScreen()
    screen.exercise_selected.connect(lambda exercise: print("selected:", exercise["id"]))
    screen.back_requested.connect(lambda: print("back_requested"))
    screen.library.load()
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Exercises")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())
