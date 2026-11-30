"""Raspberry Pi poker chip tracker with a four-button Tkinter UI."""

from dataclasses import dataclass


STARTING_STACK = 1000
BET_STEP = 10
STREETS = ("Preflop", "Flop", "Turn", "River")


@dataclass
class Player:
    name: str
    stack: int = STARTING_STACK
    bet: int = 0
    folded: bool = False


class PokerTable:
    def __init__(self, player_count=4, names=None):
        if not 2 <= player_count <= 8:
            raise ValueError("Use 2 to 8 players")
        if names is not None and len(names) != player_count:
            raise ValueError("Provide one name per player")
        self.players = [
            Player((names[i].strip() if names is not None else "") or f"P{i + 1}")
            for i in range(player_count)
        ]
        self.dealer = player_count - 1
        self.hand = 0
        self.new_hand()

    def new_hand(self):
        self.hand += 1
        self.pot = 0
        self.street = 0
        self.target = 0
        self.min_raise = BET_STEP
        self.choice = 0
        self.mode = "play"
        self.last = "New hand"
        for player in self.players:
            player.bet = 0
            player.folded = player.stack == 0
        self.dealer = self.next_seat(self.dealer, self.active)
        self.pending = set(self.active)
        self.turn = self.next_seat(self.dealer, self.pending)

    @property
    def active(self):
        return [i for i, player in enumerate(self.players) if not player.folded]

    def next_seat(self, start, seats):
        for offset in range(1, len(self.players) + 1):
            seat = (start + offset) % len(self.players)
            if seat in seats:
                return seat
        raise ValueError("No eligible seat")

    @property
    def due(self):
        return self.target - self.players[self.turn].bet

    @property
    def max_target(self):
        # Every active seat can match this amount, so the draft uses one pot.
        return min(self.players[i].stack + self.players[i].bet for i in self.active)

    def actions(self):
        options = ["Call" if self.due else "Check"]
        if self.max_target >= self.target + self.min_raise:
            options.append("Raise" if self.target else "Bet")
        return options + ["Fold", "Stacks"]

    def commit(self, seat, amount):
        player = self.players[seat]
        player.stack -= amount
        player.bet += amount
        self.pot += amount

    def advance(self):
        if len(self.active) == 1:
            self.award(self.active[0])
            return
        if self.pending:
            self.turn = self.next_seat(self.turn, self.pending)
            return
        if self.street == len(STREETS) - 1 or sum(
            self.players[i].stack > 0 for i in self.active
        ) < 2:
            self.mode = "winner"
            self.choice = 0
            return
        self.street += 1
        self.target = 0
        self.min_raise = BET_STEP
        for player in self.players:
            player.bet = 0
        self.pending = {i for i in self.active if self.players[i].stack}
        self.turn = self.next_seat(self.dealer, self.pending)

    def award(self, seat):
        player = self.players[seat]
        player.stack += self.pot
        self.last = f"{player.name} wins {self.pot}"
        self.pot = 0
        self.mode = "done"

    def press(self, button):
        if button not in ("left", "right", "ok", "back"):
            raise ValueError(f"Unknown button: {button}")
        step = {"left": -1, "right": 1}.get(button, 0)

        if self.mode == "stacks":
            if step:
                self.stack_page = (self.stack_page + step) % len(self.players)
            else:
                self.mode = self.return_mode
        elif self.mode == "done":
            if button == "ok" and sum(p.stack > 0 for p in self.players) >= 2:
                self.new_hand()
            elif button == "back":
                self.show_stacks()
        elif self.mode == "winner":
            if step:
                self.choice = (self.choice + step) % len(self.active)
            elif button == "ok":
                self.mode = "confirm_winner"
            else:
                self.show_stacks()
        elif self.mode == "confirm_winner":
            if button == "ok":
                self.award(self.active[self.choice])
            elif button == "back":
                self.mode = "winner"
        elif self.mode == "amount":
            if step:
                self.amount = min(
                    self.max_target,
                    max(self.target + self.min_raise, self.amount + step * BET_STEP),
                )
            elif button == "back":
                self.mode = "play"
            else:
                action = self.actions()[self.choice]
                self.commit(self.turn, self.amount - self.players[self.turn].bet)
                self.min_raise = self.amount - self.target
                self.target = self.amount
                self.last = f"{self.players[self.turn].name} {action} {self.target}"
                self.pending = {
                    i for i in self.active if i != self.turn and self.players[i].stack
                }
                self.mode = "play"
                self.choice = 0
                self.advance()
        elif self.mode == "confirm_fold":
            if button == "ok":
                self.finish_action("Fold")
            elif button == "back":
                self.mode = "play"
        elif step:
            self.choice = (self.choice + step) % len(self.actions())
        elif button == "back":
            self.show_stacks()
        else:
            action = self.actions()[self.choice]
            if action == "Stacks":
                self.show_stacks()
            elif action == "Fold":
                self.mode = "confirm_fold"
            elif action in ("Bet", "Raise"):
                self.amount = self.target + self.min_raise
                self.mode = "amount"
            else:
                self.finish_action(action)

    def show_stacks(self):
        self.return_mode = self.mode
        self.stack_page = self.turn
        self.mode = "stacks"

    def finish_action(self, action):
        player = self.players[self.turn]
        self.last = f"{player.name} {action}"
        if action == "Fold":
            player.folded = True
        elif action == "Call":
            self.last += f" {self.due}"
            self.commit(self.turn, self.due)
        self.pending.remove(self.turn)
        self.mode = "play"
        self.choice = 0
        self.advance()

    def lines(self):
        player = self.players[self.turn]
        header = f"{STREETS[self.street]:<7} Pot {self.pot}"
        if self.mode == "stacks":
            seat = self.players[self.stack_page]
            status = "Folded" if seat.folded else f"In round {seat.bet}"
            rows = (f"Stacks      Pot {self.pot}", f"{seat.name} Stack {seat.stack}",
                    status, "< > Seat    OK Back")
        elif self.mode == "done":
            can_continue = sum(p.stack > 0 for p in self.players) >= 2
            rows = (f"Hand {self.hand} complete", self.last,
                    "OK Next hand" if can_continue else "Game complete",
                    "Back Stacks")
        elif self.mode in ("winner", "confirm_winner"):
            winner = self.players[self.active[self.choice]]
            if self.mode == "winner":
                rows = (f"Showdown    Pot {self.pot}", f"Winner < {winner.name} >",
                        "Select winning seat", "OK Pick  Back Stacks")
            else:
                rows = ("Confirm winner", f"Award {self.pot} to {winner.name}?",
                        "", "OK Award   Back No")
        elif self.mode == "amount":
            action = self.actions()[self.choice]
            rows = (header, f"{player.name} {action} to {self.amount}",
                    f"Pay {self.amount - player.bet}  Max {self.max_target}",
                    "-/+  OK Set  Back")
        elif self.mode == "confirm_fold":
            rows = (header, f"Fold {player.name}?",
                    f"Stack {player.stack}", "OK Fold    Back No")
        else:
            action = self.actions()[self.choice]
            rows = (header, f"{player.name} S{player.stack} Call {self.due}",
                    self.last, f"< {action} >   OK")
        return rows


