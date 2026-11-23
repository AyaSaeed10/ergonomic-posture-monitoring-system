"""
Photo helpers - shared by the Profile screen and the Sidebar.

- image_to_base64: a picked image -> a small square JPEG as Base64 (saved in Firestore)
- round_photo:     the saved Base64 photo -> a round picture of any size
"""

import base64

from PyQt5.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PyQt5.QtGui import QImage, QPainter, QPainterPath, QPixmap

SAVE_SIZE = 256         # the photo is saved as a 256 x 256 JPEG (about 20-40 KB)


def image_to_base64(image):
    """Crop the image to a centered square, shrink it to SAVE_SIZE and return a JPEG as Base64."""
    side = min(image.width(), image.height())
    square = image.copy((image.width() - side) // 2, (image.height() - side) // 2, side, side)
    small = square.scaled(SAVE_SIZE, SAVE_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    small.save(buffer, "JPG", 88)               # 88 = good quality, small file
    return base64.b64encode(bytes(data)).decode()


def round_photo(photo_base64, size, pixel_ratio=1.0):
    """The saved Base64 photo cut into a circle of `size` pixels (sharp on high-DPI screens)."""
    image = QImage()
    image.loadFromData(base64.b64decode(photo_base64))
    real = int(size * pixel_ratio)
    scaled = image.scaled(real, real, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    result = QPixmap(real, real)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addEllipse(QRectF(0, 0, real, real))
    painter.setClipPath(path)
    painter.drawImage(0, 0, scaled)
    painter.end()
    result.setDevicePixelRatio(pixel_ratio)
    return result