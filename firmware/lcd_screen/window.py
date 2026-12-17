"""The dealer's touchscreen window. It shows what the game loop says and passes on every press.

The game loop (firmware/game/loop/game_loop.py) decides what happens next and sends the machine one
command at a time: home, find each seat, shuffle, transfer the deck, deal, eject the rest. It sends
nothing else until the machine reports that command Done (or a Fault), and presses that arrive
meanwhile only get "Please wait for the machine". So this window never blocks: every TICK_MS it
asks the loop for news and redraws.

Started by lcd.py, which also connects the machine, the pucks and any GPIO buttons.
"""
import tkinter as tk
from collections.abc import Callable, Iterable
from queue import Empty, SimpleQueue

from game.loop.game_loop import MAX_PLAYERS, GameLoop
from game.loop.phases import Phase
from game.loop.view import describe

BACKGROUND, PANEL, BUTTON, SEAT = "#101b19", "#203a32", "#35544b", "#2b4640"
TEXT, FADED, GOLD, WARNING, STOP_RED = "#f3f6f0", "#aabbb4", "#f4cb73", "#ffb4a8", "#b3261e"

TICK_MS = 20
KEYS = {"Left": "left", "Right": "right", "Return": "ok", "BackSpace": "back"}
SEAT_COLUMNS = 4
ACTING_MODES = ("play", "amount", "confirm_fold")  # table modes in which the highlighted seat must act

# The phases in which the machine is moving. Puck and screen presses wait until it is done.
MOVING = {Phase.HOME, Phase.SHUFFLE, Phase.TRANSFER, Phase.DEAL_HOLE, Phase.DEAL_BOARD, Phase.COLLECT}
MOVING_HELP = "The machine is moving: presses wait until it is done.  STOP halts it."

# Off the betting screens the loop treats puck CALL, RAISE and FOLD as OK, RIGHT and LEFT.
PUCK_HELP = {
    Phase.PLAYERS: "Any puck: RAISE / FOLD change the player count, CALL starts",
    Phase.LOAD: "Any puck: CALL shuffles",
    Phase.GAME_OVER: "Any puck: CALL starts a new game",
}


