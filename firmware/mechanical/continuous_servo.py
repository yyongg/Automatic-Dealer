"""Spin a continuous-rotation servo on a Raspberry Pi.

Pins are BCM numbers. In this project: slot pusher = 17, lift pusher = 22,
slot roller = 10.
"""
from time import sleep

from gpiozero import Servo


def move_continuous_servo(pin, speed, seconds, neutral=0.0):
    """Spin the servo for `seconds`, then stop and release it.

    speed: -1.0 to 1.0, full speed one way to full speed the other.
    neutral: the value at which this servo stands still. Adjust it if the
        servo creeps when it should be stopped.
    """
    if not -1 <= speed <= 1:
        raise ValueError("speed must be between -1 and 1")
    if seconds < 0:
        raise ValueError("seconds must not be negative")

    with Servo(pin, initial_value=None) as servo:
        try:
            servo.value = max(-1.0, min(1.0, neutral + speed))
            sleep(seconds)
        finally:
            # Command a stop before removing the pulses, so the servo halts
            # instead of coasting on its last command.
            servo.value = neutral
            sleep(0.06)
            servo.detach()
