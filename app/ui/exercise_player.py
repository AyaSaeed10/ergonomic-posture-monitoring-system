"""
Exercise player - FRONTEND: doing ONE exercise with a timer.

The exercise becomes a list of timed steps ("the plan"), each with a clear instruction:
    Get ready -> Get into position -> Hold the position -> Return to start -> (next rep) ... -> Change sides -> ... -> Done
"work" steps (doing the exercise) show a colored ring; "rest" steps show a grey ring.
Sounds, so the user does not have to look (app/assets/sounds/):
    start.wav (high, rising)  = start: hold the position / do the movement
    end.wav   (low, falling)  = the rep is over: return to the start
A QTimer ticks every 100 ms and moves through the plan.
When the last step ends, `exercise_completed` is sent (saving it comes later).

Run this screen alone (from the project root):
    python -m app.ui.exercise_player
"""

import math
import sys
from pathlib import Path

from PyQt5.QtCore import QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from app.services.exercises_data import GROUPS, dose_text
from app.ui import styles
from app.ui.widgets.exercise_art import ExerciseArt
from app.ui.widgets.glow_background import GlowBackground

try:
    import winsound                      # Windows: plays our own .wav files without freezing the window
except ImportError:                      # other systems: the normal system beep instead
    winsound = None

SOUNDS_DIR = Path(__file__).resolve().parents[1] / "assets" / "sounds"

TICK_MS = 100            # how often the timer updates
READY_SECONDS = 5        # "Get ready" before the first rep (time to read the instructions)
MOVE_SECONDS = 3         # slowly getting into the position, before holding it
BACK_SECONDS = 4         # slowly back to sitting straight after every rep (time to reset and read)
SWITCH_SECONDS = 5       # before the second side

# Which part of each clip (in seconds) goes with which step, so the video moves only when the user
# should move. Measured on the clips in app/assets/exercises (they are 30 frames per second).
#   "sides": one (go, hold, back, end) per side - go: starts moving, hold: in the position,
#            back: starts coming back, end: sitting straight again          (hold exercises)
#   "rep":   (start, back, end) - one repetition; the "Return" step plays back -> end
# A clip that is not here plays in a loop while the user exercises and stops while they rest.
CLIP_PARTS = {
    "neck_forward": {"sides": [(0.8, 2.1, 7.8, 9.2)]},
    "neck_back": {"sides": [(0.7, 2.1, 7.9, 9.2)]},
    "neck_tilt": {"sides": [(0.8, 2.0, 7.7, 8.9), (10.3, 11.6, 17.3, 18.5)]},
    "neck_rotate": {"sides": [(0.9, 2.0, 8.1, 9.1), (10.3, 11.6, 17.7, 18.6)]},
    "shoulder_blades": {"rep": (0.5, 5.6, 6.8)},
    "shrug": {"rep": (0.9, 3.0, 3.0)},
    "fingers": {"rep": (0.0, 3.0, 3.0)},
    "eye_squeeze": {"rep": (1.2, 3.0, 3.0)},
}


def step(kind, seconds, title, hint, rep=None, side=None, sound=None, part=None, side_index=0):
    """One timed step. kind: "work" (doing the exercise) or "rest" (getting ready / coming back).
    sound: "start" or "end" = the sound played when the step begins, None = silent.
    part: which part of the clip goes with it - "ready", "go", "hold", "back", "do" (see CLIP_PARTS)."""
    return {"kind": kind, "seconds": seconds, "title": title, "hint": hint, "rep": rep, "side": side,
            "sound": sound, "part": part, "side_index": side_index}