class DealerWindow:
    def __init__(self, loop: GameLoop, fullscreen: bool = False, notes: Iterable[str] = (),
                 polls: Iterable[Callable[[], None]] = (), buttons: SimpleQueue | None = None):
        """notes: lines shown at the bottom, such as "Simulated machine".
        polls: called every tick (two-button GPIO mode); buttons: queued left/right/ok/back presses."""
        self._loop = loop
        self._polls = list(polls)
        self._buttons = buttons or SimpleQueue()

        self.root = tk.Tk()
        self.root.title("The House")
        self.root.geometry("800x480")
        self.root.attributes("-fullscreen", fullscreen)
        self.root.configure(bg=BACKGROUND, padx=16, pady=12)
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        self._seat_bar = tk.Frame(self.root, bg=BACKGROUND)
        self._seat_labels: list[tk.Label] = []
        for column in range(SEAT_COLUMNS):
            self._seat_bar.grid_columnconfigure(column, weight=1, uniform="seat")

        display = tk.Frame(self.root, bg=PANEL, padx=10, pady=8)
        display.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        display.grid_columnconfigure(0, weight=1)
        self._rows = []
        for row, size in enumerate((22, 30, 15, 19)):
            display.grid_rowconfigure(row, weight=1)
            label = tk.Label(display, bg=PANEL, fg=GOLD if row in (0, 3) else TEXT, wraplength=740,
                             font=("Sans", size, "normal" if row == 2 else "bold"))
            label.grid(row=row, column=0, sticky="nsew")
            self._rows.append(label)
        self._names = self._names_panel(display)

        controls = tk.Frame(self.root, bg=BACKGROUND)
        controls.grid(row=2, column=0, sticky="ew")
        for column, name in enumerate(("left", "right", "ok", "back")):
            self._add_button(controls, column, name.upper(), BUTTON, lambda name=name: loop.on_button(name))
        self._add_button(controls, 4, "STOP", STOP_RED, loop.on_stop)

        self._status = tk.Label(self.root, bg=BACKGROUND, font=("Sans", 13, "bold"), wraplength=760)
        self._status.grid(row=3, column=0, pady=(6, 0))
        notes = "\n".join(notes)
        if notes:
            tk.Label(self.root, text=notes, bg=BACKGROUND, fg=WARNING, font=("Sans", 11)).grid(row=4, column=0)

        for key, button in KEYS.items():
            self.root.bind(f"<{key}>", lambda event, button=button: self._on_key(event, button))
        self.root.bind("<Escape>", lambda event: self.root.attributes("-fullscreen", False))

    def run(self):
        self._tick()
        self.root.mainloop()

    # Building

    def _add_button(self, parent, column, text, colour, command):
        parent.grid_columnconfigure(column, weight=1, uniform="button")
        tk.Button(parent, text=text, command=command, font=("Sans", 14, "bold"), bg=colour, fg="white",
                  activebackground=GOLD, activeforeground=BACKGROUND, pady=5, takefocus=False).grid(
                      row=0, column=column, sticky="ew", padx=2)

    def _names_panel(self, parent):
        """Name boxes for the players, shown while choosing players. Typing goes straight to the loop."""
        panel = tk.Frame(parent, bg=PANEL)
        panel.grid_columnconfigure((0, 1), weight=1)
        self._name_rows = []
        for seat in range(MAX_PLAYERS):
            row = tk.Frame(panel, bg=PANEL)
            tk.Label(row, text=f"Player {seat + 1}", width=9, anchor="w", bg=PANEL, fg=TEXT,
                     font=("Sans", 13)).pack(side="left")
            name = tk.StringVar(value=self._loop.setup.names[seat])
            name.trace_add("write", lambda *_, seat=seat, name=name: self._set_name(seat, name.get()))
            tk.Entry(row, textvariable=name, width=17, font=("Sans", 15)).pack(side="left", fill="x", expand=True)
            self._name_rows.append(row)
        return panel

    def _set_name(self, seat, name):
        self._loop.setup.names[seat] = name

    # Running

    def _on_key(self, event, button):
        # Left, right and backspace edit a name while typing one; Return still starts the game.
        if button != "ok" and isinstance(event.widget, tk.Entry):
            return None
        self._loop.on_button(button)
        return "break"

    def _tick(self):
        for poll in self._polls:
            poll()
        while True:
            try:
                self._loop.on_button(self._buttons.get_nowait())
            except Empty:
                break
        self._loop.tick()  # reads the machine's Done / Fault replies and the puck presses
        self.refresh()
        self.root.after(TICK_MS, self._tick)

    def refresh(self):
        loop = self._loop
        view = describe(loop)
        # On the betting screens the last line holds the table's buttons, then the puck help.
        buttons, _, table_help = view.buttons.partition("\n")
        for label, text in zip(self._rows, (view.title, view.main, view.detail, buttons)):
            label.configure(text=text)

        settled = not loop.fault and not loop.recovering
        if not settled:
            help_text = "" if loop.fault else MOVING_HELP
        elif loop.phase in MOVING:
            help_text = MOVING_HELP
        else:
            help_text = table_help or PUCK_HELP.get(loop.phase, "")
        self._status.configure(text=view.notice or help_text, fg=WARNING if view.notice else GOLD)

        if settled and loop.phase == Phase.PLAYERS:
            for seat, row in enumerate(self._name_rows):
                if seat < loop.setup.count:
                    row.grid(row=seat // 2, column=seat % 2, sticky="ew", padx=8, pady=3)
                else:
                    row.grid_remove()
            self._names.grid(row=4, column=0, sticky="ew")
        else:
            self._names.grid_remove()

        if loop.table and loop.phase != Phase.PLAYERS:
            self._refresh_seats(betting=settled and loop.phase == Phase.BET)
            self._seat_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        else:
            self._seat_bar.grid_remove()

    def _refresh_seats(self, betting):
        table = self._loop.table
        if len(self._seat_labels) != len(table.players):
            for label in self._seat_labels:
                label.destroy()
            self._seat_labels = [tk.Label(self._seat_bar, font=("Sans", 13, "bold"), padx=4, pady=4)
                                 for _ in table.players]
            for seat, label in enumerate(self._seat_labels):
                label.grid(row=seat // SEAT_COLUMNS, column=seat % SEAT_COLUMNS, sticky="ew", padx=2, pady=2)
        for seat, (player, label) in enumerate(zip(table.players, self._seat_labels)):
            acting = betting and seat == table.turn and table.mode in ACTING_MODES
            dealer = " (D)" if seat == table.dealer else ""
            status = " OUT" if player.folded and not player.stack else " FOLD" if player.folded else ""
            label.configure(text=f"{player.name}{dealer}  {player.stack}{status}",
                            bg=GOLD if acting else SEAT,
                            fg=BACKGROUND if acting else FADED if player.folded else TEXT)
