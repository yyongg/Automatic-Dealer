"""The dealer: a launch wheel (DC motor) and two positional servos that give it one card at a time.

For each card the weight presses the card into the wheel, then the feeder pushes it in and comes back.
The weight stays down until the feeder is back, then lifts (parked), so the base can turn and the next
deck can be pushed in.
"""
from time import monotonic

from game.parts import pins
from game.parts.faults import MachineFault, StopSignal
from game.parts.hardware import require_measured
from game.parts.interfaces import Throw
from game.parts.servo import PulseServo, glide

# launcher_feeder, from python3 -m calibration.show
FEEDER_FED_US = None
FEEDER_PARKED_US = None
FEEDER_SWEEP_SECONDS = None

# launcher_weight, from python3 -m calibration.show
WEIGHT_DOWN_US = None
WEIGHT_UP_US = None
WEIGHT_MOVE_SECONDS = 0.3  # wait for the weight to drop or lift. It jumps, so there is no sweep to calibrate

# launch_wheel, from python3 -m calibration.show. Starting guesses until python3 -m calibration.wheel
WHEEL_BOARD_POWER = 0.45  # PWM duty cycle, 0 to 1
WHEEL_CLEAR_SECONDS = 0.3  # for a card to leave the wheel once fed
WHEEL_PLAYER_POWER = 0.6
WHEEL_REVERSED = 0  # 1 if the wheel throws with IN2 high instead of IN1
WHEEL_SETTLE_SECONDS = 1.0  # from the weight going down to the feeder starting: it must be fully down
WHEEL_SPINUP_SECONDS = 1.0  # for the wheel to reach a new speed


class Launcher:
    def __init__(self, stop: StopSignal):
        require_measured("launcher.py", FEEDER_PARKED_US=FEEDER_PARKED_US, FEEDER_FED_US=FEEDER_FED_US,
                         FEEDER_SWEEP_SECONDS=FEEDER_SWEEP_SECONDS, WEIGHT_UP_US=WEIGHT_UP_US,
                         WEIGHT_DOWN_US=WEIGHT_DOWN_US)
        from gpiozero import DigitalOutputDevice, PWMOutputDevice

        self.is_parked = False  # unknown until park()
        self._stop = stop
        self._feeder = PulseServo(pins.LAUNCHER_FEEDER)
        self._weight = PulseServo(pins.LAUNCHER_WEIGHT)
        self._pwm = PWMOutputDevice(pins.LAUNCH_WHEEL_PWM, initial_value=0, frequency=1000)
        self._in1 = DigitalOutputDevice(pins.LAUNCH_WHEEL_IN1)
        self._in2 = DigitalOutputDevice(pins.LAUNCH_WHEEL_IN2)
        self._power = 0.0
        self._up_to_speed_at = 0.0  # monotonic() time

    def park(self):
        self._feeder.send(FEEDER_PARKED_US)
        self._weight.send(WEIGHT_UP_US)
        self._stop.sleep(max(FEEDER_SWEEP_SECONDS, WEIGHT_MOVE_SECONDS))
        self.is_parked = True

    def set_throw(self, throw: Throw):
        """Start the wheel at the power for this throw. Returns straight away; launch_card waits for it."""
        power = WHEEL_BOARD_POWER if throw == Throw.BOARD else WHEEL_PLAYER_POWER
        if power == self._power:
            return
        self._in1.value = not WHEEL_REVERSED
        self._in2.value = bool(WHEEL_REVERSED)
        self._pwm.value = power
        self._power = power
        self._up_to_speed_at = monotonic() + WHEEL_SPINUP_SECONDS

    def launch_card(self):
        if not self._power:
            raise MachineFault("Dealer", "The launch wheel is not spinning: set the throw first")
        self._stop.sleep(max(0.0, self._up_to_speed_at - monotonic()))
        self.is_parked = False
        self._weight.send(WEIGHT_DOWN_US)
        self._stop.sleep(WHEEL_SETTLE_SECONDS)  # the feeder starts only once the weight is fully down
        glide(self._feeder, FEEDER_PARKED_US, FEEDER_FED_US, FEEDER_SWEEP_SECONDS, self._stop.sleep)
        self._stop.sleep(WHEEL_CLEAR_SECONDS)
        glide(self._feeder, FEEDER_FED_US, FEEDER_PARKED_US, FEEDER_SWEEP_SECONDS, self._stop.sleep)
        self.park()  # the weight lifts only now, with the feeder back

    def stop(self):
        """Turn the wheel off. The servos hold where they are: a glide stops partway when STOP is pressed,
        and a weight left limp could drop onto the deck."""
        self._pwm.off()
        self._in1.off()
        self._in2.off()
        self._power = 0.0
