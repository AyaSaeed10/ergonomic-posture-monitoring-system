"""
Settings screen - how ErgoMon behaves: appearance, alerts, break reminders and monitoring.
(Account things - name, photo, password - are on the Profile screen.)

- load(): shows the user's settings from `user_settings` (read from Firestore once, after
  login). The main window calls it every time the page is opened.
- Save: sends the settings to Firestore (in the background), then updates `user_settings`,
  so the rest of the app uses them. Nothing is saved before that.
  The Save button is enabled only when something differs from what is saved.
  Reset to defaults: shows the defaults on the page (they are saved only with Save).
- Appearance is shown right away when clicked (a preview); Discard brings the saved theme back.
- has_unsaved_changes() / discard(): the main window asks "Save your changes?" before leaving.
- Monitoring (under the buttons) belongs to THIS computer: saved on it right away
  (QSettings), never in Firestore, and not part of Save / Reset.
Used so far: the theme and "Show the skeleton". The others wait for the monitoring part.

Run this screen alone (from the project root):
    python -m app.ui.settings_screen
"""

import sys

from PyQt5.QtCore import QTime, Qt
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QTimeEdit, QVBoxLayout,
    QWidget,
)

from app.services.database_service import save_user_settings
from app.services.background_task import BackgroundTask
from app.services.session import session
from app.services.settings import DEFAULTS, load_local, only_changes, save_local, user_settings
from app.ui import styles
from app.ui.widgets.choice_chips import ChoiceChips
from app.ui.widgets.glow_background import GlowBackground
from app.ui.widgets.section import add_divider, new_section, right_aligned, show_banner

LABEL_WIDTH = 90      # width of the small labels in front of chips ("Alert after", "Every")
SECTION_GAP = 16      # space above and below the line between two sections (so all fits in the window)
TIME_FORMAT = "HH:mm"  # how the Auto times are shown and saved, e.g. "20:00"


class SettingsScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("Root")                       # see-through -> the glows show
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.worker = None
        self.busy = False                                # loading / saving right now
        self.filling = False                             # set_values() is filling the widgets
        self._build_ui()
        self.set_values(user_settings.values)
        self.saved = self.values()                       # what is saved (to find unsaved changes)
        self._load_local()
        self._watch_changes()
        self._update_save_button()
        user_settings.changed.connect(self._on_user_settings_changed)
        user_settings.load_failed.connect(self._on_load_failed)

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        """ONE centered glass card (like Profile); the sections scroll inside it:

            Settings

            Appearance        |  [Light] [Dark] [Auto]
                              |  Dark from [20:00] to [07:00]     (only when Auto is selected)
            ───────────────────────────────────────────
            Alerts            |  Alert after   [10 s] [20 s] [30 s] [45 s] [60 s]
                              |  Alert type    [Sound] [Popup] [Both]
                              |  [x] Neck alerts  [x] Back alerts  [ ] Mute all alerts
            ───────────────────────────────────────────
            Break reminders   |  [x] Remind me to take breaks
                              |  Every         [30 min] [45 min] [60 min]
                              |  [x] Suggest an exercise with each break
            ───────────────────────────────────────────
            ───────────────────────────────────────────
                              (message)  [Reset to defaults] [Save]
            ───────────────────────────────────────────
            (Saved right away, on this computer only)      <- glowing note
            Monitoring        |  [ ] Start monitoring when the app opens
            (this computer)   |  [ ] Minimize to the tray instead of closing
                              |  [x] Show the skeleton on the video
        """
        card = QFrame(objectName="GlassPanel")
        card.setMaximumWidth(860)
        styles.add_glass_shadow(card)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(44, 36, 30, 36)   # less on the right: the scroll bar sits there
        card_layout.setSpacing(4)
        card_layout.addWidget(QLabel("Settings", objectName="Title"))
        card_layout.addWidget(QLabel("Choose how ErgoMon alerts you and how monitoring works.",
                                     objectName="Subtitle"))
        card_layout.addSpacing(18)                       # gap between the title and the scrolling part

        # the sections scroll; the title above stays in place
        page = QWidget(objectName="SettingsPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 14, 0)           # room for the scroll bar
        layout.setSpacing(0)
        sections = (self._build_appearance_section, self._build_alerts_section,
                    self._build_breaks_section, self._build_reset_row, self._build_monitoring_section)
        for number, build in enumerate(sections):
            if number:                                   # a line between sections, not above the first
                add_divider(layout, SECTION_GAP)
            layout.addLayout(build())
        layout.addStretch()

        scroll = QScrollArea(objectName="SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        card_layout.addWidget(scroll, 1)

        # the card is centered horizontally and fills the height
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch()
        row.addWidget(card, 1)
        row.addStretch()

    @staticmethod
    def _labeled(label, widget):
        """Small label in front of a widget:   Alert after   [10 s] [20 s] ..."""
        text = QLabel(label, objectName="FieldLabel")
        text.setFixedWidth(LABEL_WIDTH)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(text)
        row.addWidget(widget, 1)
        return row

    @staticmethod
    def _time_field():
        """HH:mm field without the up/down arrows (type the time, or use the mouse wheel / arrow keys)."""
        field = QTimeEdit(displayFormat=TIME_FORMAT)
        field.setButtonSymbols(QTimeEdit.NoButtons)
        field.setFixedWidth(80)
        return field

    @staticmethod
    def _checkbox(text):
        box = QCheckBox(text)
        box.setCursor(Qt.PointingHandCursor)
        return box

    # ------------------------------------------------------------ sections
    def _build_appearance_section(self):
        section, content, _ = new_section(
            "Appearance", "Light or dark look for the whole app, or switch by the time of day.")
        self.theme_choice = ChoiceChips([("light", "Light"), ("dark", "Dark"), ("auto", "Auto")], DEFAULTS["theme"])
        content.addWidget(self.theme_choice)

        # Auto: dark between these two times, light the rest of the day
        self.dark_from = self._time_field()
        self.dark_to = self._time_field()
        self.schedule_row = QWidget()
        row = QHBoxLayout(self.schedule_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addWidget(QLabel("Dark from", objectName="FieldLabel"))
        row.addWidget(self.dark_from)
        row.addWidget(QLabel("to", objectName="FieldLabel"))
        row.addWidget(self.dark_to)
        row.addStretch()
        content.addWidget(self.schedule_row)
        self.theme_choice.changed.connect(lambda value: self.schedule_row.setVisible(value == "auto"))
        return section

    def _build_alerts_section(self):
        section, content, _ = new_section(
            "Alerts", "ErgoMon alerts you only when a bad posture lasts, not for every small move.")
        self.alert_delay = ChoiceChips([(s, f"{s} s") for s in (10, 20, 30, 45, 60)], DEFAULTS["alert_delay"])
        content.addLayout(self._labeled("Alert after", self.alert_delay))
        self.alert_type = ChoiceChips([("sound", "Sound"), ("popup", "Popup"), ("both", "Both")],
                                      DEFAULTS["alert_type"])
        content.addLayout(self._labeled("Alert type", self.alert_type))

        self.neck_alerts = self._checkbox("Neck alerts")
        self.back_alerts = self._checkbox("Back alerts")
        self.mute_alerts = self._checkbox("Mute all alerts")
        boxes = QHBoxLayout()
        boxes.setSpacing(24)
        for box in (self.neck_alerts, self.back_alerts, self.mute_alerts):
            boxes.addWidget(box)
        boxes.addStretch()
        content.addLayout(boxes)
        return section

    def _build_breaks_section(self):
        section, content, _ = new_section(
            "Break reminders", "Sitting for a long time is hard on your back, even with a good posture.")
        self.breaks_on = self._checkbox("Remind me to take breaks")
        self.break_interval = ChoiceChips([(m, f"{m} min") for m in (30, 45, 60)], DEFAULTS["break_interval"])
        self.suggest_exercise = self._checkbox("Suggest an exercise with each break")
        content.addWidget(self.breaks_on)
        content.addLayout(self._labeled("Every", self.break_interval))
        content.addWidget(self.suggest_exercise)
        return section

    def _build_monitoring_section(self):
        section, content, _ = new_section("Monitoring", "What ErgoMon does on this computer.")
        self.local_boxes = {                         # setting name -> its checkbox
            "auto_start": self._checkbox("Start monitoring when the app opens"),
            "minimize_to_tray": self._checkbox("Minimize to the tray instead of closing"),
            "show_skeleton": self._checkbox("Show the skeleton on the video"),
        }
        for box in self.local_boxes.values():
            content.addWidget(box)
        # a glowing note above the section: these are not saved with Save
        note = QLabel("Saved right away, on this computer only", objectName="LocalNote")
        styles.add_glow(note)
        column = QVBoxLayout()
        column.setSpacing(12)
        column.addWidget(note, 0, Qt.AlignLeft)
        column.addLayout(section)
        return column

    def _build_reset_row(self):
        """(message)
        [Reset to defaults] [Save] on the right, at the end of the page."""
        self.banner = QLabel(objectName="Banner", wordWrap=True)
        self.banner.hide()
        self.reset_button = QPushButton("Reset to defaults", objectName="SecondaryButton")
        self.save_button = QPushButton("Save", objectName="PrimaryButton")
        self.save_button.clicked.connect(lambda: self.save())
        self.reset_button.clicked.connect(self.reset_to_defaults)
        column = QVBoxLayout()
        column.setSpacing(12)
        column.addWidget(self.banner)
        column.addLayout(right_aligned(self.reset_button, self.save_button))
        return column

    # ------------------------------------------------------------ settings <-> widgets
    def values(self):
        """All the settings shown on the page, as {name: value} (same names as DEFAULTS)."""
        return {
            "theme": self.theme_choice.value,
            "dark_from": self.dark_from.time().toString(TIME_FORMAT),
            "dark_to": self.dark_to.time().toString(TIME_FORMAT),
            "alert_delay": self.alert_delay.value,
            "alert_type": self.alert_type.value,
            "neck_alerts": self.neck_alerts.isChecked(),
            "back_alerts": self.back_alerts.isChecked(),
            "mute_alerts": self.mute_alerts.isChecked(),
            "breaks_on": self.breaks_on.isChecked(),
            "break_interval": self.break_interval.value,
            "suggest_exercise": self.suggest_exercise.isChecked(),
        }

    def set_values(self, settings):
        """Show these settings on the page (the opposite of values())."""
        self.filling = True                              # (no theme preview while filling)
        self.theme_choice.set_value(settings["theme"])
        self.schedule_row.setVisible(settings["theme"] == "auto")
        self.dark_from.setTime(QTime.fromString(settings["dark_from"], TIME_FORMAT))
        self.dark_to.setTime(QTime.fromString(settings["dark_to"], TIME_FORMAT))
        self.alert_delay.set_value(settings["alert_delay"])
        self.alert_type.set_value(settings["alert_type"])
        self.neck_alerts.setChecked(settings["neck_alerts"])
        self.back_alerts.setChecked(settings["back_alerts"])
        self.mute_alerts.setChecked(settings["mute_alerts"])
        self.breaks_on.setChecked(settings["breaks_on"])
        self.break_interval.set_value(settings["break_interval"])
        self.suggest_exercise.setChecked(settings["suggest_exercise"])
        self.filling = False

    # ------------------------------------------------------------ this computer's settings
    def _load_local(self):
        """Tick the Monitoring boxes as saved on this computer; each click is saved right away."""
        for name, value in load_local().items():
            box = self.local_boxes[name]
            box.setChecked(value)
            box.toggled.connect(lambda checked, n=name: save_local(n, checked))

    # ------------------------------------------------------------ unsaved changes
    def _watch_changes(self):
        """Any change on the page -> check if the Save button should be enabled."""
        for chips in (self.theme_choice, self.alert_delay, self.alert_type, self.break_interval):
            chips.changed.connect(self._update_save_button)
        for box in (self.neck_alerts, self.back_alerts, self.mute_alerts, self.breaks_on,
                    self.suggest_exercise):
            box.toggled.connect(self._update_save_button)
        for field in (self.dark_from, self.dark_to):
            field.timeChanged.connect(self._update_save_button)
            field.timeChanged.connect(self._preview_theme)
        self.theme_choice.changed.connect(self._preview_theme)

    def _preview_theme(self, *_):
        """Show the chosen theme right away - a preview until Save (Discard undoes it)."""
        if self.filling:
            return
        settings = self.values()
        styles.theme.set_mode(settings["theme"], settings["dark_from"], settings["dark_to"], remember=False)

    def has_unsaved_changes(self):
        """True if the page shows something different from what is saved."""
        return self.values() != self.saved

    def discard(self):
        """Forget the unsaved changes: show the saved settings again."""
        self.banner.hide()
        self.set_values(self.saved)
        styles.theme.restore()                           # end the theme preview
        self._update_save_button()

    def reset_to_defaults(self):
        """Show the default settings (Save stores them; Discard / leaving brings the saved ones back)."""
        self.banner.hide()
        self.set_values(DEFAULTS)
        self._preview_theme()
        self._update_save_button()

    def _update_save_button(self, *_):
        # (not before the user's settings are loaded - Save would overwrite them with the defaults)
        self.save_button.setEnabled(not self.busy and user_settings.loaded and self.has_unsaved_changes())

    def _set_saved(self, settings):
        """These settings are now the saved ones -> show them, nothing is unsaved."""
        self.set_values(settings)
        self.saved = self.values()
        self._update_save_button()

    # ------------------------------------------------------------ load / save (Firestore)
    def load(self):
        """Show the user's settings. If they could not be read after login (e.g. no internet),
        try again now."""
        self.banner.hide()
        self._set_saved(user_settings.values)
        if not user_settings.loaded and session.uid:
            self._set_busy("Loading...")
            user_settings.load(session.uid, session.id_token)

    def _on_user_settings_changed(self):
        """New user settings (loaded, or just saved) -> show them."""
        self._set_busy(None)
        self._set_saved(user_settings.values)

    def _on_load_failed(self, message):
        self._set_busy(None)
        show_banner(self.banner, f"Your settings could not be loaded. {message}", "error")

    def save(self, then=None):
        """Send the settings to Firestore; on success run `then` (e.g. open the next page)."""
        self.banner.hide()
        uid, token = session.uid, session.id_token   # always the newest token
        if not uid:
            show_banner(self.banner, "Log in to save your settings.", "error")
            return
        settings = self.values()
        changes = only_changes(settings)             # Firestore keeps only what differs from DEFAULTS

        def saved(_):
            user_settings.set_all(settings)          # -> `changed`: this page, the theme ... use them
            show_banner(self.banner, "Your settings were saved.", "success")
            if then:
                then()

        self._run("Saving...", lambda: save_user_settings(uid, token, changes), saved)

    def _run(self, busy_text, task, on_success):
        """Run `task` in the background; lock Save meanwhile; show errors in the banner."""
        self._set_busy(busy_text)
        self.worker = BackgroundTask(task)
        self.worker.succeeded.connect(lambda result: (self._set_busy(None), on_success(result)))
        self.worker.failed.connect(
            lambda message: (self._set_busy(None), show_banner(self.banner, message, "error")))
        self.worker.start()

    def _set_busy(self, text):
        """text ("Loading..." / "Saving...") on the locked Save button; None = done."""
        self.busy = text is not None
        self.save_button.setText(text or "Save")
        self._update_save_button()


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()          # the screen sits on the glow background
    screen = SettingsScreen()
    screen.load()                      # not logged in -> shows the defaults
    layout = QVBoxLayout(window)
    layout.setContentsMargins(32, 32, 32, 32)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Settings")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())
