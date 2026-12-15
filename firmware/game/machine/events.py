"""What the machine tells the game loop."""
from dataclasses import dataclass

from game.targets import Target


@dataclass(frozen=True)
class Progress:
    text: str


@dataclass(frozen=True)
class CardDealt:
    target: Target


@dataclass(frozen=True)
class Done:
    """The command finished. Always the last event of a command, unless it is a Fault."""


@dataclass(frozen=True)
class Fault:
    """The command failed and every motor is off."""
    step: str
    reason: str


Event = Progress | CardDealt | Done | Fault
