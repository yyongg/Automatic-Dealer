"""Keyboard sequence controller. Run: python3 fsm.py

BCM pins. Close other motor scripts first.
1 Lift stepper: up/down
2 Slot roller: run / run + Lift sweep / stop
3 Slots stepper: up/down
4 Slot pusher: forward/backward
5 Gate: +90/-90
6 Lift pusher: forward/backward
7 Dealing motor: run / run + Dealer sweep / stop
Space: stop motor outputs, detach all servos, reset sequences. Q: quit.
Steppers may retain holding torque; no ENABLE pins are connected.
"""
import curses
from contextlib import ExitStack
from time import monotonic, sleep

from gpiozero import AngularServo, DigitalOutputDevice, PWMOutputDevice, Servo

STEP_DELAY = 0.002
SERVO_MIN_PULSE = 0.0005
SERVO_MAX_PULSE = 0.005
GATE_MAX_PULSE = 0.0025  # Match the working all_motor_gui.py gate settings.
SWEEP_SECONDS = 1.0
CONTINUOUS_SPEED = 0.5
DC_SPEED = 0.6
# Logical forward is inverted for Slots stepper and continuous mechanisms.
STEPPERS = {"slots": (20, 21, True), "base": (7, 8, False), "lift": (23, 24, False)}
POSITIONAL = {"gate": 19, "lift": 27, "dealer": 18}
CONTINUOUS = {"slot_pusher": 17, "lift_pusher": 22, "slot_roller": 10}
NEUTRAL = {name: 0.0 for name in CONTINUOUS}


class Controller:
    def __init__(self, stack):
        self.steps = {}
        for name, (direction, step, inverted) in STEPPERS.items():
            self.steps[name] = (
                stack.enter_context(DigitalOutputDevice(direction)),
                stack.enter_context(DigitalOutputDevice(step)), inverted,
            )
        self.positional = {
            name: stack.enter_context(AngularServo(
                pin, initial_angle=None, min_angle=-90, max_angle=90,
                min_pulse_width=SERVO_MIN_PULSE,
                max_pulse_width=GATE_MAX_PULSE if name == "gate" else SERVO_MAX_PULSE))
            for name, pin in POSITIONAL.items()
        }
        self.continuous = {
            name: stack.enter_context(Servo(pin, initial_value=None))
            for name, pin in CONTINUOUS.items()
        }
        self.pwm = stack.enter_context(PWMOutputDevice(13, initial_value=0, frequency=1000))
        self.in1 = stack.enter_context(DigitalOutputDevice(5))
        self.in2 = stack.enter_context(DigitalOutputDevice(6))
        self.active_key = None
        self.stage = 0
        self.step_name = None
        self.sweep_name = None
        self.sweep_started = 0
        self.next_sweep = 0
        self.status = "Stopped / released"

    def stop(self):
        self.step_name = None
        self.sweep_name = None
        self.pwm.off()
        self.in1.off()
        self.in2.off()
        for _, step, _ in self.steps.values():
            step.off()
        # Neutral first commands continuous servos to stop before removing pulses.
        active_servos = [name for name, servo in self.continuous.items()
                         if servo.value is not None]
        for name in active_servos:
            self.continuous[name].value = NEUTRAL[name]
        for servo in self.positional.values():
            servo.detach()
        if active_servos:
            sleep(0.06)
        for servo in self.continuous.values():
            servo.detach()
        self.active_key = None
        self.stage = 0
        self.status = "Stopped / released"

    def run_stepper(self, name, forward):
        direction, _, inverted = self.steps[name]
        direction.value = bool(forward) != inverted
        sleep(STEP_DELAY)
        self.step_name = name

    def run_continuous(self, name, forward=True):
        endpoint = -1 if forward else 1
        neutral = NEUTRAL[name]
        self.continuous[name].value = neutral + CONTINUOUS_SPEED * (endpoint - neutral)

    def start_sweep(self, name, now):
        self.sweep_name = name
        self.sweep_started = now
        self.next_sweep = now
        self.positional[name].angle = -90

    def press(self, key, now):
        if key != self.active_key:
            self.stop()
            self.active_key = key
        stages = 3 if key in (2, 7) else 2
        self.stage = self.stage % stages + 1
        if self.stage == 3:
            self.stop()
            return
        if key == 1:
            self.run_stepper("lift", self.stage == 1)
            self.status = "Lift stepper UP" if self.stage == 1 else "Lift stepper DOWN"
        elif key == 2:
            self.run_continuous("slot_roller")
            if self.stage == 2:
                self.start_sweep("lift", now)
            self.status = "Slot roller forward" + (" + Lift sweep" if self.stage == 2 else "")
        elif key == 3:
            self.run_stepper("slots", self.stage == 1)
            self.status = "Slots stepper UP" if self.stage == 1 else "Slots stepper DOWN"
        elif key == 5:
            angle = 90 if self.stage == 1 else -90
            self.positional["gate"].angle = angle
            self.status = f"Gate holding {angle:+d} degrees"
        elif key == 4:
            self.run_continuous("slot_pusher", self.stage == 1)
            self.status = "Slot pusher forward" if self.stage == 1 else "Slot pusher backward"
        elif key == 6:
            self.run_continuous("lift_pusher", self.stage == 1)
            self.status = "Lift pusher forward" if self.stage == 1 else "Lift pusher backward"
        elif key == 7:
            self.in1.on()
            self.in2.off()
            self.pwm.value = DC_SPEED
            if self.stage == 2:
                self.start_sweep("dealer", now)
            self.status = "Dealing motor 60%" + (" + Dealer sweep" if self.stage == 2 else "")

    def tick(self, now):
        if self.sweep_name and now >= self.next_sweep:
            phase = ((now - self.sweep_started) / SWEEP_SECONDS) % 2
            fraction = phase if phase <= 1 else 2 - phase
            self.positional[self.sweep_name].angle = -90 + 180 * fraction
            self.next_sweep = now + 0.02
        if self.step_name:
            step = self.steps[self.step_name][1]
            step.on()
            sleep(STEP_DELAY)
            step.off()
            sleep(STEP_DELAY)
        else:
            sleep(0.005)


