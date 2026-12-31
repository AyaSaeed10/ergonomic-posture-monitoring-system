"""
Saved emails - the emails that logged in on this computer, offered in a list under the Email box.

Only the email is saved (never a password), in the same place as the theme and the camera.
Typing shows the saved emails that match; clicking the empty box shows all of them.
Each email has an x on the right: click it to remove that email from this computer.

    self.email_history = email_history.EmailHistory(self.email_input)   # attach to the Email box
    email_history.add("dana@example.com")                               # after a successful login
"""

from PyQt5.QtCore import QEvent, QRect, QSettings, QStringListModel, Qt
from PyQt5.QtWidgets import QCompleter, QListView, QStyledItemDelegate

from app.ui import styles

KEY = "login/emails"
MAX_EMAILS = 5
X_SIZE = 16          # size of the x icon
X_MARGIN = 10        # space between the x and the right edge
ROW_HEIGHT = 36


def saved_emails():
    return list(QSettings("ErgoMon", "UserApp").value(KEY, []) or [])


def _save(emails):
    QSettings("ErgoMon", "UserApp").setValue(KEY, emails)


def add(email):
    """Put this email first in the list (newest first, at most MAX_EMAILS)."""
    emails = [email] + [e for e in saved_emails() if e.lower() != email.lower()]
    _save(emails[:MAX_EMAILS])


def remove(email):
    _save([e for e in saved_emails() if e != email])


def _x_rect(row_rect):
    return QRect(row_rect.right() - X_MARGIN - X_SIZE, row_rect.center().y() - X_SIZE // 2, X_SIZE, X_SIZE)


class _Delegate(QStyledItemDelegate):
    """Draws each email as usual, plus the x on the right."""
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        icon = styles.load_icon("x", styles.theme.colors["MUTED"], X_SIZE)
        icon.paint(painter, _x_rect(option.rect))

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(ROW_HEIGHT)
        return size


class EmailHistory(QCompleter):
    def __init__(self, field):
        super().__init__(field)
        self.field = field
        self.emails = QStringListModel(saved_emails(), self)
        self.setModel(self.emails)
        self.setCaseSensitivity(Qt.CaseInsensitive)
        self.setFilterMode(Qt.MatchContains)
        self.setCompletionMode(QCompleter.PopupCompletion)

        self.list = QListView(objectName="EmailList")
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # at most MAX_EMAILS rows
        self.setPopup(self.list)
        self.list.setItemDelegate(_Delegate(self.list))   # after setPopup (it sets its own)
        self.list.viewport().installEventFilter(self)  # clicks on the x
        field.installEventFilter(self)                 # a click on the empty box shows all emails
        field.setCompleter(self)

    def eventFilter(self, watched, event):
        if not hasattr(self, "list"):                  # still being built
            return super().eventFilter(watched, event)
        if watched is self.list.viewport() and event.type() == QEvent.MouseButtonPress:
            index = self.list.indexAt(event.pos())
            if index.isValid() and _x_rect(self.list.visualRect(index)).contains(event.pos()):
                remove(index.data())
                self.reload()
                return True                             # don't pick the email
        if watched is self.field and event.type() == QEvent.MouseButtonRelease and not self.field.text():
            self.show_all()
        return super().eventFilter(watched, event)

    def reload(self):
        """Read the saved emails again (after a login or a removal)."""
        self.emails.setStringList(saved_emails())
        if self.list.isVisible():
            if self.emails.rowCount():
                self.complete()
            else:
                self.list.hide()

    def show_all(self):
        if self.emails.rowCount():
            self.setCompletionPrefix("")
            self.complete()
