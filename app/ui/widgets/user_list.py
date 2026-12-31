"""
UserList - all the users, one under the other (the Users part of the Admin page):

    [ 12 users ] [ 2 new this week ] [ 2 admins ] [ 1 blocked ]      (counts of all the users)
    [Search by name or email]

A click on a tile shows only those users ("users" = everyone); the selected tile is outlined.
    (photo)  Dana Levi                                          [Admin]
             dana@example.com

    users = UserList()
    users.load()        # read the users (see CardList) - only admins can

A click on a card opens it (see UserCard); only one is open at a time.
"""

from datetime import datetime, timedelta, timezone

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from app.services.database_service import get_users
from app.services.session import session
from app.ui import styles
from app.ui.widgets.card_list import CardList
from app.ui.widgets.confirm_overlay import ConfirmOverlay
from app.ui.widgets.section import show_banner
from app.ui.widgets.user_card import UserCard


class UserList(CardList):
    own_profile_changed = pyqtSignal(dict)   # the admin edited their own card -> their new profile

    def __init__(self):
        self.open_card = None                # the card that is open now
        self.rows = QVBoxLayout()
        self.rows.setSpacing(10)
        self.filter = "users"                # the selected tile
        super().__init__(lambda: get_users(session.id_token), None, "user", self.rows)
        self.search_box = QLineEdit(placeholderText="Search by name or email")
        self.search_box.setFixedWidth(270)
        self.search_box.textChanged.connect(lambda _: self._refresh())
        self.search_icon = self.search_box.addAction(styles.load_icon("search", styles.theme.colors["ICON"]),
                                                     QLineEdit.LeadingPosition)
        self.top_row.addWidget(self.search_box)
        self.top_row.addStretch()
        self.banner = QLabel(objectName="Banner", wordWrap=True, textFormat=Qt.PlainText)   # "... was saved."
        self.banner.hide()
        self.layout().insertWidget(2, self.banner)
        self.layout().insertLayout(0, self._build_summary())
        self.layout().insertSpacing(1, 18)
        styles.theme.changed.connect(self._update_icon)

    def _build_summary(self):
        """Four tiles: how many users, new this week, admins, blocked. A click = the filter."""
        self.summary = {}                    # name -> (tile, number label, text label)
        row = QHBoxLayout()
        row.setSpacing(12)
        for name in ("users", "new", "admins", "blocked"):
            tile = QPushButton(objectName="StatTile")
            tile.setCursor(Qt.PointingHandCursor)
            tile.setFixedHeight(72)
            tile.clicked.connect(lambda _, n=name: self._select_filter(n))
            number = QLabel("–", objectName="StatValue", alignment=Qt.AlignCenter)
            text = QLabel("", objectName="StatLabel", alignment=Qt.AlignCenter)
            column = QVBoxLayout(tile)
            column.setContentsMargins(16, 10, 16, 10)
            column.setSpacing(0)
            column.addWidget(number)
            column.addWidget(text)
            for label in (number, text):     # a click on the texts = a click on the tile
                label.setAttribute(Qt.WA_TransparentForMouseEvents)
            row.addWidget(tile, 1)
            self.summary[name] = (tile, number, text)
        self._select_filter("users")
        return row

    def _select_filter(self, name):
        self.filter = name
        for tile_name, (tile, _, _) in self.summary.items():
            tile.setProperty("active", tile_name == name)
            tile.style().unpolish(tile)      # re-apply the style for the new "active" value
            tile.style().polish(tile)
        self._refresh()

    def _update_summary(self):
        """Count all the users (not only the ones the filter shows)."""
        week_ago = self._week_ago()
        users = [card.user for card in self.cards]
        counts = {
            "users": (len(users), "user", "users"),
            "new": (sum(1 for user in users if self._joined_after(user, week_ago)),
                    "new this week", "new this week"),
            "admins": (sum(1 for user in users if user.get("role") == "admin"), "admin", "admins"),
            "blocked": (sum(1 for user in users if user.get("blocked")), "blocked", "blocked"),
        }
        for name, (count, one, many) in counts.items():
            _, number, text = self.summary[name]
            number.setText(str(count))
            text.setText(one if count == 1 else many)

    @staticmethod
    def _week_ago():
        return datetime.now(timezone.utc) - timedelta(days=7)

    @staticmethod
    def _joined_after(user, moment):
        created_at = user.get("created_at")  # e.g. "2026-11-12T10:20:30Z"
        return bool(created_at) and datetime.fromisoformat(created_at) >= moment

    def _update_icon(self, _theme_name):
        self.search_icon.setIcon(styles.load_icon("search", styles.theme.colors["ICON"]))

    def _new_card(self, user):
        card = UserCard(user)
        card.clicked.connect(self._on_card_clicked)
        card.close_requested.connect(lambda: self._open(None))
        card.changed.connect(self._on_card_changed)
        card.deleted.connect(self._on_card_deleted)
        self.rows.addWidget(card)
        return card

    def _show_cards(self, users):
        self.open_card = None                # the old cards are removed
        self.banner.hide()
        super()._show_cards(users)

    # ------------------------------------------------------------ the open card
    def _on_card_clicked(self, card):
        card_to_open = None if card is self.open_card else card
        if self.has_unsaved_changes():
            ConfirmOverlay.ask_save(self, lambda: self._open(card_to_open))
        else:
            self._open(card_to_open)

    def _open(self, card):
        """Close the open card and open this one (None -> only close)."""
        self.banner.hide()
        if self.open_card:
            self.open_card.set_open(False)
        self.open_card = card
        if card:
            card.set_open(True)
            QTimer.singleShot(0, self._scroll_to_open_card)      # after Qt gave the card its new height

    def _scroll_to_open_card(self):
        if self.open_card:
            self.scroll.ensureWidgetVisible(self.open_card, 0, 0)

    def _on_card_changed(self, card, message):
        self._refresh()                      # e.g. not an admin any more -> not in "Admins"
        show_banner(self.banner, message, "success")
        if card.is_me:
            self.own_profile_changed.emit(card.user)

    def _on_card_deleted(self, card):
        self._open(None)
        self.cards.remove(card)
        card.hide()
        card.deleteLater()
        self._refresh()
        show_banner(self.banner, f"{card.name} was deleted.", "success")

    # the main window asks these before the Admin page is closed (see leave_page_then)
    def has_unsaved_changes(self):
        return self.open_card is not None and self.open_card.has_unsaved_changes()

    def save(self, then=None):
        self.open_card.save(then)

    def discard(self):
        if self.open_card:
            self.open_card.discard()

    # ------------------------------------------------------------ search and filter
    def _refresh(self):
        """Show only the users that match the filter and the search."""
        if not self.loaded:
            return
        self._update_summary()
        visible = [card for card in self.cards if self._matches(card)]
        for card in self.cards:
            card.setVisible(card in visible)
        self.scroll.setVisible(bool(visible))
        self.message.show_text("No users found.")
        self.message.setVisible(not visible)

    def _matches(self, card):
        if self.filter == "new" and not self._joined_after(card.user, self._week_ago()):
            return False
        if self.filter == "admins" and card.user.get("role") != "admin":
            return False
        if self.filter == "blocked" and not card.user.get("blocked"):
            return False
        return self.search_box.text().strip().lower() in f"{card.name} {card.email}".lower()