def main(screen):
    screen.nodelay(True)
    screen.keypad(True)
    with ExitStack() as stack:
        controller = Controller(stack)
        # Runs before the GPIO devices are closed, including on exceptions.
        stack.callback(controller.stop)
        next_display = 0
        while True:
            key = screen.getch()
            if key in (ord("q"), ord("Q")):
                break
            if key == ord(" "):
                controller.stop()
                curses.flushinp()
            elif ord("1") <= key <= ord("7"):
                controller.press(key - ord("0"), monotonic())
            controller.tick(monotonic())
            now = monotonic()
            if key != -1 or now >= next_display:
                lines = [
                    "FSM motor controller — SPACE: stop/release/reset | Q: quit",
                    "",
                    "1  Lift stepper: UP / DOWN / repeat",
                    "2  Slot roller: RUN / RUN + Lift SWEEP / STOP / repeat",
                    "3  Slots stepper: UP / DOWN / repeat",
                    "4  Slot pusher: FORWARD / BACKWARD / repeat",
                    "5  Gate: +90 / -90 / repeat",
                    "6  Lift pusher: FORWARD / BACKWARD / repeat",
                    "7  Dealing motor: 60% / 60% + Dealer SWEEP / STOP / repeat",
                    "",
                    f"Active key: {controller.active_key or '-'} | Stage: {controller.stage}",
                    controller.status,
                    "",
                    "Switching numbered keys stops and resets the previous sequence.",
                    "Sweeps repeat: -90 to +90, 1 second each way. Pulses: 0.5–5 ms.",
                    "Gate pulses: 0.5–2.5 ms (matching all-motor GUI).",
                    "Space detaches servos; steppers stop pulses but may hold torque.",
                    "Holding a number key can cycle stages through keyboard auto-repeat.",
                ]
                screen.erase()
                height, width = screen.getmaxyx()
                for row, line in enumerate(lines[:max(0, height - 1)]):
                    if width > 1:
                        screen.addnstr(row, 0, line, width - 1)
                screen.refresh()
                next_display = now + 0.1


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
