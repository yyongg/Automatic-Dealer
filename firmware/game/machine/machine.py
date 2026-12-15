"""The whole machine as a few commands: home, shuffle, transfer, deal, eject.

Commands return straight away and run on a background thread, the only one that moves anything.
Progress and results arrive on the `events` queue. Send one command at a time: wait for Done or
Fault before sending the next.
"""
import logging
from collections.abc import Callable, Sequence
from queue import SimpleQueue
from threading import Event as Flag
from threading import Thread

from game.deal.deal import deal
from game.deal.eject import eject
from game.deal.transfer import transfer
from game.machine.events import CardDealt, Done, Event, Fault, Progress
from game.machine.homing import home
from game.movements import Movements
from game.parts.faults import MachineFault, StopSignal
from game.parts.hardware import Hardware
from game.shuffle.shuffle import shuffle
from game.targets import Target


class Machine:
    def __init__(self, hardware: Hardware, stop: StopSignal):
        self.events: SimpleQueue[Event] = SimpleQueue()
        self._hardware = hardware
        self._moves = Movements(hardware)
        self._stop = stop
        self._positions: dict[Target, int] = {}  # where the base faces each seat and the board
        self._target_found = Flag()
        self._commands: SimpleQueue[Callable[[], None] | None] = SimpleQueue()
        self._thread = Thread(target=self._run, name="machine", daemon=True)
        self._thread.start()

    # Commands

    def home(self):
        self._send(lambda: home(self._moves))

    def learn_position(self, target: Target):
        """Turn slowly until target_found() is called, then remember that position."""
        def learn():
            self._positions[target] = self._moves.turn_base_until(self._target_found.is_set)

        self._target_found.clear()
        self._send(learn)

    def shuffle(self, passes: int):
        self._send(lambda: shuffle(self._moves, passes, self._report))

    def transfer(self):
        self._send(lambda: transfer(self._moves))

    def deal(self, targets: Sequence[Target]):
        targets = tuple(targets)
        self._send(lambda: deal(self._moves, targets, self._positions,
                                lambda target: self.events.put(CardDealt(target))))

    def eject(self, cards: int):
        self._send(lambda: eject(self._moves, cards, self._positions, self._report))

    # These act at once, on the command that is running

    def target_found(self):
        self._target_found.set()

    def stop(self):
        """Interrupt the running command, which then ends with a Fault."""
        self._stop.set()

    def close(self):
        """Stop everything for good, when the program ends."""
        self._stop.set()
        self._commands.put(None)
        self._thread.join(timeout=5)
        self._hardware.stop()

    # Background thread

    def _send(self, command: Callable[[], None]):
        self._stop.clear()
        self._commands.put(command)

    def _report(self, text: str):
        self.events.put(Progress(text))

    def _run(self):
        while (command := self._commands.get()) is not None:
            self.events.put(self._attempt(command))

    def _attempt(self, command: Callable[[], None]) -> Done | Fault:
        try:
            command()
            return Done()
        except MachineFault as fault:
            result = Fault(fault.step, fault.reason)
        except Exception as error:  # a bug must not leave motors running
            logging.exception("The machine thread hit an unexpected error")
            result = Fault("Unexpected error", repr(error))
        self._hardware.stop()
        return result
