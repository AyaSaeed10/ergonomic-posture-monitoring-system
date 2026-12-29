"""
ExerciseArt - the drawing of one exercise on a soft rounded tile.

The drawings (user_app/assets/exercises/<name>.png) are black lines on a transparent
background. They are painted in the theme's TEXT color, so they look right in Light
and Dark. No drawing -> the "person-standing" icon instead.

An exercise can also have a clip (<name>.mp4 in the same folder), shown instead of the drawing.
A video can't be transparent, so every frame has two halves: the colors on top and the
transparency mask below. One clip fits both themes. The exercise player plays it
(play=True); the library cards show one still frame, saved as <name>_still.png (faster
than opening the video).

Run alone (from the project root):
    python -m user_app.ui.widgets.exercise_art
"""

import sys
from pathlib import Path

import cv2
from PyQt5.QtCore import QRect, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QPushButton, QVBoxLayout

from user_app.ui import styles

ART_DIR = Path(__file__).resolve().parents[2] / "assets" / "exercises"
PADDING = 16                 # space between the tile's edge and the drawing
FALLBACK_SIZE = 44           # the icon shown when there is no drawing
FRAME_MS = 33                # the clips are 30 frames per second
STILL_MS = 2500              # backup, only if there is no saved picture: the clip's frame shown on the card


def tinted(mask, color):
    """The drawing with its lines painted in `color` (the transparent parts stay transparent)."""
    image = mask.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)   # paint only where there are lines
    painter.fillRect(image.rect(), color)
    painter.end()
    return image


class ExerciseArt(QFrame):
    def __init__(self, art=None, play=False):
        super().__init__(objectName="" if play else "ArtTile")    # the player shows it without the tile
        self.setAttribute(Qt.WA_StyledBackground, True)    # the tile background comes from QSS
        self.setMinimumSize(120, 100)
        self.mask = QImage()
        self.cache = (None, None)                          # (color, tinted image) - not re-tinted on every paint
        self.play = play
        self.clip = None                                   # the open video (None = no clip)
        self.frame = QImage()                              # the clip's current frame
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._next_frame)
        self.set_art(art)
        # a method of this widget (not a lambda) -> PyQt disconnects it by itself when the widget is deleted
        styles.theme.changed.connect(self._on_theme_changed)

    def _on_theme_changed(self, _theme_name):
        """The theme changed -> paint again in the new colors."""
        self.update()

    def set_art(self, art):
        """Show another exercise's clip or drawing (art = the file name without .mp4 / .png, or None)."""
        self.timer.stop()
        self.clip, self.frame = None, QImage()
        clip_path = ART_DIR / f"{art}.mp4"
        still_path = ART_DIR / f"{art}_still.png"
        if art and not self.play and still_path.exists():
            self.frame = QImage(str(still_path))           # the card's small picture
        elif art and clip_path.exists():
            self.clip = cv2.VideoCapture(str(clip_path))
            if not self.play:                              # backup: no saved picture -> take one frame from the clip
                self.clip.set(cv2.CAP_PROP_POS_MSEC, STILL_MS)
            self._next_frame()
            if not self.play:
                self.clip = None                           # one frame is enough -> close the file
            elif self.isVisible():
                self.timer.start(FRAME_MS)
        path = ART_DIR / f"{art}.png"
        self.mask = QImage(str(path)) if art and path.exists() else QImage()
        self.cache = (None, None)
        self.update()

    def _next_frame(self):
        """Read the clip's next frame (after the last one: start again)."""
        ok, picture = self.clip.read()
        if not ok:
            self.clip.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, picture = self.clip.read()
            if not ok:                                     # the file can't be read -> the drawing stays
                self.timer.stop()
                return
        half = picture.shape[0] // 2
        pixels = cv2.cvtColor(picture[:half], cv2.COLOR_BGR2BGRA)
        pixels[:, :, 3] = picture[half:, :, 0]             # the transparency
        self.frame = QImage(pixels.data, pixels.shape[1], half, QImage.Format_ARGB32_Premultiplied).copy()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.play and self.clip:
            self.timer.start(FRAME_MS)

    def hideEvent(self, event):
        self.timer.stop()                                  # another page is open -> don't play
        super().hideEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)                          # the tile itself
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        area = self.rect().adjusted(PADDING, PADDING, -PADDING, -PADDING)

        if self.frame.isNull() and self.mask.isNull():     # no clip and no drawing -> the icon
            icon = styles.load_icon("person-standing", styles.theme.colors["MUTED"])
            box = QRect(0, 0, FALLBACK_SIZE, FALLBACK_SIZE)
            box.moveCenter(area.center())
            icon.paint(painter, box)
            return

        if self.frame.isNull():                            # the drawing, in the theme's color
            color = styles.theme.colors["TEXT"]
            if self.cache[0] != color:
                self.cache = (color, tinted(self.mask, QColor(color)))
            picture = self.cache[1]
        else:
            picture = self.frame
        ratio = self.devicePixelRatioF()                   # sharp on high-DPI screens
        image = picture.scaled(int(area.width() * ratio), int(area.height() * ratio),
                               Qt.KeepAspectRatio, Qt.SmoothTransformation)
        image.setDevicePixelRatio(ratio)
        box = QRect(0, 0, int(image.width() / ratio), int(image.height() / ratio))
        box.moveCenter(area.center())
        if self.play:
            box.moveTop(0)                                 # next to the first instruction, in any window height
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