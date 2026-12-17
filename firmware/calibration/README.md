# Servo calibration

These scripts measure the numbers the servo parts in `game/parts/` need. Every number is saved
straight away in `calibration/servos.json`, so you can stop and carry on later. Commit that file:
it's the record of the measurements.

Run everything on the Pi, from the `firmware` folder, with no other GPIO script running (close
`motor_controlling/motor_gui.py` first):

```
python3 -m calibration.positional gate              # gate, shuffler_feeder, launcher_feeder, launcher_weight
python3 -m calibration.continuous slot_pusher       # slot_pusher, lift_pusher, slot_roller
python3 -m calibration.feed_test                    # shuffler feeder and roller together
python3 -m calibration.wheel                        # launch wheel (DC motor): direction, power, timing
python3 -m calibration.deal_test                    # transfer a deck and deal it, with the real dealing parts
python3 -m calibration.show                         # print all the constants for the parts files
```

Each script is a prompt: type `help` for its commands. Pulses are in microseconds (µs); 1500 is the
middle. Ctrl-C stops a movement that is running; `q` quits and leaves the servo stopped and limp.

## Before you start

- Power the servos from the 5 V UBEC, not from the Pi's 5 V pin, and connect UBEC ground to Pi ground.
- `SLOT_ROLLER`, `SLOT_PUSHER` and `SHUFFLER_FEEDER` are `None` in `game/parts/pins.py` (the dealer
  took pins 17 and 27). Trace their wires, then set them there or pass `--pin` (the old tester used 10
  for the roller).
- The pushers retract to their home limit switch, so wire those two switches before calibrating the
  pushers. Each goes between its pin and GND.
- A servo may twitch when its script starts or stops. Keep fingers out of the mechanism.

## Order

1. **Gate, shuffler feeder, launcher feeder, launcher weight** (`positional`). They don't depend on anything else.
2. **Slot pusher, lift pusher** (`continuous`). Lift 1 and the slots won't move until both pushers
   are home, so the pushers come before the steppers.
3. **Slot roller** (`continuous`), then **`feed_test`** for the shuffler's timing.
4. **`wheel`**, once the launcher feeder and weight are done: it throws one card at a time to set the
   launch wheel's direction, power for players and for the board, and timing. See its `--help`.
5. **`deal_test`**, once the gate, lift pusher and launcher numbers are pasted into `game/parts/`.
   It pushes a deck into the dealer and deals it.

## Positional servos: gate and feeders

| Step | What to do | Saved as |
|---|---|---|
| Limits | Type `1500`. Nudge with `+20` (then just Enter to repeat) until the servo stops turning, buzzes, or the mechanism touches something. Back off 20–30 µs and type `max`. Do the same downwards for `min`. From then on, nothing outside the limits is sent. | `MIN_US`, `MAX_US` |
| Positions | Move to each position and `save` it. Gate: `save closed`, `save open`. Feeders: `save parked` (out of the deck's way, no card in the wheel), `save fed` (the end of the push). Launcher weight: `save up` (clear of the deck), `save down` (pressing the card into the wheel). | `CLOSED_US`, `OPEN_US` / `FEEDER_PARKED_US`, `FEEDER_FED_US` |
| Sweep time | `sweep parked fed 0.5 5` glides there over 0.5 s and back, 5 times. Try shorter times with cards loaded. A feeder that's too fast pushes two cards or none. Then `save sweep`. | `SWEEP_SECONDS` / `FEEDER_SWEEP_SECONDS` |

If the limits are wrong, `unlimit` forgets them.

## Continuous servos: pushers and roller

| Step | What to do | Saved as |
|---|---|---|
| Neutral | Type `1500` and nudge by 5 until it stands completely still. It is usually still over a range: go to the middle of it and `save neutral`. | `NEUTRAL_US` |
| Direction and speed | `run 1700 1` spins for 1 s and stops. Pushers: find the pulse that pushes out and `save out`, and the one that pulls back and `save in`. Roller: find a speed that throws cards reliably and `save spin`. | `OUT_US`, `IN_US` / `ROLLER_SPIN_US` |
| Push time (pushers) | Start home (`retract` first). `push 1.5` runs out for 1.5 s. Find the shortest time that pushes all the way out, then `save push`. | `PUSH_SECONDS` |
| Retract time (pushers) | `retract` pulls back until the home switch closes and prints how long it took. Do it 3–5 times, then `save retract` saves the slowest. The part waits a little longer than this for the switch before raising a fault. | `RETRACT_SECONDS` |

`switch` prints the home switch state, which is also shown in the prompt. If it never changes when you
press the switch by hand, check the wiring before trying `retract`.

## Shuffler timing

With the feeder and roller calibrated, put a few cards on lift 1 at slot level and run
`python3 -m calibration.feed_test --cards 5 --spinup 1 --land 0.5`. Lower `--spinup` and `--land`
until it stops working, then go back up a step. Answer `y` to save. These become `SPINUP_SECONDS`
and `LAND_SECONDS` in `shuffler.py`.

## Using the results

`python3 -m calibration.show` prints the constants for each part file. Paste them at the top of the
part's file, then drive the servo with `PulseServo` from `game/parts/servo.py`, the same driver these
scripts use, so the numbers mean the same thing:

```python
from game.parts import pins
from game.parts.servo import PulseServo

CLOSED_US = 1210
OPEN_US = 1830
SWEEP_SECONDS = 0.4

class Gate:
    def __init__(self, stop):
        self._stop = stop
        self._servo = PulseServo(pins.GATE)
        self.is_open = False

    def close(self):
        self._servo.send(CLOSED_US)
        self._stop.sleep(SWEEP_SECONDS)
        self.is_open = False
```

## If a servo jitters

gpiozero's default pins make software PWM, so a servo can twitch slightly while it holds still.
That's fine for calibrating. If it bothers you in the game, release a positional servo once it has
arrived (if nothing pushes on it), or on a Pi 4 or older use the `pigpio` pin factory.
