"""
Admin screen - FRONTEND: the page where admins manage the app (only admins can open it).

Big tabs at the top switch between its parts:
- Exercises: all of them as cards (also the hidden ones). The button on a card shows or
  hides the exercise for all users; it is saved in Firestore right away. Clicking the card
  sends `exercise_selected` (main.py then opens the exercise editor).
- Users: everyone who has a profile, with search and filters. A click on a card opens it:
  edit the name, role and picture, block or delete the user (see UserCard).
- Announcement: one short message at the top of the app, for everyone (see AnnouncementEditor).
- Activity: who changed what on this page, newest first (see ActivityLog).

Every time the page is opened, load() reads the user's role from Firestore again:
still an admin -> the page is shown; not an admin any more -> a message is shown
and `access_removed` is sent (main.py then hides the Admin button).
(This only prevents mistakes in the app - real data protection is the
Firestore security rules.)

Run this screen alone (from the project root):
    python -m app.ui.admin_screen
"""

import sys

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QFrame, QLabel, QStackedWidget, QVBoxLayout, QWidget

from app.services import admin_log
from app.services.background_task import BackgroundTask
from app.services.database_service import get_exercises, get_user_profile, update_exercise
from app.services.session import session
from app.ui import styles
from app.ui.widgets.activity_log import ActivityLog
from app.ui.widgets.announcement_editor import AnnouncementEditor
from app.ui.widgets.exercise_card import AdminExerciseCard
from app.ui.widgets.exercise_library import ExerciseLibrary
from app.ui.widgets.glow_background import GlowBackground
from app.ui.widgets.load_message import LoadMessage
from app.ui.widgets.page_tabs import PageTabs
from app.ui.widgets.section import show_banner
from app.ui.widgets.user_list import UserList


