"""
Text box - a box for one text that can be edited; it grows with the text (#TextBox in styles.py).

    box = TextBox("Name", name="TextBoxTitle")   # name: another look from styles.py
    box.set_text("Bend your head forward")
    box.textChanged.connect(...)
    box.text()                                   # the text on one line, without extra spaces
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QTextEdit


class TextBox(QTextEdit):
    def __init__(self, placeholder, name="TextBox"):
        super().__init__(objectName=name)
        self.setPlaceholderText(placeholder)
        self.setAcceptRichText(False)              # pasted text loses its fonts and colors
        self.setTabChangesFocus(True)              # Tab jumps to the next box
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.document().documentLayout().documentSizeChanged.connect(lambda _: self._fit())
        self.textChanged.connect(lambda: self.set_invalid(False))

    def text(self):
        return " ".join(self.toPlainText().split())

    def set_text(self, text):
        self.setPlainText(text)

    def set_invalid(self, invalid):
        """A red box, until the text is changed."""
        if bool(self.property("invalid")) != invalid:
            self.setProperty("invalid", invalid)
            self.style().unpolish(self)            # re-apply the style for the new "invalid" value
            self.style().polish(self)

    def _fit(self):
        """As high as the text needs."""
        borders = self.height() - self.viewport().height()
        self.setFixedHeight(int(self.document().size().height()) + borders)

    def keyPressEvent(self, event):
        if event.key() not in (Qt.Key_Return, Qt.Key_Enter):   # it is one text -> no new lines
            super().keyPressEvent(event)
