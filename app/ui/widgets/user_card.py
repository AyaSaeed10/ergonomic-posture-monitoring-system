"""
UserCard - one user in the Users part of the Admin page. A click opens it, so the admin can edit the user:

    (photo)  Dana Levi                          Joined 12 Nov 2026  [User]  v
             dana@example.com
    [First name]  [Last name]                                [ User | Admin ]
    [Delete picture] [Reset password] [Block user] [Delete account]   [Cancel]  [Save]

- Name, role and picture are saved together, by Save. The role switch asks "Are you sure?" before it moves.
- Block and Delete ask too, and then work right away.
- Reset password asks, then Firebase emails the user a link to choose a new password
  (for a user who can't log in; the admin never sees or sets the password).
- Admins can't change their own role, or block or delete themselves here (the Firestore rules refuse it too).
"""

from datetime import datetime

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from app.services import admin_log
from app.services.auth_service import send_password_reset_email
from app.services.background_task import BackgroundTask
from app.services.database_service import delete_user, update_user
from app.services.session import session
from app.ui.widgets.avatar import Avatar
from app.ui.widgets.chevron import Chevron
from app.ui.widgets.confirm_overlay import ConfirmOverlay
from app.ui.widgets.floating_field import FloatingField
from app.ui.widgets.section import show_banner
from app.ui.widgets.two_way_switch import TwoWaySwitch


