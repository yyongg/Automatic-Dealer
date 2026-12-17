# The game program

Runs a full game of Texas Hold'em on the machine. The plan behind it is in
[docs/game_loop.md](../../docs/game_loop.md).

Run everything from the `firmware` folder:

```
python3 lcd_screen/lcd.py --fullscreen  # the dealer: lcd_screen's window on this game loop
python3 -m game --simulate              # the same loop with the older window in screen/
python3 -m unittest discover -t . -s game/tests
```

The real machine can't run yet: five files in `parts/` are still blank (`lift.py`, `slots.py`, `shuffler.py`,
`slot_pusher.py`, `base.py`). The dealing parts (`gate.py`, `lift_pusher.py`, `launcher.py`) are written and
only need their calibrated numbers; `python3 -m calibration.deal_test` runs `transfer()` and `deal()` on them
with lift 1 fixed at the bottom.

## Layers

Each layer only uses the ones below it.

| Layer | Folder | Job |
|---|---|---|
| Screen | `lcd_screen/window.py` (or `screen/`) | Draws the window and passes on button presses |
| Game loop | `loop/` | Decides what happens next: shuffle, deal, bet, collect |
| Machine | `machine/` | Runs one command at a time on its own thread and reports back |
| Steps | `shuffle/`, `deal/`, `machine/homing.py` | Put movements in the right order |
| Movements | `movements.py` | Refuses any movement that could jam or break something |
| Parts | `parts/` | One class per moving part, described in `interfaces.py` |
| Drivers | `parts/stepper.py`, gpiozero | Turn one motor |

The betting rules are `PokerTable` in `lcd_screen/lcd.py`, used as it is.

**Waiting for the machine:** the game loop sends one command, marks itself busy, and does nothing else
with the machine until it reads that command's `Done` or `Fault` from `Machine.events`. A command is done
when the step function returns, so each part's methods must return only once the movement has finished.
`machine/logged.py` logs every command and reply (`lcd.py --debug-machine`), and the tests use it to check
that no command is sent early.

**Follow a shuffle through the layers:** `loop/game_loop.py` enters `Phase.SHUFFLE` → `Machine.shuffle()`
→ `shuffle/shuffle.py` repeats passes → `shuffle/spread.py` throws each card into a random slot →
`Movements.move_slots()` checks that the pusher is out of the way → `Slots.move_to(3)` in
`parts/slots.py` (blank) turns the motor.

## Blank files to fill in

Each file needs one class, created with one argument, the `StopSignal`. What it must do is described in
[parts/interfaces.py](parts/interfaces.py), and [parts/simulated.py](parts/simulated.py) has an example of
each. Keep measured numbers at the top of the part's own file.

| File | Class | To measure |
|---|---|---|
| `parts/lift.py` | `Lift` | Steps from the bottom switch to the top, speed |
| `parts/slots.py` | `Slots` | Steps to each slot, cards that fit in a slot, pushes needed to empty them all |
| `parts/shuffler.py` | `Shuffler` | Feeder angles and sweep time, roller speed, time for a card to land |
| `parts/slot_pusher.py` | `SlotPusher` | Push time, speed |
| `parts/lift_pusher.py` | `LiftPusher` | Push time, speed |
| `parts/gate.py` | `Gate` | Open and closed angles |
| `parts/launcher.py` | `Launcher` | Feeder and weight angles and sweep times, wheel power for players and for the board, spin-up time |
| `parts/base.py` | `Base` | Speed, how far it may turn each way |

Already there to help: `Stepper` moves to a position or until a switch closes, `StopSignal.wait_until()`
waits for a switch with a time limit, and `pins.py` has the pin numbers. Two pins in `pins.py` are `None`
because the pin diagram and the older code disagree, and the limit switch pins are only a proposal.

For example, a part that uses a switch looks like this:

```python
class Lift:
    def __init__(self, stop):
        self.level = None
        self._motor = Stepper("Lift 1", pins.LIFT_DIR, pins.LIFT_STEP, stop)
        self._bottom = Button(pins.LIFT_AT_BOTTOM_SWITCH, pull_up=True)

    def home(self):
        self.level = None
        self._motor.move_until(lambda: self._bottom.is_pressed, False, SPEED, MAX_STEPS)
        self._motor.position = 0
        self.level = Level.BOTTOM
```

`Stepper` runs at a constant speed. If a motor skips steps when it starts, add a gradual speed-up there.

## Not included

- The camera. To arrange the deck instead of shuffling it, replace `random_slots()` in
  `shuffle/shuffle.py` with the output of `sorting_algorithm/card_sort.py`, one list per pass.
- Blinds. `PokerTable` doesn't have them.
