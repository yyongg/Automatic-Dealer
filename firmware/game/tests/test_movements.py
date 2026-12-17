"""Checks that unsafe movements are refused. Run from the firmware folder: python3 -m unittest discover -t . -s game/tests"""
import unittest

from game.machine.homing import home
from game.movements import Movements
from game.parts.faults import MachineFault, StopSignal
from game.parts.hardware import NotWrittenYet, connect
from game.parts.interfaces import Level
from game.parts.simulated import simulate


class MovementsTest(unittest.TestCase):
    def setUp(self):
        self.hardware, _ = simulate(StopSignal(), pace=0)
        self.moves = Movements(self.hardware)
        home(self.moves)

    def assert_refused(self, movement, *args):
        with self.assertRaisesRegex(MachineFault, "Not safe"):
            movement(*args)

    def test_nothing_moves_into_a_pusher(self):
        self.hardware.slot_pusher.is_home = False
        self.assert_refused(self.moves.move_lift, Level.SLOTS)
        self.assert_refused(self.moves.home_lift)
        self.assert_refused(self.moves.move_slots, 3)
        self.assert_refused(self.moves.home_slots)
        self.hardware.slot_pusher.is_home = True
        self.hardware.lift_pusher.is_home = False
        self.assert_refused(self.moves.move_lift, Level.SLOTS)
        self.assert_refused(self.moves.close_gate)

    def test_slot_pusher_needs_the_lift_and_a_parked_feeder(self):
        self.assert_refused(self.moves.push_slots_onto_lift)  # lift 1 is at the top
        self.moves.move_lift(Level.SLOTS)
        self.hardware.shuffler.is_parked = False
        self.assert_refused(self.moves.push_slots_onto_lift)

    def test_lift_pusher_needs_the_bottom_and_an_open_gate(self):
        self.moves.open_gate()
        self.assert_refused(self.moves.push_deck_into_dealer)  # lift 1 is at the top
        self.moves.move_lift(Level.BOTTOM)
        self.moves.close_gate()
        self.assert_refused(self.moves.push_deck_into_dealer)

    def test_lift_pusher_needs_a_parked_dealer(self):
        self.moves.move_lift(Level.BOTTOM)
        self.moves.open_gate()
        self.hardware.launcher.is_parked = False
        self.assert_refused(self.moves.push_deck_into_dealer)

    def test_cards_are_only_thrown_level_with_the_slots(self):
        self.assert_refused(self.moves.throw_card_into_slot)

    def test_dealer_needs_a_closed_gate(self):
        self.moves.open_gate()
        self.assert_refused(self.moves.launch_card)

    def test_base_waits_for_the_dealer(self):
        self.hardware.launcher.is_parked = False
        self.assert_refused(self.moves.turn_base, 10)
        self.assert_refused(self.moves.turn_base_until, lambda: True)


class BlankPartsTest(unittest.TestCase):
    def test_connect_names_the_blank_files(self):
        """Delete this test once every file in parts/ is written."""
        with self.assertRaisesRegex(NotWrittenYet, "parts/lift.py"):
            connect(StopSignal())


if __name__ == "__main__":
    unittest.main()
