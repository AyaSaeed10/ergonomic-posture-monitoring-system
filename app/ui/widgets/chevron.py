"""
Chevron - the small arrow on something that opens and closes: down = closed, up = open.
"""

from PyQt5.QtGui import QTransform
from PyQt5.QtWidgets import QLabel

from app.ui import styles


class Chevron(QLabel):
    def __init__(self):
        super().__init__()
        self.setFixedSize(18, 18)
        self.is_open = False
        styles.theme.changed.connect(self._update)
        self._update()

    def set_open(self, is_open):
        self.is_open = is_open
        self._update()

    def _update(self, _theme_name=None):
        pixmap = styles.load_icon("chevron-down", styles.theme.colors["ICON"]).pixmap(18, 18)
        if self.is_open:                                # point up when open
            pixmap = pixmap.transformed(QTransform().rotate(180))
        self.setPixmap(pixmap)
