"""
Dropdown - a drop-down list with the app's look (#Dropdown in styles.py) and a small arrow.

    camera_list = Dropdown()
    camera_list.addItems([...])      # it IS a QComboBox, so it is used exactly like one
"""

from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import QComboBox, QStyledItemDelegate

from app.ui import styles


class Dropdown(QComboBox):
    def __init__(self):
        super().__init__(objectName="Dropdown")
        self.setItemDelegate(QStyledItemDelegate())   # lets QSS style the list items
        popup = self.view().window()                  # rounded corners on the open list
        popup.setWindowFlags(popup.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, event):
        super().paintEvent(event)
        icon = styles.load_icon("chevron-down", styles.theme.colors["MUTED"], 16)
        icon.paint(QPainter(self), QRect(self.width() - 28, (self.height() - 16) // 2, 16, 16))
