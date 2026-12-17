"""Calibrate a continuous servo: one of the two pushers, or the slot roller.

Run on the Pi, from the firmware folder, with no other GPIO script running:
    python3 -m calibration.continuous slot_pusher
    python3 -m calibration.continuous lift_pusher
    python3 -m calibration.continuous slot_roller --pin 10   (its pin is not settled in pins.py yet)

1. Neutral: start at 1500 and nudge by 5 until the servo stands completely still, then save neutral.
   It is often a range: pick the middle of it.
2. Direction and speed: try pulses with run, and save the ones you want
   (pushers: out and in; roller: spin). Further from neutral is faster.
3. Pushers only: with the pusher home, try push with different times and save the shortest that
   pushes all the way out. Then retract a few times, and save retract: the slowest retract seen.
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
