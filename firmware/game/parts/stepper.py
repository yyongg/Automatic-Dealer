"""Drives any stepper motor through a step/direction driver. Knows nothing about what it moves."""
from collections.abc import Callable

from gpiozero import DigitalOutputDevice

from game.parts.faults import MachineFault, StopSignal


class Stepper:
    def __init__(self, name: str, dir_pin: int, step_pin: int, stop: StopSignal, inverted: bool = False):
        self.name = name
        self.position = 0  # steps forward from where it started, or from the last reset to 0
        self._direction = DigitalOutputDevice(dir_pin)
        self._step = DigitalOutputDevice(step_pin)
        self._stop = stop
        self._inverted = inverted

    def move_to(self, position: int, steps_per_second: float):
        forward = position > self.position
        for _ in range(abs(position - self.position)):
            self._take_step(forward, steps_per_second)

    def move_until(self, condition: Callable[[], bool], forward: bool, steps_per_second: float, max_steps: int):
        """Move until a condition is true, such as a limit switch closing. Give up after max_steps."""
        for _ in range(max_steps):
            if condition():
                return
            self._take_step(forward, steps_per_second)
        if not condition():
            raise MachineFault(self.name, f"Did not arrive within {max_steps} steps")

    def _take_step(self, forward: bool, steps_per_second: float):
        self._stop.check()
        self._direction.value = forward != self._inverted
        self._step.on()
        try:
            self._stop.sleep(0.5 / steps_per_second)
        finally:
            self._step.off()
            self.position += 1 if forward else -1
        self._stop.sleep(0.5 / steps_per_second)
