"""
LoadMessage - the text in the middle of a page while it loads, or an error with "Try again".

    message = LoadMessage()
    message.retry.connect(...)              # "Try again" was clicked
    message.show_text("Loading…")
    message.show_error("No internet connection.")   # the same text + the button
    message.hide()                          # the page is ready
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class LoadMessage(QWidget):
    retry = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.label = QLabel("", objectName="Hint", alignment=Qt.AlignCenter)
        self.retry_button = QPushButton("Try again", objectName="SecondaryButton")
        self.retry_button.setCursor(Qt.PointingHandCursor)
        self.retry_button.setFixedWidth(160)
        self.retry_button.clicked.connect(self.retry.emit)
        self.retry_button.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addStretch()
        layout.addWidget(self.label)
        layout.addWidget(self.retry_button, 0, Qt.AlignCenter)
        layout.addStretch()

    def show_text(self, text):
        self.label.setText(text)
        self.retry_button.hide()
        self.show()

    def show_error(self, text):
        self.show_text(text)
        self.retry_button.show()
