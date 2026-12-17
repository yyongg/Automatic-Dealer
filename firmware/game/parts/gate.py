"""The gate between lift 1 and the dealer: a positional servo."""
from game.parts import pins
from game.parts.faults import StopSignal
from game.parts.hardware import require_measured
from game.parts.servo import PulseServo

# gate, from python3 -m calibration.show
CLOSED_US = None
OPEN_US = None
SWEEP_SECONDS = None  # time to swing from one to the other


class Gate:
    def __init__(self, stop: StopSignal):
        require_measured("gate.py", CLOSED_US=CLOSED_US, OPEN_US=OPEN_US, SWEEP_SECONDS=SWEEP_SECONDS)
        self.is_open = True  # unknown until it first moves: counting it as open keeps the dealer from launching
        self._stop = stop
        self._servo = PulseServo(pins.GATE)

    def open(self):
        self.is_open = True  # partly open already counts as open
        self._servo.send(OPEN_US)
        self._stop.sleep(SWEEP_SECONDS)

    def close(self):
        self._servo.send(CLOSED_US)
        self._stop.sleep(SWEEP_SECONDS)
        self.is_open = False

    def stop(self):
        self._servo.release()
