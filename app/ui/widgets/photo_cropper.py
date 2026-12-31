"""
Photo cropper - choose which part of a picture becomes the profile photo.

An overlay INSIDE the app window (like ConfirmOverlay): a dim layer and a card in the middle.

    Crop your photo
    Drag the picture to move it, scroll or use the slider to zoom.
    +--------------------+
    |     ( photo  )     |      <- only what is inside the circle is kept
    +--------------------+
    [-] ----o------- [+]
                         [Cancel]  [Save]

    PhotoCropper.ask(self, image, on_save=self.upload)    # on_save(cropped QImage, square)

Cancel button or Esc -> the overlay just closes.
"""

from PyQt5.QtCore import QEvent, QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from app.ui import styles

AREA_SIZE = 320          # the square where the picture is shown
CIRCLE_SIZE = 270        # the circle that is kept
MAX_ZOOM = 4             # at most 4x closer than "the whole short side fits the circle"
WORK_SIZE = 1200         # big pictures are shrunk to this short side first (smooth dragging)


class CropArea(QWidget):
    """The picture under a round frame. Drag = move, mouse wheel = zoom."""
    zoom_changed = pyqtSignal(float)

    def __init__(self, image):
        super().__init__()
        self.setFixedSize(AREA_SIZE, AREA_SIZE)
        self.setCursor(Qt.OpenHandCursor)
        short = min(image.width(), image.height())
        if short > WORK_SIZE:
            image = image.scaled(image.width() * WORK_SIZE // short, image.height() * WORK_SIZE // short,
                                 Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image = image
        self.fit_scale = CIRCLE_SIZE / min(image.width(), image.height())   # zoom 1 = short side fits
        self.zoom = 1.0
        self.center = QPointF(image.width() / 2, image.height() / 2)        # picture point in the middle
        self.drag_from = None
        styles.theme.changed.connect(lambda _: self.update())

    # ------------------------------------------------------------ zoom / move
    def set_zoom(self, zoom):
        self.zoom = min(max(zoom, 1.0), MAX_ZOOM)
        self._keep_inside()
        self.update()
        self.zoom_changed.emit(self.zoom)

    def _scale(self):
        return self.fit_scale * self.zoom

    def _keep_inside(self):
        """The circle must always be filled by the picture."""
        half = CIRCLE_SIZE / 2 / self._scale()                 # half the circle, in picture pixels
        x = min(max(self.center.x(), half), self.image.width() - half)
        y = min(max(self.center.y(), half), self.image.height() - half)
        self.center = QPointF(x, y)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_from = event.pos()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.drag_from is not None:
            moved = event.pos() - self.drag_from
            self.drag_from = event.pos()
            self.center -= QPointF(moved) / self._scale()      # the picture follows the mouse
            self._keep_inside()
            self.update()

    def mouseReleaseEvent(self, event):
        self.drag_from = None
        self.setCursor(Qt.OpenHandCursor)

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120                   # one wheel click = 120
        self.set_zoom(self.zoom * (1.1 ** steps))

    # ------------------------------------------------------------ the result
    def cropped(self):
        """The square of the picture that is inside the circle."""
        side = CIRCLE_SIZE / self._scale()
        left, top = self.center.x() - side / 2, self.center.y() - side / 2
        return self.image.copy(QRect(round(left), round(top), round(side), round(side)))

    # ------------------------------------------------------------ drawing
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        area = QRectF(self.rect())
        frame = QPainterPath()
        frame.addRoundedRect(area, 18, 18)
        painter.setClipPath(frame)

        scale = self._scale()                                  # the picture, placed and zoomed
        painter.drawImage(QRectF(AREA_SIZE / 2 - self.center.x() * scale,
                                 AREA_SIZE / 2 - self.center.y() * scale,
                                 self.image.width() * scale, self.image.height() * scale), self.image)

        circle = QRectF((AREA_SIZE - CIRCLE_SIZE) / 2, (AREA_SIZE - CIRCLE_SIZE) / 2, CIRCLE_SIZE, CIRCLE_SIZE)
        outside = QPainterPath()                               # dim everything outside the circle
        outside.addRect(area)
        hole = QPainterPath()
        hole.addEllipse(circle)
        painter.fillPath(outside.subtracted(hole), QColor(0, 0, 0, 140))
        painter.setPen(QPen(QColor(styles.theme.colors["LINK"]), 2))
        painter.drawEllipse(circle)


class PhotoCropper(QWidget):
    saved = pyqtSignal(object)     # the cropped QImage (a square)

    def __init__(self, host, image):
        super().__init__(host)                           # a child of the app window
        self.setObjectName("Overlay")                    # dim layer (styles.py)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.host = host

        card = QFrame(objectName="OverlayCard")
        card.setFixedWidth(AREA_SIZE + 64)
        styles.add_glass_shadow(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(0)
        layout.addWidget(QLabel("Crop your photo", objectName="PanelTitle"))
        layout.addSpacing(8)
        layout.addWidget(QLabel("Drag the picture to move it, scroll or use the slider to zoom.",
                                objectName="PanelSubtitle", wordWrap=True))
        layout.addSpacing(18)

        self.area = CropArea(image)
        layout.addWidget(self.area, 0, Qt.AlignHCenter)
        layout.addSpacing(16)

        # [-] ----o------- [+]   (slider 100 .. 400 = zoom 1x .. 4x)
        self.slider = QSlider(Qt.Horizontal, objectName="ZoomSlider")
        self.slider.setRange(100, MAX_ZOOM * 100)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.valueChanged.connect(lambda value: self.area.set_zoom(value / 100))
        self.area.zoom_changed.connect(self._show_zoom)
        self.zoom_out = QLabel()
        self.zoom_in = QLabel()
        zoom_row = QHBoxLayout()
        zoom_row.setSpacing(10)
        zoom_row.addWidget(self.zoom_out)
        zoom_row.addWidget(self.slider, 1)
        zoom_row.addWidget(self.zoom_in)
        layout.addLayout(zoom_row)
        layout.addSpacing(22)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch()
        cancel = QPushButton("Cancel", objectName="TextButton")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setFixedWidth(120)
        cancel.clicked.connect(self._close)
        save = QPushButton("Save", objectName="PrimaryButton")
        save.setCursor(Qt.PointingHandCursor)
        save.setFixedWidth(150)
        save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        center = QVBoxLayout(self)
        center.addWidget(card, 0, Qt.AlignCenter)

        self._update_icons()
        styles.theme.changed.connect(self._update_icons)
        host.installEventFilter(self)                    # cover the whole window, also after a resize
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        self.setFocus()

    def _update_icons(self, _theme_name=None):
        color = styles.theme.colors["MUTED"]
        self.zoom_out.setPixmap(styles.load_icon("zoom-out", color).pixmap(18, 18))
        self.zoom_in.setPixmap(styles.load_icon("zoom-in", color).pixmap(18, 18))

    def _show_zoom(self, zoom):
        self.slider.blockSignals(True)                   # the wheel moved the zoom -> move the slider too
        self.slider.setValue(round(zoom * 100))
        self.slider.blockSignals(False)

    def eventFilter(self, watched, event):
        if watched is self.host and event.type() == QEvent.Resize:
            self.setGeometry(self.host.rect())
        return False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self._close()
        else:
            super().keyPressEvent(event)

    def _save(self):
        image = self.area.cropped()
        self._close()
        self.saved.emit(image)

    def _close(self):
        styles.theme.changed.disconnect(self._update_icons)
        self.host.removeEventFilter(self)
        self.hide()
        self.deleteLater()

    @staticmethod
    def ask(widget, image, on_save):
        """Show the cropper over the window that holds `widget`; on_save(QImage) runs only on Save."""
        cropper = PhotoCropper(widget.window(), image)
        cropper.saved.connect(on_save)
        return cropper
