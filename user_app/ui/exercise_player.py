"""
Exercise player - FRONTEND: doing ONE exercise with a timer.

The exercise becomes a list of timed steps ("the plan"):
    Get ready 3 s -> Hold 5 s (rep 1) -> Relax 2 s -> Hold 5 s (rep 2) ... -> Switch sides -> ... -> Done
A QTimer ticks every 100 ms and moves through the plan.
When the last step ends, `exercise_completed` is sent (saving it comes later).

Run this screen alone (from the project root):
    python -m user_app.ui.exercise_player
"""

import math
import sys

from PyQt5.QtCore import QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from shared.exercises_data import GROUPS, dose_text
from user_app.ui import styles
from user_app.ui.widgets.exercise_art import ExerciseArt
from user_app.ui.widgets.glow_background import GlowBackground

TICK_MS = 100            # how often the timer updates
READY_SECONDS = 3        # "Get ready" before the first rep
RELAX_SECONDS = 2        # between two "Hold" reps
SWITCH_SECONDS = 3       # before the second side


def build_plan(exercise):
    """The exercise as a list of timed steps."""
    reps, seconds, hold = exercise["reps"], exercise["seconds"], exercise["hold"]
    sides = ["Left side", "Right side"] if exercise["both_sides"] else [None]
    plan = [{"caption": "Get ready", "seconds": READY_SECONDS, "rep": None, "side": sides[0], "work": False}]
    for number, side in enumerate(sides):
        if number > 0:
            plan.append({"caption": "Switch sides", "seconds": SWITCH_SECONDS, "rep": None, "side": side, "work": False})
        for rep in range(1, reps + 1):
            plan.append({"caption": "Hold" if hold else "Go", "seconds": seconds, "rep": rep, "side": side, "work": True})
            if hold and rep < reps:
                plan.append({"caption": "Relax", "seconds": RELAX_SECONDS, "rep": rep, "side": side, "work": False})
    return plan


# =====================================================================
# The round timer: a ring that fills up, with the seconds in the middle
# =====================================================================
class TimerRing(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(210, 210)
        self.progress, self.big, self.small = 0.0, "", ""
        styles.theme.changed.connect(lambda _: self.update())

    def set_values(self, progress, big, small):
        self.progress, self.big, self.small = progress, big, small
        self.update()

    def paintEvent(self, event):
        colors = styles.theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        ring = QRectF(self.rect()).adjusted(12, 12, -12, -12)

        track = QColor(colors["MUTED"])
        track.setAlphaF(0.22)
        pen = QPen(track, 12)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawEllipse(ring)
        if self.progress > 0:
            pen.setColor(QColor(colors["LINK"]))
            painter.setPen(pen)
            painter.drawArc(ring, 90 * 16, -int(360 * 16 * min(self.progress, 1.0)))   # clockwise from the top

        font = QFont(self.font())
        font.setPixelSize(46)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(colors["TEXT"]))
        painter.drawText(ring.adjusted(0, -22, 0, -22), Qt.AlignCenter, self.big)
        font.setPixelSize(14)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(colors["MUTED"]))
        painter.drawText(ring.adjusted(0, 38, 0, 38), Qt.AlignCenter, self.small)


