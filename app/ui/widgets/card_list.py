"""
CardList - a list that is read from Firestore and shown as cards, with filters.
It is the shared part of ExerciseLibrary and UserList:

    [All] [filter] [filter] ...                 13 exercises
    (the cards, in a scroll area)

    card_list.load()        # read the list (in the background)

Each of them only adds how a card is made (_new_card) and which cards are shown (_refresh).
filters=None -> no filter buttons and no count (UserList filters with its own tiles).
"""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from app.services.background_task import BackgroundTask
from app.ui.widgets.choice_chips import ChoiceChips
from app.ui.widgets.load_message import LoadMessage


class CardList(QWidget):
    def __init__(self, read_list, filters, item_name, cards_layout):
        """read_list: reads the list from Firestore; filters: list of (value, label);
        item_name: what one card is, for the texts ("exercise"); cards_layout: where the cards go."""
        super().__init__()
        self.read_list = read_list
        self.item_name = item_name
        self.cards = []           # one card per item
        self.loaded = False       # False -> load() is needed before the page is shown
        self.worker = None
        self._build_ui(filters, cards_layout)

    # ------------------------------------------------------------ layout
    def _build_ui(self, filters, cards_layout):
        self.top_row = QHBoxLayout()
        self.top_row.setSpacing(16)
        self.chips = self.count_label = None
        if filters is not None:
            self.chips = ChoiceChips([("all", "All")] + filters, selected="all")
            self.chips.changed.connect(lambda _: self._refresh())
            self.count_label = QLabel("", objectName="Hint")
            self.top_row.addWidget(self.chips, 1)
            self.top_row.addWidget(self.count_label)

        self.message = LoadMessage()         # while loading / after an error
        self.message.retry.connect(self.load)

        # the cards, in a scroll area
        page = QWidget(objectName="ExercisePage")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 12, 0)           # room for the scroll bar
        page_layout.addLayout(cards_layout)
        page_layout.addStretch()
        self.scroll = QScrollArea(objectName="ExerciseScroll")
        self.scroll.setWidget(page)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(self.top_row)
        layout.addSpacing(12)
        layout.addSpacing(16)                # UserList puts its message between these two
        layout.addWidget(self.message, 1)
        layout.addWidget(self.scroll, 1)

    # ------------------------------------------------------------ loading
    def load(self):
        """Read the list from Firestore in the background."""
        if self.worker and self.worker.isRunning():   # still loading
            return
        self.loaded = False
        self.scroll.hide()
        self.message.show_text(f"Loading {self.item_name}s…")
        self.worker = BackgroundTask(self.read_list)
        self.worker.succeeded.connect(self._show_cards)
        self.worker.failed.connect(self.message.show_error)
        self.worker.start()

    def _show_cards(self, items):
        for card in self.cards:                    # remove the old cards (after a reload)
            card.deleteLater()
        self.cards = [self._new_card(item) for item in items]
        self.loaded = True
        self.message.hide()
        self.scroll.show()
        self._refresh()

    def _show_count(self, count):
        if self.count_label:
            self.count_label.setText(f"{count} {self.item_name}{'s' if count != 1 else ''}")
