"""
Sidebar - floating glass icon bar on the left of the app (after login).

Top: the Profile button (the user's photo, or the Profile icon if there is no photo),
     then one icon per page (tooltip on hover, the active page is highlighted).
     The Admin button is under the pages and only admins see it (set_admin).
Bottom: theme switch (sun / moon - guests only; signed-in users choose it in Settings) and Log out.
Pages that are not built yet show "coming soon" in their tooltip and do nothing.

Guest mode (set_guest(True)): only the pages in GUEST_PAGES can be opened. The
others stay visible but dimmed ("locked"); clicking one shows "Create an account
to use this". The Log out button becomes "Sign in" (back to the Login screen).
"""

from PyQt5.QtCore import QPoint, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QFrame, QPushButton, QToolTip, QVBoxLayout

from app.ui import styles
from app.ui.widgets.photo import round_photo

# (page name, Lucide icon file, tooltip, is the page built yet?)
PROFILE = ("profile", "user", "Profile", True)     # at the top of the sidebar
PAGES = [
    ("monitor", "video", "Monitor", True),
    ("dashboard", "layout-dashboard", "Dashboard", False),
    ("settings", "settings", "Settings", True),
    ("help", "circle-question-mark", "Help", True),
]
ADMIN = ("admin", "shield-check", "Admin", True)    # under the pages, only admins see it
GUEST_PAGES = {"monitor", "help", "exercises", "exercise_player"}   # the only pages a guest can open (main.py checks this too)

PHOTO_ICON_SIZE = 30                # the user's photo on the Profile button (the icons are 22)


class Sidebar(QFrame):
    page_selected = pyqtSignal(str)    # sends the page name, e.g. "monitor"
    logout_requested = pyqtSignal()    # "Log out" (signed in) or "Sign in" (guest)

    def __init__(self):
        super().__init__(objectName="GlassPanel")
        self.setFixedWidth(76)
        self.active_page = "monitor"
        self.guest = False
        self.photo = ""                # the user's photo (Base64) -> shown instead of the Profile icon
        self.buttons = {}              # page name -> (button, icon, label, ready)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 18, 14, 18)
        layout.setSpacing(8)

        for name, icon, label, ready in [PROFILE] + PAGES + [ADMIN]:
            button = self._add_button(layout, "")
            button.clicked.connect(lambda _, n=name: self._on_page_clicked(n))
            self.buttons[name] = (button, icon, label, ready)
            if name == "profile":
                layout.addSpacing(22)   # gap between the Profile (top) and the pages
        self.set_admin(False)           # hidden until an admin signs in

        layout.addStretch()
        self.theme_button = self._add_button(layout, "")
        self.theme_button.clicked.connect(styles.theme.toggle)
        self.logout_button = self._add_button(layout, "")
        self.logout_button.clicked.connect(self.logout_requested.emit)

        styles.theme.changed.connect(lambda _: self._refresh())
        self._refresh()

    def _add_button(self, layout, tooltip):
        button = QPushButton(objectName="SidebarButton", toolTip=tooltip)
        button.setFixedSize(48, 48)
        button.setIconSize(QSize(22, 22))
        button.setCursor(Qt.PointingHandCursor)
        layout.addWidget(button, 0, Qt.AlignHCenter)
        return button

    def set_guest(self, guest):
        """Switch between the signed-in look and the guest look (locked pages, "Sign in", theme switch)."""
        self.guest = guest
        self.theme_button.setVisible(guest)     # signed in -> the theme is chosen in Settings
        self._refresh()

    def set_admin(self, admin):
        """Show the Admin button (admins) or hide it (everyone else)."""
        self.buttons["admin"][0].setVisible(admin)

    def set_photo(self, photo):
        """Show the user's photo instead of the Profile icon ("" -> the normal icon)."""
        self.photo = photo or ""
        self._refresh()

    def _is_locked(self, name):
        return self.guest and name not in GUEST_PAGES

    def _on_page_clicked(self, name):
        button, _, label, ready = self.buttons[name]
        if self._is_locked(name):
            # show the message right away next to the icon (not only on hover)
            QToolTip.showText(button.mapToGlobal(QPoint(button.width() + 4, 12)),
                              button.toolTip(), button)
        elif ready:
            self.select_page(name)

    def select_page(self, name):
        self.mark_active(name)
        self.page_selected.emit(name)

    def mark_active(self, name):
        """Highlight a page's icon without opening the page."""
        self.active_page = name
        self._refresh()

    def _refresh(self):
        """Redraw icons in the current theme's colors and highlight the active page."""
        colors = styles.theme.colors
        for name, (button, icon, label, ready) in self.buttons.items():
            active = name == self.active_page
            if self._is_locked(name):
                tooltip, color = f"{label}: create an account to use this", colors["DISABLED_TEXT"]
            else:
                tooltip = label if ready else f"{label} (coming soon)"
                color = colors["ICON_ACTIVE"] if active else colors["ICON"]
            button.setToolTip(tooltip)
            button.setProperty("active", active)
            button.style().unpolish(button)
            button.style().polish(button)
            if name == "profile" and self.photo and not self.guest:     # the photo instead of the icon
                button.setIconSize(QSize(PHOTO_ICON_SIZE, PHOTO_ICON_SIZE))
                button.setIcon(QIcon(round_photo(self.photo, PHOTO_ICON_SIZE, button.devicePixelRatioF())))
            else:
                button.setIconSize(QSize(22, 22))
                button.setIcon(styles.load_icon(icon, color))

        dark = styles.theme.name == "dark"   # the icon shows the theme you will switch TO
        self.theme_button.setIcon(styles.load_icon("sun" if dark else "moon", colors["ICON"]))
        self.theme_button.setToolTip("Light mode" if dark else "Dark mode")
        if self.guest:
            self.logout_button.setIcon(styles.load_icon("log-in", colors["ICON"]))
            self.logout_button.setToolTip("Sign in or create an account")
        else:
            self.logout_button.setIcon(styles.load_icon("log-out", colors["ICON"]))
            self.logout_button.setToolTip("Log out")