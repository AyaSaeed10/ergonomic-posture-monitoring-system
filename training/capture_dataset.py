"""
Dataset capture - takes the pictures for the training dataset.

Shows the live camera with the same camera setup checks as the Monitor screen
(side view, ear/shoulder/hip/knee visible, right distance, hold still).
Pick the class, then press Space: the picture is saved ONLY when all checks are OK.
The saved picture is the clean camera frame (no outline, no skeleton, no text).

Pictures go to:  dataset/<class folder>/<class folder>_<date>_<time>.jpg  (in the project root)

Run it from the project root:
    python -m training.capture_dataset

Keys:  Space = take a picture,  1-9 = choose the class,  Esc = quit
"""

import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
from PyQt5.QtCore import QSettings, Qt, QTimer
from PyQt5.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt5.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel, QPushButton, QShortcut,
                             QSizePolicy, QVBoxLayout, QWidget)

from shared import target_pose
from shared.pose import draw_skeleton
from shared.setup_checks import check
from user_app.services.camera_service import CameraService, list_cameras

DATASET = Path(__file__).resolve().parent.parent / "dataset"
HOLD_SECONDS = 2      # same as the Monitor screen: all checks must stay OK this long
JPG_QUALITY = 95
FLASH_MS = 350        # how long the white flash takes to fade out

# (folder name, name shown in the list)
CLASSES = [
    ("correct_pose", "Correct pose"),
    ("back_bent_forward", "Back bent forward"),
    ("back_bent_backward", "Back bent backward"),
    ("back_bent_left", "Back bent to the left"),
    ("back_bent_right", "Back bent to the right"),
    ("neck_bent_forward", "Neck bent forward"),
    ("neck_bent_backward", "Neck bent backward"),
    ("neck_bent_left", "Neck bent to the left"),
    ("neck_bent_right", "Neck bent to the right"),
]
ROWS = [("side", "Side view"), ("body", "Ear, shoulder, hip, knee visible"),
        ("distance", "Right distance"), ("hold", "Hold still")]
CAMERA_ERRORS = {"not_found": "No camera found", "busy": "Unable to connect to the camera",
                 "disconnected": "Camera disconnected"}

STYLE = """
QWidget { background: #14161b; color: #e8eaed; font-size: 14px; }
QLabel#Title { font-size: 20px; font-weight: 600; }
QLabel#Video { background: #000; border-radius: 10px; }
QLabel#Row[ok="true"] { color: #3ddc84; }
QLabel#Row[ok="false"] { color: #ff6b6b; }
QLabel#Row[ok="wait"] { color: #f5c542; }
QLabel#Status { font-size: 18px; font-weight: 600; padding: 10px; border-radius: 8px; }
QLabel#Status[kind="saved"] { background: #1e6b3d; color: white; }
QLabel#Status[kind="blocked"] { background: #7a2a2a; color: white; }
QLabel#Status[kind="info"] { background: #23262d; color: #b8bcc4; }
QLabel#Counter { color: #b8bcc4; }
QComboBox, QPushButton { background: #23262d; border: 1px solid #3a3e47; border-radius: 6px; padding: 6px 10px; }
QPushButton#Capture { background: #2d6cdf; border: none; font-weight: 600; padding: 10px; }
QPushButton#Capture:disabled { background: #3a3e47; color: #80848c; }
"""


