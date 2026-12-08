"""Textbox and sweep tuning for positional servos 3, 5, and 6.

Run on the Pi desktop: python3 servo_tuner.py
Stop other GPIO scripts first. Pin numbers are BCM.
Angle labels are nominal: -360..360 maps to the configured 1..2 ms pulses.
"""
import tkinter as tk
from tkinter import ttk
from contextlib import ExitStack
from math import isfinite
from time import monotonic

from gpiozero import AngularServo, Servo, DigitalOutputDevice, PWMOutputDevice
from threading import Event, Lock, Thread

SERVO_PINS = {1: 19, 5: 27, 6: 18}
SERVO_NAMES = {1: "Gate", 5: "Lift", 6: "Dealer"}
STEPPER_NAMES = {1: "Slots stepper", 2: "Base rotator", 3: "Lift stepper"}
CONTINUOUS_NAMES = {17: "Slot pusher", 22: "Lift pusher", 10: "Slot roller"}
MIN_ANGLE, MAX_ANGLE = -90, 90
MIN_PULSE_WIDTH = 0.0005
MAX_PULSE_WIDTH = 0.0025


def number(text, low, high):
    value = float(text)
    if not isfinite(value) or not low <= value <= high:
        raise ValueError(f"Enter a number from {low} to {high}")
    return value


class ServoPanel:
    def __init__(self, parent, servo, label, create_servo):
        self.servo = servo
        self.create_servo = create_servo
        self.pulse_min = MIN_PULSE_WIDTH
        self.pulse_max = MAX_PULSE_WIDTH
        self.job = None
        self.angle = None
        self.frame = ttk.LabelFrame(parent, text=label, padding=10)
        self.frame.pack(fill="x", pady=6)
        self.target = tk.StringVar(value="0")
        self.low = tk.StringVar(value="-90")
        self.high = tk.StringVar(value="90")
        self.duration = tk.StringVar(value="1")
        self.pulse_min_text = tk.StringVar(value="0.5")
        self.pulse_max_text = tk.StringVar(value="2.5")
        self.status = tk.StringVar(value="No position commanded")
        ttk.Label(self.frame, text="Angle:").grid(row=0, column=0)
        entry = ttk.Entry(self.frame, textvariable=self.target, width=8)
        entry.grid(row=0, column=1)
        entry.bind("<Return>", lambda event: self.apply())
        ttk.Button(self.frame, text="Apply", command=self.apply).grid(row=0, column=2, padx=4)
        ttk.Button(self.frame, text="Stop / hold", command=self.stop).grid(row=0, column=3, padx=4)
        ttk.Button(self.frame, text="Release", command=self.release).grid(row=0, column=4, padx=4)
        for col, (label, variable) in enumerate([
            ("Sweep min:", self.low), ("max:", self.high),
            ("seconds each way:", self.duration),
        ]):
            ttk.Label(self.frame, text=label).grid(row=1, column=col * 2, pady=8)
            ttk.Entry(self.frame, textvariable=variable, width=8).grid(row=1, column=col * 2 + 1)
        ttk.Button(self.frame, text="Start sweep", command=self.start).grid(row=0, column=5, padx=4)
        ttk.Label(self.frame, text="Min pulse (ms):").grid(row=2, column=0)
        ttk.Entry(self.frame, textvariable=self.pulse_min_text, width=8).grid(row=2, column=1)
        ttk.Label(self.frame, text="Max pulse (ms):").grid(row=2, column=2)
        ttk.Entry(self.frame, textvariable=self.pulse_max_text, width=8).grid(row=2, column=3)
        ttk.Button(self.frame, text="Apply pulse range", command=self.configure_pulses).grid(
            row=2, column=4, columnspan=2, pady=6)
        ttk.Label(self.frame, textvariable=self.status).grid(row=3, column=0, columnspan=6, sticky="w")

    def configure_pulses(self):
        try:
            minimum = float(self.pulse_min_text.get()) / 1000
            maximum = float(self.pulse_max_text.get()) / 1000
            if not (isfinite(minimum) and isfinite(maximum)
                    and 0 < minimum < maximum < 0.020):
                raise ValueError("Require 0 < min < max < 20 ms; use your servo's specified limits")
        except ValueError as error:
            self.status.set(str(error))
            return
        self.cancel()
        if self.servo is not None:
            self.servo.detach()
            self.servo.close()
        self.servo = None
        self.angle = None
        try:
            self.servo = self.create_servo(minimum, maximum)
            self.pulse_min, self.pulse_max = minimum, maximum
            self.status.set(f"Applied {minimum * 1000:g}–{maximum * 1000:g} ms; released until next command")
        except Exception as error:
            self.status.set(f"Output unavailable: {error}. Correct range and apply again.")

    def cancel(self):
        if self.job is not None:
            self.frame.after_cancel(self.job)
            self.job = None

    def command(self, angle, sweeping=False):
        self.servo.angle = angle
        self.angle = angle
        self.target.set(f"{angle:.1f}")
        pulse = 1000 * (self.pulse_min + (angle - MIN_ANGLE) /
                       (MAX_ANGLE - MIN_ANGLE) * (self.pulse_max - self.pulse_min))
        self.status.set(f"{'Sweeping' if sweeping else 'Holding'}: {angle:+.1f} nominal deg | {pulse:.3f} ms")

    def apply(self):
        self.cancel()
        try:
            self.command(number(self.target.get(), MIN_ANGLE, MAX_ANGLE))
        except Exception as error:
            self.status.set(str(error))

    def stop(self):
        self.cancel()
        self.status.set("No position commanded" if self.angle is None
                        else f"Holding: {self.angle:+.1f} nominal deg")

    def release(self):
        self.cancel()
        if self.servo is not None:
            self.servo.detach()
        self.status.set("Released — no pulses")

    def start(self):
        self.cancel()
        try:
            self.minimum = number(self.low.get(), MIN_ANGLE, MAX_ANGLE)
            self.maximum = number(self.high.get(), MIN_ANGLE, MAX_ANGLE)
            self.seconds = number(self.duration.get(), 0.1, 3600)
            if self.minimum >= self.maximum:
                raise ValueError("Sweep min must be smaller than max")
            # Resume within the range; first use starts at the minimum.
            start = self.minimum if self.angle is None else max(self.minimum, min(self.maximum, self.angle))
            self.command(start, sweeping=True)
            self.phase = (start - self.minimum) / (self.maximum - self.minimum)
            self.started = monotonic()
            self.job = self.frame.after(20, self.tick)
        except Exception as error:
            self.status.set(str(error))

    def tick(self):
        self.job = None
        try:
            phase = (self.phase + (monotonic() - self.started) / self.seconds) % 2
            fraction = phase if phase <= 1 else 2 - phase
            self.command(self.minimum + fraction * (self.maximum - self.minimum), sweeping=True)
            self.job = self.frame.after(20, self.tick)
        except Exception as error:
            self.status.set(f"Sweep stopped: {error}")



