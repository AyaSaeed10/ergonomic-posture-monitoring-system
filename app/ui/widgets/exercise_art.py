"""
ExerciseArt - the clip (video) of one exercise.

The clips are app/assets/exercises/<name>.mp4. A video can't be transparent, so every frame
has two halves: the colors on top and the transparency mask below. One clip fits both themes.
The exercise player plays it (play=True); the library cards show one still frame on a soft
rounded tile, saved as <name>_still.png (faster than opening the video).
The player can also play only a part of the clip and stay on its last frame (play_part), or
stay on one frame (show_moment), so the clip follows the exercise's timer.
No clip -> the "person-standing" icon instead.

Run alone (from the project root):
    python -m app.ui.widgets.exercise_art
"""

import sys
from pathlib import Path

import cv2
from PyQt5.QtCore import QRect, Qt, QTimer
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QPushButton, QVBoxLayout

from app.ui import styles

ART_DIR = Path(__file__).resolve().parents[2] / "assets" / "exercises"
PADDING = 16                 # space between the tile's edge and the picture
FALLBACK_SIZE = 44           # the icon shown when there is no clip
FRAME_MS = 33                # the clips are 30 frames per second
CLIP_RATIO = 1.25            # the clips' height / width
STILL_MS = 2500              # backup, only if there is no saved picture: the clip's frame shown on the card


class ExerciseArt(QFrame):
    def __init__(self, art=None, play=False):
        super().__init__(objectName="" if play else "ArtTile")    # the player shows it without the tile
        self.setAttribute(Qt.WA_StyledBackground, True)    # the tile background comes from QSS
        self.setMinimumSize(120, 100)
        self.play = play
        self.paused = False                                # stopped by the user (the button in the exercise editor)
        self.clip = None                                   # the open video (None = no clip)
        self.frame = QImage()                              # the clip's current frame
        self.stop_frame = None                             # play_part / show_moment: stay here (None = loop)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._next_frame)
        self.set_art(art)
        # a method of this widget (not a lambda) -> PyQt disconnects it by itself when the widget is deleted
        styles.theme.changed.connect(self._on_theme_changed)

    def _on_theme_changed(self, _theme_name):
        """The theme changed -> paint the icon again in the new color."""
        self.update()

    def set_art(self, art):
        """Show another exercise's clip (art = the file name without .mp4, or None)."""
        self.timer.stop()
        self.paused = False                                # a new clip starts playing
        self.stop_frame = None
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
        self.update()

    def set_paused(self, paused):
        """Stop the clip on the current frame / play it on from there."""
        self.paused = paused
        if paused:
            self.timer.stop()
        elif self.clip:
            self.timer.start(FRAME_MS)

    def play_part(self, start, end):
        """Play the clip from `start` to `end` (seconds) once, then stay on the last frame."""
        if not self.clip:
            return
        self.clip.set(cv2.CAP_PROP_POS_FRAMES, int(start * 1000 / FRAME_MS))
        self.stop_frame = int(end * 1000 / FRAME_MS)
        self._next_frame()
        if self.isVisible() and not self.paused:
            self.timer.start(FRAME_MS)

    def show_moment(self, seconds):
        """Stay on the clip's frame at `seconds`."""
        if not self.clip:
            return
        self.timer.stop()
        self.stop_frame = None
        self.clip.set(cv2.CAP_PROP_POS_FRAMES, int(seconds * 1000 / FRAME_MS))
        self._next_frame()
        self.stop_frame = int(self.clip.get(cv2.CAP_PROP_POS_FRAMES))

    def play_loop(self):
        """Play the clip again and again from where it is (the normal way)."""
        self.stop_frame = None
        if self.clip and self.isVisible() and not self.paused:
            self.timer.start(FRAME_MS)

    def freeze(self):
        """Stay on the frame that is shown now."""
        self.timer.stop()
        if self.clip:
            self.stop_frame = int(self.clip.get(cv2.CAP_PROP_POS_FRAMES))

    def _next_frame(self):
        """Read the clip's next frame (after the last one: start again)."""
        if self.stop_frame is not None and self.clip.get(cv2.CAP_PROP_POS_FRAMES) >= self.stop_frame:
            self.timer.stop()                              # the end of the part -> stay on this frame
            return
        ok, picture = self.clip.read()
        if not ok:
            self.clip.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, picture = self.clip.read()
            if not ok:                                     # the file can't be read -> the icon stays
                self.timer.stop()
                return
        half = picture.shape[0] // 2
        pixels = cv2.cvtColor(picture[:half], cv2.COLOR_BGR2BGRA)
        pixels[:, :, 3] = picture[half:, :, 0]             # the transparency
        self.frame = QImage(pixels.data, pixels.shape[1], half, QImage.Format_ARGB32_Premultiplied).copy()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.play and self.clip and not self.paused:
            self.timer.start(FRAME_MS)

    def hideEvent(self, event):
        self.timer.stop()                                  # another page is open -> don't play
        super().hideEvent(event)

    def heightForWidth(self, width):
        """The height a clip needs (used only where the size policy asks for it: the exercise editor)."""
        return int((width - 2 * PADDING) * CLIP_RATIO) + 2 * PADDING

    def paintEvent(self, event):
        super().paintEvent(event)                          # the tile itself
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        area = self.rect().adjusted(PADDING, PADDING, -PADDING, -PADDING)

        if self.frame.isNull():                            # no clip -> the icon
            icon = styles.load_icon("person-standing", styles.theme.colors["MUTED"])
            box = QRect(0, 0, FALLBACK_SIZE, FALLBACK_SIZE)
            box.moveCenter(area.center())
            icon.paint(painter, box)
            return

        ratio = self.devicePixelRatioF()                   # sharp on high-DPI screens
        image = self.frame.scaled(int(area.width() * ratio), int(area.height() * ratio),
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
    from app.ui.widgets.glow_background import GlowBackground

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