"""Drives any hobby servo by pulse width, in microseconds. Knows nothing about what it moves.

A positional servo turns to the angle that matches the pulse. A continuous servo spins instead:
at its neutral pulse it stands still, and the further the pulse is from neutral, the faster it turns.
The numbers measured with the scripts in calibration/ are pulse widths for this class.
"""
import time
from collections.abc import Callable

MIN_US = 500
MAX_US = 2500
_MIDDLE_US = (MIN_US + MAX_US) / 2
_HALF_RANGE_US = (MAX_US - MIN_US) / 2
GLIDE_TICK = 0.02  # seconds between pulse changes while gliding: one servo frame


class PulseServo:
    def __init__(self, pin: int):
        from gpiozero import Servo  # imported here so the part files still import on a PC without gpiozero

        self.pulse_us: float | None = None  # None while no pulses are sent
        self._servo = Servo(pin, initial_value=None,
                            min_pulse_width=MIN_US / 1e6, max_pulse_width=MAX_US / 1e6)

    def send(self, pulse_us: float):
        if not MIN_US <= pulse_us <= MAX_US:
            raise ValueError(f"A pulse must be from {MIN_US} to {MAX_US} us, not {pulse_us:g}")
        self._servo.value = (pulse_us - _MIDDLE_US) / _HALF_RANGE_US
        self.pulse_us = pulse_us

    def release(self):
        """Stop sending pulses. A positional servo goes limp; stop a continuous one at neutral first."""
        self._servo.detach()
        self.pulse_us = None

    def close(self):
        self._servo.close()


def glide(servo: PulseServo, start_us: float, end_us: float, seconds: float,
          sleep: Callable[[float], None] = time.sleep):
    """Move evenly from one pulse to another over some seconds. 0 seconds jumps straight there.

    The parts pass StopSignal.sleep, so that STOP halts the servo partway.
    """
    ticks = max(1, round(seconds / GLIDE_TICK))
    for tick in range(1, ticks + 1):
        servo.send(start_us + (end_us - start_us) * tick / ticks)
        sleep(seconds / ticks)