def build_plan(exercise):
    """The exercise as a list of timed steps, each with a short, clear instruction."""
    reps, seconds, hold = exercise["reps"], exercise["seconds"], exercise["hold"]
    sides = ["Left side", "Right side"] if exercise["both_sides"] else [None]
    plan = [step("rest", READY_SECONDS, "Get ready", "Sit up straight and read the instructions on the left.",
                 side=sides[0], part="ready")]
    for number, side in enumerate(sides):
        if number > 0:
            plan.append(step("rest", SWITCH_SECONDS, "Change sides",
                             f"Now do the same on the {side.lower()}.", side=side, part="ready", side_index=number))
        for rep in range(1, reps + 1):
            if reps == 1:                                # one timed block, e.g. "Relax your eyes"
                plan.append(step("work", seconds, "Do the exercise", "Keep going until the time is up.",
                                 rep, side, sound="start", part="do", side_index=number))
            elif hold:                                   # get into position -> hold it -> return
                plan.append(step("rest", MOVE_SECONDS, "Get into position",
                                 "Slowly move into the position shown in the picture.", rep, side,
                                 part="go", side_index=number))
                plan.append(step("work", seconds, "Hold the position",
                                 f"Stay still for {seconds} seconds.", rep, side, sound="start",
                                 part="hold", side_index=number))
                plan.append(step("rest", BACK_SECONDS, "Return to start",
                                 "Slowly go back to sitting straight and relax.", rep, side, sound="end",
                                 part="back", side_index=number))
            else:                                        # do it once -> return
                plan.append(step("work", seconds, "Do the exercise",
                                 "Do the movement once, as shown in the picture.", rep, side, sound="start",
                                 part="do", side_index=number))
                plan.append(step("rest", BACK_SECONDS, "Return to start",
                                 "Go back to sitting straight and relax.", rep, side, sound="end",
                                 part="back", side_index=number))
    return plan


