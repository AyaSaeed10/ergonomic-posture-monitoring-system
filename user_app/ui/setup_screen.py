"""
Setup screen - FRONTEND (camera setup; home screen after login).

Ready state: live camera (with a camera dropdown) on the left and the setup
checklist on the right, with the Start Monitoring button.
The "Exercises" button (top right, always there) opens the exercises.

Run this screen alone (from the project root):
    python -m user_app.ui.setup_screen
"""

import sys
import time
from PyQt5.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PyQt5.QtCore import QRectF, QSettings, QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget, QComboBox,
                             QStyledItemDelegate,)

from user_app.services.camera_service import CameraService, list_cameras
from shared.pose import draw_skeleton
from shared import target_pose
from shared.setup_checks import check
from user_app.ui import styles
from user_app.ui.widgets.glow_background import GlowBackground

ICONS = {"ok": "✓", "fail": "!", "wait": "…"}
HOLD_SECONDS = 2   # all checks must stay OK this long before Start unlocks
CAMERA_ERRORS = {
    "not_found": "No camera found",
    "busy": "Unable to connect to the camera",
    "disconnected": "Camera disconnected",
}

# =====================================================================
# One row of the checklist: [icon]  Title
#                                   detail text
# =====================================================================
class CheckRow(QWidget):
    def __init__(self, title):
        super().__init__()
        self.icon = QLabel(objectName="CheckIcon", alignment=Qt.AlignCenter)
        self.icon.setFixedSize(26, 26)
        self.detail = QLabel(objectName="CheckDetail")

        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(QLabel(title, objectName="CheckTitle"))
        text.addWidget(self.detail)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)
        row.addWidget(self.icon, 0, Qt.AlignTop)
        row.addLayout(text, 1)

    def set_state(self, state, detail):
        """state: "ok", "fail" or "wait" (changes the icon's color via QSS)."""
        self.icon.setText(ICONS[state])
        self.icon.setProperty("state", state)
        self.icon.style().unpolish(self.icon)
        self.icon.style().polish(self.icon)
        self.detail.setText(detail)


