"""Plays whole hands on the simulated machine. Run from the firmware folder: python3 -m unittest discover -t . -s game/tests"""
import unittest
from queue import SimpleQueue
from time import monotonic, sleep

from game.loop.game_loop import GameLoop
from game.loop.phases import Phase
from game.loop.view import describe
from game.machine.logged import LoggedMachine
from game.machine.machine import Machine
from game.parts.faults import MachineFault, StopSignal
from game.parts.interfaces import Throw
from game.parts.simulated import simulate
from lcd_screen.rf_receiver import PuckPress


class GameLoopTest(unittest.TestCase):
    def start(self, players, pace=0):
        stop = StopSignal()
        self.hardware, self.cards = simulate(stop, pace)
        self.machine = Machine(self.hardware, stop)
        self.addCleanup(self.machine.close)
        self.pucks = SimpleQueue()
        # Every test also checks that no command is sent before the last one finished.
        self.machine_log = []
        self.addCleanup(lambda: self.assertEqual([line for line in self.machine_log if "ERROR" in line], []))
        self.loop = GameLoop(LoggedMachine(self.machine, self.machine_log.append), self.pucks)
        self.run_until(lambda: self.loop.phase == Phase.PLAYERS)
        self.loop.setup.count = players
        self.puck(0, "CALL")

    def run_until(self, condition, timeout=10):
        deadline = monotonic() + timeout
        while not condition():
            self.assertLess(monotonic(), deadline, f"Stuck in {self.loop.phase}, fault {self.loop.fault}")
            self.loop.tick()
            describe(self.loop)  # must never fail, whatever the moment
            sleep(0.0002)

    def wait(self):
        """Wait until the machine is free or has failed."""
        self.run_until(lambda: not self.loop._busy)

    def puck(self, seat, action):
        self.pucks.put(PuckPress(seat, action))
        self.loop.tick()

    def find_seats(self):
        for seat in [*range(self.loop.setup.count), "board"]:
            self.run_until(lambda: self.loop.target == seat)
            sleep(0.005)  # let the base turn a bit, so every position is different
            self.puck(0 if seat == "board" else seat, "CALL")
        self.run_until(lambda: self.loop.phase == Phase.LOAD)
        self.positions = dict(self.machine._positions)

    def start_hand(self):
        """Insert the deck and wait until the first betting round."""
        self.puck(0, "CALL")
        self.run_until(lambda: self.loop.phase == Phase.BET or self.loop.fault)

    def start_to_bet(self, players):
        self.start(players)
        self.find_seats()
        self.start_hand()

    def act(self, action):
        self.puck(self.loop.table.turn, action)
        self.wait()

    def all_in(self):
        self.act("RAISE")
        while self.loop.table.amount < self.loop.table.max_target:
            self.act("RAISE")
        self.act("CALL")
        self.act("CALL")

    def claim_pot(self):
        winner, other = self.loop.table.active[:2]
        self.puck(winner, "CALL")
        self.puck(other, "CALL")

    def cards_at(self, target):
        throw = Throw.BOARD if target == "board" else Throw.PLAYER
        return [card for card, position, thrown in self.cards.launched
                if position == self.positions[target] and thrown == throw]

    # Whole hands

    def test_hand_checked_to_the_end(self):
        self.start_to_bet(4)
        self.assertEqual([len(self.cards_at(seat)) for seat in range(4)], [2, 2, 2, 2])
        for board_cards in (3, 4, 5):
            for _ in range(4):
                self.act("CALL")
            self.assertEqual(len(self.cards_at("board")), board_cards)
        for _ in range(4):
            self.act("CALL")
        self.assertEqual(self.loop.phase, Phase.SHOWDOWN)
        self.claim_pot()
        self.run_until(lambda: self.loop.phase == Phase.LOAD)
        self.assertEqual(sorted(card for card, *_ in self.cards.launched), list(range(52)))

    def test_each_machine_step_waits_for_the_one_before(self):
        self.start_to_bet(2)
        for _ in range(4):  # check every street, then claim the pot
            self.act("CALL")
            self.act("CALL")
        self.claim_pot()
        self.run_until(lambda: self.loop.phase == Phase.LOAD)
        sent = [line for line in self.machine_log if line.startswith("-> ")]
        replies = [line for line in self.machine_log if line.startswith("<- ")]
        self.assertEqual([line.split("(")[0][3:] for line in sent],
                         ["home", "learn_position", "learn_position", "learn_position", "shuffle", "transfer",
                          "deal", "deal", "deal", "deal", "eject"])
        self.assertEqual(len(replies), len(sent))
        self.assertTrue(all(line.endswith(" done") for line in replies))
        # Hole cards, then flop, turn and river.
        self.assertEqual([line.count("'board'") for line in sent if line.startswith("-> deal")], [0, 3, 1, 1])
        self.assertEqual(sent[-1], "-> eject(43)")

    def test_hole_cards_start_left_of_the_dealer_button(self):
        self.start_to_bet(3)
        order = [position for _, position, _ in self.cards.launched]
        dealer = self.loop.table.dealer
        seats = [(dealer + offset) % 3 for offset in (1, 2, 3)] * 2
        self.assertEqual(order, [self.positions[seat] for seat in seats])

    def test_everyone_folds(self):
        self.start_to_bet(3)
        for _ in range(4):  # two players, two presses each
            self.act("FOLD")
        self.run_until(lambda: self.loop.phase == Phase.LOAD)
        self.assertEqual(self.cards.in_dealer, [])
        self.assertEqual(len(self.cards.launched), 52)

    def test_all_in_deals_the_whole_board_and_ends_the_game(self):
        self.start_to_bet(2)
        self.all_in()
        self.assertEqual(self.loop.phase, Phase.SHOWDOWN)
        self.assertEqual(len(self.cards_at("board")), 5)
        self.claim_pot()
        self.run_until(lambda: self.loop.phase == Phase.GAME_OVER)
        self.loop.on_button("ok")
        self.assertEqual(self.loop.phase, Phase.PLAYERS)

    def test_second_hand_moves_the_dealer_button(self):
        self.start_to_bet(2)
        dealer = self.loop.table.dealer
        self.act("FOLD")
        self.act("FOLD")
        self.run_until(lambda: self.loop.phase == Phase.LOAD)
        self.start_hand()
        self.assertEqual(self.loop.table.hand, 2)
        self.assertNotEqual(self.loop.table.dealer, dealer)

    # Missing cards

    def test_missing_hole_card_is_dealt_again(self):
        self.start(2)
        self.find_seats()
        self.hardware.launcher.misses = 1  # the first card goes to the seat left of the dealer
        self.start_hand()
        seat = self.loop.table.turn
        self.assertEqual(len(self.cards_at(seat)), 1)
        self.puck(seat, "DEAL")
        self.wait()
        self.assertEqual(len(self.cards_at(seat)), 2)
        self.assertEqual(self.loop.phase, Phase.BET)

    def test_missing_board_card_is_dealt_again(self):
        self.start_to_bet(2)
        self.hardware.launcher.misses = 1
        self.act("CALL")
        self.act("CALL")
        self.assertEqual(len(self.cards_at("board")), 2)
        self.puck(1, "DEAL")
        self.wait()
        self.assertEqual(len(self.cards_at("board")), 3)
        self.assertEqual(self.loop.phase, Phase.BET)

    def test_no_extra_card_once_betting_started(self):
        self.start_to_bet(3)
        self.act("CALL")
        self.puck(0, "DEAL")
        self.assertEqual(len(self.cards.launched), 6)
        self.assertIn("Too late", self.loop.notice)

    # Presses at the wrong time

    def test_presses_are_ignored_while_the_machine_moves(self):
        self.start(2)
        self.find_seats()
        self.puck(0, "CALL")
        self.assertEqual(self.loop.phase, Phase.SHUFFLE)
        self.puck(0, "CALL")
        self.assertIn("wait", self.loop.notice)

    def test_only_the_right_puck_confirms_a_seat(self):
        self.start(3)
        self.run_until(lambda: self.loop.target == 0)
        self.puck(2, "CALL")
        sleep(0.01)
        self.loop.tick()
        self.assertEqual(self.loop.target, 0)

    def test_seats_can_be_found_again(self):
        self.start(2)
        self.find_seats()
        self.loop.on_button("back")
        self.assertEqual(self.loop.phase, Phase.SEATS)
        self.find_seats()

    # Faults

    def fail_after(self, part, method, calls):
        """Make a part's method raise a fault once, after it has worked a number of times."""
        original = getattr(part, method)
        left = iter(range(calls))

        def wrapped(*args):
            if next(left, None) is None:
                setattr(part, method, original)
                raise MachineFault("Test part", "jammed")
            return original(*args)
        setattr(part, method, wrapped)

    def test_fault_while_dealing_continues_with_the_next_card(self):
        self.start(4)
        self.find_seats()
        self.fail_after(self.hardware.launcher, "launch_card", 3)
        self.start_hand()
        self.assertEqual((self.loop.phase, self.loop.fault.step), (Phase.DEAL_HOLE, "Test part"))
        self.loop.on_button("ok")
        self.run_until(lambda: self.loop.phase == Phase.BET)
        self.assertEqual([len(self.cards_at(seat)) for seat in range(4)], [2, 2, 2, 2])

    def test_fault_while_shuffling_starts_the_deck_again_but_not_the_hand(self):
        self.start(2)
        self.find_seats()
        self.fail_after(self.hardware.slot_pusher, "push", 1)
        self.start_hand()
        self.assertEqual(self.loop.phase, Phase.SHUFFLE)
        self.assertIn("Take out all the cards", describe(self.loop).detail)
        self.loop.on_button("ok")
        self.run_until(lambda: self.loop.phase == Phase.LOAD)
        self.start_hand()
        self.assertEqual((self.loop.phase, self.loop.table.hand), (Phase.BET, 1))

    def test_stop_interrupts_a_shuffle(self):
        self.start(2, pace=0.001)
        self.find_seats()
        self.puck(0, "CALL")
        sleep(0.02)
        self.loop.on_stop()
        self.run_until(lambda: self.loop.fault, timeout=1)
        self.assertEqual(self.loop.fault.step, "Stopped")

    def test_unexpected_error_becomes_a_fault(self):
        self.start(2)
        self.find_seats()
        self.hardware.gate.open = None  # calling it raises TypeError
        with self.assertLogs(level="ERROR"):
            self.start_hand()
        self.assertEqual(self.loop.fault.step, "Unexpected error")


if __name__ == "__main__":
    unittest.main()