STEPPER_PINS = [(20, 21), (7, 8), (23, 24)]
CONTINUOUS_PINS = [17, 22, 10]
DC_PINS = (13, 5, 6)  # PWMA, AIN1, AIN2


class MotionPanel:
    def __init__(self, parent, stack, label, kind, pins, inverted=False):
        self.kind = kind
        self.inverted = inverted
        self.direction = 0
        self.active = False
        self.lock = Lock()
        self.shutdown = Event()
        self.frame = ttk.LabelFrame(parent, text=label, padding=10)
        self.frame.pack(fill="x", pady=5)
        self.status = tk.StringVar(value="Stopped")
        self.speed = tk.StringVar(value="250" if kind == "stepper" else "50")
        self.neutral = tk.StringVar(value="0")
        self.applied_neutral = 0
        self.rate = 250
        if kind == "stepper":
            self.dir_pin = stack.enter_context(DigitalOutputDevice(pins[0]))
            self.step_pin = stack.enter_context(DigitalOutputDevice(pins[1]))
        elif kind == "continuous":
            self.servo = stack.enter_context(Servo(pins[0], initial_value=None))
        else:
            self.pwm = stack.enter_context(PWMOutputDevice(pins[0], initial_value=0, frequency=1000))
            self.in1 = stack.enter_context(DigitalOutputDevice(pins[1]))
            self.in2 = stack.enter_context(DigitalOutputDevice(pins[2]))
        ttk.Button(self.frame, text="Forward", command=lambda: self.run(1)).grid(row=0, column=0, padx=4)
        ttk.Button(self.frame, text="Backward", command=lambda: self.run(-1)).grid(row=0, column=1, padx=4)
        ttk.Button(self.frame, text="Stop", command=self.stop).grid(row=0, column=2, padx=4)
        ttk.Label(self.frame, text="Steps/sec:" if kind == "stepper" else "Speed %:").grid(row=0, column=3)
        ttk.Entry(self.frame, textvariable=self.speed, width=8).grid(row=0, column=4)
        if kind == "continuous":
            ttk.Label(self.frame, text="Neutral (-1 to 1):").grid(row=1, column=0, columnspan=2)
            ttk.Entry(self.frame, textvariable=self.neutral, width=8).grid(row=1, column=2)
        ttk.Label(self.frame, textvariable=self.status).grid(row=2, column=0, columnspan=6, sticky="w")
        self.worker = None
        if kind == "stepper":
            self.worker = Thread(target=self.pulse_loop, daemon=True)
            self.worker.start()
        stack.callback(self.close)

    def pulse_loop(self):
        try:
            while not self.shutdown.is_set():
                with self.lock:
                    moving = self.direction
                    delay = 0.5 / self.rate
                    if moving:
                        self.step_pin.on()
                        self.shutdown.wait(delay)
                        self.step_pin.off()
                self.shutdown.wait(delay if moving else 0.005)
        finally:
            self.step_pin.off()

    def stop_locked(self):
        self.direction = 0
        if self.kind == "stepper":
            self.step_pin.off()
        elif self.kind == "continuous":
            if self.active:
                self.servo.value = self.applied_neutral
        else:
            self.pwm.off()
            self.in1.off()
            self.in2.off()

    def run(self, direction):
        try:
            physical_direction = -direction if self.inverted else direction
            speed = number(self.speed.get(), 1 if self.kind == "stepper" else 0,
                           1000 if self.kind == "stepper" else 100)
            neutral = number(self.neutral.get(), -1, 1) if self.kind == "continuous" else 0
            with self.lock:
                if self.kind == "dc" and self.direction and self.direction != direction:
                    self.stop_locked()
                    self.status.set("Stopped. Let motor stop, then click direction again.")
                    return
                if self.kind == "stepper":
                    self.dir_pin.value = physical_direction == 1
                    self.rate = speed
                    self.shutdown.wait(0.002)
                elif self.kind == "continuous":
                    self.applied_neutral = neutral
                    self.servo.value = neutral + speed / 100 * (physical_direction - neutral)
                    self.active = True
                else:
                    self.pwm.off()
                    self.in1.value = physical_direction == 1
                    self.in2.value = physical_direction == -1
                    self.pwm.value = speed / 100
                self.direction = direction
            self.status.set("Forward" if direction == 1 else "Backward")
        except Exception as error:
            self.status.set(str(error))

    def stop(self):
        with self.lock:
            if self.kind == "continuous":
                try:
                    self.applied_neutral = number(self.neutral.get(), -1, 1)
                except ValueError:
                    pass
            self.stop_locked()
        self.status.set("Stopped")

    def close(self):
        self.shutdown.set()
        if self.worker:
            self.worker.join()
        with self.lock:
            self.stop_locked()
        if self.kind == "continuous" and self.active:
            self.shutdown.clear()
            self.shutdown.wait(0.1)
            self.servo.detach()


