"""The buttons along the bottom, including STOP."""
import tkinter as tk
from collections.abc import Callable

from game.screen.style import BACKGROUND, BUTTON, GOLD, STOP


class ButtonsPanel(tk.Frame):
    def __init__(self, parent, on_button: Callable[[str], None], on_stop: Callable[[], None]):
        super().__init__(parent, bg=BACKGROUND)
        self.grid_columnconfigure(tuple(range(5)), weight=1, uniform="button")
        for column, name in enumerate(("left", "right", "ok", "back")):
            self._add(column, name.upper(), BUTTON, lambda name=name: on_button(name))
        self._add(4, "STOP", STOP, on_stop)

    def _add(self, column, text, colour, command):
        tk.Button(self, text=text, command=command, font=("Sans", 14, "bold"), bg=colour, fg="white",
                  activebackground=GOLD, pady=5, takefocus=False).grid(row=0, column=column, sticky="ew", padx=2)
