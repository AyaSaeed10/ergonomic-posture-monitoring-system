"""
Monitoring screen - FRONTEND (shown after "Start Monitoring").

Same layout as the setup screen: the live camera on the left (clean, no outline),
and on the right the current posture, the session timer and the Stop button.
It opens no camera itself: the camera's posture_ready(frame, result) is connected to show_posture.

Run this screen alone (from the project root), with the real camera and classifier:
    python -m user_app.ui.monitoring_screen [camera number] [flip]
    (flip = the user faces right; the model was trained on people facing left)
"""

import onnxruntime  # noqa: F401 - before PyQt5, else Windows crashes (the classifier uses it)
import sys
import time
from PyQt5.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PyQt5.QtCore import QRectF, QSettings, Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from user_app.ui import styles
from user_app.ui.widgets.glow_background import GlowBackground

# the 9 classes of the model, as the user reads them
POSTURE_TEXT = {
    "correct_pose": "Good posture",
    "neck_bent_forward": "Neck bent forward",
    "neck_bent_backward": "Neck bent backward",
    "neck_bent_left": "Neck bent left",
    "neck_bent_right": "Neck bent right",
    "back_bent_forward": "Back bent forward",
    "back_bent_backward": "Back bent backward",
    "back_bent_left": "Back bent left",
    "back_bent_right": "Back bent right",
}


class MonitoringScreen(QWidget):
    stop_requested = pyqtSignal()   # sent when "Stop Monitoring" is clicked

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.started_at = None
        self.timer = QTimer(self, interval=1000, timeout=self._update_timer)
        self._build_ui()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        panels = QHBoxLayout()
        panels.setSpacing(20)
        panels.addWidget(self._build_camera_card(), 1)
        panels.addWidget(self._build_status_panel())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        root.addWidget(QLabel("Monitoring", objectName="Title"))
        root.addLayout(panels, 1)

    def _build_camera_card(self):
        card = QFrame(objectName="GlassPanel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(4)
        header = QHBoxLayout()
        header.addWidget(QLabel("Live camera", objectName="PanelTitle"))
        header.addStretch()
        header.addWidget(QLabel("●  LIVE", objectName="LiveBadge"))
        layout.addLayout(header)
        layout.addWidget(QLabel("Keep working as usual. ErgoMon watches your posture.",
                                objectName="PanelSubtitle", wordWrap=True))
        layout.addSpacing(14)
        self.video = QLabel("Waiting for the camera…", objectName="CameraPlaceholder", alignment=Qt.AlignCenter)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        layout.addWidget(self.video, 1)
        return card

    def _build_status_panel(self):
        panel = QFrame(objectName="GlassPanel")
        panel.setFixedWidth(340)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 22, 26, 26)
        layout.setSpacing(4)
        layout.addWidget(QLabel("Your posture", objectName="PanelTitle"))
        layout.addWidget(QLabel("Updated live from the camera.", objectName="PanelSubtitle", wordWrap=True))
        layout.addSpacing(22)

        # status card: color from its "state" property (good / bad / none)
        self.status_card = QFrame(objectName="StatusCard")
        card = QVBoxLayout(self.status_card)
        card.setContentsMargins(20, 18, 20, 18)
        card.setSpacing(4)
        card.addWidget(QLabel("Current posture", objectName="StatusCaption"))
        self.status_text = QLabel(objectName="StatusText", wordWrap=True)
        card.addWidget(self.status_text)
        layout.addWidget(self.status_card)
        layout.addSpacing(22)

        layout.addWidget(QLabel("Session time", objectName="StatusCaption"))
        self.timer_label = QLabel("00:00:00", objectName="SessionTimer")
        layout.addWidget(self.timer_label)

        layout.addStretch()   # room for later: alerts, break reminder, today's score
        self.side_label = QLabel(objectName="FieldHint", wordWrap=True)   # check line (camera side), may be removed later
        layout.addWidget(self.side_label)
        layout.addSpacing(10)
        self.stop_button = QPushButton("Stop Monitoring", objectName="DangerButton")
        self.stop_button.setCursor(Qt.PointingHandCursor)
        self.stop_button.clicked.connect(self.stop_requested.emit)
        layout.addWidget(self.stop_button)
        self._set_status("none", "Waiting for the camera")
        return panel

    # ------------------------------------------------------------ session
    def start(self):
        """A new session: timer from 0, status waiting."""
        self.started_at = time.time()
        self.timer_label.setText("00:00:00")
        self.timer.start()
        self.video.setText("Waiting for the camera…")
        self._set_status("none", "Waiting for the camera")

    def set_camera_side(self, facing_right):
        """Small check line: which side the camera is on (from the setup page's hold)."""
        self.side_label.setText("Camera on your right side (frames mirrored for the model)" if facing_right
                                else "Camera on your left side (same as the training pictures)")

    def stop(self):
        self.timer.stop()
        self.started_at = None

    def _update_timer(self):
        if self.started_at is not None:
            seconds = int(time.time() - self.started_at)
            self.timer_label.setText(f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}")

    # ------------------------------------------------------------ each frame
    def show_posture(self, frame, result):
        """Called for each camera frame with its posture Result (None = no person)."""
        if result is None:
            self._set_status("none", "No person in view")
        elif result.label == "correct_pose":
            self._set_status("good", POSTURE_TEXT[result.label])
        else:
            self._set_status("bad", POSTURE_TEXT.get(result.label, result.label))
        self._show_frame(frame)

    def _set_status(self, state, text):
        self.status_text.setText(text)
        if self.status_card.property("state") != state:
            self.status_card.setProperty("state", state)
            for widget in [self.status_card] + self.status_card.findChildren(QLabel):
                widget.style().unpolish(widget)
                widget.style().polish(widget)

    def _show_frame(self, frame):
        """The frame, scaled into the video box with rounded corners (same as the setup screen)."""
        h, w, _ = frame.shape
        image = QImage(frame.data, w, h, 3 * w, QImage.Format_BGR888)
        pixmap = QPixmap.fromImage(image).scaled(self.video.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        rounded = QPixmap(pixmap.size())
        rounded.fill(Qt.transparent)
        painter = QPainter(rounded)
        painter.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(rounded.rect()), 18, 18)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        self.video.setPixmap(rounded)


# =====================================================================
# Run this screen alone for testing (real camera + classifier)
# =====================================================================
if __name__ == "__main__":
    from user_app.services.camera_service import CameraService, list_cameras

    index = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    flip = "flip" in sys.argv[2:]
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    screen = MonitoringScreen()
    names = list_cameras()
    rotation = int(QSettings("ErgoMon", "UserApp").value(f"rotation/{names[index]}", 0)) if index < len(names) else 0
    camera = CameraService(index, rotation)
    camera.set_mode("monitoring", flip)
    camera.posture_ready.connect(screen.show_posture)
    camera.error.connect(lambda error: screen.video.setText(f"Camera error: {error}"))
    screen.stop_requested.connect(lambda: (screen.stop(), print("Stop Monitoring clicked")))
    app.aboutToQuit.connect(camera.stop)
    screen.set_camera_side(flip)
    screen.start()
    camera.start()
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Monitoring")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())
