"""Run a DC motor through an H-bridge driver (e.g. L298N) on a Raspberry Pi.

Pins are BCM numbers. In this project the dealing motor uses
enable (PWM) = 13, IN1 = 5, IN2 = 6.
"""
from time import sleep

from gpiozero import DigitalOutputDevice, PWMOutputDevice


def move_dc_motor(enable_pin, in1_pin, in2_pin, speed, seconds):
    """Spin the motor for `seconds`, then stop it.

    speed: -1.0 to 1.0. The sign sets the direction (positive drives IN1
    high, negative drives IN2 high) and the size sets the PWM duty cycle.
    """
    if not -1 <= speed <= 1:
        raise ValueError("speed must be between -1 and 1")
    if seconds < 0:
        raise ValueError("seconds must not be negative")

    with PWMOutputDevice(enable_pin, initial_value=0, frequency=1000) as pwm, \
            DigitalOutputDevice(in1_pin) as in1, \
            DigitalOutputDevice(in2_pin) as in2:
        try:
            in1.value = speed > 0
            in2.value = speed < 0
            pwm.value = abs(speed)
            sleep(seconds)
        finally:
            pwm.off()
            in1.off()
            in2.off()
