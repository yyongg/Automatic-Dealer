"""Calibrate the launch wheel (the DC motor), throwing one card at a time with the dealer's servos.

Calibrate launcher_feeder (parked, fed, sweep) and launcher_weight (up, down: it needs no sweep)
first. Put a few cards in the dealer, point it somewhere safe, then run on the Pi, from the firmware
folder:
    python3 -m calibration.wheel

1. Direction: spin 0.3 spins the wheel until stop. If it turns the way that would pull a card back in,
   type reverse (saved straight away).
2. Power: throw 0.6 spins up, throws one card, and stops. Change the power until a card lands at a
   player's seat, then save player. Do the same for the board, then save board.
   throw 0.6 5 keeps the weight down and feeds 5 cards in a row before lifting it.
3. Timing: spinup 0.5 waits less for the wheel before each throw. Lower it until the first card
   falls short, go back up a step, and save spinup. clear works the same way for the wait after the
   feed, before the feeder goes back: too short and the card gets dragged back.
   The weight stays down from before the feed until the feeder is back, then lifts. settle 1.5 waits
   longer after the weight goes down before the feeder starts: raise it until the weight is fully
   down every time, then save settle.
4. q, then python3 -m calibration.show, and paste the launch_wheel numbers into game/parts/launcher.py.
"""
import argparse
import time

from gpiozero import DigitalOutputDevice, PWMOutputDevice

from calibration.common import WHEEL, constants, glide, number, record, saved
from calibration.feed_test import require
from game.parts import pins
from game.parts.launcher import WEIGHT_MOVE_SECONDS
from game.parts.servo import PulseServo

HELP = """\
  spin P        spin the wheel at power P (0 to 1) until stop
  stop          stop the wheel
  reverse       swap the wheel's direction (saved straight away)
  throw P [N]   spin up at power P, weight down, feed N cards (default 1), weight up, stop
  spinup S      seconds to wait for the wheel before throwing
  settle S      seconds from the weight going down to the feeder starting
  clear S       seconds to wait after the feed before the feeder goes back
  save NAME     player or board: the last throw's power. spinup, settle or clear: the current wait
  show          print what is saved
  help          print this
  q             quit (Ctrl-C also stops a throw that is running)"""


class Wheel:
    def __init__(self):
        self.parked_us, self.fed_us, self.feed_seconds = require(
            "launcher_feeder", ["parked_us", "fed_us", "sweep_seconds"])
        self.up_us, self.down_us = require("launcher_weight", ["up_us", "down_us"])
        self.weight_seconds = WEIGHT_MOVE_SECONDS
        values = saved(WHEEL)
        self.reversed = bool(values.get("reversed", 0))
        self.spinup = values.get("spinup_seconds", 1.0)
        self.settle = values.get("settle_seconds", 1.0)
        self.clear = values.get("clear_seconds", 0.3)
        self.power = 0.0
        self.last_throw: float | None = None
        self.pwm = PWMOutputDevice(pins.LAUNCH_WHEEL_PWM, initial_value=0, frequency=1000)
        self.in1 = DigitalOutputDevice(pins.LAUNCH_WHEEL_IN1)
        self.in2 = DigitalOutputDevice(pins.LAUNCH_WHEEL_IN2)
        self.feeder = PulseServo(pins.LAUNCHER_FEEDER)
        self.weight = PulseServo(pins.LAUNCHER_WEIGHT)

    def spin(self, power: float):
        self.in1.value = not self.reversed
        self.in2.value = self.reversed
        self.pwm.value = power
        self.power = power

    def stop(self):
        self.pwm.off()
        self.in1.off()
        self.in2.off()
        self.power = 0.0

    def reverse(self):
        self.stop()
        self.reversed = not self.reversed
        record(WHEEL, "reversed", int(self.reversed))

    def park(self):
        self.feeder.send(self.parked_us)
        self.weight.send(self.up_us)
        time.sleep(max(self.feed_seconds, self.weight_seconds))

    def throw(self, power: float, cards: int = 1):
        """The same steps as Launcher.launch_card in game/parts/launcher.py. With more than one card,
        the weight stays down while the feeder sweeps once per card."""
        self.park()
        try:
            self.spin(power)
            time.sleep(self.spinup)
            self.weight.send(self.down_us)
            time.sleep(self.settle)  # the feeder starts only once the weight is fully down
            for card in range(1, cards + 1):
                if cards > 1:
                    print(f"  card {card} of {cards}")
                glide(self.feeder, self.parked_us, self.fed_us, self.feed_seconds)
                time.sleep(self.clear)
                glide(self.feeder, self.fed_us, self.parked_us, self.feed_seconds)  # weight still down
        finally:  # weight up last, then the wheel stops
            self.park()
            self.stop()
        self.last_throw = power

    def save(self, name: str):
        if name in ("player", "board"):
            if self.last_throw is None:
                raise ValueError("Throw a card first")
            record(WHEEL, f"{name}_power", self.last_throw)
        elif name == "spinup":
            record(WHEEL, "spinup_seconds", self.spinup)
        elif name == "settle":
            record(WHEEL, "settle_seconds", self.settle)
        elif name == "clear":
            record(WHEEL, "clear_seconds", self.clear)
        else:
            raise ValueError("Save player, board, spinup, settle or clear")

    def prompt(self) -> str:
        wheel = f"spinning at {self.power:g}" if self.power else "stopped"
        return (f"wheel [{wheel}, spinup {self.spinup:g} s, settle {self.settle:g} s, "
                f"clear {self.clear:g} s]> ")

    def do(self, words: list[str]):
        command, args = words[0], words[1:]
        power = lambda: number(args[0], 0, 1, "P")  # noqa: E731
        seconds = lambda: number(args[0], 0, 10, "S")  # noqa: E731
        if command == "throw" and len(args) not in (1, 2):
            raise ValueError("Type the power, and optionally how many cards: throw 0.6 5")
        if command in ("spin", "spinup", "settle", "clear", "save") and len(args) != 1:
            raise ValueError(f"Type one number or name after {command}")
        if command == "spin":
            self.spin(power())
        elif command == "stop":
            self.stop()
        elif command == "reverse":
            self.reverse()
        elif command == "throw":
            cards = int(number(args[1], 1, 52, "N")) if len(args) == 2 else 1
            self.throw(power(), cards)
        elif command == "spinup":
            self.spinup = seconds()
        elif command == "settle":
            self.settle = seconds()
        elif command == "clear":
            self.clear = seconds()
        elif command == "save":
            self.save(args[0])
        elif command == "show":
            print(constants(WHEEL))
        elif command == "help":
            print(HELP)
        else:
            raise ValueError(f"Unknown command '{command}'. Type help")

    def close(self):
        self.stop()
        for servo in (self.feeder, self.weight):
            servo.release()
            servo.close()
        for device in (self.pwm, self.in1, self.in2):
            device.close()


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    wheel = Wheel()
    print("Launch wheel. Type help for the commands.")
    try:
        wheel.park()
        while True:
            try:
                words = input(wheel.prompt()).split()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not words:
                continue
            if words[0] in ("q", "quit"):
                break
            try:
                wheel.do(words)
            except KeyboardInterrupt:
                wheel.stop()
                print("\n  stopped")
            except ValueError as error:
                print(f"  {error}")
    finally:
        wheel.close()
        print(constants(WHEEL))


if __name__ == "__main__":
    main()
