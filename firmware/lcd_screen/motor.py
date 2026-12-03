
from gpiozero import Motor, Button, Servo
from threading import Event, Thread
from time import sleep, monotonic

# -------------------------
# DC MOTOR A (TB6612FNG)
# -------------------------
motor_a = Motor(
    forward=23,   # AIN1
    backward=24,  # AIN2
    enable=13,    # PWMA
    pwm=True
)

# -------------------------
# DC MOTOR B (TB6612FNG)
# -------------------------
motor_b = Motor(
    forward=20,   # BIN1
    backward=21,  # BIN2
    enable=16,    # PWMB
    pwm=True
)

# -------------------------
# SERVOS
# -------------------------
servo_a = Servo(
    26,
    min_pulse_width=0.00085,
    max_pulse_width=0.00215,
    frame_width=0.02,
    initial_value=0
)

servo_b = Servo(
    22,
    min_pulse_width=0.00085,
    max_pulse_width=0.00215,
    frame_width=0.02,
    initial_value=0
)   
SERVO_DELAY = 1.0  # Seconds between 0 and 180 degrees

# -------------------------
# BUTTONS
# -------------------------
button_a = Button(17, pull_up=True, bounce_time=0.05)
button_b = Button(27, pull_up=True, bounce_time=0.05)

running_a = Event()
running_b = Event()
shutdown = Event()

# -------------------------
# MOTOR A CONTROLS
# -------------------------
def start_a():
    print("Motor A and Servo A START")
    motor_a.forward(1.0)
    running_a.set()

def stop_a():
    print("Motor A and Servo A STOP")
    running_a.clear()
    motor_a.stop()
    servo_a.detach()

# -------------------------
# MOTOR B CONTROLS
# -------------------------
def start_b():
    print("Motor B and Servo B START")
    motor_b.forward(1.0)
    running_b.set()

def stop_b():
    print("Motor B and Servo B STOP")
    running_b.clear()
    motor_b.stop()
    servo_b.detach()

# -------------------------
# BUTTON CALLBACKS
# -------------------------
button_a.when_pressed = start_a
button_a.when_released = stop_a

button_b.when_pressed = start_b
button_b.when_released = stop_b

# -------------------------
# INTERRUPTIBLE DELAY
# -------------------------
def wait_while_running(duration, running):
    end_time = monotonic() + duration

    while monotonic() < end_time:
        if not running.is_set() or shutdown.is_set():
            return False
        sleep(0.01)

    return running.is_set() and not shutdown.is_set()

# -------------------------
# SERVO SWEEP FUNCTION
# -------------------------
def sweep_servo(servo, running, name):

    while not shutdown.is_set():

        if not running.is_set():
            servo.detach()
            sleep(0.02)
            continue

        # Move to 0 degrees
        servo.value = -1

        if not wait_while_running(SERVO_DELAY, running):
            servo.detach()
            continue

        # Move to 180 degrees
        servo.value = 1

        if not wait_while_running(SERVO_DELAY, running):
            servo.detach()
            continue

# -------------------------
# START SERVO THREADS
# -------------------------
thread_a = Thread(
    target=sweep_servo,
    args=(servo_a, running_a, "A"),
    daemon=True
)

thread_b = Thread(
    target=sweep_servo,
    args=(servo_b, running_b, "B"),
    daemon=True
)

thread_a.start()
thread_b.start()

print("GPIO 17: Hold for Motor A + Servo A")
print("GPIO 27: Hold for Motor B + Servo B")
print("Release button to stop")

# -------------------------
# MAIN LOOP
# -------------------------
try:
    while True:
        sleep(0.1)

except KeyboardInterrupt:
    print("Program Ended")

finally:
    button_a.when_pressed = None
    button_a.when_released = None
    button_b.when_pressed = None
    button_b.when_released = None

    running_a.clear()
    running_b.clear()
    shutdown.set()

    motor_a.stop()
    motor_b.stop()

    thread_a.join()
    thread_b.join()

    servo_a.detach()
    servo_b.detach()

    motor_a.close()
    motor_b.close()
    servo_a.close()
    servo_b.close()

    button_a.close()
    button_b.close()
