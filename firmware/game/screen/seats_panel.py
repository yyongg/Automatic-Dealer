"""The row of players along the top: chips, dealer button, who folded and whose turn it is."""
import tkinter as tk

from game.screen.style import BACKGROUND, FADED, GOLD, SEAT, TEXT

COLUMNS = 4


class SeatsPanel(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BACKGROUND)
        self._labels = []
        self.grid_columnconfigure(tuple(range(COLUMNS)), weight=1, uniform="seat")

    def refresh(self, table, betting: bool):
        if len(self._labels) != len(table.players):
            self._create_labels(len(table.players))
        for seat, (player, label) in enumerate(zip(table.players, self._labels)):
            acting = betting and seat == table.turn
            button = " (D)" if seat == table.dealer else ""
            folded = " FOLD" if player.folded and player.stack else " OUT" if player.folded else ""
            label.configure(text=f"{player.name}{button}  {player.stack}{folded}",
                            bg=GOLD if acting else SEAT,
                            fg=BACKGROUND if acting else FADED if player.folded else TEXT)

    def _create_labels(self, count):
        for label in self._labels:
            label.destroy()
        self._labels = [tk.Label(self, font=("Sans", 13, "bold"), pady=4) for _ in range(count)]
        for seat, label in enumerate(self._labels):
            label.grid(row=seat // COLUMNS, column=seat % COLUMNS, sticky="ew", padx=2, pady=2)
