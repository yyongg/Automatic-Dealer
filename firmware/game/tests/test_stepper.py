"""Checks the stepper driver on pretend pins. Run from the firmware folder: python3 -m unittest discover -t . -s game/tests"""
import unittest
from importlib.util import find_spec

from game.parts.faults import MachineFault, Stopped, StopSignal

FAST = 100_000  # steps per second


@unittest.skipUnless(find_spec("gpiozero"), "needs gpiozero")
class StepperTest(unittest.TestCase):
    def setUp(self):
        from gpiozero import Device
        from gpiozero.pins.mock import MockFactory

        from game.parts.stepper import Stepper
        Device.pin_factory = MockFactory()
        self.addCleanup(Device.pin_factory.reset)
        self.stop = StopSignal()
        self.stepper = Stepper("Test", 20, 21, self.stop)
        self.inverted = Stepper("Inverted", 7, 8, self.stop, inverted=True)
        self.direction = Device.pin_factory.pin(20)
        self.inverted_direction = Device.pin_factory.pin(7)

    def test_moves_both_ways(self):
        self.stepper.move_to(30, FAST)
        self.assertEqual((self.stepper.position, self.direction.state), (30, 1))
        self.stepper.move_to(-5, FAST)
        self.assertEqual((self.stepper.position, self.direction.state), (-5, 0))
        self.inverted.move_to(5, FAST)
        self.assertEqual(self.inverted_direction.state, 0)

    def test_stops_at_a_switch(self):
        self.stepper.move_until(lambda: self.stepper.position == -12, False, FAST, max_steps=100)
        self.assertEqual(self.stepper.position, -12)

    def test_gives_up_if_the_switch_never_closes(self):
        with self.assertRaises(MachineFault):
            self.stepper.move_until(lambda: False, True, FAST, max_steps=10)

    def test_stop_button(self):
        self.stop.set()
        with self.assertRaises(Stopped):
            self.stepper.move_to(10, FAST)
        self.assertEqual(self.stepper.position, 0)


if __name__ == "__main__":
    unittest.main()