class AdminScreen(QWidget):
    access_removed = pyqtSignal()     # Firestore says this user is not an admin any more
    exercise_selected = pyqtSignal(dict)   # a card was clicked -> edit this exercise
    exercises_changed = pyqtSignal()  # an exercise was changed -> the Exercises page must reload
    own_profile_changed = pyqtSignal(dict)   # the admin edited their own card in Users
    announcement_changed = pyqtSignal()      # published / removed -> main.py reads the bar again

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.worker = None
        self.saver = None
        self._build_ui()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        panel = QFrame(objectName="GlassPanel")
        styles.add_glass_shadow(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(32, 28, 20, 24)
        layout.setSpacing(0)

        layout.addWidget(QLabel("Admin", objectName="Title"))
        layout.addSpacing(14)

        self.message = LoadMessage()          # while checking the role / after an error
        self.message.retry.connect(self.load)
        layout.addWidget(self.message, 1)

        # the tabs and the part that is open
        self.users = UserList()
        self.users.own_profile_changed.connect(self.own_profile_changed.emit)
        self.announcement = AnnouncementEditor()
        self.announcement.published.connect(self.announcement_changed.emit)
        self.activity = ActivityLog()
        self.pages = {"exercises": self._build_exercises(), "users": self.users,
                      "announcement": self.announcement, "activity": self.activity}
        self.stack = QStackedWidget()
        for page in self.pages.values():
            self.stack.addWidget(page)
        self.tabs = PageTabs([("exercises", "dumbbell", "Exercises", "Show, hide and edit"),
                              ("users", "users", "Users", "Accounts and admins"),
                              ("announcement", "megaphone", "Announcement", "A message for everyone"),
                              ("activity", "history", "Activity", "Who changed what")], selected="exercises")
        self.tabs.changed.connect(self._on_tab_changed)
        self.content = QWidget()
        content = QVBoxLayout(self.content)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(18)
        content.addWidget(self.tabs)
        content.addWidget(self.stack, 1)
        self.content.hide()                   # shown after the role check
        layout.addWidget(self.content, 1)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(panel)

    def _build_exercises(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.banner = QLabel(objectName="Banner", wordWrap=True)   # a change could not be saved
        self.banner.hide()
        layout.addWidget(self.banner)
        self.library = ExerciseLibrary(lambda: get_exercises(include_hidden=True), self._make_card)
        self.library.exercise_selected.connect(self.exercise_selected.emit)
        layout.addWidget(self.library, 1)
        return page

    # ------------------------------------------------------------ the two parts
    def _on_tab_changed(self, value):
        self.stack.setCurrentWidget(self.pages[value])
        self._load_open_part()

    def _load_open_part(self):
        """Each part is read from Firestore only when it is opened (Activity: every time - it changes)."""
        part = self.library if self.tabs.value == "exercises" else self.pages[self.tabs.value]
        if not part.loaded or part is self.activity:
            part.load()

    # ------------------------------------------------------------ unsaved changes (a user's card)
    def has_unsaved_changes(self):
        return self.users.has_unsaved_changes() or self.announcement.has_unsaved_changes()

    def save(self, then=None):
        if self.users.has_unsaved_changes():
            self.users.save(then)
        else:
            self.announcement.publish(then)

    def discard(self):
        self.users.discard()
        self.announcement.discard()

    # ------------------------------------------------------------ is this user still an admin?
    def load(self):
        """Read the user's role from Firestore (called every time the screen is opened)."""
        if self.worker and self.worker.isRunning():   # still checking
            return
        self.banner.hide()
        self.content.hide()
        self.message.show_text("Checking your access…")
        uid, token = session.uid, session.id_token
        self.worker = BackgroundTask(lambda: get_user_profile(uid, token).get("role"))
        self.worker.succeeded.connect(lambda role: self._on_role_loaded(uid, role))
        self.worker.failed.connect(self.message.show_error)
        self.worker.start()

    def _on_role_loaded(self, uid, role):
        if uid != session.uid:            # the user logged out meanwhile - ignore
            return
        if role == "admin":
            self.message.hide()
            self.content.show()
            self.library.loaded = self.users.loaded = self.announcement.loaded = False   # read everything again
            self._load_open_part()
        else:
            self.message.show_text("You are not an admin any more.")
            self.access_removed.emit()

    # ------------------------------------------------------------ an exercise was edited
    def show_saved(self, exercise):
        """The editor saved this exercise -> show its new card and say so."""
        self.library.replace_exercise(exercise)
        show_banner(self.banner, f"\"{exercise['title']}\" was saved.", "success")
        self.exercises_changed.emit()

    # ------------------------------------------------------------ show / hide an exercise
    def _make_card(self, exercise):
        card = AdminExerciseCard(exercise)
        card.visibility_clicked.connect(self._on_visibility_clicked)
        return card

    def _on_visibility_clicked(self, card):
        """The button on a card -> save the opposite in Firestore."""
        self.banner.hide()
        card.set_saving()
        exercise_id, active, token = card.exercise["id"], not card.exercise["active"], session.id_token
        self.saver = BackgroundTask(lambda: update_exercise(exercise_id, token, {"active": active}))
        self.saver.succeeded.connect(lambda _: self._on_visibility_saved(exercise_id, active))
        self.saver.failed.connect(lambda text: self._on_visibility_failed(exercise_id, active, text))
        self.saver.start()

    def _on_visibility_saved(self, exercise_id, active):
        self._update_card(exercise_id, active)
        titles = [card.exercise.get("title", exercise_id) for card in self.library.cards
                  if card.exercise["id"] == exercise_id]
        admin_log.record("showed the exercise" if active else "hid the exercise", titles[0] if titles else exercise_id)
        self.exercises_changed.emit()

    def _on_visibility_failed(self, exercise_id, active, text):
        self._update_card(exercise_id, not active)      # back to what it was
        show_banner(self.banner, text, "error")

    def _update_card(self, exercise_id, active):
        """Found by id: if the page was opened again meanwhile, its cards are new."""
        for card in self.library.cards:
            if card.exercise["id"] == exercise_id:
                card.set_active(active)


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()
    screen = AdminScreen()
    screen.message.hide()                 # nobody is signed in here -> skip the role check
    screen.content.show()                 # (so changes are refused: the rules allow only admins)
    screen.library.load()
    layout = QVBoxLayout(window)
    layout.setContentsMargins(24, 24, 24, 24)
    layout.addWidget(screen)
    window.setWindowTitle("ErgoMon - Admin")
    window.resize(1200, 800)
    window.show()
    sys.exit(app.exec_())