# =====================================================================
# The round timer: a ring that fills up, with the seconds in the middle
# =====================================================================
class TimerRing(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(210, 210)
        self.progress, self.big, self.small, self.active = 0.0, "", "", True
        styles.theme.changed.connect(lambda _: self.update())

    def set_values(self, progress, big, small, active=True):
        """active=True: colored ring (doing the exercise); False: grey ring (rest)."""
        self.progress, self.big, self.small, self.active = progress, big, small, active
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
            pen.setColor(QColor(colors["LINK"] if self.active else colors["MUTED"]))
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

        # [Left side] [Rep 2 of 5]
        tags = QHBoxLayout()
        tags.setSpacing(6)
        tags.addStretch()
        self.side_tag = QLabel(objectName="Tag")
        self.rep_tag = QLabel(objectName="TagMuted")
        tags.addWidget(self.side_tag)
        tags.addWidget(self.rep_tag)
        tags.addStretch()
        layout.addLayout(tags)
        layout.addSpacing(16)
        self.ring = TimerRing()
        layout.addWidget(self.ring, 0, Qt.AlignHCenter)
        layout.addSpacing(18)
        layout.addWidget(self._build_phase_card())
        layout.addSpacing(10)
        self.next_label = QLabel(objectName="PhaseNext", alignment=Qt.AlignCenter, wordWrap=True)
        layout.addWidget(self.next_label)                    # "Next: Hold the position"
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

    def _build_phase_card(self):
        """The card under the ring: what to do NOW (colored while doing the exercise, calm while resting).
            NOW
            Hold the position
            Stay still for 5 seconds."""
        self.phase_card = QFrame(objectName="PhaseCard")
        self.phase_card.setAttribute(Qt.WA_StyledBackground, True)
        card = QVBoxLayout(self.phase_card)
        card.setContentsMargins(18, 14, 18, 16)
        card.setSpacing(4)
        self.phase_eyebrow = QLabel("NOW", objectName="PhaseEyebrow", alignment=Qt.AlignCenter)
        self.phase_title = QLabel(objectName="PhaseTitle", alignment=Qt.AlignCenter, wordWrap=True)
        self.phase_hint = QLabel(objectName="PhaseHint", alignment=Qt.AlignCenter, wordWrap=True)
        card.addWidget(self.phase_eyebrow)
        card.addWidget(self.phase_title)
        card.addWidget(self.phase_hint)
        return self.phase_card

    def _set_phase(self, kind, title, hint):
        """Fill the card; kind "work" = colored, "rest" = calm (styled by #PhaseCard[kind] in styles.py)."""
        self.phase_title.setText(title)
        self.phase_hint.setText(hint)
        for widget in (self.phase_card, self.phase_eyebrow):
            widget.setProperty("kind", kind)
            widget.style().unpolish(widget)
            widget.style().polish(widget)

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
        self.art.set_paused(False)
        if self.plan:
            self._show_step()
            self._sync_clip()

    def _on_primary(self):
        if self.finished:                                # "Do it again"
            self._reset()
        if self.running:
            self._pause()
        else:
            self.running = True
            self.timer.start(TICK_MS)
            self.art.set_paused(False)                   # the clip goes on from where it stopped
            self.primary_button.setText("Pause")

    def _pause(self):
        self.running = False
        self.timer.stop()
        self.art.set_paused(True)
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
            self._play(self.plan[self.index]["sound"])   # tell the user, even if they don't look at the screen
            self._sync_clip()
        self._show_step()

    @staticmethod
    def _play(sound):
        """Play start.wav or end.wav (two different sounds). Without the file (or not on Windows):
        the normal system beep, so the user still hears something."""
        if not sound:
            return
        path = SOUNDS_DIR / f"{sound}.wav"
        if winsound and path.exists():
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)   # ASYNC = don't wait
        else:
            QApplication.beep()

    def _show_step(self):
        current = self.plan[self.index]
        reps = self.exercise["reps"]
        self.ring.set_values(1 - self.left / current["seconds"], str(math.ceil(self.left)), "seconds",
                             active=current["kind"] == "work")
        self._set_phase(current["kind"], current["title"], current["hint"])
        self.rep_tag.setVisible(bool(current["rep"]) and reps > 1)
        self.rep_tag.setText(f"Rep {current['rep']} of {reps}")
        self.side_tag.setVisible(current["side"] is not None)
        self.side_tag.setText(current["side"] or "")
        following = self.plan[self.index + 1]["title"] if self.index + 1 < len(self.plan) else "Finished"
        self.next_label.setText(f"Next: {following}")

    def _sync_clip(self):
        """Make the clip show what the current step asks the user to do."""
        current = self.plan[self.index]
        parts = CLIP_PARTS.get(self.exercise.get("art"), {})
        part = current["part"]
        if "sides" in parts:
            sides = parts["sides"]
            go, hold, back, end = sides[min(current["side_index"], len(sides) - 1)]
            if part == "ready":
                self.art.show_moment(go)                  # sitting straight, before moving
            elif part == "go":
                self.art.play_part(go, hold)              # moving into the position, then stay there
            elif part == "hold":
                self.art.play_part(hold, back)            # in the position
            else:
                self.art.play_part(back, end)             # coming back, then sitting straight
        elif "rep" in parts:
            start, back, end = parts["rep"]
            if part == "ready":
                self.art.show_moment(start)
            elif part == "do":
                self.art.play_part(start, back)           # one repetition
            else:
                self.art.play_part(back, end)
        elif part == "do":
            self.art.play_loop()                          # a timed block: the clip plays all the time
        elif part == "ready":
            self.art.show_moment(0)
        else:
            self.art.freeze()                             # resting -> the clip waits too

    def _finish(self):
        self.timer.stop()
        self.running, self.finished = False, True
        if self.plan and self.plan[-1]["kind"] == "work":
            self._play("end")                            # a timed block (e.g. "Relax your eyes") ended
        self.ring.set_values(1.0, "Done", "")
        self._set_phase("work", "Well done!", "You finished this exercise.")
        self.next_label.setText("")
        self.side_tag.hide()
        self.rep_tag.hide()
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
    from app.services.exercises_data import EXERCISES_BY_ID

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
