"""The House: the betting rules (PokerTable) and the program that runs the dealer.

    python3 lcd.py [--fullscreen] [--simulate] [--debug-machine]

main() opens the touchscreen window (window.py) on top of the game loop in
firmware/game. The loop homes the machine, finds each seat, then for every hand
shuffles, moves the deck into the dealer, deals the hole cards, deals the flop,
turn and river between betting rounds, and ejects the rest of the deck. Each
step is sent only after the machine has replied Done to the one before. While
the motor files in firmware/game/parts/ are blank, it uses the simulated machine.

Players act from their own pucks over LoRa (see rf_receiver.py for the radio
protocol). Puck N plays seat N. The radio on /dev/ttyAMA0 is opened by default;
use --rf PORT for another port, or --no-rf to play without pucks.

Raising from a puck: RAISE opens a prompt at the minimum raise. Then RAISE adds
BET_STEP, FOLD takes BET_STEP off and CALL submits. Submitting a raise of 0
cancels it.
"""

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
        self.notice = ""  # Feedback for the last puck press, shown under the display.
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
                self.adjust_amount(step)
            elif button == "back" or self.amount <= self.target:
                # Submitting a raise of 0 backs out without acting.
                self.mode = "play"
                self.notice = f"{self.actions()[self.choice]} cancelled"
                self.choice = 0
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

    @property
    def raise_by(self):
        """How much the bet being chosen adds to the current bet (0 = cancel)."""
        return self.amount - self.target

    def adjust_amount(self, step):
        """Move the bet being chosen up or down by one BET_STEP.

        It stays between the minimum raise and what every player can match.
        Lowering it from the minimum drops it to 0, which cancels on submit.
        """
        lowest = self.target + self.min_raise
        if step > 0:
            self.amount = max(lowest, min(self.max_target, self.amount + BET_STEP))
        elif self.amount > lowest:
            self.amount = max(lowest, self.amount - BET_STEP)
        else:
            self.amount = self.target

    def puck(self, seat, action):
        """Apply a press of `action` (CALL, RAISE, FOLD or DEAL) from the puck at `seat`.

        Betting presses only count from the seat whose turn it is. Returns True
        when a card should be dealt to `seat`; the caller drives the dealer.
        """
        self.notice = ""
        if not 0 <= seat < len(self.players):
            self.notice = f"Puck {seat} has no seat ({len(self.players)} players)"
            return False
        player = self.players[seat]

        if action == "DEAL":
            if player.folded:
                self.notice = f"{player.name} is out of this hand"
                return False
            self.notice = f"Dealing a card to {player.name}"
            return True

        # A puck press closes the stack viewer, then counts as normal.
        if self.mode == "stacks":
            self.mode = self.return_mode

        if self.mode == "done":
            if action == "CALL":
                self.press("ok")
        elif self.mode == "winner":
            # The winner claims the pot; another player then has to agree.
            if player.folded:
                self.notice = f"{player.name} folded and cannot win this pot"
            elif action == "CALL":
                self.choice = self.active.index(seat)
                self.mode = "confirm_winner"
        elif self.mode == "confirm_winner":
            claimant = self.players[self.active[self.choice]]
            if player.folded:
                self.notice = "Only players still in the hand can confirm"
            elif action == "FOLD":
                self.mode = "winner"
                self.notice = f"{player.name} rejected {claimant.name}'s claim"
            elif action == "CALL" and player is claimant:
                self.notice = "Another player must agree"
            elif action == "CALL":
                self.press("ok")
        elif seat != self.turn:
            self.notice = f"Not your turn, {player.name}: {self.players[self.turn].name} to act"
        elif self.mode == "amount":
            # RAISE adds a step, FOLD takes one off (it never folds the hand
            # here, however often it is pressed), CALL submits the amount.
            if action == "CALL":
                self.press("ok")
            elif action == "RAISE" and self.amount >= self.max_target:
                self.notice = f"{self.max_target} is the most every player can match"
            elif action == "RAISE":
                self.press("right")
            else:
                self.press("left")
        elif self.mode == "confirm_fold":
            self.press("ok" if action == "FOLD" else "back")
        else:
            options = self.actions()
            wanted = {"CALL": options[0], "RAISE": "Raise" if self.target else "Bet",
                      "FOLD": "Fold"}[action]
            if wanted not in options:
                self.notice = f"Cannot {wanted.lower()}: someone has too few chips"
                return False
            self.choice = options.index(wanted)
            self.press("ok")
        return False

    def puck_help(self):
        """One line telling players what their puck buttons do right now."""
        mode = self.return_mode if self.mode == "stacks" else self.mode
        if mode == "done":
            return "Puck: 1 Next hand    4 Card"
        if mode == "winner":
            return "Showdown: the winner presses 1 to claim the pot"
        if mode == "confirm_winner":
            return "Another player in the hand: 1 Agree    3 Reject"
        name = self.players[self.turn].name
        if mode == "amount":
            if self.raise_by <= 0:
                return f"{name}'s puck: 1 Cancel    2 +{BET_STEP}"
            return f"{name}'s puck: 2 +{BET_STEP}    3 -{BET_STEP}    1 Submit"
        if mode == "confirm_fold":
            return f"{name}'s puck: 3 Fold    1 or 2 Cancel"
        options = self.actions()
        raise_text = f"    2 {options[1]}" if options[1] in ("Bet", "Raise") else ""
        return f"{name}'s puck: 1 {options[0]}{raise_text}    3 Fold    4 Card"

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
            # The raise prompt: RAISE adds, FOLD subtracts, CALL submits.
            action = self.actions()[self.choice].lower()  # "bet" or "raise"
            most = self.max_target - self.target
            if self.raise_by <= 0:
                rows = (header, f"{player.name}: no {action}",
                        f"Lowest {action} is {self.min_raise}",
                        f"CALL Cancel    RAISE +{BET_STEP}")
            else:
                pay = f"pay {self.amount - player.bet}"
                pay = f"To {self.amount}, you {pay}" if self.target else f"You {pay}"
                rows = (header, f"{player.name}: {action} by {self.raise_by}?",
                        f"{pay}    Max {most}",
                        f"RAISE +{BET_STEP}   FOLD -{BET_STEP}   CALL Submit")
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


