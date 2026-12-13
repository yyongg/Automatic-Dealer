from gpiozero import DigitalOutputDevice
from time import sleep

step = DigitalOutputDevice(21)       # GPIO21 to STEP
direction = DigitalOutputDevice(20)  # GPIO20 to DIR

STEPS_PER_REV = 200   # 1.8° motor
DELAY = 0.002         # seconds between pulses

def move(steps, up=True):
    """
    Turn motor by step count. Clockwise by default.
    Up = Clockwise
    Down = Counter-clockwise
    """
    direction.value = up
    for _ in range(steps):
        step.on()
        sleep(DELAY)
        step.off()
        sleep(DELAY)

move(5*STEPS_PER_REV, up=True)
