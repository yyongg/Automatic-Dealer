"""Calibrate a positional servo: the gate, one of the two feeders, or the launcher weight.

Run on the Pi, from the firmware folder, with no other GPIO script running:
    python3 -m calibration.positional gate
    python3 -m calibration.positional shuffler_feeder
    python3 -m calibration.positional launcher_feeder
    python3 -m calibration.positional launcher_weight

1. Limits: nudge toward each end until the servo stops turning or the mechanism touches something,
   back off a little, and save with min / max. After that, no pulse outside them is sent.
2. Positions: move to each position the part needs and save it (gate: closed, open; feeders:
   parked, fed; launcher weight: up, down).
3. Sweep time: sweep between the two positions with different times, and save the shortest one
   that works every time (for a feeder: that pushes exactly one card).
"""
import argparse
import time

from calibration.common import PAUSE, POSITIONAL, Session, forget, glide, number, pin_for, record


class PositionalSession(Session):
    HELP = Session.HELP + """
  min / max     save the current pulse as the lowest / highest one allowed
  unlimit       forget both limits, to find them again
  save NAME     save the current pulse as a position ({names})
  go NAME       go to a saved position
  sweep A B S [N]
                glide from A to B over S seconds and back, N times (default 1).
                A and B are position names or us. S = 0 jumps
  save sweep    save the last sweep's S as the sweep time"""

    def __init__(self, *args):
        super().__init__(*args)
        self.HELP = self.HELP.format(names=", ".join(self.info.names))
        self._last_sweep: float | None = None
        self.commands.update(min=self.save_min, max=self.save_max, unlimit=self.unlimit,
                             save=self.save, go=self.go, sweep=self.sweep)

    def save_min(self):
        if self.current() >= self.limits()[1]:
            raise ValueError("The lowest pulse must be below the highest one")
        record(self.name, "min_us", self.current())

    def save_max(self):
        if self.current() <= self.limits()[0]:
            raise ValueError("The highest pulse must be above the lowest one")
        record(self.name, "max_us", self.current())

    def unlimit(self):
        forget(self.name, "min_us")
        forget(self.name, "max_us")

    def save(self, name: str):
        if name != "sweep":
            self.save_pulse(name)
        elif self._last_sweep is None:
            raise ValueError("Run a sweep first")
        else:
            record(self.name, "sweep_seconds", self._last_sweep)

    def go(self, name: str):
        self.send(self.pulse(name))

    def sweep(self, start: str, end: str, seconds: str, times: str = "1"):
        start_us, end_us = self.pulse(start), self.pulse(end)
        low, high = self.limits()
        for pulse_us in (start_us, end_us):
            if not low <= pulse_us <= high:
                raise ValueError(f"{pulse_us:g} us is outside the limits, {low:g} to {high:g} us")
        glide_seconds = number(seconds, 0, 10, "S")
        count = int(number(times, 1, 100, "N"))
        for sweep in range(1, count + 1):
            print(f"  sweep {sweep} of {count}")
            self.send(start_us)
            time.sleep(PAUSE)
            glide(self.servo, start_us, end_us, glide_seconds)
            time.sleep(PAUSE)
            glide(self.servo, end_us, start_us, glide_seconds)
        self._last_sweep = glide_seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("servo", choices=POSITIONAL)
    parser.add_argument("--pin", type=int, help="BCM pin, instead of the one in game/parts/pins.py")
    args = parser.parse_args()
    info = POSITIONAL[args.servo]
    PositionalSession(args.servo, info, pin_for(args.servo, info, args.pin)).run()


if __name__ == "__main__":
    main()