def set_prop(widget, name, value):
    """Change a style property and redraw the widget with it."""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class CaptureWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("ErgoMon", "DatasetCapture")
        self.target = target_pose.load()
        self.camera = None
        self.raw_frame = None       # last clean frame from the camera (what gets saved)
        self.problem = "Waiting for the camera"   # why a picture can't be taken now (None = ready)
        self.all_ok_since = None
        self.flash_start = None
        self._build_ui()
        self._update_counters()

        # keys work wherever the focus is
        for key, action in ((Qt.Key_Space, self.capture), (Qt.Key_Escape, self.close)):
            QShortcut(key, self, action, context=Qt.ApplicationShortcut)
        for i in range(len(CLASSES)):
            QShortcut(str(i + 1), self, lambda i=i: self.class_list.setCurrentIndex(i), context=Qt.ApplicationShortcut)

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        self.setStyleSheet(STYLE)
        self.setWindowTitle("ErgoMon - Dataset capture")

        self.camera_list = QComboBox(focusPolicy=Qt.NoFocus)
        self.camera_list.addItems(list_cameras())
        saved = self.camera_list.findText(self.settings.value("camera", ""))
        if saved >= 0:
            self.camera_list.setCurrentIndex(saved)
        self.camera_list.currentIndexChanged.connect(self.on_camera_changed)

        self.video = QLabel("Starting camera…", objectName="Video", alignment=Qt.AlignCenter)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.video.setMinimumSize(640, 360)

        left = QVBoxLayout()
        top = QHBoxLayout()
        top.addWidget(QLabel("Dataset capture", objectName="Title"))
        top.addStretch()
        top.addWidget(QLabel("Camera:"))
        top.addWidget(self.camera_list)
        left.addLayout(top)
        left.addWidget(self.video, 1)

        # right panel: class, checks, capture button, status
        self.class_list = QComboBox(focusPolicy=Qt.NoFocus)
        self.class_list.currentIndexChanged.connect(self.on_class_changed)

        self.rows = {}
        checks = QVBoxLayout()
        checks.setSpacing(6)
        for name, title in ROWS:
            self.rows[name] = QLabel(objectName="Row", wordWrap=True)
            checks.addWidget(self.rows[name])

        self.capture_button = QPushButton("Take picture  (Space)", objectName="Capture", focusPolicy=Qt.NoFocus)
        self.capture_button.clicked.connect(self.capture)
        self.status = QLabel(objectName="Status", alignment=Qt.AlignCenter, wordWrap=True)
        self.counter = QLabel(objectName="Counter", wordWrap=True)
        self.status_timer = QTimer(self, singleShot=True, timeout=self._status_idle)

        right = QVBoxLayout()
        right.addWidget(QLabel("Class (keys 1-9):"))
        right.addWidget(self.class_list)
        right.addSpacing(16)
        right.addWidget(QLabel("Camera setup checks:"))
        right.addLayout(checks)
        right.addSpacing(16)
        right.addWidget(self.capture_button)
        right.addWidget(self.status)
        right.addSpacing(8)
        right.addWidget(self.counter)
        right.addStretch()
        right.addWidget(QLabel(f"Saved to:\n{DATASET}", objectName="Counter", wordWrap=True))
        panel = QWidget()
        panel.setFixedWidth(330)
        panel.setLayout(right)

        root = QHBoxLayout(self)
        root.addLayout(left, 1)
        root.addWidget(panel)
        self.reset_checks()
        self._status_idle()

    # ------------------------------------------------------------ camera
    def start_camera(self):
        self.stop_camera()
        index = self.camera_list.currentIndex()
        if index < 0:
            self.show_camera_error("not_found")
            return
        self.video.setText("Starting camera…")
        # the rotation set with the rotate button in the app (Monitor page), for this camera
        rotation = int(QSettings("ErgoMon", "UserApp").value(f"rotation/{self.camera_list.currentText()}", 0))
        self.camera = CameraService(index, rotation)
        self.camera.frame_ready.connect(self.show_frame)
        self.camera.error.connect(self.show_camera_error)
        self.camera.start()

    def stop_camera(self):
        if self.camera:
            self.camera.frame_ready.disconnect()
            self.camera.error.disconnect()
            self.camera.stop()
            self.camera = None
        self.raw_frame = None
        self.reset_checks()

    def on_camera_changed(self):
        self.settings.setValue("camera", self.camera_list.currentText())
        self.start_camera()

    def show_camera_error(self, error):
        self.video.setText(CAMERA_ERRORS[error] + "\n(choose the camera again to retry)")
        self.raw_frame = None
        self.reset_checks()
        self.problem = CAMERA_ERRORS[error]

    def show_frame(self, frame, points):
        self.raw_frame = frame.copy()   # keep a clean copy before drawing on it
        h, w = frame.shape[:2]
        self.update_checks(points, w, h)
        if self.target:
            target_pose.draw_outline(frame, self.target)
        if points:
            draw_skeleton(frame, points)
        image = QImage(frame.data, w, h, 3 * w, QImage.Format_BGR888)
        pixmap = QPixmap.fromImage(image).scaled(self.video.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._draw_flash(pixmap)
        self.video.setPixmap(pixmap)

    # ------------------------------------------------------------ checks
    def update_checks(self, points, w, h):
        """Same rule as the Monitor screen: all checks OK for HOLD_SECONDS = ready."""
        results = check(points, self.target, w, h)
        for name, (ok, text) in results.items():
            self._set_row(name, ok, text)
        all_ok = all(ok for ok, _ in results.values())
        if not all_ok:
            self.all_ok_since = None
        elif self.all_ok_since is None:
            self.all_ok_since = time.time()
        ready = self.all_ok_since is not None and time.time() - self.all_ok_since >= HOLD_SECONDS
        if ready:
            self._set_row("hold", True, "Ready")
            self.problem = None
        elif all_ok:
            self._set_row("hold", "wait", "Hold still…")
            self.problem = "Hold still for a moment"
        else:
            self._set_row("hold", "wait", "Waiting for the other checks")
            self.problem = next(text for ok, text in results.values() if not ok)
        self.capture_button.setEnabled(ready)

    def reset_checks(self):
        self.all_ok_since = None
        self.problem = "Waiting for the camera"
        self.capture_button.setEnabled(False)
        for name, _ in ROWS:
            self._set_row(name, "wait", "Waiting for the camera")

    def _set_row(self, name, ok, text):
        icon = {True: "✓", False: "✗", "wait": "…"}[ok]
        title = dict(ROWS)[name]
        self.rows[name].setText(f"{icon}  {title}: {text}")
        set_prop(self.rows[name], "ok", "wait" if ok == "wait" else str(ok).lower())

    # ------------------------------------------------------------ capture
    def capture(self):
        if self.problem or self.raw_frame is None:
            self._show_status("blocked", f"NOT saved: {self.problem or 'no picture yet'}")
            return
        folder_name = CLASSES[self.class_list.currentIndex()][0]
        folder = DATASET / folder_name
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]   # down to milliseconds
        path = folder / f"{folder_name}_{stamp}.jpg"
        if not cv2.imwrite(str(path), self.raw_frame, [cv2.IMWRITE_JPEG_QUALITY, JPG_QUALITY]):
            self._show_status("blocked", f"NOT saved: could not write {path.name}")
            return
        self.flash_start = time.time()
        QApplication.beep()
        count = self._update_counters()
        self._show_status("saved", f"✓ SAVED  #{count}\n{CLASSES[self.class_list.currentIndex()][1]}")

    def _draw_flash(self, pixmap):
        """White flash + green border over the video right after a picture is saved."""
        if self.flash_start is None:
            return
        fade = 1 - (time.time() - self.flash_start) * 1000 / FLASH_MS
        if fade <= 0:
            self.flash_start = None
            return
        painter = QPainter(pixmap)
        painter.fillRect(pixmap.rect(), QColor(255, 255, 255, int(200 * fade)))
        painter.setPen(QColor(61, 220, 132))
        for i in range(10):   # thick green border
            painter.drawRect(pixmap.rect().adjusted(i, i, -i - 1, -i - 1))
        painter.end()

    def _show_status(self, kind, text):
        self.status.setText(text)
        set_prop(self.status, "kind", kind)
        self.status_timer.start(2500)

    def _status_idle(self):
        self.status.setText("Press Space to take a picture")
        set_prop(self.status, "kind", "info")

    def _update_counters(self):
        """Shows how many pictures each class has; returns the count of the chosen class."""
        counts = [len(list((DATASET / folder).glob("*.jpg"))) for folder, _ in CLASSES]
        index = self.class_list.currentIndex()
        self.class_list.blockSignals(True)
        self.class_list.clear()
        self.class_list.addItems([f"{i + 1}. {title}  ({n})" for i, ((_, title), n) in enumerate(zip(CLASSES, counts))])
        self.class_list.setCurrentIndex(max(index, 0))
        self.class_list.blockSignals(False)
        self.counter.setText(f"Pictures in this class: {counts[max(index, 0)]}\nTotal: {sum(counts)}")
        return counts[max(index, 0)]

    def on_class_changed(self):
        self._update_counters()

    def closeEvent(self, event):
        self.stop_camera()
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CaptureWindow()
    window.resize(1280, 760)
    window.show()
    window.start_camera()
    sys.exit(app.exec_())