# =====================================================================
# The screen
# =====================================================================
class SetupScreen(QWidget):
    start_requested = pyqtSignal()       # sent when "Start Monitoring" is clicked
    exercises_requested = pyqtSignal()   # the "Exercises" button (always there)

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.camera = None
        self.settings = QSettings("ErgoMon", "UserApp")
        self.target = target_pose.load()   # outline = visual guide only, no check uses it
        self.outline = self.target         # the target, mirrored if the user faces the other way
        self.show_skeleton = True          # Settings > "Show the skeleton" (set by the main window)
        self.all_ok_since = None           # when all checks became OK (for "Hold still")
        self.active = True                 # False while another page is shown (the camera then only idles)
        self.monitoring = False            # True while monitoring runs (the camera is then used by the monitoring page)
        self.hold_facings = []             # which way the user faced in each frame while all checks were OK
        self._build_ui()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        # greeting header, directly on the background (text set by set_greeting)
        self.greeting = QLabel("Hello", objectName="Title")

        # "Exercises" on the right of the greeting
        self.exercises_button = QPushButton("  Exercises", objectName="SecondaryButton")
        self.exercises_button.setCursor(Qt.PointingHandCursor)
        self.exercises_button.setIconSize(QSize(18, 18))
        self.exercises_button.setFixedWidth(170)
        self.exercises_button.clicked.connect(self.exercises_requested.emit)
        self._update_exercises_icon()
        styles.theme.changed.connect(self._update_exercises_icon)
        header = QHBoxLayout()
        header.addWidget(self.greeting)
        header.addStretch()
        header.addWidget(self.exercises_button)

        panels = QHBoxLayout()
        panels.setSpacing(20)
        panels.addWidget(self._build_camera_card(), 1)
        panels.addWidget(self._build_checklist_panel())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        root.addLayout(header)
        root.addLayout(panels, 1)

    def set_greeting(self, first_name):
        """ "Hello, {first_name}" - or just "Hello" for a guest / an account without a first name.
        Gets first_name from the session (never a word taken from a full name)."""
        self.greeting.setText(f"Hello, {first_name}" if first_name else "Hello")

    def _update_exercises_icon(self, _theme_name=None):
        """Dumbbell icon on the Exercises button, in the button's text color."""
        self.exercises_button.setIcon(styles.load_icon("dumbbell", styles.theme.colors["LINK"], 18))

    def _build_camera_card(self):
        card = QFrame(objectName="GlassPanel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(4)
        self.camera_list = QComboBox(objectName="CameraSelect")
        self.camera_list.setFixedSize(220, 36)
        self.camera_list.setIconSize(QSize(16, 16))
        self.camera_list.setItemDelegate(QStyledItemDelegate())   # lets QSS style the list items
        popup = self.camera_list.view().window()                   # rounded corners on the open list
        popup.setWindowFlags(popup.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground)
        self.camera_list.addItems(list_cameras())
        self._update_camera_icons()
        styles.theme.changed.connect(self._update_camera_icons)
        saved = self.camera_list.findText(self.settings.value("camera", ""))
        if saved >= 0:
            self.camera_list.setCurrentIndex(saved)
        self.camera_list.currentIndexChanged.connect(self.on_camera_changed)
        self.rotate_button = QPushButton(" Rotate", objectName="RotateButton", toolTip="Rotate the picture 90°")
        self.rotate_button.setFixedHeight(36)                      # same height as the camera box
        self.rotate_button.setIconSize(QSize(16, 16))
        self.rotate_button.setCursor(Qt.PointingHandCursor)
        self.rotate_button.clicked.connect(self.rotate_camera)
        self.rotate_button.hide()                                  # shown only while the camera is connected

        header = QHBoxLayout()
        header.addWidget(QLabel("Camera setup", objectName="PanelTitle"))
        header.addStretch()
        header.addWidget(self.camera_list)
        header.addWidget(self.rotate_button)
        layout.addLayout(header)
        layout.addWidget(QLabel("Sit as you normally work. Place the camera at your side, 1.5–2 m away.",
                                objectName="PanelSubtitle", wordWrap=True))
        layout.addSpacing(14)
        self.video = QLabel("Starting camera…", objectName="CameraPlaceholder", alignment=Qt.AlignCenter)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        layout.addWidget(self.video, 1)

        # camera error: message + "Try again" button, centred together inside the video box
        self.error_label = QLabel(objectName="CameraMessage", alignment=Qt.AlignCenter, wordWrap=True)
        self.retry_button = QPushButton(" Try again", objectName="RetryButton")
        self.retry_button.setIconSize(QSize(16, 16))
        self.retry_button.setCursor(Qt.PointingHandCursor)
        self.retry_button.clicked.connect(lambda: self.start_camera())
        overlay = QVBoxLayout(self.video)
        overlay.addStretch()
        overlay.addWidget(self.error_label)
        overlay.addSpacing(14)
        overlay.addWidget(self.retry_button, 0, Qt.AlignCenter)
        overlay.addStretch()
        self.error_label.hide()
        self.retry_button.hide()
        self._update_retry_icon()
        styles.theme.changed.connect(self._update_retry_icon)
        return card

    def _update_camera_icons(self, _theme_name=None):
        """Video icon before each camera name, in the theme's MUTED color."""
        icon = styles.load_icon("video", styles.theme.colors["MUTED"], 16)
        for i in range(self.camera_list.count()):
            self.camera_list.setItemIcon(i, icon)

    def _update_retry_icon(self, _theme_name=None):
        """Icons on the Try again and Rotate buttons, in the LINK color."""
        self.retry_button.setIcon(styles.load_icon("refresh-cw", styles.theme.colors["LINK"], 16))
        self.rotate_button.setIcon(styles.load_icon("rotate-cw", styles.theme.colors["LINK"], 16))

    def set_monitoring(self, running):
        """Lock the camera choice while monitoring runs."""
        self.monitoring = running
        self.camera_list.setEnabled(not running)
        self.rotate_button.setEnabled(not running)

    def show_frame(self, frame, points):
        if self.target and points:
            flip = target_pose.facing(points) != target_pose.facing(self.target)
            self.outline = target_pose.mirrored(self.target) if flip else self.target
        if self.outline:
            target_pose.draw_outline(frame, self.outline)
        if points and self.show_skeleton:
            draw_skeleton(frame, points)
        h, w, _ = frame.shape
        self.update_checks(points, w, h)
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

    def start_camera(self):
        self.stop_camera()
        index = self.camera_list.currentIndex()
        if index < 0:
            self.show_camera_error("not_found")
            return
        self.video.setText("Starting camera…")
        self.rows["camera"].set_state("wait", "Connecting…")
        self.camera = CameraService(index, self._rotation())
        self.camera.frame_ready.connect(self.show_frame)
        self.camera.opened.connect(self.on_camera_opened)
        self.camera.error.connect(self.show_camera_error)
        self.camera.set_mode("setup" if self.active else "idle")
        self.camera.start()

    def on_camera_opened(self):
        self.rows["camera"].set_state("ok", "Connected")
        self.rotate_button.show()

    def set_active(self, active):
        """Called by the main window: True when this page is shown, False when another page is.
        Away from this page the camera stays open but idles (no MediaPipe); back here the checks start over."""
        self.active = active
        if self.camera and not self.monitoring:   # while monitoring, the camera keeps running on every page
            self.camera.set_mode("setup" if active else "idle")
            if not active:
                self.reset_checks()   # Start locked; the 2 s hold starts again when the user comes back

    def _rotation(self):
        """The saved rotation (degrees) of the chosen camera, 0 if never rotated."""
        return int(self.settings.value(f"rotation/{self.camera_list.currentText()}", 0))

    def rotate_camera(self):
        """Turn the picture of the chosen camera 90° clockwise, remember it, restart the camera."""
        self.settings.setValue(f"rotation/{self.camera_list.currentText()}", (self._rotation() + 90) % 360)
        self.start_camera()

    def on_camera_changed(self):
        self.settings.setValue("camera", self.camera_list.currentText())
        self.start_camera()

    def stop_camera(self):
        if self.camera:
            self.camera.frame_ready.disconnect()
            self.camera.opened.disconnect()
            self.camera.error.disconnect()
            self.camera.stop()
            self.camera = None
        self.rotate_button.hide()
        self.error_label.hide()
        self.retry_button.hide()
        self.video.setText("Camera off")
        self.reset_checks()

    def show_camera_error(self, error):
        self.video.setText("")                     # the message is shown by error_label, above the button
        self.error_label.setText(CAMERA_ERRORS[error])
        self.error_label.show()
        self.retry_button.show()
        self.rotate_button.hide()
        self.rows["camera"].set_state("fail", CAMERA_ERRORS[error])
        self.reset_checks()

    def update_checks(self, points, w, h):
        """Updates the checklist from the body points; Start unlocks after all checks stay OK for HOLD_SECONDS."""
        results = check(points, self.target, w, h)
        for name, (ok, text) in results.items():
            self.rows[name].set_state("ok" if ok else "fail", text)
        all_ok = all(ok for ok, _ in results.values())
        if not all_ok:
            self.all_ok_since = None
            self.hold_facings = []
        else:
            if self.all_ok_since is None:
                self.all_ok_since = time.time()
            self.hold_facings.append(target_pose.facing(points))
        ready = self.all_ok_since is not None and time.time() - self.all_ok_since >= HOLD_SECONDS
        if ready:
            self.rows["hold"].set_state("ok", "Ready")
        elif all_ok:
            self.rows["hold"].set_state("wait", "Hold still…")
        else:
            self.rows["hold"].set_state("wait", "Waiting for the other checks")
        self.start_button.setEnabled(ready)

    def reset_checks(self):
        """Back to waiting (camera stopped or failed): Start is locked again."""
        self.all_ok_since = None
        self.hold_facings = []
        self.start_button.setEnabled(False)
        for name in ("side", "body", "distance", "hold"):
            self.rows[name].set_state("wait", "Waiting for the camera")

    def facing_right(self):
        """True if the user faced the right of the picture in most frames of the hold (camera on the user's right).
        The model was trained on users facing left, so monitoring then mirrors each frame."""
        return sum(self.hold_facings) > 0

    def _build_checklist_panel(self):
        panel = QFrame(objectName="GlassPanel")
        panel.setFixedWidth(340)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 22, 26, 26)
        layout.setSpacing(4)
        layout.addWidget(QLabel("Setup checklist", objectName="PanelTitle"))
        layout.addWidget(QLabel("All checks must pass before monitoring starts.",
                                objectName="PanelSubtitle", wordWrap=True))
        layout.addSpacing(22)

        self.rows = {
            "camera": CheckRow("Camera connected"),
            "side": CheckRow("Side view"),
            "body": CheckRow("Ear, shoulder, hip, knee visible"),
            "distance": CheckRow("Right distance"),
            "hold": CheckRow("Hold still"),
        }
        for row in self.rows.values():
            row.set_state("wait", "Waiting for the camera")
            layout.addWidget(row)
            layout.addSpacing(16)

        layout.addStretch()
        self.start_button = QPushButton("Start Monitoring", objectName="PrimaryButton")
        self.start_button.setCursor(Qt.PointingHandCursor)
        self.start_button.clicked.connect(self.start_requested.emit)
        self.start_button.setEnabled(False)   # unlocked by update_checks
        layout.addWidget(self.start_button)

        # shown only in guest mode (see set_guest)
        self.guest_hint = QLabel("You're using ErgoMon as a guest. Nothing is saved.",
                                 objectName="FieldHint", alignment=Qt.AlignCenter, wordWrap=True)
        self.guest_hint.setContentsMargins(0, 10, 0, 0)   # gap only when visible
        layout.addWidget(self.guest_hint)
        self.guest_hint.hide()
        return panel

    def set_guest(self, guest):
        """Show or hide the guest hint under the Start button."""
        self.guest_hint.setVisible(guest)


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    screen = SetupScreen()
    screen.start_camera()
    app.aboutToQuit.connect(screen.stop_camera)
    screen.start_requested.connect(lambda: print("Start Monitoring clicked"))
    screen.exercises_requested.connect(lambda: print("Exercises clicked"))
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Setup")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())