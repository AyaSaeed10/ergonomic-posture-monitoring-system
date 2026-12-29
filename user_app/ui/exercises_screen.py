"""
Exercises screen - FRONTEND: the library of the physiotherapist's exercises.

The exercises come from Firestore (exercises/, managed by the admin) and are shown
as cards, with filters by group. Clicking a card sends `exercise_selected`;
"Back to monitoring" sends `back_requested`.

Run this screen alone (from the project root):
    python -m user_app.ui.exercises_screen
"""

import sys

from PyQt5.QtCore import QSize, Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from shared.database_service import get_exercises
from shared.exercises_data import GROUPS
from user_app.ui import styles
from user_app.ui.widgets.exercise_card import ExerciseCard
from user_app.ui.widgets.glow_background import GlowBackground

CARD_WIDTH = 250          # the same as ExerciseCard's width
SPACING = 16              # space between the cards


# =====================================================================
# Loads the exercises from Firestore in the background
# =====================================================================
class LoadExercisesWorker(QThread):
    loaded = pyqtSignal(list)
    failed = pyqtSignal(str)

    def run(self):
        try:
            self.loaded.emit(get_exercises())
        except Exception as error:
            if "Connection" in type(error).__name__ or "Max retries" in str(error):
                self.failed.emit("No internet connection. Please check your network.")
            else:
                self.failed.emit(f"Could not load the exercises ({error}).")


# =====================================================================
# The screen
# =====================================================================
class ExercisesScreen(QWidget):
    exercise_selected = pyqtSignal(dict)     # a card was clicked -> open this exercise
    back_requested = pyqtSignal()            # "Back to monitoring"

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.cards = []           # one ExerciseCard per exercise
        self.group = "all"        # the active filter
        self.columns = 0
        self.worker = None
        self._build_ui()

    # ------------------------------------------------------------ layout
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
        layout.addLayout(self._build_chips())
        layout.addSpacing(16)

        # message while loading / after an error
        self.message = QLabel("Loading exercises…", objectName="Hint", alignment=Qt.AlignCenter)
        self.retry_button = QPushButton("Try again", objectName="SecondaryButton")
        self.retry_button.setCursor(Qt.PointingHandCursor)
        self.retry_button.setFixedWidth(160)
        self.retry_button.clicked.connect(self.load)
        self.retry_button.hide()
        layout.addStretch()
        layout.addWidget(self.message)
        layout.addSpacing(12)
        layout.addWidget(self.retry_button, 0, Qt.AlignCenter)
        layout.addStretch()

        # the cards, in a scroll area
        page = QWidget(objectName="ExercisePage")
        self.grid = QGridLayout()
        self.grid.setSpacing(SPACING)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 12, 0)           # room for the scroll bar
        page_layout.addLayout(self.grid)
        page_layout.addStretch()
        self.scroll = QScrollArea(objectName="ExerciseScroll")
        self.scroll.setWidget(page)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.hide()
        layout.addWidget(self.scroll, 1)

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

    def _build_chips(self):
        """[All] [Neck] [Shoulders & back] ...                 13 exercises"""
        row = QHBoxLayout()
        row.setSpacing(8)
        self.chips = {}
        for group, label in [("all", "All")] + list(GROUPS.items()):
            chip = QPushButton(label.replace("&", "&&"), objectName="Chip")   # && shows a real "&"
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _, g=group: self._set_group(g))
            self.chips[group] = chip
            row.addWidget(chip)
        row.addStretch()
        self.count_label = QLabel("", objectName="Hint")
        row.addWidget(self.count_label)
        self._mark_active_chip()
        return row

    # ------------------------------------------------------------ loading
    def load(self):
        """Read the exercises from Firestore (called when the screen is opened)."""
        self.retry_button.hide()
        self.message.setText("Loading exercises…")
        self.message.show()
        self.worker = LoadExercisesWorker()
        self.worker.loaded.connect(self._show_exercises)
        self.worker.failed.connect(self._show_error)
        self.worker.start()

    def _show_exercises(self, exercises):
        for card in self.cards:                    # remove the old cards (after a reload)
            card.deleteLater()
        self.cards = []
        for exercise in exercises:
            card = ExerciseCard(exercise)
            card.clicked.connect(self.exercise_selected.emit)
            self.cards.append(card)
        self.message.hide()
        self.scroll.show()
        self.columns = 0                           # force a new layout
        self._layout_cards()

    def _show_error(self, text):
        self.scroll.hide()
        self.message.setText(text)
        self.message.show()
        self.retry_button.show()

    # ------------------------------------------------------------ filter + grid
    def _set_group(self, group):
        self.group = group
        self._mark_active_chip()
        self.columns = 0
        self._layout_cards()

    def _mark_active_chip(self):
        for group, chip in self.chips.items():
            chip.setProperty("active", group == self.group)
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def _layout_cards(self):
        """Put the cards of the active group in the grid - as many columns as fit."""
        width = self.scroll.viewport().width() - 12
        columns = max(1, (width + SPACING) // (CARD_WIDTH + SPACING))
        if columns == self.columns:
            return
        self.columns = columns

        while self.grid.count():                   # empty the grid (the cards themselves stay)
            self.grid.takeAt(0)
        visible = [card for card in self.cards if self.group in ("all", card.exercise["group"])]
        for i, card in enumerate(visible):
            self.grid.addWidget(card, i // columns, i % columns, Qt.AlignTop)
        for card in self.cards:                    # only now: a card shown before it is in the grid opens its own window
            card.setVisible(card in visible)
        self.count_label.setText(f"{len(visible)} exercise{'s' if len(visible) != 1 else ''}")

    def resizeEvent(self, event):
        """The window changed size -> maybe more / fewer columns fit."""
        super().resizeEvent(event)
        if self.cards:
            self._layout_cards()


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
    screen.load()
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Exercises")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())