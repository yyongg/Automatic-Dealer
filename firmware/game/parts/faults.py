"""How a movement fails, and how it gets interrupted."""
from collections.abc import Callable
from threading import Event
from time import monotonic


class MachineFault(Exception):
    """A movement failed and a person has to look at the machine."""

    def __init__(self, step: str, reason: str):
        super().__init__(f"{step}: {reason}")
        self.step = step
        self.reason = reason


class Stopped(MachineFault):
    def __init__(self):
        super().__init__("Stopped", "STOP was pressed")


class StopSignal:
    """Set by the STOP button, and checked by every movement while it runs."""

    def __init__(self):
        self._event = Event()

    def set(self):
        self._event.set()

    def clear(self):
        self._event.clear()

    def check(self):
        """Raise Stopped if STOP was pressed."""
        if self._event.is_set():
            raise Stopped

    def sleep(self, seconds: float):
        """Like time.sleep, but ends early by raising Stopped."""
        if self._event.wait(seconds):
            raise Stopped

    def wait_until(self, condition: Callable[[], bool], timeout: float, step: str, reason: str):
        """Wait for a condition, such as a limit switch closing. Raise MachineFault if it takes too long."""
        deadline = monotonic() + timeout
        while not condition():
            if monotonic() > deadline:
                raise MachineFault(step, reason)
            self.sleep(0.002)
