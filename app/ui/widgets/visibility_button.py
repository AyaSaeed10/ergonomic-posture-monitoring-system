"""
VisibilityButton - a small label that says if the users see an exercise: green "Visible" / red "Hidden".
It only shows the state; the screen that uses it decides what a click does.
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QPushButton


class VisibilityButton(QPushButton):
    def __init__(self):
        super().__init__(objectName="VisibilityButton")
        self.setCursor(Qt.PointingHandCursor)
        self.active = False

    def set_active(self, active):
        self.active = active
        self.setText("Visible" if active else "Hidden")
        self.setToolTip("Click to hide it from the users" if active else "Click to show it to the users")
        self.setProperty("active", active)
        self.style().unpolish(self)          # re-apply the style for the new "active"
        self.style().polish(self)
