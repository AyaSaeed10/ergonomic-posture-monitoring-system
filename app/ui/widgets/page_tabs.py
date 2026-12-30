"""
Page tabs - big buttons side by side that switch between the parts of a page (#PageTab in styles.py):

    [icon  Exercises           ] [icon  Users               ]
    [      Show, hide and edit ] [      Accounts and admins ]

    tabs = PageTabs([("exercises", "dumbbell", "Exercises", "Show, hide and edit"), ...],
                    selected="exercises")
    tabs.changed.connect(...)    # sends the value of the tab that was clicked
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.ui import styles


class PageTab(QPushButton):
    """One tab: an icon, a title and a short text."""

    def __init__(self, icon, title, text):
        super().__init__(objectName="PageTab")
        self.icon_name = icon
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(72)
        self.icon_label = QLabel(objectName="PageTabIcon", alignment=Qt.AlignCenter)
        self.icon_label.setFixedSize(44, 44)
        self.title_label = QLabel(title, objectName="PageTabTitle")

        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addStretch()
        texts.addWidget(self.title_label)
        texts.addWidget(QLabel(text, objectName="Hint"))
        texts.addStretch()
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(14)
        row.addWidget(self.icon_label)
        row.addLayout(texts, 1)
        for label in self.findChildren(QLabel):          # a click on the texts = a click on the tab
            label.setAttribute(Qt.WA_TransparentForMouseEvents)

    def set_active(self, active):
        color = styles.theme.colors["ICON_ACTIVE" if active else "ICON"]
        self.icon_label.setPixmap(styles.load_icon(self.icon_name, color).pixmap(22, 22))
        for widget in (self, self.icon_label, self.title_label):
            widget.setProperty("active", active)
            widget.style().unpolish(widget)   # re-apply the style for the new "active" value
            widget.style().polish(widget)


class PageTabs(QWidget):
    changed = pyqtSignal(object)   # the new value

    def __init__(self, options, selected):
        """options: list of (value, icon, title, text); selected: the value that starts selected."""
        super().__init__()
        self.tabs = {}             # value -> PageTab
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        for value, icon, title, text in options:
            tab = PageTab(icon, title, text)
            tab.clicked.connect(lambda _, v=value: self._on_clicked(v))
            self.tabs[value] = tab
            row.addWidget(tab, 1)
        self.set_value(selected)
        styles.theme.changed.connect(lambda _: self.set_value(self.value))   # the icons in the new colors

    def set_value(self, value):
        """Select a tab from code (does not send `changed`)."""
        self.value = value
        for tab_value, tab in self.tabs.items():
            tab.set_active(tab_value == value)

    def _on_clicked(self, value):
        if value != self.value:
            self.set_value(value)
            self.changed.emit(value)
