"""
Login screen - FRONTEND.

Checks email + password with Firebase (app/services/auth_service.py), blocks accounts whose
email is not verified yet, then reads the user's profile from Firestore
(app/services/database_service.py) - and creates it on the first verified login.
Not verified yet -> a "Resend verification email" button appears under the message.

Run this screen alone (from the project root):
    python -m app.ui.login_screen
"""

import sys

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from app.services.auth_service import (
    delete_account, is_email_verified, login, send_password_reset_email, send_verification_email,
)
from app.services.database_service import create_user_profile, get_user_profile, is_deleted, remove_from_deleted
from app.services.session import session
from app.ui import styles
from app.ui.brand_panel import build_brand_panel
from app.ui.widgets import email_history
from app.ui.widgets.floating_field import FloatingField
from app.ui.widgets.glow_background import GlowBackground
from app.ui.widgets.help_bubble import HelpBubble

VERIFY_HELP = ("<p style='line-height:130%'>"                  # the "?" after "Verification email sent"
               "<b>What now?</b><br>"
               "Open the email and click the link in it,<br>"
               "then come back and log in.<br><br>"
               "<b>Can't find it?</b><br>"
               "Check the Junk / Spam folder.<br>"
               "It can take up to 5 minutes to arrive.</p>")

RESET_HELP = ("<p style='line-height:130%'>"                   # the "?" after "Password reset email sent"
              "<b>What now?</b><br>"
              "Open the email, click the link in it and<br>"
              "set a new password. Then log in with it.<br><br>"
              "<b>Can't find it?</b><br>"
              "Check the Junk / Spam folder.<br>"
              "It can take up to 5 minutes to arrive.<br>"
              "Still nothing? No account uses this email -<br>"
              "check the spelling or create a new account.</p>")

BLOCKED_MESSAGE = "Your account is blocked."

# Firebase error codes -> friendly messages for the user
FIREBASE_ERRORS = {
    "INVALID_LOGIN_CREDENTIALS": "Wrong email or password.",
    "EMAIL_NOT_FOUND": "Wrong email or password.",
    "INVALID_PASSWORD": "Wrong email or password.",
    "INVALID_EMAIL": "The email address is not valid.",
    "USER_DISABLED": "This account has been disabled.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many failed attempts. Please try again later.",
    "PERMISSION_DENIED": "Could not load your profile (database permission denied).",
    "EMAIL_NOT_VERIFIED": "Please verify your email first - check your inbox (and spam folder).",
    "ACCOUNT_BLOCKED": BLOCKED_MESSAGE,
    "ACCOUNT_DELETED": "Your account was deleted. You can register again.",
}
NOT_VERIFIED_MESSAGE = FIREBASE_ERRORS["EMAIL_NOT_VERIFIED"]   # this message also shows the Resend button


# =====================================================================
# Background worker - talks to Firebase without freezing the window
# =====================================================================
class LoginWorker(QThread):
    succeeded = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, email, password):
        super().__init__()
        self.email = email
        self.password = password

    def run(self):
        try:
            # Step 1: check email + password
            result = login(self.email, self.password)
            uid, token = result["localId"], result["idToken"]

            # Step 2: block users who did not click the link in the email
            if not is_email_verified(token):
                raise Exception("EMAIL_NOT_VERIFIED")

            # Step 3: read the profile - create it on the first verified login
            profile = get_user_profile(uid, token)
            if profile.get("blocked"):
                raise Exception("ACCOUNT_BLOCKED")
            if not profile and is_deleted(uid, token):
                # an admin deleted the data; only this person's own token can delete the login too
                delete_account(token)
                remove_from_deleted(uid, token)
                raise Exception("ACCOUNT_DELETED")
            if not profile:
                # displayName was saved at registration as "First Last"
                full_name = result.get("displayName", "")
                first_name, _, last_name = full_name.partition(" ")      # split at the ONE normal space
                first_name = first_name.replace("\u00a0", " ")           # back to normal spaces
                last_name = last_name.replace("\u00a0", " ")
                create_user_profile(uid, token, first_name, last_name, result["email"])
                profile = {"first_name": first_name, "last_name": last_name}

            # Step 4: everything the app needs about the logged-in user
            first_name = profile.get("first_name", "")
            last_name = profile.get("last_name", "")
            user = {
                "uid": uid,
                "email": result["email"],
                "id_token": token,
                "refresh_token": result["refreshToken"],
                "expires_in": int(result["expiresIn"]),
                "first_name": first_name,
                "last_name": last_name,
                "name": f"{first_name} {last_name}".strip(),
                "photo": profile.get("photo", ""),
                "role": profile.get("role", ""),
            }
            self.succeeded.emit(user)

        except Exception as error:
            code = str(error).split(" ")[0]
            if "ConnectionError" in type(error).__name__ or "Max retries" in str(error):
                self.failed.emit("No internet connection. Please check your network.")
            else:
                self.failed.emit(FIREBASE_ERRORS.get(code, f"Login failed: {error}"))