# =====================================================================
# The screen
# =====================================================================
class ExercisePlayer(QWidget):
    back_requested = pyqtSignal()             # "All exercises"
    exercise_completed = pyqtSignal(dict)     # {"exercise_id", "group", "duration_sec"}

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.exercise = None
        self.plan = []
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._build_ui()
        styles.theme.changed.connect(lambda _: self._update_icons())
        self._update_icons()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        self.back_button = QPushButton("  All exercises", objectName="TextButton")
        self.back_button.setCursor(Qt.PointingHandCursor)
        self.back_button.setIconSize(QSize(16, 16))
        self.back_button.clicked.connect(self._on_back)
        top = QHBoxLayout()
        top.addWidget(self.back_button)
        top.addStretch()

        panels = QHBoxLayout()
        panels.setSpacing(20)
        panels.addWidget(self._build_info_panel(), 1)
        panels.addWidget(self._build_timer_panel())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        root.addLayout(top)
        root.addLayout(panels, 1)

    def _build_info_panel(self):
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(0)

        tags = QHBoxLayout()
        tags.setSpacing(6)
        self.group_tag = QLabel(objectName="Tag")
        self.dose_tag = QLabel(objectName="TagMuted")
        tags.addWidget(self.group_tag)
        tags.addWidget(self.dose_tag)
        tags.addStretch()
        layout.addLayout(tags)
        layout.addSpacing(10)
        self.title = QLabel(objectName="Title", wordWrap=True)
        layout.addWidget(self.title)
        layout.addSpacing(18)

        body = QHBoxLayout()
        body.setSpacing(26)
        self.art = ExerciseArt(play=True)
        self.art.setMinimumSize(240, 240)
        body.addWidget(self.art, 5)
        steps_column = QVBoxLayout()
        steps_column.setSpacing(12)
        steps_column.setContentsMargins(0, 30, 0, 0)       # starts next to the head, not above it
        steps_column.addWidget(QLabel("Your physiotherapist's instructions", objectName="FieldLabel"))
        self.steps_box = QVBoxLayout()
        self.steps_box.setSpacing(12)
        steps_column.addLayout(self.steps_box)
        steps_column.addStretch()
        body.addLayout(steps_column, 4)
        layout.addLayout(body, 1)
        layout.addSpacing(18)

        note = QHBoxLayout()
        note.setSpacing(8)
        self.info_icon = QLabel()
        self.info_icon.setFixedSize(16, 16)
        note.addWidget(self.info_icon, 0, Qt.AlignTop)
        note.addWidget(QLabel("Recommended by a physiotherapist. Stop if you feel pain.", objectName="Hint"), 1)
        layout.addLayout(note)
        return panel

    def _build_timer_panel(self):
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        panel.setFixedWidth(330)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 26, 26, 26)
        layout.setSpacing(0)

        self.side_tag = QLabel(objectName="Tag")
        layout.addWidget(self.side_tag, 0, Qt.AlignHCenter)
        layout.addSpacing(18)
        self.ring = TimerRing()
        layout.addWidget(self.ring, 0, Qt.AlignHCenter)
        layout.addSpacing(16)
        self.rep_label = QLabel(objectName="PanelTitle", alignment=Qt.AlignCenter)
        layout.addWidget(self.rep_label)
        layout.addStretch()

        self.primary_button = QPushButton("Start", objectName="PrimaryButton")
        self.primary_button.setCursor(Qt.PointingHandCursor)
        self.primary_button.clicked.connect(self._on_primary)
        layout.addWidget(self.primary_button)
        layout.addSpacing(10)
        self.restart_button = QPushButton("Restart", objectName="SecondaryButton")
        self.restart_button.setCursor(Qt.PointingHandCursor)
        self.restart_button.clicked.connect(self._reset)
        layout.addWidget(self.restart_button)
        return panel

    def _update_icons(self):
        colors = styles.theme.colors
        self.back_button.setIcon(styles.load_icon("arrow-left", colors["TEXT"]))
        self.info_icon.setPixmap(styles.load_icon("info", colors["MUTED"]).pixmap(16, 16))

    # ------------------------------------------------------------ called from outside
    def open_exercise(self, exercise):
        """Show this exercise, ready to start."""
        self.exercise = exercise
        self.group_tag.setText(GROUPS.get(exercise["group"], exercise["group"]))
        self.dose_tag.setText(dose_text(exercise))
        self.title.setText(exercise["title"])
        self.art.set_art(exercise.get("art"))

        while self.steps_box.count():                     # remove the previous exercise's steps
            item = self.steps_box.takeAt(0)
            if item.layout():
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
        for number, text in enumerate(exercise["steps"], start=1):
            row = QHBoxLayout()
            row.setSpacing(12)
            circle = QLabel(str(number), objectName="StepNumber", alignment=Qt.AlignCenter)
            circle.setFixedSize(28, 28)
            row.addWidget(circle, 0, Qt.AlignTop)
            row.addWidget(QLabel(text, objectName="ExerciseStep", wordWrap=True), 1)
            self.steps_box.addLayout(row)

        self.plan = build_plan(exercise)
        self._reset()

    # ------------------------------------------------------------ the timer
    def _reset(self):
        """Back to the start (nothing is sent)."""
        self.timer.stop()
        self.running, self.finished = False, False
        self.index, self.elapsed = 0, 0.0
        self.left = self.plan[0]["seconds"] if self.plan else 0
        self.primary_button.setText("Start")
        if self.plan:
            self._show_step()

    def _on_primary(self):
        if self.finished:                                # "Do it again"
            self._reset()
        if self.running:
            self._pause()
        else:
            self.running = True
            self.timer.start(TICK_MS)
            self.primary_button.setText("Pause")

    def _pause(self):
        self.running = False
        self.timer.stop()
        self.primary_button.setText("Resume")

    def _tick(self):
        step = TICK_MS / 1000
        self.left -= step
        self.elapsed += step
        if self.left <= 0.001:                           # this step ended -> the next one
            self.index += 1
            if self.index >= len(self.plan):
                self._finish()
                return
            self.left = self.plan[self.index]["seconds"]
        self._show_step()

    def _show_step(self):
        current = self.plan[self.index]
        reps = self.exercise["reps"]
        self.ring.set_values(1 - self.left / current["seconds"], str(math.ceil(self.left)), current["caption"])
        if current["work"] and reps > 1:
            self.rep_label.setText(f"Rep {current['rep']} of {reps}")
        elif current["caption"] == "Relax":
            self.rep_label.setText(f"Next: rep {current['rep'] + 1} of {reps}")
        else:
            self.rep_label.setText("")
        self.side_tag.setVisible(current["side"] is not None)
        self.side_tag.setText(current["side"] or "")

    def _finish(self):
        self.timer.stop()
        self.running, self.finished = False, True
        self.ring.set_values(1.0, "Done", "Great job!")
        self.rep_label.setText("")
        self.side_tag.hide()
        self.primary_button.setText("Do it again")
        self.exercise_completed.emit({
            "exercise_id": self.exercise["id"],
            "group": self.exercise["group"],
            "duration_sec": round(self.elapsed),
        })

    # ------------------------------------------------------------ leaving
    def _on_back(self):
        self.timer.stop()
        self.back_requested.emit()

    def hideEvent(self, event):
        """The user went to another screen in the middle -> pause."""
        if self.running:
            self._pause()
        super().hideEvent(event)


# =====================================================================
# Run this screen alone for testing (with the local list, no internet needed)
# =====================================================================
if __name__ == "__main__":
    from shared.exercises_data import EXERCISES_BY_ID

    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    player = ExercisePlayer()
    player.open_exercise(EXERCISES_BY_ID["neck_tilt"])
    player.back_requested.connect(lambda: print("back_requested"))
    player.exercise_completed.connect(lambda result: print("exercise_completed:", result))
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(player)
    window.setWindowTitle("ErgoMon - Exercise player")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())