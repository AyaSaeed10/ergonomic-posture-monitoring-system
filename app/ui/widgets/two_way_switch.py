"""
Two-way switch - one button with two sides; every click moves it to the other side:

    [ User | Admin ]

    switch = TwoWaySwitch("User", "Admin")
    switch.toggled.connect(...)
    switch.isChecked()          # True = the right side
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton


class TwoWaySwitch(QPushButton):
    def __init__(self, left, right):
        super().__init__(objectName="TwoWaySwitch", checkable=True)
        self.setCursor(Qt.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(0)
        self.sides = [QLabel(text, objectName="SwitchSide", alignment=Qt.AlignCenter) for text in (left, right)]
        for side in self.sides:
            side.setAttribute(Qt.WA_TransparentForMouseEvents)    # the click goes to the button
            row.addWidget(side, 1)
        self.toggled.connect(self._update_sides)
        self._update_sides(False)

    def _update_sides(self, is_right):
        for side, active in zip(self.sides, (not is_right, is_right)):
            side.setProperty("active", active)
            side.style().unpolish(side)          # re-apply the style for the new "active"
            side.style().polish(side)