def bind_tap_and_hold(button, events, tap, hold, log=lambda message: None):
    from queue import Empty, SimpleQueue
    from time import monotonic

    presses = SimpleQueue()
    pressed_at = None
    released_at = None

    def on_press():
        presses.put(monotonic())
        log("raw press detected")

    def poll():
        nonlocal pressed_at, released_at
        try:
            while True:
                timestamp = presses.get_nowait()
                if pressed_at is None:
                    pressed_at = timestamp
        except Empty:
            pass

        if pressed_at is None:
            return
        if button.is_pressed:
            released_at = None
            return

        now = monotonic()
        if released_at is None:
            released_at = now
        elif now - released_at >= 0.04:
            duration = released_at - pressed_at
            action = hold if duration >= 0.6 else tap
            log(f"released after {duration:.2f}s; queued {action}")
            events.put(action)
            pressed_at = released_at = None

    button.when_pressed = on_press
    return poll



def bind_two_buttons_with_motor(button_a, button_b, events, start_pair, stop_pair,
                                log=lambda message: None):
    """Keep tap/hold UI actions, reserving simultaneous presses for Motor/Servo A."""
    from time import monotonic

    buttons = (button_a, button_b)
    tap_actions = ("right", "ok")
    hold_actions = ("left", "back")
    started_at = [None, None]
    released_at = [None, None]
    chord = False
    consumed = False

    def poll():
        nonlocal chord, consumed
        now = monotonic()
        pressed = [button.is_pressed for button in buttons]

        # Once both are down, the chord wins over either button's UI action.
        if all(pressed):
            if not chord:
                chord = True
                consumed = True
                log("both pressed: Motor A + Servo A ON")
                start_pair()
        elif chord:
            chord = False
            log("a button released: Motor A + Servo A OFF")
            stop_pair()

        # Ignore any residual button release after a two-button chord.
        if consumed:
            for i in range(2):
                if not pressed[i]:
                    started_at[i] = None
                    released_at[i] = None
            if not any(pressed):
                consumed = False
            return

        for i in range(2):
            if pressed[i]:
                if started_at[i] is None:
                    started_at[i] = now
                released_at[i] = None
            elif started_at[i] is not None:
                if released_at[i] is None:
                    released_at[i] = now
                elif now - released_at[i] >= 0.04:
                    duration = released_at[i] - started_at[i]
                    action = hold_actions[i] if duration >= 0.6 else tap_actions[i]
                    log(f"GPIO {17 if i == 0 else 27}: {duration:.2f}s -> {action}")
                    events.put(action)
                    started_at[i] = None
                    released_at[i] = None

    return poll