class ResetPasswordWorker(QThread):
    """Sends the password-reset email in the background."""
    succeeded = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, email):
        super().__init__()
        self.email = email

    def run(self):
        try:
            send_password_reset_email(self.email)
            self.succeeded.emit()
        except Exception as error:
            code = str(error).split(" ")[0]
            if code == "EMAIL_NOT_FOUND":
                self.succeeded.emit()   # same message as success - don't reveal who is registered
            elif "ConnectionError" in type(error).__name__ or "Max retries" in str(error):
                self.failed.emit("No internet connection. Please check your network.")
            else:
                self.failed.emit(FIREBASE_ERRORS.get(code, f"Could not send the email: {error}"))


class ResendVerificationWorker(QThread):
    """Logs in again (the email is not verified, so the app keeps no token) and asks
    Firebase to send a new verification email."""
    succeeded = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, email, password):
        super().__init__()
        self.email = email
        self.password = password

    def run(self):
        try:
            result = login(self.email, self.password)
            if is_email_verified(result["idToken"]):
                self.failed.emit("Your email is already verified - you can log in.")
                return
            send_verification_email(result["idToken"])
            self.succeeded.emit()
        except Exception as error:
            code = str(error).split(" ")[0]
            if "ConnectionError" in type(error).__name__ or "Max retries" in str(error):
                self.failed.emit("No internet connection. Please check your network.")
            elif code == "TOO_MANY_ATTEMPTS_TRY_LATER":
                self.failed.emit("We already sent you a few emails. Please wait a few minutes and try again.")
            else:
                self.failed.emit(FIREBASE_ERRORS.get(code, f"Could not send the email: {error}"))