class UserCard(QFrame):
    clicked = pyqtSignal(object)         # this card -> the list opens or closes it
    close_requested = pyqtSignal()       # Cancel, or saved
    changed = pyqtSignal(object, str)    # this card + a message: the user was changed in Firestore
    deleted = pyqtSignal(object)         # this card: the user was deleted from Firestore
    notice = pyqtSignal(str)             # a message for the list, nothing in Firestore changed

    def __init__(self, user):
        super().__init__(objectName="UserCard")
        self.user = user
        self.is_me = user["uid"] == session.uid
        self.form = None                 # built when the card is opened for the first time
        self.photo = None                # the picture in the open card (None = no picture)
        self.saved = {}                  # what is saved (to find unsaved changes)
        self.worker = None
        self.after_task = None
        self.setCursor(Qt.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 18, 12)
        layout.setSpacing(14)
        layout.addLayout(self._build_header())
        self._show_user()

    @property
    def name(self):
        return f"{self.user.get('first_name', '')} {self.user.get('last_name', '')}".strip() or "No name"

    @property
    def email(self):
        return self.user.get("email", "")

    # ------------------------------------------------------------ layout
    def _build_header(self):
        """The part that is always shown."""
        self.avatar = Avatar(44, small=True)
        self.name_label = QLabel(objectName="ExerciseTitle")
        self.email_label = QLabel(objectName="ExerciseText")
        texts = QVBoxLayout()
        texts.setSpacing(2)
        for label in (self.name_label, self.email_label):
            label.setTextFormat(Qt.PlainText)                                 # users type it -> never read it as HTML
            label.setAlignment(Qt.AlignLeft | Qt.AlignAbsolute)               # Hebrew and Arabic names too
            label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # a very long one is cut
            texts.addWidget(label)
        self.joined_label = QLabel(objectName="FieldHint")
        self.joined_label.hide()                                              # only in the open card
        self.blocked_tag = QLabel("Blocked", objectName="TagBlocked")
        self.role_tag = QLabel()
        self.chevron = Chevron()

        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(self.avatar)
        row.addLayout(texts, 1)
        for widget in (self.joined_label, self.blocked_tag, self.role_tag, self.chevron):
            row.addWidget(widget, 0, Qt.AlignVCenter)
        return row

    def _build_form(self):
        """The part that opens: the fields and the buttons."""
        self.form = QWidget()
        self.form.setCursor(Qt.ArrowCursor)
        self.form.setAttribute(Qt.WA_NoMousePropagation)     # a click between the fields doesn't close the card
        layout = QVBoxLayout(self.form)
        layout.setContentsMargins(0, 0, 0, 2)
        layout.setSpacing(12)

        self.banner = QLabel(objectName="Banner", wordWrap=True)      # errors
        layout.addWidget(self.banner)

        self.first_name_input = FloatingField("First name")
        self.last_name_input = FloatingField("Last name")
        self.role_switch = TwoWaySwitch("User", "Admin")
        self.role_switch.setFixedSize(180, 46)
        self.role_switch.toggled.connect(self._on_edited)
        self.role_switch.clicked.connect(self._on_role_clicked)
        fields = QHBoxLayout()
        fields.setSpacing(12)
        for field in (self.first_name_input, self.last_name_input):
            field.textChanged.connect(lambda _, f=field: (self._set_invalid(f, False), self._on_edited()))
            field.returnPressed.connect(self._on_enter)
            fields.addWidget(field, 1)
        fields.addWidget(self.role_switch)
        layout.addLayout(fields)

        self.photo_button = self._new_button("Delete picture", "SecondaryButton", self._on_delete_photo)
        self.reset_button = self._new_button("Reset password", "SecondaryButton", self._on_reset_password)
        self.block_button = self._new_button("", "BlockButton", self._on_block)
        self.delete_button = self._new_button("Delete account", "DangerButton", self._on_delete)
        self.cancel_button = self._new_button("Cancel", "TextButton", lambda: (self.discard(), self.close_requested.emit()))
        self.save_button = self._new_button("Save", "PrimaryButton", lambda: self.save())
        self.save_button.setMinimumWidth(110)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        for button in (self.photo_button, self.reset_button, self.block_button, self.delete_button):
            buttons.addWidget(button)
        buttons.addStretch()
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        layout.addLayout(buttons)

        if self.is_me:
            for widget in (self.role_switch, self.block_button, self.delete_button):
                widget.setEnabled(False)
                widget.setToolTip("You can't do this to your own account here")
        self.layout().addWidget(self.form)

    @staticmethod
    def _new_button(text, style, on_click):
        button = QPushButton(text, objectName=style)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(on_click)
        return button

    # ------------------------------------------------------------ open / close
    def mouseReleaseEvent(self, event):
        """A click = the mouse was pressed AND released on the card."""
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self)
        super().mouseReleaseEvent(event)

    def set_open(self, is_open):
        if not self.form:
            self._build_form()
        if is_open:
            self.discard()                   # the fields start with the saved values
        self.setProperty("open", is_open)
        self.style().unpolish(self)          # re-apply the style for the new "open"
        self.style().polish(self)
        self.form.setVisible(is_open)
        self.joined_label.setVisible(is_open)
        self.chevron.set_open(is_open)

    # ------------------------------------------------------------ show the saved user
    def _show_user(self):
        """The header, as it is saved in Firestore."""
        self.avatar.show_user(self.user)
        self.name_label.setText(self.name)
        self.email_label.setText(self.email)
        self.joined_label.setText(self._joined_text())
        self.blocked_tag.setVisible(bool(self.user.get("blocked")))
        is_admin = self.user.get("role") == "admin"
        self.role_tag.setText("Admin" if is_admin else "User")
        self.role_tag.setObjectName("Tag" if is_admin else "TagMuted")
        self.role_tag.style().unpolish(self.role_tag)
        self.role_tag.style().polish(self.role_tag)

    def _joined_text(self):
        created_at = self.user.get("created_at")       # e.g. "2026-11-12T10:20:30Z"
        if not created_at:
            return ""
        date = datetime.fromisoformat(created_at).astimezone()      # -> this computer's time zone
        return f"Joined {date.day} {date:%b %Y}"

    def _show_block_button(self):
        blocked = bool(self.user.get("blocked"))
        self.block_button.setText("Unblock user" if blocked else "Block user")
        self.block_button.setProperty("blocked", blocked)
        self.block_button.style().unpolish(self.block_button)
        self.block_button.style().polish(self.block_button)

    # ------------------------------------------------------------ unsaved changes
    def values(self):
        """What the open card shows now, with the field names of Firestore."""
        return {
            "first_name": self.first_name_input.text().strip(),
            "last_name": self.last_name_input.text().strip(),
            "role": "admin" if self.role_switch.isChecked() else "user",
            "photo": self.photo,
        }

    def discard(self):
        """Forget the unsaved changes: show the saved values again."""
        self.banner.hide()
        self.photo = self.user.get("photo") or None
        self.first_name_input.setText(self.user.get("first_name", ""))
        self.last_name_input.setText(self.user.get("last_name", ""))
        self.role_switch.setChecked(self.user.get("role") == "admin")
        self.saved = self.values()
        self._show_user()
        self._show_block_button()
        self._on_edited()

    def has_unsaved_changes(self):
        return bool(self.property("open")) and self.values() != self.saved

    def _on_edited(self, *_):
        self.save_button.setEnabled(self.values() != self.saved)
        self.photo_button.setEnabled(bool(self.photo))

    def _on_enter(self):
        if self.save_button.isEnabled():
            self.save()

    def _on_delete_photo(self):
        self.photo = None
        self.avatar.show_user({**self.user, "photo": None})
        self._on_edited()

    def _on_role_clicked(self, make_admin):
        """Ask before the switch moves to a new role. Back to the saved role: nothing to ask."""
        if self.values()["role"] == self.saved["role"]:
            return
        self.role_switch.setChecked(not make_admin)      # stays where it was until the answer

        def move(_):
            self.role_switch.setChecked(make_admin)

        if make_admin:
            ConfirmOverlay.ask(self, f"Make {self.name} an admin?",
                               f"{self.email} will be able to change the exercises and all the users, "
                               "after you click Save.",
                               "Make admin", on_confirm=move, confirm_style="PrimaryButton")
        else:
            ConfirmOverlay.ask(self, f"Remove {self.name} from the admins?",
                               f"{self.email} will not see the Admin page any more, after you click Save.",
                               "Remove admin", on_confirm=move)

    # ------------------------------------------------------------ save
    def save(self, then=None):
        """Send the changes to Firestore; on success close the card and run `then`."""
        changes = {name: value for name, value in self.values().items() if value != self.saved[name]}
        fields = {"first_name": self.first_name_input, "last_name": self.last_name_input}
        empty = [field for name, field in fields.items() if changes.get(name) == ""]
        for field in empty:
            self._set_invalid(field, True)
        if empty:
            show_banner(self.banner, "Please fill in the red boxes.", "error")
            return

        self._run(self.save_button, "Saving…", lambda uid, token: update_user(uid, token, changes),
                  lambda: self._on_saved(changes, then))

    def _on_saved(self, changes, then):
        target = f"{self.name} ({self.email})"            # the name before the change
        if "role" in changes:
            admin_log.record("made an admin" if changes["role"] == "admin" else "removed from the admins", target)
        if "first_name" in changes or "last_name" in changes:
            new_name = " ".join(changes.get(part, self.user.get(part, "")) for part in ("first_name", "last_name"))
            admin_log.record(f"renamed to {new_name.strip()}", target)
        if "photo" in changes:
            admin_log.record("deleted the picture of", target)
        self.user.update(changes)
        self.discard()                       # the new values are the saved ones now
        self.close_requested.emit()
        self.changed.emit(self, f"{self.name} was saved.")
        if then:
            then()

    # ------------------------------------------------------------ block / delete
    def _on_block(self):
        blocked = not self.user.get("blocked")

        def send(_):
            self._run(self.block_button, "Saving…", lambda uid, token: update_user(uid, token, {"blocked": blocked}),
                      lambda: self._on_blocked(blocked))

        if blocked:
            ConfirmOverlay.ask(self, f"Block {self.name}?",
                               f"{self.email} can't use the account until you unblock it. All the data is kept.",
                               "Block user", on_confirm=send)
        else:
            ConfirmOverlay.ask(self, f"Unblock {self.name}?", f"{self.email} can use the account again.",
                               "Unblock user", on_confirm=send, confirm_style="PrimaryButton")

    def _on_blocked(self, blocked):
        admin_log.record("blocked" if blocked else "unblocked", f"{self.name} ({self.email})")
        self.user["blocked"] = blocked
        self.blocked_tag.setVisible(blocked)
        self._show_block_button()            # the other changes stay in the fields until Save
        self.changed.emit(self, f"{self.name} was {'blocked' if blocked else 'unblocked'}.")

    def _on_reset_password(self):
        ConfirmOverlay.ask(
            self, f"Send {self.name} a password reset email?",
            f"{self.email} will get a link to choose a new password. "
            "The current password keeps working until it is changed.",
            "Send email", confirm_style="PrimaryButton",
            on_confirm=lambda _: self._run(self.reset_button, "Sending…",
                                           lambda uid, token: send_password_reset_email(self.email),
                                           self._on_reset_sent))

    def _on_reset_sent(self):
        admin_log.record("sent a password reset email to", f"{self.name} ({self.email})")
        self.notice.emit(f"We sent a password reset link to {self.email}.")

    def _on_delete(self):
        ConfirmOverlay.ask(
            self, f"Delete {self.name}'s account?",
            f"This permanently deletes {self.email} and all the data of this user. It cannot be undone.",
            "Delete account",
            on_confirm=lambda _: self._run(self.delete_button, "Deleting…",
                                           lambda uid, token: delete_user(uid, token, by_admin=True),
                                           self._on_deleted))

    def _on_deleted(self):
        admin_log.record("deleted the account of", f"{self.name} ({self.email})")
        self.deleted.emit(self)

    # ------------------------------------------------------------ helpers
    def _run(self, button, busy_text, task, on_success):
        """Run task(uid, token) in the background; the card is locked meanwhile."""
        self.banner.hide()
        self.setEnabled(False)
        self.busy_button, self.normal_text = button, button.text()
        button.setText(busy_text)
        self.after_task = on_success
        uid, token = self.user["uid"], session.id_token
        self.worker = BackgroundTask(lambda: task(uid, token))
        self.worker.succeeded.connect(self._on_task_succeeded)   # methods, not lambdas: Qt skips them
        self.worker.failed.connect(self._on_task_failed)         # if the list was read again meanwhile
        self.worker.start()

    def _on_task_succeeded(self, _):
        self._unlock()
        self.after_task()

    def _on_task_failed(self, message):
        self._unlock()
        show_banner(self.banner, message, "error")

    def _unlock(self):
        self.setEnabled(True)
        self.busy_button.setText(self.normal_text)

    @staticmethod
    def _set_invalid(field, invalid):
        field.setProperty("invalid", invalid)
        field.style().unpolish(field)
        field.style().polish(field)