class MotorServoA:
    """Run the original Motor A and Servo A while BOTH physical buttons are down."""

    def __init__(self, log=lambda message: None):
        from gpiozero import Motor, Servo
        from threading import Event, Thread

        self.log = log
        self.motor = Motor(forward=23, backward=24, enable=13, pwm=True)
        self.servo = Servo(
            26,
            min_pulse_width=0.00085,
            max_pulse_width=0.00215,
            frame_width=0.02,
            initial_value=None,
        )
        self.active = Event()
        self.shutdown = Event()
        self.thread = Thread(target=self._sweep, daemon=True)
        self.thread.start()

    def start(self):
        if not self.active.is_set():
            self.motor.forward(1.0)
            self.active.set()
            self.log("Motor A + Servo A started")

    def stop(self):
        if self.active.is_set():
            self.active.clear()
            self.motor.stop()
            # Only the sweep thread manages the servo, avoiding GPIO races.
            self.log("Motor A + Servo A stopped")

    def _wait_while_active(self, seconds):
        from time import monotonic, sleep
        end = monotonic() + seconds
        while monotonic() < end:
            if self.shutdown.is_set() or not self.active.is_set():
                return False
            sleep(0.01)
        return self.active.is_set() and not self.shutdown.is_set()

    def _sweep(self):
        from time import sleep
        while not self.shutdown.is_set():
            if not self.active.is_set():
                self.servo.detach()
                sleep(0.02)
                continue
            self.servo.min()
            if not self._wait_while_active(1.0):
                continue
            self.servo.max()
            self._wait_while_active(1.0)
        self.servo.detach()

    def close(self):
        self.stop()
        self.shutdown.set()
        self.thread.join()
        self.motor.stop()
        self.servo.detach()
        self.motor.close()
        self.servo.close()


