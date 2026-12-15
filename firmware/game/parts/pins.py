"""Which Raspberry Pi pin each part is wired to (BCM numbers).

Source: docs/media/rasp_pi_gpio_pins.jpeg. None means not settled yet; gpiozero refuses to use it.
"""

# Steppers
LIFT_DIR = 23
LIFT_STEP = None  # 25 in the pin diagram, 24 in motor_controlling/
SLOTS_DIR = 20
SLOTS_STEP = 21
BASE_DIR = 7
BASE_STEP = 8

# Servos
GATE = 19
SHUFFLER_FEEDER = 27
LAUNCHER_FEEDER = 18
SLOT_PUSHER = 17
LIFT_PUSHER = 22
SLOT_ROLLER = None  # 9 or 11 in the pin diagram, 10 in motor_controlling/

# Launch wheel (DC motor)
LAUNCH_WHEEL_PWM = 13
LAUNCH_WHEEL_IN1 = 5
LAUNCH_WHEEL_IN2 = 6

# Limit switches. These pins are a proposal: nothing is wired yet.
# Wire each switch between its pin and GND, never to 5 V.
LIFT_AT_SLOTS_SWITCH = 2
LIFT_AT_BOTTOM_SWITCH = 3
SLOTS_HOME_SWITCH = 12
SLOT_PUSHER_HOME_SWITCH = 16
LIFT_PUSHER_HOME_SWITCH = 26
