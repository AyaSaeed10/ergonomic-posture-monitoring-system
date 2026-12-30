"""
Avatar - a user's photo in a circle, or the initials (JS) when there is no photo.

    avatar = Avatar(64)
    avatar.show_user(user)      # a dict with first_name, last_name, email and photo (Base64)
"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QLabel

from app.ui.widgets.photo import round_photo


class Avatar(QLabel):
    def __init__(self, size, small=False):
        super().__init__("", objectName="Avatar", alignment=Qt.AlignCenter)
        self.setFixedSize(size, size)
        self.setProperty("small", small)      # 44 px in the users list, 64 px on the Profile page

    def show_user(self, user):
        photo = user.get("photo")
        if photo:
            self.setText("")
            self.setPixmap(round_photo(photo, self.width(), self.devicePixelRatioF()))
        else:
            first, last = user.get("first_name", ""), user.get("last_name", "")
            self.setPixmap(QPixmap())
            self.setText((first[:1] + last[:1]).upper() or user.get("email", "?")[:1].upper())