def main():
    import argparse
    import tkinter as tk
    from queue import Empty, SimpleQueue

    parser = argparse.ArgumentParser(description="Raspberry Pi poker table display")
    parser.add_argument("--players", type=int, choices=range(2, 9), default=4)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--debug-gpio", action="store_true",
                        help="Print GPIO setup, presses, and screen actions")
    gpio_mode = parser.add_mutually_exclusive_group()
    gpio_mode.add_argument("--two-buttons", action="store_true",
                           help="Use active-low buttons on BCM GPIO 17 and 27")
    gpio_mode.add_argument("--gpio", type=int, nargs=4,
                        metavar=("LEFT", "RIGHT", "OK", "BACK"),
                        help="Optional BCM GPIO pins for four active-low buttons")
    args = parser.parse_args()
    if args.gpio and len(set(args.gpio)) != 4:
        parser.error("Use a different GPIO pin for each button")
    pins = (17, 27) if args.two_buttons else args.gpio
    def debug(message):
        if args.debug_gpio:
            print(f"[GPIO] {message}", flush=True)

    if pins:
        debug(f"Opening BCM pins {pins}")
        try:
            from gpiozero import Button
        except ImportError:
            parser.error("GPIO button modes require the gpiozero package")

    else:
        debug("GPIO input disabled. Add --two-buttons for BCM 17 and 27.")

    table = None
    root = tk.Tk()
    root.title("Poker Table")
    root.geometry("800x480")
    root.attributes("-fullscreen", args.fullscreen)
    root.configure(bg="#101b19")

    actions = ("left", "right", "ok", "back")
    refresh_game = None
    setup = tk.Frame(root, bg="#101b19", padx=24, pady=12)
    setup.pack(fill="both", expand=True)
    tk.Label(setup, text="Welcome to Poker Table", font=("Sans", 24, "bold"),
             bg="#101b19", fg="#f4cb73").pack(pady=(0, 8))
    count_row = tk.Frame(setup, bg="#101b19")
    count_row.pack()
    tk.Label(count_row, text="Number of players (2–8):", font=("Sans", 14),
             bg="#101b19", fg="#f3f6f0").pack(side="left", padx=8)
    player_count = tk.StringVar(value=str(args.players))
    count_input = tk.Spinbox(count_row, from_=2, to=8, width=3,
                             textvariable=player_count, font=("Sans", 16))
    count_input.pack(side="left")
    tk.Label(setup, text="Enter names, or leave blank for P1, P2, …",
             bg="#101b19", fg="#f3f6f0", font=("Sans", 12)).pack(pady=8)
    names_frame = tk.Frame(setup, bg="#101b19")
    names_frame.pack(fill="both", expand=True)
    name_vars = [tk.StringVar() for _ in range(8)]
    name_widgets = []
    for seat, variable in enumerate(name_vars):
        row = tk.Frame(names_frame, bg="#101b19")
        tk.Label(row, text=f"Player {seat + 1}", width=9, anchor="w",
                 bg="#101b19", fg="#f3f6f0", font=("Sans", 13)).pack(side="left")
        entry = tk.Entry(row, textvariable=variable, width=17, font=("Sans", 15))
        entry.pack(side="left", fill="x", expand=True)
        name_widgets.append((row, entry))
    for column in range(2):
        names_frame.grid_columnconfigure(column, weight=1)
    error_text = tk.StringVar()
    tk.Label(setup, textvariable=error_text, bg="#101b19", fg="#ffb4a8").pack()

    def selected_count():
        try:
            count = int(player_count.get())
        except ValueError:
            return None
        return count if 2 <= count <= 8 else None

    def update_names(*_):
        count = selected_count()
        for seat, (row, entry) in enumerate(name_widgets):
            row.grid_forget()
            if count is not None and seat < count:
                row.grid(row=seat // 2, column=seat % 2, sticky="ew", padx=8, pady=5)
        error_text.set("" if count is not None else "Choose a player count from 2 to 8.")

    def start_game():
        nonlocal table, refresh_game
        count = selected_count()
        if count is None:
            error_text.set("Choose a player count from 2 to 8.")
            count_input.focus_set()
            return
        table = PokerTable(count, [v.get() for v in name_vars[:count]])
        setup.destroy()
        refresh_game = build_game()
        root.focus_set()
        refresh_game()

    tk.Button(setup, text="Start Game", command=start_game,
              font=("Sans", 16, "bold"), bg="#f4cb73", fg="#101b19",
              padx=24, pady=8).pack(pady=(4, 0))
    player_count.trace_add("write", update_names)
    update_names()
    count_input.focus_set()

    def press(action):
        if table is None:
            if action in ("left", "right"):
                count = selected_count() or args.players
                player_count.set(str(max(2, min(8, count + (1 if action == "right" else -1)))))
            elif action == "ok":
                start_game()
            return
        table.press(action)
        refresh_game()

    def build_game():
        panel = tk.Frame(root, bg="#101b19", padx=16, pady=12)
        panel.pack(fill="both", expand=True)
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)

        stacks = tk.Frame(panel, bg="#101b19")
        stacks.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        seat_labels = []
        columns = min(4, len(table.players))
        for column in range(columns):
            stacks.grid_columnconfigure(column, weight=1, uniform="seat")
        for seat in range(len(table.players)):
            label = tk.Label(stacks, font=("Sans", 13, "bold"), padx=4, pady=4)
            label.grid(row=seat // columns, column=seat % columns, sticky="ew",
                       padx=2, pady=2)
            seat_labels.append(label)

        display = tk.Frame(panel, bg="#203a32", padx=10, pady=8)
        display.grid(row=1, column=0, sticky="nsew")
        display.grid_columnconfigure(0, weight=1)
        row_labels = []
        for row, size in enumerate((22, 30, 15, 19)):
            display.grid_rowconfigure(row, weight=1)
            label = tk.Label(display, bg="#203a32",
                             fg="#f4cb73" if row in (0, 3) else "#f3f6f0",
                             font=("Sans", size, "bold" if row != 2 else "normal"))
            label.grid(row=row, column=0, sticky="nsew")
            row_labels.append(label)

        def refresh():
            for label, line in zip(row_labels, table.lines()):
                label.configure(text=line)
            for seat, (player, label) in enumerate(zip(table.players, seat_labels)):
                acting = seat == table.turn and table.mode in (
                    "play", "amount", "confirm_fold"
                )
                dealer = " (D)" if seat == table.dealer else ""
                status = " OUT" if not player.stack and player.folded else (
                    " FOLD" if player.folded else ""
                )
                label.configure(text=f"{player.name}{dealer}  {player.stack}{status}",
                                bg="#f4cb73" if acting else "#2b4640",
                                fg="#101b19" if acting else (
                                    "#aabbb4" if player.folded else "#f3f6f0"
                                ))

        controls = tk.Frame(panel, bg="#101b19")
        controls.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        actions = ("left", "right", "ok", "back")
        for column, action in enumerate(actions):
            controls.grid_columnconfigure(column, weight=1, uniform="button")
            tk.Button(controls, text=action.upper(), command=lambda a=action: press(a),
                      font=("Sans", 14, "bold"), bg="#35544b", fg="#ffffff",
                      activebackground="#f4cb73", activeforeground="#101b19",
                      pady=5, takefocus=False).grid(row=0, column=column,
                                                   sticky="ew", padx=2)
        if args.two_buttons:
            tk.Label(panel, text="17: Next/hold Previous   27: OK/hold Back   BOTH: Motor A + Servo A",
                     bg="#101b19", fg="#f3f6f0", font=("Sans", 11)).grid(
                         row=3, column=0, pady=(6, 0))
        return refresh

    def keyboard_action(event, action):
        # Let name entries and the count selector handle typing normally.
        if table is not None:
            press(action)
            return "break"
        if action == "ok":
            start_game()
            return "break"

    for key, action in zip(("Left", "Right", "Return", "BackSpace"), actions):
        root.bind(f"<{key}>", lambda event, a=action: keyboard_action(event, a))
    root.bind("<Escape>", lambda event: root.attributes("-fullscreen", False))

    gpio_buttons = []
    button_polls = []
    events = SimpleQueue()
    motor_servo_a = None

    def poll_gpio():
        for poll in button_polls:
            poll()
        try:
            while True:
                action = events.get_nowait()
                debug(f"Tkinter applying {action} in {table.mode if table else 'setup'} mode")
                press(action)
        except Empty:
            root.after(20, poll_gpio)

    try:
        if pins:
            for pin in pins:
                if args.two_buttons:
                    button = Button(pin, pull_up=True)
                else:
                    button = Button(pin, pull_up=True, bounce_time=0.06)
                gpio_buttons.append(button)
                debug(f"BCM {pin} ready; initially pressed={button.is_pressed}")
            if args.two_buttons:
                motor_servo_a = MotorServoA(log=debug)
                button_polls.append(bind_two_buttons_with_motor(
                    gpio_buttons[0], gpio_buttons[1], events,
                    motor_servo_a.start, motor_servo_a.stop, log=debug,
                ))
            else:
                for button, action in zip(gpio_buttons, actions):
                    button.when_pressed = lambda a=action: events.put(a)
            root.after(20, poll_gpio)
        root.mainloop()
    finally:
        if motor_servo_a is not None:
            motor_servo_a.close()
        for button in gpio_buttons:
            button.close()


if __name__ == "__main__":
    main()
