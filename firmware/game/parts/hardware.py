"""All the moving parts together, and how to connect to the real ones."""
import logging
from dataclasses import dataclass, fields
from importlib import import_module

from game.parts.faults import StopSignal
from game.parts.interfaces import Base, Gate, Launcher, Lift, Pusher, Shuffler, Slots


@dataclass
class Hardware:
    lift: Lift
    slots: Slots
    shuffler: Shuffler
    slot_pusher: Pusher
    lift_pusher: Pusher
    gate: Gate
    launcher: Launcher
    base: Base

    def stop(self):
        """Turn every motor off, even if one of them fails to respond."""
        for field in fields(self):
            try:
                getattr(self, field.name).stop()
            except Exception:
                logging.exception("Could not stop the %s", field.name)


class NotWrittenYet(Exception):
    """Some of the files in parts/ are still blank."""


class NotCalibrated(NotWrittenYet):
    """A part file is written, but some of its numbers are not measured yet."""


def require_measured(part_file: str, **numbers: float | None):
    """Refuse to create a part while any of its numbers is still None, rather than guess a pulse."""
    missing = [name for name, value in numbers.items() if value is None]
    if missing:
        raise NotCalibrated(f"parts/{part_file} needs {', '.join(missing)} (see calibration/README.md)")


def connect(stop: StopSignal) -> Hardware:
    """Create every real part, e.g. slot_pusher from the class SlotPusher in parts/slot_pusher.py."""
    classes = {}
    for field in fields(Hardware):
        class_name = field.name.title().replace("_", "")
        classes[field.name] = getattr(import_module(f"game.parts.{field.name}"), class_name, None)
    missing = [f"parts/{name}.py" for name, part in classes.items() if part is None]
    if missing:
        raise NotWrittenYet(", ".join(missing))
    return Hardware(**{name: part(stop) for name, part in classes.items()})
