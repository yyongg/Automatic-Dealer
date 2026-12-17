"""Shared pieces of the servo calibration scripts: the servos, where results go, the prompt."""
import inspect
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

try:
    import readline  # noqa: F401 (gives the prompt up-arrow history on the Pi)
except ImportError:  # not on Windows
    pass

from game.parts import pins
from game.parts.servo import MAX_US, MIN_US, PulseServo, glide  # noqa: F401 (glide is used by the scripts)

RESULTS = Path(__file__).with_name("servos.json")
PAUSE = 0.5  # seconds to wait at each end of a sweep


@dataclass(frozen=True)
class ServoInfo:
    pin: int | None
    part_file: str  # the file in game/parts/ the numbers go in
    prefix: str  # put in front of each constant, when one part file has two servos
    names: tuple[str, ...]  # the pulses that can be saved by name
    switch: int | None = None  # the home limit switch, for the pushers
    switch_reversed: bool = False  # the switch reads high when pressed, not low


POSITIONAL = {
    "gate": ServoInfo(pins.GATE, "gate.py", "", ("closed", "open")),
    "shuffler_feeder": ServoInfo(pins.SHUFFLER_FEEDER, "shuffler.py", "FEEDER_", ("parked", "fed")),
    "launcher_feeder": ServoInfo(pins.LAUNCHER_FEEDER, "launcher.py", "FEEDER_", ("parked", "fed")),
    "launcher_weight": ServoInfo(pins.LAUNCHER_WEIGHT, "launcher.py", "WEIGHT_", ("up", "down")),
}
CONTINUOUS = {
    "slot_pusher": ServoInfo(pins.SLOT_PUSHER, "slot_pusher.py", "", ("neutral", "out", "in"),
                             pins.SLOT_PUSHER_HOME_SWITCH),
    "lift_pusher": ServoInfo(pins.LIFT_PUSHER, "lift_pusher.py", "", ("neutral", "out", "in"),
                             pins.LIFT_PUSHER_HOME_SWITCH, pins.LIFT_PUSHER_SWITCH_REVERSED),
    "slot_roller": ServoInfo(pins.SLOT_ROLLER, "shuffler.py", "ROLLER_", ("neutral", "spin")),
}
FEED_TEST = "shuffler_timing"  # results of feed_test.py
WHEEL = "launch_wheel"  # results of wheel.py
SECTIONS = {**POSITIONAL, **CONTINUOUS, FEED_TEST: ServoInfo(None, "shuffler.py", "", ()),
            WHEEL: ServoInfo(None, "launcher.py", "WHEEL_", ())}


# Results, kept in servos.json and written straight away so nothing is lost if a script crashes

def load() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}


def saved(section: str) -> dict:
    return load().get(section, {})


def record(section: str, key: str, value: float):
    results = load()
    results.setdefault(section, {})[key] = round(value, 3)
    RESULTS.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"  saved {section}: {key} = {value:g}")


def forget(section: str, key: str):
    results = load()
    if results.get(section, {}).pop(key, None) is not None:
        RESULTS.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"  forgot {section}: {key}")


def constants(section: str) -> str:
    """The saved numbers as Python, ready to paste at the top of the part's file."""
    values = saved(section)
    info = SECTIONS[section]
    lines = [f"# {section}, for game/parts/{info.part_file}"]
    lines += [f"{info.prefix}{key.upper()} = {value:g}" for key, value in sorted(values.items())]
    if not values:
        lines.append("# nothing saved yet")
    return "\n".join(lines)


# Connecting

def pin_for(name: str, info: ServoInfo, override: int | None) -> int:
    pin = override if override is not None else info.pin
    if pin is None:
        raise SystemExit(f"The {name} pin is not settled in game/parts/pins.py. Check the wiring, "
                         f"then set it there or pass --pin.")
    return pin


def number(text: str, low: float, high: float, what: str) -> float:
    value = float(text)
    if not low <= value <= high:  # also refuses nan
        raise ValueError(f"{what} must be from {low:g} to {high:g}")
    return value


# The prompt

class Session:
    """A prompt that sends pulses to one servo. positional.py and continuous.py add their own commands."""

    HELP = """\
  1500          send this pulse width (us). 1500 is the middle
  +20 / -20     nudge the pulse. Just Enter repeats the last nudge
  release       stop sending pulses
  show          print what is saved for this servo
  help          print this
  q             quit (Ctrl-C also stops a movement that is running)"""

    def __init__(self, name: str, info: ServoInfo, pin: int):
        self.name = name
        self.info = info
        self.pin = pin
        self.servo = PulseServo(pin)
        self._last_nudge: float | None = None
        self.commands: dict[str, Callable[..., None]] = {"release": self.release, "show": self.show}

    def limits(self) -> tuple[float, float]:
        values = saved(self.name)
        return values.get("min_us", MIN_US), values.get("max_us", MAX_US)

    def send(self, pulse_us: float):
        low, high = self.limits()
        if not low <= pulse_us <= high:
            raise ValueError(f"{pulse_us:g} us is outside the limits, {low:g} to {high:g} us")
        self.servo.send(pulse_us)

    def pulse(self, word: str) -> float:
        """A pulse given as us, or as the name of a saved pulse."""
        values = saved(self.name)
        if f"{word}_us" in values:
            return values[f"{word}_us"]
        if word in self.info.names:
            raise ValueError(f"'{word}' is not saved yet")
        try:
            return float(word)
        except ValueError:
            raise ValueError(f"'{word}' is neither a number nor a saved name") from None

    def current(self) -> float:
        if self.servo.pulse_us is None:
            raise ValueError("Send a pulse first")
        return self.servo.pulse_us

    def save_pulse(self, name: str):
        if name not in self.info.names:
            raise ValueError(f"Names to save for the {self.name}: {', '.join(self.info.names)}")
        record(self.name, f"{name}_us", self.current())

    def release(self):
        self.servo.release()

    def show(self):
        print(constants(self.name))

    def status(self) -> str:
        return "limp" if self.servo.pulse_us is None else f"{self.servo.pulse_us:g} us"

    def prompt(self) -> str:
        return f"{self.name} [{self.status()}]> "

    def on_interrupt(self):
        """Ctrl-C stopped a movement. Leave the servo somewhere safe."""

    def finish(self):
        self.release()

    def run(self):
        print(f"{self.name} on GPIO {self.pin}. No pulses yet. Type help for the commands.")
        try:
            while True:
                try:
                    line = input(self.prompt())
                except (EOFError, KeyboardInterrupt):
                    print()
                    break
                words = line.split()
                if words and words[0] in ("q", "quit"):
                    break
                try:
                    self._do(words)
                except KeyboardInterrupt:
                    print("\n  stopped")
                    self.on_interrupt()
                except ValueError as error:
                    print(f"  {error}")
        finally:
            self.finish()
            self.servo.close()
            print(constants(self.name))
            print(f"(saved in {RESULTS})")

    def _do(self, words: list[str]):
        if not words:
            if self._last_nudge is not None:
                self.send(self.current() + self._last_nudge)
        elif words[0] == "help":
            print(self.HELP)
        elif words[0] in self.commands:
            command = self.commands[words[0]]
            try:
                inspect.signature(command).bind(*words[1:])
            except TypeError:
                raise ValueError(f"Wrong number of words after '{words[0]}'. Type help") from None
            command(*words[1:])
        else:
            try:
                value = float(words[0])
            except ValueError:
                raise ValueError(f"Unknown command '{words[0]}'. Type help") from None
            if words[0][0] in "+-":
                self.send(self.current() + value)
                self._last_nudge = value
            else:
                self.send(value)
