"""Step a stepper motor through a STEP/DIR driver (e.g. A4988, DRV8825) on a Raspberry Pi.

Pins are BCM numbers. In this project (DIR, STEP):
slots stepper = (20, 21, inverted), base rotator = (7, 8), lift stepper = (23, 24).
"""
from time import sleep

from gpiozero import DigitalOutputDevice


def move_stepper_motor(dir_pin, step_pin, steps, step_delay=0.002, inverted=False):
    """Move the motor `steps` steps, then return.

    steps: positive for forward, negative for backward.
    step_delay: seconds the STEP pin stays high, and then low, for each step.
        Smaller is faster; too small and the motor stalls.
    inverted: flip which DIR level counts as forward.

    The driver may keep holding torque afterwards if its ENABLE pin is tied on.
    """
    if step_delay <= 0:
        raise ValueError("step_delay must be positive")

    with DigitalOutputDevice(dir_pin) as direction, DigitalOutputDevice(step_pin) as step:
        direction.value = (steps > 0) != inverted
        sleep(step_delay)  # Let DIR settle before the first pulse.
        for _ in range(abs(steps)):
            step.on()
            sleep(step_delay)
            step.off()
            sleep(step_delay)