def connect_machine(simulate_only=False):
    """Return the Machine and a note for the screen ("" for the real one).

    Uses the real motors once every file in game/parts/ is written, and the
    simulated machine until then (or with simulate_only).
    """
    from game.machine.machine import Machine
    from game.parts.faults import StopSignal
    from game.parts.hardware import NotWrittenYet, connect
    from game.parts.simulated import simulate

    stop = StopSignal()
    if simulate_only:
        return Machine(simulate(stop)[0], stop), "Simulated machine (--simulate)"
    try:
        return Machine(connect(stop), stop), ""
    except NotWrittenYet as missing:
        print(f"Warning: these motor files are still blank: {missing}. "
              "Using the simulated machine.", flush=True)
        return (Machine(simulate(stop)[0], stop),
                "Simulated machine: the motor files in game/parts/ are still blank")


def main():
    import argparse
    import sys
    from pathlib import Path
    from queue import SimpleQueue

    # The game package lives next to this folder, in firmware/.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from game.loop.game_loop import MAX_PLAYERS, MIN_PLAYERS, GameLoop
    from game.machine.logged import LoggedMachine
    from lcd_screen.rf_receiver import DEFAULT_PORT, RfReceiver
    from lcd_screen.window import DealerWindow

    parser = argparse.ArgumentParser(description="The House: automatic poker dealer")
    parser.add_argument("--players", type=int, choices=range(MIN_PLAYERS, MAX_PLAYERS + 1),
                        default=4, help="Player count shown first on the setup screen")
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--simulate", action="store_true",
                        help="Use the simulated machine even if the motor files are written")
    parser.add_argument("--debug-machine", action="store_true",
                        help="Print each machine command and its Done or Fault reply")
    parser.add_argument("--debug-gpio", action="store_true",
                        help="Print GPIO setup, presses, and screen actions")
    gpio_mode = parser.add_mutually_exclusive_group()
    gpio_mode.add_argument("--two-buttons", action="store_true",
                           help="Use active-low buttons on BCM GPIO 17 and 27")
    gpio_mode.add_argument("--gpio", type=int, nargs=4,
                           metavar=("LEFT", "RIGHT", "OK", "BACK"),
                           help="Optional BCM GPIO pins for four active-low buttons")
    rf_mode = parser.add_mutually_exclusive_group()
    rf_mode.add_argument("--rf", nargs="?", const=DEFAULT_PORT, metavar="PORT",
                         help="Serial port of the RYLR998 that receives the puck presses "
                              f"(default {DEFAULT_PORT}). Pucks are on by default; giving "
                              "--rf makes a missing radio an error instead of a warning.")
    rf_mode.add_argument("--no-rf", action="store_true",
                         help="Play without pucks (screen, keyboard and GPIO buttons only)")
    parser.add_argument("--debug-rf", action="store_true",
                        help="Print every message from the RF module")
    args = parser.parse_args()
    if args.gpio and len(set(args.gpio)) != 4:
        parser.error("Use a different GPIO pin for each button")
    pins = (17, 27) if args.two_buttons else args.gpio

    def debug(message):
        if args.debug_gpio:
            print(f"[GPIO] {message}", flush=True)

    def rf_debug(message):
        if args.debug_rf:
            print(f"[RF] {message}", flush=True)

    notes = []  # Shown at the bottom of the screen.
    puck_presses = SimpleQueue()
    receiver = machine = None
    gpio_buttons = []
    try:
        if not args.no_rf:
            port = args.rf or DEFAULT_PORT
            problem = ""
            try:
                receiver = RfReceiver(puck_presses, port, log=rf_debug)
            except ImportError:
                problem = "Pucks need pyserial: sudo apt install python3-serial"
            except OSError as error:  # serial.SerialException is an OSError
                problem = f"Cannot open the puck radio on {port}: {error}"
            if problem:
                if args.rf:  # Asked for by name, so stop rather than play without pucks.
                    parser.error(problem)
                print(f"Warning: {problem}. Playing without pucks (--no-rf hides this).",
                      flush=True)
                notes.append(problem)

        machine, machine_note = connect_machine(args.simulate)
        if machine_note:
            notes.append(machine_note)
        commands = machine
        if args.debug_machine:
            commands = LoggedMachine(machine, lambda line: print(f"[MACHINE] {line}", flush=True))
        # The loop sends the first command (home) straight away, then waits for its reply.
        loop = GameLoop(commands, puck_presses)
        loop.setup.count = args.players

        polls = []
        buttons = SimpleQueue()  # GPIO callbacks only queue presses; the window applies them.
        if pins:
            debug(f"Opening BCM pins {pins}")
            try:
                from gpiozero import Button
            except ImportError:
                parser.error("GPIO button modes require the gpiozero package")
            for pin in pins:
                bounce = None if args.two_buttons else 0.06
                gpio_buttons.append(Button(pin, pull_up=True, bounce_time=bounce))
                debug(f"BCM {pin} ready; initially pressed={gpio_buttons[-1].is_pressed}")
            if args.two_buttons:
                polls = [
                    bind_tap_and_hold(gpio_buttons[0], buttons, "right", "left",
                                      lambda message: debug(f"BCM 17: {message}")),
                    bind_tap_and_hold(gpio_buttons[1], buttons, "ok", "back",
                                      lambda message: debug(f"BCM 27: {message}")),
                ]
                notes.append("GPIO 17: Next / hold Previous     GPIO 27: OK / hold Back")
            else:
                for button, action in zip(gpio_buttons, ("left", "right", "ok", "back")):
                    button.when_pressed = lambda a=action: buttons.put(a)
        else:
            debug("GPIO input disabled. Add --two-buttons for BCM 17 and 27.")

        DealerWindow(loop, args.fullscreen, notes, polls, buttons).run()
    finally:
        if machine is not None:
            machine.close()  # Stops every motor.
        if receiver is not None:
            receiver.close()
        for button in gpio_buttons:
            button.close()


if __name__ == "__main__":
    main()
