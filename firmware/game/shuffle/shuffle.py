"""Shuffles the deck on lift 1. The deck is back on lift 1, level with the slots, at the end."""
from collections.abc import Callable

from game.movements import Movements
from game.parts.interfaces import Level
from game.settings import DECK_SIZE, EXTRA_FEEDS
from game.shuffle.restack import restack
from game.shuffle.slot_plan import random_slots
from game.shuffle.spread import spread


def shuffle(moves: Movements, passes: int, report: Callable[[str], None]):
    moves.move_lift(Level.SLOTS)
    for number in range(1, passes + 1):
        shuffle_once(moves, lambda text: report(f"Pass {number} of {passes}: {text}"))


def shuffle_once(moves: Movements, report: Callable[[str], None]):
    moves.home_slots()  # every pass, so that missed steps don't add up
    plan = random_slots(DECK_SIZE + EXTRA_FEEDS, moves.slot_count, moves.slot_capacity)
    spread(moves, plan, report)
    report("Restacking")
    restack(moves)
