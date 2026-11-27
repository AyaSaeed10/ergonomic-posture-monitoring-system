"""
ErgoMon ADMIN app - entry point.

Uses the Firebase admin key (secrets/firebase-admin-key.json).
Same look as the user app: glow background, glass panels, Light/Dark theme.

Two screens, chosen with the buttons at the top:
  - Unverified accounts  (cleanup of accounts that never verified their email)
  - Exercises            (which exercises the users see)

Run from the project root:
    python -m admin_app.main
"""

import sys

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QHBoxLayout, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout,
)

from admin_app.ui.cleanup_screen import CleanupScreen
from admin_app.ui.exercises_screen import ExercisesAdminScreen
from user_app.ui import styles
from user_app.ui.widgets.glow_background import GlowBackground


class AdminWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ErgoMon Admin")
        self.resize(1100, 760)
        self.setMinimumSize(900, 620)

        # 1. The screens, one on top of the other (only one is visible)
        self.cleanup_screen = CleanupScreen()
        self.exercises_screen = ExercisesAdminScreen()
        self.exercises_loaded = False          # the exercises are read the first time the screen opens
        self.pages = QStackedWidget()
        self.pages.addWidget(self.cleanup_screen)
        self.pages.addWidget(self.exercises_screen)

        # 2. The menu at the top: one button per screen (#Chip in styles.py)
        self.nav_buttons = {}
        nav = QHBoxLayout()
        nav.setSpacing(8)
        for name, label in (("cleanup", "Unverified accounts"), ("exercises", "Exercises")):
            button = QPushButton(label, objectName="Chip")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _, n=name: self.show_page(n))
            self.nav_buttons[name] = button
            nav.addWidget(button)
        nav.addStretch()                       # the theme button floats on the right

        # 3. Everything sits on the glow background
        background = GlowBackground()
        layout = QVBoxLayout(background)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(16)
        layout.addLayout(nav)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(background)

        # 4. Light / Dark button in the top-right corner (#ThemeToggle in styles.py)
        self.theme_button = QPushButton(self, objectName="ThemeToggle")
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.clicked.connect(styles.theme.toggle)
        styles.theme.changed.connect(self.update_theme_button)
        self.update_theme_button(styles.theme.name)

        # 5. Start on the cleanup screen
        self.show_page("cleanup")

    # ------------------------------------------------------------ navigation
    def show_page(self, name):
        """Show one screen and highlight its button at the top."""
        if name == "exercises" and not self.exercises_loaded:
            self.exercises_screen.load()
            self.exercises_loaded = True
        self.pages.setCurrentWidget(self.cleanup_screen if name == "cleanup" else self.exercises_screen)
        for button_name, button in self.nav_buttons.items():
            button.setProperty("active", button_name == name)
            button.style().unpolish(button)
            button.style().polish(button)

    # ------------------------------------------------------------ theme button
    def update_theme_button(self, theme_name):
        self.theme_button.setText("Light mode" if theme_name == "dark" else "Dark mode")
        self.theme_button.adjustSize()
        self.place_theme_button()

    def place_theme_button(self):
        margin = 20
        self.theme_button.move(self.width() - self.theme_button.width() - margin, margin)
        self.theme_button.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place_theme_button()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = AdminWindow()
    window.show()
    sys.exit(app.exec_())