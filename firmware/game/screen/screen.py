"""The window. Shows what the game loop says and passes on presses; makes no decisions."""
import tkinter as tk

from game.loop.game_loop import GameLoop
from game.loop.phases import Phase
from game.loop.view import describe
from game.screen.buttons_panel import ButtonsPanel
from game.screen.names_panel import NamesPanel
from game.screen.seats_panel import SeatsPanel
from game.screen.style import BACKGROUND, GOLD, PANEL, TEXT, WARNING

TICK_MS = 20
KEYS = {"Left": "left", "Right": "right", "Return": "ok"}


class Screen:
    def __init__(self, loop: GameLoop, fullscreen: bool = False):
        self._loop = loop
        self.root = tk.Tk()
        self.root.title("The House")
        self.root.geometry("800x480")
        self.root.attributes("-fullscreen", fullscreen)
        self.root.configure(bg=BACKGROUND, padx=16, pady=12)
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        self._seats = SeatsPanel(self.root)
        display = tk.Frame(self.root, bg=PANEL)
        display.grid(row=1, column=0, sticky="nsew", pady=8)
        display.grid_columnconfigure(0, weight=1)
        self._title = self._add_line(display, 0, 20, GOLD)
        self._main = self._add_line(display, 1, 28, TEXT)
        self._detail = self._add_line(display, 2, 15, TEXT)
        self._names = NamesPanel(display)
        self._buttons = self._add_line(display, 4, 14, GOLD)
        self._notice = self._add_line(display, 5, 13, WARNING)
        ButtonsPanel(self.root, loop.on_button, loop.on_stop).grid(row=2, column=0, sticky="ew")

        for key, button in KEYS.items():
            self.root.bind(f"<{key}>", lambda event, button=button: self._on_key(event, button))
        self.root.bind("<Escape>", lambda event: self.root.attributes("-fullscreen", False))

    def run(self):
        self._tick()
        self.root.mainloop()

    def _add_line(self, parent, row, size, colour):
        label = tk.Label(parent, bg=PANEL, fg=colour, font=("Sans", size, "bold"), wraplength=740)
        label.grid(row=row, column=0, sticky="nsew")
        parent.grid_rowconfigure(row, weight=1)
        return label

    def _on_key(self, event, button):
        # Left and right move the cursor while typing a name.
        if button == "ok" or not isinstance(event.widget, tk.Entry):
            self._loop.on_button(button)

    def _tick(self):
        self._loop.tick()
        self.refresh()
        self.root.after(TICK_MS, self._tick)

    def refresh(self):
        view = describe(self._loop)
        for label, text in ((self._title, view.title), (self._main, view.main), (self._detail, view.detail),
                            (self._buttons, view.buttons), (self._notice, view.notice)):
            label.configure(text=text)

        if self._loop.phase == Phase.PLAYERS:
            self._names.refresh(self._loop.setup)
            self._names.grid(row=3, column=0, sticky="ew", padx=40)
        else:
            self._names.grid_remove()

        if self._loop.table:
            self._seats.refresh(self._loop.table, betting=self._loop.phase == Phase.BET)
            self._seats.grid(row=0, column=0, sticky="ew")
        else:
            self._seats.grid_remove()
