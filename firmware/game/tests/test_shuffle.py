"""Run from the firmware folder: python3 -m unittest discover -t . -s game/tests"""
import unittest

from game.machine.homing import home
from game.movements import Movements
from game.parts.faults import StopSignal
from game.parts.simulated import simulate
from game.shuffle.shuffle import shuffle
from game.shuffle.slot_plan import random_slots


class ShuffleTest(unittest.TestCase):
    def test_no_slot_gets_too_many_cards(self):
        plan = random_slots(55, 7, 8)
        self.assertEqual(len(plan), 55)
        self.assertLessEqual(max(plan.count(slot) for slot in range(7)), 8)

    def test_too_many_cards_for_the_slots(self):
        with self.assertRaises(ValueError):
            random_slots(55, 7, 7)

    def test_shuffle_keeps_every_card_and_changes_the_order(self):
        for push_stops in ((0,), range(7)):
            hardware, cards = simulate(StopSignal(), pace=0)
            hardware.slots.push_stops = push_stops
            moves = Movements(hardware)
            home(moves)
            shuffle(moves, 3, lambda text: None)
            self.assertEqual(sorted(cards.on_lift), list(range(52)))
            self.assertNotEqual(cards.on_lift, list(range(52)))


if __name__ == "__main__":
    unittest.main()
