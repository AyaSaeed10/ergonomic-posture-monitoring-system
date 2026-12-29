"""
ErgoMon user app - entry point.

The main window holds all the screens, one on top of the other
(like a deck of cards), and shows one at a time.

Run from the project root:
    python -m user_app.main
"""

import ctypes
import sys
from pathlib import Path

import onnxruntime  # noqa: F401 - must be loaded before PyQt5, else Windows crashes (monitoring uses it)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QApplication, QHBoxLayout, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from user_app.services.camera_service import preload_classifier
from user_app.services.session import session
from user_app.services.settings import load_local, user_settings
from user_app.ui import styles
from user_app.ui.exercise_player import ExercisePlayer
from user_app.ui.exercises_screen import ExercisesScreen
from user_app.ui.help_screen import HelpScreen
from user_app.ui.login_screen import LoginScreen
from user_app.ui.monitoring_screen import MonitoringScreen
from user_app.ui.setup_screen import SetupScreen
from user_app.ui.profile_screen import ProfileScreen
from user_app.ui.register_screen import RegisterScreen
from user_app.ui.settings_screen import SettingsScreen
from user_app.ui.widgets.confirm_overlay import ConfirmOverlay
from user_app.ui.widgets.glow_background import GlowBackground
from user_app.ui.widgets.sidebar import GUEST_PAGES, Sidebar


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ErgoMon")
        self.resize(1100, 800)
        self.setMinimumSize(1000, 760)

        # 1. Create the screens
        self.login_screen = LoginScreen()
        self.register_screen = RegisterScreen()

        # 2. Put them in a "deck" - only one is visible at a time
        self.stack = QStackedWidget()
        self.stack.addWidget(self.login_screen)
        self.stack.addWidget(self.register_screen)
        self.app_shell = self._build_app_shell()   # sidebar + pages, shown after login
        self.stack.addWidget(self.app_shell)

        # the glow background sits behind the deck (the screens are see-through)
        background = GlowBackground()
        background_layout = QVBoxLayout(background)
        background_layout.setContentsMargins(0, 0, 0, 0)
        background_layout.addWidget(self.stack)
        self.setCentralWidget(background)

        # 3. Connect the screens' signals to navigation
        self.login_screen.go_to_register.connect(self.show_register)
        self.register_screen.go_to_login.connect(self.show_login)
        self.register_screen.registered.connect(self.after_register)
        self.login_screen.logged_in.connect(self.after_login)
        self.login_screen.continue_as_guest.connect(self.open_guest)

        # 4. ONE theme button for the whole app (floats in the top-right corner)
        self.theme_button = QPushButton(self, objectName="ThemeToggle")
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.clicked.connect(styles.theme.toggle)
        styles.theme.changed.connect(self.update_theme_button)
        self.update_theme_button(styles.theme.name)

        # 5. The session (who is signed in) can end or be restored on its own
        session.expired.connect(self.on_session_expired)
        session.restored.connect(self.open_app)
        session.restore_failed.connect(self.on_restore_failed)
        user_settings.changed.connect(self.apply_user_settings)   # after login and after Save

        # 6. Start on the login screen; if "Remember me" saved a token, sign in with it
        self.show_login()
        if session.has_saved_token():
            self.login_screen.show_signing_in()
            session.restore()

    def _build_app_shell(self):
        """The part of the app after login: [sidebar | pages].
        Each page is a screen; the sidebar chooses which one is shown."""
        self.setup_screen = SetupScreen()
        self.setup_screen.start_requested.connect(self.start_monitoring)
        self.setup_screen.exercises_requested.connect(lambda: self.show_page("exercises"))

        self.monitoring_screen = MonitoringScreen()
        self.monitoring_screen.stop_requested.connect(lambda: (self.stop_monitoring(), self.show_page("monitor")))

        # Exercises: the library (Monitor -> Exercises) and the player (a card -> the player)
        self.exercises_screen = ExercisesScreen()
        self.exercises_screen.back_requested.connect(lambda: self.show_page("monitor"))
        self.exercises_screen.exercise_selected.connect(self.open_exercise)

        self.exercise_player = ExercisePlayer()
        self.exercise_player.back_requested.connect(lambda: self.show_page("exercises"))
        self.exercise_player.exercise_completed.connect(
            lambda result: print("Exercise completed (not saved yet):", result))

        self.profile_screen = ProfileScreen()
        self.profile_screen.profile_updated.connect(self.on_profile_updated)
        self.profile_screen.tokens_changed.connect(
            lambda tokens: session.update_tokens(**tokens))
        self.profile_screen.account_deleted.connect(self.on_account_deleted)
        self.profile_screen.photo_changed.connect(self.on_photo_changed)

        self.settings_screen = SettingsScreen()
        self.help_screen = HelpScreen()

        self.pages = QStackedWidget()
        self.pages.addWidget(self.setup_screen)
        self.pages.addWidget(self.monitoring_screen)
        self.pages.addWidget(self.profile_screen)
        self.pages.addWidget(self.settings_screen)
        self.pages.addWidget(self.help_screen)
        self.pages.addWidget(self.exercises_screen)
        self.pages.addWidget(self.exercise_player)
        self.page_by_name = {
            "monitor": self.setup_screen,          # the monitoring page while monitoring runs
            "profile": self.profile_screen,
            "settings": self.settings_screen,
            "help": self.help_screen,
            "exercises": self.exercises_screen,
            "exercise_player": self.exercise_player,
        }

        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.show_page)
        self.sidebar.logout_requested.connect(self.on_logout_clicked)

        shell = QWidget()
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        layout.addWidget(self.sidebar)
        layout.addWidget(self.pages, 1)
        return shell

    # ------------------------------------------------------------ theme button
    def update_theme_button(self, theme_name):
        # the button shows the theme you will switch TO
        self.theme_button.setText("☀  Light mode" if theme_name == "dark" else "☾  Dark mode")
        self.theme_button.adjustSize()
        self.place_theme_button()

    def place_theme_button(self):
        margin = 20
        self.theme_button.move(self.width() - self.theme_button.width() - margin, margin)
        self.theme_button.raise_()   # keep it above the screens

    def resizeEvent(self, event):
        """Runs every time the window changes size - keep the button in the corner."""
        super().resizeEvent(event)
        self.place_theme_button()

    def closeEvent(self, event):
        """Runs when the window is closed - turn the camera off first."""
        if not self.leave_settings_then(self.close):   # unsaved settings -> ask first, close later
            event.ignore()
            return
        self.stop_monitoring()
        self.setup_screen.stop_camera()
        super().closeEvent(event)

    # ------------------------------------------------------------ navigation
    def show_login(self):
        self.login_screen.reset()
        self.stack.setCurrentWidget(self.login_screen)

    def show_register(self):
        self.register_screen.reset()
        self.stack.setCurrentWidget(self.register_screen)

    def after_register(self, email):
        """Registration succeeded -> go to Login with the email already filled in."""
        self.register_screen.reset()
        self.login_screen.show_account_created(email)
        self.stack.setCurrentWidget(self.login_screen)

    def after_login(self, user):
        """Login succeeded (the Login screen already filled the session)."""
        self.open_app()

    def open_app(self):
        """Open the app on the setup screen (after login or after "Remember me")."""
        print(f"Signed in: {session.first_name or session.email} ({session.email})")
        self._enter_app_shell(guest=False)

    def open_guest(self):
        """"Continue without an account": only GUEST_PAGES, nothing is saved."""
        session.start_guest()
        print("Guest mode: nothing is saved")
        self._enter_app_shell(guest=True)

    def _enter_app_shell(self, guest):
        self.theme_button.hide()            # after login: in the sidebar (guests) or in Settings
        if guest:
            user_settings.clear()           # guests use the defaults, nothing is read or saved
        else:
            user_settings.load(session.uid, session.id_token)   # once -> apply_user_settings()
        self.sidebar.set_guest(guest)
        self.sidebar.set_photo("" if guest else session.photo)   # the photo on the Profile button
        self.setup_screen.set_guest(guest)
        # refreshed every time the app opens, so it always matches the current user (or guest)
        self.setup_screen.set_greeting("" if guest else session.first_name)
        self.sidebar.select_page("monitor")   # -> show_page("monitor") (through the guard)
        self.setup_screen.start_camera()

    # ------------------------------------------------------------ access guard
    def show_page(self, name):
        """The ONE place that opens a page after login. Checks who is using the app first:
        signed in -> every page; guest -> only GUEST_PAGES; signed out -> Login.
        (This only prevents mistakes in the app - real data protection is the
        Firestore security rules.)"""
        state = session.state
        if state == "signed_out":
            self.show_login()
            return
        if state == "guest" and name not in GUEST_PAGES:
            print(f"Access guard: guests cannot open '{name}'")
            return
        if name not in self.page_by_name:   # page not built yet
            return
        if name != "settings" and not self.leave_settings_then(
                lambda: (self.sidebar.mark_active(name), self.show_page(name))):
            self.sidebar.mark_active("settings")   # stay on Settings until the user answers
            return
        if name == "monitor":               # "Show the skeleton" (saved on this computer)
            self.setup_screen.show_skeleton = load_local()["show_skeleton"]
        if name == "profile":               # always show the current user's details
            self.profile_screen.load_user(self._session_user())
        if name == "settings" and self.pages.currentWidget() is not self.settings_screen:
            self.settings_screen.load()     # opened from another page -> show the saved settings
        if name == "exercises" and not self.exercises_screen.cards:   # first time -> read them from Firestore
            self.exercises_screen.load()
        self.setup_screen.set_active(name == "monitor")   # other pages: the camera idles (no MediaPipe)
        self.pages.setCurrentWidget(self.page_by_name[name])
        self.stack.setCurrentWidget(self.app_shell)

    def apply_user_settings(self):
        """The user's settings arrived (after login) or were saved -> use them in the app."""
        if session.state != "signed_in":    # e.g. logged out before the settings arrived
            return
        styles.theme.set_mode(user_settings.get("theme"),
                              user_settings.get("dark_from"), user_settings.get("dark_to"))

    def leave_settings_then(self, action):
        """Leaving the Settings page: if it has unsaved changes, ask "Save your changes?" first.
        Returns True if nothing is unsaved (go on now). Otherwise returns False and runs
        `action` later - after Save worked or after Discard. Cancel -> nothing happens."""
        settings_open = (self.stack.currentWidget() is self.app_shell
                         and self.pages.currentWidget() is self.settings_screen)
        if not settings_open or not self.settings_screen.has_unsaved_changes():
            return True
        ConfirmOverlay.ask(
            self, "Save your changes?", "You changed some settings but did not save them.",
            "Save", on_confirm=lambda _: self.settings_screen.save(then=action),
            discard_text="Discard", on_discard=lambda: (self.settings_screen.discard(), action()),
            confirm_style="PrimaryButton")
        return False

    # ------------------------------------------------------------ monitoring
    def start_monitoring(self):
        """Start was clicked: the same camera (still open) now runs the posture model,
        and "Monitor" in the sidebar shows the monitoring page until Stop."""
        camera = self.setup_screen.camera
        if camera is None:
            return
        facing_right = self.setup_screen.facing_right()
        self.setup_screen.set_monitoring(True)
        camera.posture_ready.connect(self.monitoring_screen.show_posture)
        camera.set_mode("monitoring", flip=facing_right)   # the model knows left-facing users only
        self.monitoring_screen.set_camera_side(facing_right)
        self.monitoring_screen.start()
        self.page_by_name["monitor"] = self.monitoring_screen
        self.show_page("monitor")

    def stop_monitoring(self):
        """Stop was clicked (or logout / closing the window): the camera goes back to the setup checks."""
        if not self.setup_screen.monitoring:
            return
        self.monitoring_screen.stop()
        self.setup_screen.set_monitoring(False)
        camera = self.setup_screen.camera
        if camera:
            camera.posture_ready.disconnect(self.monitoring_screen.show_posture)
            camera.set_mode("setup")
        self.setup_screen.reset_checks()
        self.page_by_name["monitor"] = self.setup_screen

    def open_exercise(self, exercise):
        """A card was clicked in the library -> open it in the player."""
        self.exercise_player.open_exercise(exercise)
        self.show_page("exercise_player")

    def on_logout_clicked(self):
        """Bottom sidebar button: "Log out" when signed in, "Sign in" for a guest."""
        if not self.leave_settings_then(self.on_logout_clicked):   # unsaved settings -> ask first
            return
        if session.is_guest:
            self.leave_guest()
        else:
            self.logout()

    def leave_guest(self):
        """Guest -> Login. Does NOT call session.clear(), so a saved "Remember me" token stays."""
        self.stop_monitoring()
        self.setup_screen.stop_camera()
        session.end_guest()
        self._leave_app_shell()
        self.show_login()

    def logout(self):
        self.stop_monitoring()
        self.setup_screen.stop_camera()
        session.clear()                     # also deletes the saved "Remember me" token
        self._leave_app_shell()
        self.show_login()

    def _leave_app_shell(self):
        """Back to Login/Register: forget unsaved settings and the user's settings."""
        self.settings_screen.discard()      # also ends a theme preview
        user_settings.clear()               # (the theme itself stays - remembered on this computer)
        self.theme_button.show()

    def on_session_expired(self):
        """Firebase rejected the token while the app was open -> back to Login."""
        self.logout()
        self.login_screen.show_message("Your session expired. Please log in again.")

    def on_restore_failed(self, reason):
        """App start: signing in with the saved token did not work."""
        self.login_screen.reset()
        if reason == "network":             # the saved token is kept for next time
            self.login_screen.show_message("No internet connection. Please try again.")

    # ------------------------------------------------------------ profile
    def _session_user(self):
        """The signed-in user as a dict, for the Profile screen."""
        return {
            "uid": session.uid,
            "email": session.email,
            "id_token": session.id_token,
            "first_name": session.first_name,
            "last_name": session.last_name,
        }

    def on_profile_updated(self, names):
        """Name saved -> update the session and the "Hello, ..." greeting."""
        session.update_name(names["first_name"], names["last_name"])
        self.setup_screen.set_greeting(session.first_name)

    def on_photo_changed(self, photo):
        """New photo / photo removed in the Profile screen -> remember it and show it in the sidebar."""
        session.update_photo(photo)
        self.sidebar.set_photo(photo)

    def on_account_deleted(self):
        """The account no longer exists -> log out and say so on the Login screen."""
        self.logout()
        self.login_screen.show_message("Your account was deleted.", "success")


if __name__ == "__main__":
    if sys.platform == "win32":     # own taskbar icon instead of the Python one
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ErgoMon.UserApp")
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "brand" / "app_icon.png")))
    styles.theme.apply()
    preload_classifier()            # load the posture models in the background, once (Start is then instant)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
