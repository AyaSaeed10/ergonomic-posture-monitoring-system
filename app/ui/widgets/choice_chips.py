"""
Choice chips - a row of chips where exactly one is selected (#Chip in styles.py):

    [10 s] [20 s] [30 s] [45 s] [60 s]

    chips = ChoiceChips([(10, "10 s"), (20, "20 s")], selected=20)
    chips.changed.connect(...)   # sends the new value when the user picks another chip
    chips.value                  # the selected value
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QWidget


class ChoiceChips(QWidget):
    changed = pyqtSignal(object)   # the new value

    def __init__(self, options, selected):
        """options: list of (value, label); selected: the value that starts selected."""
        super().__init__()
        self.chips = {}            # value -> chip button
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        for value, label in options:
            chip = QPushButton(label.replace("&", "&&"), objectName="Chip")   # && shows a real "&"
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _, v=value: self._on_clicked(v))
            self.chips[value] = chip
            row.addWidget(chip)
        row.addStretch()
        self.set_value(selected)

    def set_value(self, value):
        """Select a chip from code (does not send `changed`)."""
        self.value = value
        for chip_value, chip in self.chips.items():
            chip.setProperty("active", chip_value == value)
            chip.style().unpolish(chip)   # re-apply the style for the new "active" value
            chip.style().polish(chip)

    def _on_clicked(self, value):
        if value != self.value:
            self.set_value(value)
            self.changed.emit(value)
