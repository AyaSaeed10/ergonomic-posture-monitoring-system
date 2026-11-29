"""
ExerciseArt - the drawing of one exercise on a soft rounded tile.

The drawings (user_app/assets/exercises/<name>.png) are black lines on a transparent
background. They are painted in the theme's TEXT color, so they look right in Light
and Dark. No drawing -> the "person-standing" icon instead.

Run alone (from the project root):
    python -m user_app.ui.widgets.exercise_art
"""

import sys
from pathlib import Path

from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QPushButton, QVBoxLayout

from user_app.ui import styles

ART_DIR = Path(__file__).resolve().parents[2] / "assets" / "exercises"
PADDING = 16                 # space between the tile's edge and the drawing
FALLBACK_SIZE = 44           # the icon shown when there is no drawing


def tinted(mask, color):
    """The drawing with its lines painted in `color` (the transparent parts stay transparent)."""
    image = mask.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)   # paint only where there are lines
    painter.fillRect(image.rect(), color)
    painter.end()
    return image


class ExerciseArt(QFrame):
    def __init__(self, art=None):
        super().__init__(objectName="ArtTile")
        self.setAttribute(Qt.WA_StyledBackground, True)    # the tile background comes from QSS
        self.setMinimumSize(120, 100)
        self.mask = QImage()
        self.cache = (None, None)                          # (color, tinted image) - not re-tinted on every paint
        self.set_art(art)
        # a method of this widget (not a lambda) -> PyQt disconnects it by itself when the widget is deleted
        styles.theme.changed.connect(self._on_theme_changed)

    def _on_theme_changed(self, _theme_name):
        """The theme changed -> paint again in the new colors."""
        self.update()

    def set_art(self, art):
        """Show another exercise's drawing (art = the file name without .png, or None)."""
        path = ART_DIR / f"{art}.png"
        self.mask = QImage(str(path)) if art and path.exists() else QImage()
        self.cache = (None, None)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)                          # the tile itself
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        area = self.rect().adjusted(PADDING, PADDING, -PADDING, -PADDING)

        if self.mask.isNull():                             # no drawing -> the icon
            icon = styles.load_icon("person-standing", styles.theme.colors["MUTED"])
            box = QRect(0, 0, FALLBACK_SIZE, FALLBACK_SIZE)
            box.moveCenter(area.center())
            icon.paint(painter, box)
            return

        color = styles.theme.colors["TEXT"]
        if self.cache[0] != color:
            self.cache = (color, tinted(self.mask, QColor(color)))
        ratio = self.devicePixelRatioF()                   # sharp on high-DPI screens
        image = self.cache[1].scaled(int(area.width() * ratio), int(area.height() * ratio),
                                     Qt.KeepAspectRatio, Qt.SmoothTransformation)
        image.setDevicePixelRatio(ratio)
        box = QRect(0, 0, int(image.width() / ratio), int(image.height() / ratio))
        box.moveCenter(area.center())
        painter.drawImage(box, image)


# =====================================================================
# Run alone for testing: three tiles + a button that switches the theme
# =====================================================================
if __name__ == "__main__":
    from user_app.ui.widgets.glow_background import GlowBackground

    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    tiles = QHBoxLayout()
    tiles.setSpacing(16)
    for art in ("neck_tilt", "eyes_relax", None):
        tile = ExerciseArt(art)
        tile.setFixedSize(220, 170)
        tiles.addWidget(tile)
    toggle = QPushButton("Switch theme", objectName="SecondaryButton")
    toggle.clicked.connect(styles.theme.toggle)
    layout = QVBoxLayout(window)
    layout.setContentsMargins(32, 32, 32, 32)
    layout.addLayout(tiles)
    layout.addWidget(toggle, 0, Qt.AlignCenter)
    window.setWindowTitle("ErgoMon - Exercise art")
    window.show()
    sys.exit(app.exec_())