def main():
    root = tk.Tk()
    root.title("Servo and motor tester")
    panels = []
    try:
        with ExitStack() as stack:
            controls = ttk.Frame(root, padding=8)
            controls.pack(fill="x")
            ttk.Button(controls, text="STOP ALL / HOLD", command=lambda: [p.stop() for p in panels]).pack(side="left")
            ttk.Button(controls, text="Quit", command=root.quit).pack(side="right")
            ttk.Label(controls, text="Independent controls: other motors keep running.").pack(side="left", padx=12)
            dashboard = ttk.Frame(root, padding=8)
            dashboard.pack(fill="both", expand=True)
            dashboard.columnconfigure(0, weight=1)
            dashboard.columnconfigure(1, weight=1)
            positions = ttk.LabelFrame(dashboard, text="Positional servos", padding=6)
            continuous = ttk.LabelFrame(dashboard, text="Continuous servos", padding=6)
            steppers = ttk.LabelFrame(dashboard, text="Steppers", padding=6)
            motors = ttk.LabelFrame(dashboard, text="DC motor", padding=6)
            positions.grid(row=0, column=0, sticky="new", padx=(0, 6), pady=(0, 6))
            continuous.grid(row=0, column=1, sticky="new", padx=(6, 0), pady=(0, 6))
            steppers.grid(row=1, column=0, sticky="new", padx=(0, 6))
            motors.grid(row=1, column=1, sticky="new", padx=(6, 0))
            for servo_id, pin in SERVO_PINS.items():
                def create_servo(minimum, maximum, pin=pin):
                    return stack.enter_context(AngularServo(
                        pin, initial_angle=None, min_angle=MIN_ANGLE, max_angle=MAX_ANGLE,
                        min_pulse_width=minimum, max_pulse_width=maximum))
                servo = create_servo(MIN_PULSE_WIDTH, MAX_PULSE_WIDTH)
                panel = ServoPanel(positions, servo, f"{SERVO_NAMES[servo_id]} / GPIO{pin}", create_servo)
                panels.append(panel)
                stack.callback(panel.release)
            for index, pins in enumerate(STEPPER_PINS, 1):
                panels.append(MotionPanel(steppers, stack, f"{STEPPER_NAMES[index]}: DIR{pins[0]} STEP{pins[1]}", "stepper", pins, inverted=index == 1))
            for pin in CONTINUOUS_PINS:
                panels.append(MotionPanel(continuous, stack, f"{CONTINUOUS_NAMES[pin]} / GPIO{pin}", "continuous", (pin,), inverted=True))
            used = set(SERVO_PINS.values()) | set(CONTINUOUS_PINS) | {pin for pair in STEPPER_PINS for pin in pair}
            conflicts = used.intersection(DC_PINS)
            if conflicts:
                ttk.Label(motors, text=f"Dealing motor unavailable: GPIO {sorted(conflicts)} also assigned to a servo/motor.\nCorrect DC_PINS or the servo pin mapping before running DC control.", foreground="red").pack(pady=8)
            else:
                panels.append(MotionPanel(motors, stack, "Dealing motor", "dc", DC_PINS))
            root.protocol("WM_DELETE_WINDOW", root.quit)
            root.mainloop()
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
