"""Follow the machine from a terminal: each command as it is sent, and its reply when the game loop reads it.

    machine = LoggedMachine(Machine(hardware, stop), print)

Every command must wait for the Done or Fault of the one before. A command sent too early is logged
as an ERROR line, which the tests check for.
"""
from collections.abc import Callable

from game.machine.events import CardDealt, Done, Fault
from game.machine.machine import Machine
from game.targets import name_of

COMMANDS = ("home", "learn_position", "shuffle", "transfer", "deal", "eject")


class LoggedMachine:
    """Wraps a Machine and has the same commands, events and other methods."""

    def __init__(self, machine: Machine, log: Callable[[str], None]):
        self._machine = machine
        self._log = log
        self.running: str | None = None  # the command still waiting for its Done or Fault
        self.events = _LoggedEvents(self)

    def __getattr__(self, name):
        attribute = getattr(self._machine, name)
        if name not in COMMANDS:
            return attribute

        def command(*args):
            if self.running:
                self._log(f"ERROR: {name} sent before {self.running} finished")
            self.running = name
            self._log(f"-> {name}({', '.join(map(repr, args))})")
            attribute(*args)
        return command


class _LoggedEvents:
    """The machine's event queue, as the game loop reads it."""

    def __init__(self, machine: LoggedMachine):
        self._machine = machine

    def get_nowait(self):
        event = self._machine._machine.events.get_nowait()  # raises Empty, which ends the loop's read
        match event:
            case CardDealt(target):
                self._machine._log(f"   card dealt to {name_of(target)}")
            case Done():
                self._machine._log(f"<- {self._machine.running} done")
                self._machine.running = None
            case Fault(step, reason):
                self._machine._log(f"<- {self._machine.running} FAULT: {step}: {reason}")
                self._machine.running = None
        return event
