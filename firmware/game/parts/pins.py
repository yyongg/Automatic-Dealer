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
GATE = 12
LIFT_PUSHER = 22
LAUNCHER_WEIGHT = 17  # presses the card into the launch wheel
LAUNCHER_FEEDER = 27  # feeds the card into the launch wheel
SHUFFLER_FEEDER = None  # was 27, now the launcher feeder's
SLOT_PUSHER = None  # was 17, now the launcher weight's
SLOT_ROLLER = None  # 9 or 11 in the pin diagram, 10 in motor_controlling/

# Launch wheel (DC motor)
LAUNCH_WHEEL_PWM = 13
LAUNCH_WHEEL_IN1 = 5
LAUNCH_WHEEL_IN2 = 6

# Limit switches. Wire each switch between its pin and GND, never to 5 V.
LIFT_PUSHER_HOME_SWITCH = 2
LIFT_PUSHER_SWITCH_REVERSED = True  # wired normally closed: reads low when released, high when pressed
# The rest are a proposal: nothing else is wired yet.
LIFT_AT_SLOTS_SWITCH = None  # was 2, now the lift pusher's switch
LIFT_AT_BOTTOM_SWITCH = 3
SLOTS_HOME_SWITCH = None  # was 12, now the gate's
SLOT_PUSHER_HOME_SWITCH = 16
