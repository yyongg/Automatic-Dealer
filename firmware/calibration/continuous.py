"""Calibrate a continuous servo: one of the two pushers, or the slot roller.

Run on the Pi, from the firmware folder, with no other GPIO script running:
    python3 -m calibration.continuous slot_pusher
    python3 -m calibration.continuous lift_pusher
    python3 -m calibration.continuous slot_roller --pin 10   (its pin is not settled in pins.py yet)

A continuous servo spins: the pulse sets its speed and direction, not a position. Only a bare number
(1500, +5) keeps it running. run, push and retract stop it by themselves, and so do stop and Ctrl-C:
the prompt then shows "limp", meaning no pulses are sent.

1. Switch (pushers): press it by hand and type switch: pressed. Let go: open.
2. Neutral, the pulse where it doesn't move at all: type 1500, nudge with +5 / -5 (Enter repeats)
   until it is still, save neutral, stop. Test it with run neutral 5: nothing should move.
3. Direction: run 1600 0.3 moves for 0.3 s. If that went out, save out, then run 1400 0.3 and
   save in (the other way round if it went in). Further from neutral is faster.
   Roller: run 1700 3, and save spin once it throws cards well.
4. Push time (pushers): retract, then push 0.2. Retract and push a little longer each time
   (0.4, 0.6, ...) until it reaches fully out, then save push right after that push.
5. Retract time (pushers): push and retract 3 times, then save retract.
6. q, then python3 -m calibration.show, and paste the numbers into the part's file in game/parts/.
"""
import argparse
import time

from gpiozero import Button

from calibration.common import CONTINUOUS, Session, number, pin_for, record, saved

RETRACT_LIMIT = 10  # seconds to retract before giving up, until a push time is saved


class ContinuousSession(Session):
    HELP = Session.HELP + """
  stop          stop: neutral for a moment, then no pulses at all
  save NAME     save the current pulse, or the last run's if stopped ({names})
  run P S       send pulse P (a saved name or us) for S seconds, then stop"""
    PUSHER_HELP = """
  switch        show whether the home switch is pressed
  push S        from home, run the out pulse for S seconds, then stop
  save push     save the last push's S as the push time
  retract       run the in pulse until the home switch closes, and time it
  save retract  save the slowest retract so far, to set how long to wait for the switch"""

    def __init__(self, *args):
        super().__init__(*args)
        self._switch = Button(self.info.switch, pull_up=True) if self.info.switch is not None else None
        self._last_push: float | None = None
        self._last_run: float | None = None
        self._slowest_retract: float | None = None
        self.commands.update(stop=self.stop, save=self.save, run=self.run_for)
        if self._switch:
            self.HELP += self.PUSHER_HELP
            self.commands.update(switch=self.show_switch, push=self.push, retract=self.retract)
        self.HELP = self.HELP.format(names=", ".join(self.info.names))

    def neutral(self) -> float:
        return saved(self.name).get("neutral_us", 1500)

    def stop(self):
        """Brake at neutral, then stop sending pulses. With no pulses a continuous servo stands still,
        even if neutral is a little off."""
        if self.servo.pulse_us is not None:
            self.send(self.neutral())
            time.sleep(0.06)
        self.release()

    def save(self, name: str):
        if name == "push" and self._switch:
            if self._last_push is None:
                raise ValueError("Push first")
            record(self.name, "push_seconds", self._last_push)
        elif name == "retract" and self._switch:
            if self._slowest_retract is None:
                raise ValueError("Retract first")
            record(self.name, "retract_seconds", self._slowest_retract)
        elif name != "neutral" and name in self.info.names and self._last_run is not None \
                and self.servo.pulse_us in (None, self.neutral()):
            record(self.name, f"{name}_us", self._last_run)  # stopped after a run: save the run's pulse
        else:
            self.save_pulse(name)

    def run_for(self, pulse: str, seconds: str):
        pulse_us = self.pulse(pulse)
        self._spin(pulse_us, number(seconds, 0, 30, "S"))
        self._last_run = pulse_us

    def _spin(self, pulse_us: float, seconds: float):
        self.send(pulse_us)
        try:
            time.sleep(seconds)
        finally:
            self.stop()

    def is_home(self) -> bool:
        return self._switch.is_pressed != self.info.switch_reversed

    def show_switch(self):
        print(f"  home switch {'pressed' if self.is_home() else 'open'}")

    def push(self, seconds: str):
        if not self.is_home():
            raise ValueError("The pusher is not home: retract first")
        push_seconds = number(seconds, 0, 30, "S")
        self._spin(self.pulse("out"), push_seconds)
        self._last_push = push_seconds
        self.show_switch()

    def retract(self):
        in_us = self.pulse("in")
        saved_push = saved(self.name).get("push_seconds")
        limit = max(3 * saved_push, 3) if saved_push else RETRACT_LIMIT
        start = time.monotonic()
        self.send(in_us)
        try:
            while not self.is_home():
                if time.monotonic() - start > limit:
                    raise ValueError(f"The switch did not close within {limit:g} s. "
                                     "Check its wiring with switch, and that the in pulse pulls back")
                time.sleep(0.002)
        finally:
            self.stop()
        took = time.monotonic() - start
        self._slowest_retract = max(took, self._slowest_retract or 0)
        print(f"  home after {took:.2f} s (slowest so far {self._slowest_retract:.2f} s)")

    def status(self) -> str:
        if not self._switch:
            return super().status()
        return f"{super().status()}, switch {'pressed' if self.is_home() else 'open'}"

    def on_interrupt(self):
        self.stop()

    def finish(self):
        self.stop()
        if self._switch:
            self._switch.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("servo", choices=CONTINUOUS)
    parser.add_argument("--pin", type=int, help="BCM pin, instead of the one in game/parts/pins.py")
    args = parser.parse_args()
    info = CONTINUOUS[args.servo]
    ContinuousSession(args.servo, info, pin_for(args.servo, info, args.pin)).run()


if __name__ == "__main__":
    main()
