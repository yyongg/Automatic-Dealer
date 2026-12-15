"""Boxes for typing the players' names, shown while choosing players."""
import tkinter as tk

from game.loop.game_loop import MAX_PLAYERS, PlayerSetup
from game.screen.style import BACKGROUND, TEXT


class NamesPanel(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BACKGROUND)
        self._setup = PlayerSetup()
        self._names = [tk.StringVar() for _ in range(MAX_PLAYERS)]
        self._rows = []
        for seat, name in enumerate(self._names):
            row = tk.Frame(self, bg=BACKGROUND)
            tk.Label(row, text=f"Player {seat + 1}", width=9, bg=BACKGROUND, fg=TEXT,
                     font=("Sans", 12)).pack(side="left")
            tk.Entry(row, textvariable=name, font=("Sans", 12)).pack(side="left", fill="x", expand=True)
            name.trace_add("write", lambda *_, seat=seat: self._save(seat))
            self._rows.append(row)
        self.grid_columnconfigure((0, 1), weight=1)

    def refresh(self, setup: PlayerSetup):
        self._setup = setup
        for seat, row in enumerate(self._rows):
            if seat < setup.count:
                row.grid(row=seat // 2, column=seat % 2, sticky="ew", padx=8, pady=2)
            else:
                row.grid_remove()

    def _save(self, seat):
        self._setup.names[seat] = self._names[seat].get()
