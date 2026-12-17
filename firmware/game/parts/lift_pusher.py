"""The rack that pushes the deck off lift 1 into the dealer: a continuous servo, with a limit switch
that closes when it is back home."""
import time

from game.parts import pins
from game.parts.faults import StopSignal
from game.parts.hardware import require_measured
from game.parts.servo import PulseServo

# lift_pusher, from python3 -m calibration.show
IN_US = None
NEUTRAL_US = None
OUT_US = None
PUSH_SECONDS = None
RETRACT_SECONDS = None  # the slowest retract measured

RETRACT_MARGIN = 1.5  # how many times RETRACT_SECONDS to wait for the switch before giving up


class LiftPusher:
    def __init__(self, stop: StopSignal):
        require_measured("lift_pusher.py", NEUTRAL_US=NEUTRAL_US, OUT_US=OUT_US, IN_US=IN_US,
                         PUSH_SECONDS=PUSH_SECONDS, RETRACT_SECONDS=RETRACT_SECONDS)
        from gpiozero import Button

        self._stop = stop
        self._servo = PulseServo(pins.LIFT_PUSHER)
        self._switch = Button(pins.LIFT_PUSHER_HOME_SWITCH, pull_up=True)

    @property
    def is_home(self) -> bool:
        return self._switch.is_pressed != pins.LIFT_PUSHER_SWITCH_REVERSED

    def push(self):
        self._servo.send(OUT_US)
        try:
            self._stop.sleep(PUSH_SECONDS)
        finally:
            self._halt()

    def retract(self):
        if self.is_home:
            return
        self._servo.send(IN_US)
        try:
            self._stop.wait_until(lambda: self.is_home, RETRACT_SECONDS * RETRACT_MARGIN + 0.5,
                                  "Lift pusher", "Did not get back to its home switch")
        finally:
            self._halt()

    def stop(self):
        self._halt()

    def _halt(self):
        if self._servo.pulse_us is None:
            return
        self._servo.send(NEUTRAL_US)
        time.sleep(0.06)  # let it stop before the pulses do, or it coasts
        self._servo.release()
