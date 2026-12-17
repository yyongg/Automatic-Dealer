"""Move a positional (standard) servo to an angle on a Raspberry Pi.

Pins are BCM numbers. In this project: gate = 19 (0.5–2.5 ms pulses),
lift = 27, dealer = 18.
"""
from time import sleep

from gpiozero import AngularServo


def move_positional_servo(pin, angle, settle_seconds=0.5,
                          min_angle=-90, max_angle=90,
                          min_pulse_width=0.0005, max_pulse_width=0.0025):
    """Turn the servo to `angle` degrees, wait for it to get there, then release it.

    settle_seconds: how long to keep sending the pulse so the servo reaches
        the angle. After that the pulses stop, so the servo no longer holds
        its position against a load.
    min_pulse_width / max_pulse_width: pulse widths in seconds for
        min_angle and max_angle. Check them against your servo's datasheet.
    """
    if not min_angle <= angle <= max_angle:
        raise ValueError(f"angle must be between {min_angle} and {max_angle}")

    with AngularServo(pin, initial_angle=None,
                      min_angle=min_angle, max_angle=max_angle,
                      min_pulse_width=min_pulse_width,
                      max_pulse_width=max_pulse_width) as servo:
        servo.angle = angle
        sleep(settle_seconds)
        servo.detach()
