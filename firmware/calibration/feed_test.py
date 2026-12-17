"""Feed real cards with the shuffler feeder and the slot roller together, to find the shuffler's timing.

Calibrate the shuffler_feeder (parked, fed, sweep) and the slot_roller (neutral, spin) first.
Put a few cards on lift 1, level with the slots, then run from the firmware folder:
    python3 -m calibration.feed_test --cards 5 --spinup 1 --land 0.5 --roller-pin 10

For each card the feeder glides from parked to fed and back, then waits --land seconds
for the card to finish landing in the slot. Lower --spinup and --land until it stops working,
then go back up a step and save.
"""
import argparse
import time

from calibration.common import CONTINUOUS, FEED_TEST, POSITIONAL, constants, glide, pin_for, record, saved
from game.parts.servo import PulseServo


def require(section: str, keys: list[str]) -> list[float]:
    values = saved(section)
    missing = [key for key in keys if key not in values]
    if missing:
        raise SystemExit(f"Calibrate the {section} first: {', '.join(missing)} not saved")
    return [values[key] for key in keys]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cards", type=int, default=5, help="how many cards to feed")
    parser.add_argument("--spinup", type=float, default=1.0, help="seconds for the roller to get up to speed")
    parser.add_argument("--land", type=float, default=0.5, help="seconds to wait after each feed")
    parser.add_argument("--feeder-pin", type=int)
    parser.add_argument("--roller-pin", type=int)
    args = parser.parse_args()

    parked_us, fed_us, sweep_seconds = require("shuffler_feeder", ["parked_us", "fed_us", "sweep_seconds"])
    neutral_us, spin_us = require("slot_roller", ["neutral_us", "spin_us"])
    feeder = PulseServo(pin_for("shuffler_feeder", POSITIONAL["shuffler_feeder"], args.feeder_pin))
    roller = PulseServo(pin_for("slot_roller", CONTINUOUS["slot_roller"], args.roller_pin))

    try:
        feeder.send(parked_us)
        roller.send(spin_us)
        time.sleep(args.spinup)
        for card in range(1, args.cards + 1):
            print(f"card {card} of {args.cards}")
            glide(feeder, parked_us, fed_us, sweep_seconds)
            glide(feeder, fed_us, parked_us, sweep_seconds)
            time.sleep(args.land)
    except KeyboardInterrupt:
        print("\nstopped")
        return
    finally:
        roller.send(neutral_us)
        time.sleep(0.1)
        roller.release()
        feeder.release()
        roller.close()
        feeder.close()

    answer = input(f"Did all {args.cards} cards go into the slot, one at a time? [y/N] ")
    if answer.strip().lower() == "y":
        record(FEED_TEST, "spinup_seconds", args.spinup)
        record(FEED_TEST, "land_seconds", args.land)
        print(constants(FEED_TEST))


if __name__ == "__main__":
    main()
