"""Empties the dealer at the end of a hand."""
from collections.abc import Callable, Mapping

from game.deal.deal import aim
from game.movements import Movements
from game.settings import EXTRA_FEEDS
from game.targets import BOARD, Target


def eject(moves: Movements, cards: int, positions: Mapping[Target, int], report: Callable[[str], None]):
    """Launch the remaining cards at the board, then face Player 1."""
    aim(moves, BOARD, positions)
    for number in range(1, cards + EXTRA_FEEDS + 1):
        report(f"Card {min(number, cards)} of {cards}")
        moves.launch_card()
    moves.stop_launcher()
    moves.turn_base(positions[0])  # if it no longer faces Player 1, the wheel slipped: re-aim the seats
