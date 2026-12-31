"""
HelpBubble - a small blue "?" in the bottom right corner of a message (banner).
Hover or click it -> a short help text appears.

    self.help = HelpBubble(self.banner)
    self.help.set_help(SOME_HELP)   # shows the "?" (and makes room for it)
    self.help.set_help(None)        # hides it
"""

from PyQt5.QtCore import QEvent, QPoint, Qt
from PyQt5.QtWidgets import QPushButton, QToolTip


class HelpBubble(QPushButton):
    def __init__(self, banner):
        super().__init__("?", banner, objectName="HelpBubble")
        self.banner = banner
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(20, 20)
        self.clicked.connect(lambda: QToolTip.showText(       # a click shows it too
            self.mapToGlobal(QPoint(0, self.height())), self.toolTip(), self))
        banner.installEventFilter(self)                       # keeps the "?" in the corner
        self.hide()

    def set_help(self, text):
        """Show the "?" with this help text, or hide it (None)."""
        self.setToolTip(text or "")
        self.setVisible(bool(text))
        self.banner.setContentsMargins(*((14, 8, 34, 8) if text else (0, 0, 0, 0)))

    def eventFilter(self, watched, event):
        if watched is self.banner and event.type() == QEvent.Resize:
            self.move(self.banner.width() - 28, self.banner.height() - 28)
        return super().eventFilter(watched, event)