# =====================================================================
# The screen
# =====================================================================
class LoginScreen(QWidget):
    logged_in = pyqtSignal(dict)    # sent after a successful login (with the user)
    go_to_register = pyqtSignal()   # sent when "Create new account" is clicked
    continue_as_guest = pyqtSignal()   # sent when "Continue without an account" is clicked

    def __init__(self):
        super().__init__()
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.worker = None
        self.reset_worker = None
        self.resend_worker = None
        self._build_ui()

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        # glass card on the right holds the form
        card = QFrame(objectName="GlassPanel")
        card.setFixedSize(460, 600)
        styles.add_glass_shadow(card)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.addWidget(self._build_form())

        # card + the calm guest option under it (outside the card, centered)
        card_column = QVBoxLayout()
        card_column.setSpacing(16)
        card_column.addWidget(card)
        card_column.addLayout(self._build_guest_row())

        # brand message on the left, directly on the background
        brand = build_brand_panel()
        brand.setFixedSize(416, 676)

        # [stretch | brand | gap | card | stretch] -> both stay centered in the window
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 74, 0, 10)      # top: room for the light / dark button
        root.addStretch()
        root.addWidget(brand, 0, Qt.AlignVCenter)
        root.addSpacing(64)
        root.addLayout(card_column)
        root.setAlignment(card_column, Qt.AlignVCenter)
        root.addStretch()

    def _build_guest_row(self):
        """ "Just want to try it? Continue without an account ->" (muted text + link button)."""
        self.guest_button = QPushButton("Continue without an account →", objectName="LinkButton")
        self.guest_button.setCursor(Qt.PointingHandCursor)
        self.guest_button.clicked.connect(self.continue_as_guest.emit)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addStretch()
        row.addWidget(QLabel("Just want to try it?", objectName="Hint"))
        row.addWidget(self.guest_button)
        row.addStretch()
        return row

    def _build_form(self):
        form = QWidget()
        layout = QVBoxLayout(form)
        layout.setContentsMargins(56, 44, 56, 36)
        layout.setSpacing(0)
        layout.addStretch()

        layout.addWidget(QLabel("Welcome back", objectName="Title"))
        layout.addSpacing(6)
        layout.addWidget(QLabel("Log in to continue caring for your posture.", objectName="Subtitle"))
        layout.addSpacing(24)

        self.banner = QLabel(objectName="Banner", wordWrap=True)
        self.banner.setMinimumHeight(40)
        self.banner.hide()
        layout.addWidget(self.banner)
        self.help_bubble = HelpBubble(self.banner)  # "?" after "Verification email sent"
        # only after "Please verify your email first"
        self.resend_button = QPushButton("Resend verification email", objectName="TextButton")
        self.resend_button.setCursor(Qt.PointingHandCursor)
        self.resend_button.clicked.connect(self._on_resend_verification)
        self.resend_button.hide()
        layout.addWidget(self.resend_button)
        layout.addSpacing(12)

        self.email_input, self.email_error = self._add_field(layout, "Email")
        self.email_history = email_history.EmailHistory(self.email_input)   # emails that logged in here
        self.password_input, self.password_error = self._add_field(layout, "Password", password=True)

        # saves only the refresh token (never the password) - see app/services/session.py
        self.remember_me = QCheckBox("Remember me")
        self.remember_me.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.remember_me)
        layout.addSpacing(14)

        self.submit_button = QPushButton("Log in", objectName="PrimaryButton")
        self.submit_button.setCursor(Qt.PointingHandCursor)
        self.submit_button.clicked.connect(self._on_submit)
        layout.addWidget(self.submit_button)
        layout.addSpacing(4)

        self.forgot_button = QPushButton("Forgot password?", objectName="TextButton")
        self.forgot_button.setCursor(Qt.PointingHandCursor)
        self.forgot_button.clicked.connect(self._on_forgot_password)
        layout.addWidget(self.forgot_button)
        layout.addSpacing(4)

        register_button = QPushButton("Create new account", objectName="SecondaryButton")
        register_button.setCursor(Qt.PointingHandCursor)
        register_button.clicked.connect(self.go_to_register.emit)
        layout.addWidget(register_button)
        layout.addStretch()

        # Enter key = click "Log in"
        self.email_input.returnPressed.connect(self.password_input.setFocus)
        self.password_input.returnPressed.connect(self._on_submit)
        for field in (self.email_input, self.password_input):
            field.textChanged.connect(lambda _, f=field: self._set_invalid(f, False))
        return form

    def _add_field(self, layout, label, password=False):
        field = FloatingField(label, password=password)   # label sits inside the box
        layout.addWidget(field)
        layout.addSpacing(4)
        error = QLabel("", objectName="FieldError")
        error.setFixedHeight(16)
        layout.addWidget(error)
        layout.addSpacing(4)
        return field, error

    # ------------------------------------------------------------ called by the main window
    def show_account_created(self, email):
        """Called right after registration: fill the email and show a green message."""
        self.reset()
        self.email_input.setText(email)
        self._show_banner(f"Verification email sent to {email}", "success", VERIFY_HELP)
        self.password_input.setFocus()

    def show_message(self, text, kind="error"):
        """Show a message at the top of the form (e.g. "Your session expired...")."""
        self._show_banner(text, kind)

    def show_signing_in(self):
        """App start with a saved token: lock the button while we sign in automatically."""
        self.submit_button.setEnabled(False)
        self.submit_button.setText("Signing you in...")
        self.guest_button.setEnabled(False)   # avoid guest mode and auto sign-in at the same time

    def reset(self):
        """Clear the form."""
        for field in (self.email_input, self.password_input):
            field.clear()
            self._set_invalid(field, False)   # clearing also hides the password again
        self.remember_me.setChecked(False)
        self.banner.hide()
        self.resend_button.hide()
        self._set_loading(False)
        self.guest_button.setEnabled(True)

    # ------------------------------------------------------------ behaviour
    def _set_invalid(self, field, invalid, message=""):
        field.setProperty("invalid", invalid)
        field.style().unpolish(field)
        field.style().polish(field)
        errors = {self.email_input: self.email_error, self.password_input: self.password_error}
        errors[field].setText(message)

    def _validate(self):
        ok = True
        if not self.email_input.text().strip():
            self._set_invalid(self.email_input, True, "Please enter your email")
            ok = False
        if not self.password_input.text():
            self._set_invalid(self.password_input, True, "Please enter your password")
            ok = False
        return ok

    def _show_banner(self, text, kind, help_text=None):
        self.resend_button.hide()            # a new message -> the old button is not relevant
        self.help_bubble.set_help(help_text)
        self.banner.setText(text)
        self.banner.setProperty("kind", kind)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner.show()

    def _set_loading(self, loading):
        self.submit_button.setEnabled(not loading)
        self.submit_button.setText("Logging in..." if loading else "Log in")

    def _on_submit(self):
        self.banner.hide()
        self.resend_button.hide()
        if not self._validate():
            return
        self._set_loading(True)
        self.worker = LoginWorker(self.email_input.text().strip(), self.password_input.text())
        self.worker.succeeded.connect(self._on_success)
        self.worker.failed.connect(self._on_failure)
        self.worker.start()

    def _on_success(self, user):
        self._set_loading(False)
        session.start(user, remember=self.remember_me.isChecked())
        email_history.add(user["email"])
        self.email_history.reload()
        # first_name is used directly; old accounts without one are greeted by email
        self._show_banner(f"Welcome back, {user['first_name'] or user['email']}!", "success")
        self.logged_in.emit(user)

    def _on_failure(self, message):
        self._set_loading(False)
        self._show_banner(message, "error")
        if message == NOT_VERIFIED_MESSAGE:
            self.resend_button.show()

    # ------------------------------------------------------------ resend verification email
    def _on_resend_verification(self):
        email, password = self.email_input.text().strip(), self.password_input.text()
        if not self._validate():
            return
        self.resend_button.setEnabled(False)
        self.resend_button.setText("Sending...")
        self.resend_worker = ResendVerificationWorker(email, password)
        self.resend_worker.succeeded.connect(lambda: self._on_resend_done(email))
        self.resend_worker.failed.connect(self._on_resend_failed)
        self.resend_worker.start()

    def _on_resend_done(self, email):
        self._restore_resend_button()
        self._show_banner(f"Verification email sent to {email}", "success", VERIFY_HELP)

    def _on_resend_failed(self, message):
        self._restore_resend_button()
        self._show_banner(message, "error")

    def _restore_resend_button(self):
        self.resend_button.setEnabled(True)
        self.resend_button.setText("Resend verification email")

    # ------------------------------------------------------------ forgot password
    def _on_forgot_password(self):
        self.banner.hide()
        self.resend_button.hide()
        email = self.email_input.text().strip()
        if not email:
            self._set_invalid(self.email_input, True, "Enter your email first, then click 'Forgot password?'")
            self.email_input.setFocus()
            return
        self.forgot_button.setEnabled(False)
        self.forgot_button.setText("Sending...")
        self.reset_worker = ResetPasswordWorker(email)
        self.reset_worker.succeeded.connect(lambda: self._on_reset_done(email))
        self.reset_worker.failed.connect(self._on_reset_failed)
        self.reset_worker.start()

    def _on_reset_done(self, email):
        self._restore_forgot_button()
        self._show_banner(f"Password reset email sent to {email} (if it has an account)",
                          "success", RESET_HELP)

    def _on_reset_failed(self, message):
        self._restore_forgot_button()
        self._show_banner(message, "error")

    def _restore_forgot_button(self):
        self.forgot_button.setEnabled(True)
        self.forgot_button.setText("Forgot password?")


# =====================================================================
# Run this screen alone for testing
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    styles.theme.apply()
    window = GlowBackground()          # the screen sits on the glow background
    QVBoxLayout(window).addWidget(LoginScreen())
    window.setWindowTitle("ErgoMon - Log in")
    window.resize(1100, 800)
    window.show()
    sys.exit(app.exec_())