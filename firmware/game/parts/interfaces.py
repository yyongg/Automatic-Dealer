"""What each moving part must be able to do.

The layers above only use what is listed here, so they don't know about pins, steps or angles.
Each part lives in its own file in this folder, as a class with the same name as here, created
with one argument: the StopSignal. simulated.py has a working example of every part.

Every method returns only when the movement has finished, unless it says otherwise. While moving,
it must use the StopSignal (check, sleep or wait_until) so that STOP works. If a movement fails,
such as a limit switch that never closes, it raises MachineFault.
"""
from collections.abc import Callable, Sequence
from enum import Enum
from typing import Protocol


class Level(Enum):
    """The heights lift 1 stops at."""
    TOP = "top"  # people load the deck here
    SLOTS = "slots"  # level with the card slots
    BOTTOM = "bottom"  # level with the dealer


class Throw(Enum):
    """How far to launch a card."""
    PLAYER = "player"
    BOARD = "board"


class Part(Protocol):
    def stop(self) -> None:
        """Turn the motor off now. Must be safe to call at any time."""


class Lift(Part, Protocol):
    """Lift 1, which carries the deck."""
    level: Level | None  # None while moving, or when the height is unknown

    def home(self) -> None:
        """Go down to the bottom limit switch and count steps from there."""

    def move_to(self, level: Level) -> None: ...


class Slots(Part, Protocol):
    """The tower of card slots, on its own lift. Slot 0 is the bottom one."""
    count: int
    capacity: int  # the most cards that fit in one slot
    push_stops: Sequence[int]  # slots to line up with the slot pusher to empty them all:
    #                            (0,) if one push empties every slot, range(count) if it's one at a time

    def home(self) -> None: ...

    def move_to(self, slot: int) -> None:
        """Line a slot up with the roller (or with the pusher, when emptying the slots)."""


class Shuffler(Part, Protocol):
    """The feeder and roller that throw cards from lift 1 into a slot."""
    is_parked: bool  # the feeder is in the middle, out of the way of the deck

    def park(self) -> None: ...

    def start_roller(self) -> None:
        """Start the roller and wait until it is up to speed."""

    def feed_card(self) -> None:
        """Throw one card. Return once it has landed, so the slots can move."""


class Pusher(Part, Protocol):
    """A rack that pushes a whole stack of cards. SlotPusher and LiftPusher both work like this."""
    is_home: bool  # read from the limit switch

    def push(self) -> None:
        """Push all the way out."""

    def retract(self) -> None:
        """Pull back to the limit switch."""


class Gate(Part, Protocol):
    """The gate between lift 1 and the dealer."""
    is_open: bool

    def open(self) -> None: ...

    def close(self) -> None: ...


class Launcher(Part, Protocol):
    """The dealer's feeder and launch wheel."""
    is_parked: bool  # the feeder is back, with no card in the wheel

    def park(self) -> None: ...

    def set_throw(self, throw: Throw) -> None:
        """Start changing the wheel speed. Returns straight away."""

    def launch_card(self) -> None:
        """Wait for the wheel to be up to speed, launch one card, and bring the feeder back."""


class Base(Part, Protocol):
    """The wheel that turns the whole machine. Positions count from where it faced at power-on."""

    def turn_to(self, position: int) -> None: ...

    def turn_until(self, found: Callable[[], bool]) -> int:
        """Turn slowly back and forth until found() is true. Return the position."""
