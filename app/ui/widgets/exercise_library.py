"""
ExerciseLibrary - the exercises as cards, with filters by group. It is used by the
Exercises page (visible exercises only) and by the Admin page (all of them).

    [All] [Neck] [Shoulders & back] ...                 13 exercises
    [card] [card] [card]
    [card] [card] ...

    library = ExerciseLibrary(get_exercises)
    library.exercise_selected.connect(...)   # a card was clicked (sends the exercise)
    library.load()                           # read the exercises (see CardList)

make_card: a function that builds the card of one exercise (default: a normal ExerciseCard).
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QGridLayout

from app.services.exercises_data import GROUPS
from app.ui.widgets.card_list import CardList
from app.ui.widgets.exercise_card import ExerciseCard

CARD_WIDTH = 250          # the same as ExerciseCard's width
SPACING = 16              # space between the cards


class ExerciseLibrary(CardList):
    exercise_selected = pyqtSignal(dict)     # a card was clicked -> open this exercise

    def __init__(self, get_exercises, make_card=ExerciseCard):
        self.grid = QGridLayout()
        self.grid.setSpacing(SPACING)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        super().__init__(get_exercises, list(GROUPS.items()), "exercise", self.grid)
        self.make_card = make_card
        self.columns = 0

    def _new_card(self, exercise):
        card = self.make_card(exercise)
        card.clicked.connect(self.exercise_selected.emit)
        return card

    def replace_exercise(self, exercise):
        """This exercise was edited -> a new card in the same place."""
        for i, card in enumerate(self.cards):
            if card.exercise["id"] == exercise["id"]:
                self.cards[i] = self._new_card(exercise)
                card.hide()
                card.deleteLater()
        self._refresh()

    # ------------------------------------------------------------ filter + grid
    def _refresh(self):
        """Other cards or another filter -> fill the grid again."""
        self.columns = 0
        self._layout_cards()

    def _layout_cards(self):
        """Put the cards of the active group in the grid - as many columns as fit."""
        width = self.scroll.viewport().width() - 12
        columns = max(1, (width + SPACING) // (CARD_WIDTH + SPACING))
        if columns == self.columns:
            return
        self.columns = columns

        while self.grid.count():                   # empty the grid (the cards themselves stay)
            self.grid.takeAt(0)
        group = self.chips.value
        visible = [card for card in self.cards if group in ("all", card.exercise["group"])]
        for i, card in enumerate(visible):
            self.grid.addWidget(card, i // columns, i % columns, Qt.AlignTop)
        for card in self.cards:                    # only now: a card shown before it is in the grid opens its own window
            card.setVisible(card in visible)
        self._show_count(len(visible))

    def resizeEvent(self, event):
        """The window changed size -> maybe more / fewer columns fit."""
        super().resizeEvent(event)
        if self.cards:
            self._layout_cards()
