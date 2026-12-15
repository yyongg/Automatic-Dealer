"""Deals cards to seats and to the board."""
from collections.abc import Callable, Mapping, Sequence

from game.movements import Movements
from game.parts.interfaces import Throw
from game.targets import BOARD, Target


def deal(moves: Movements, targets: Sequence[Target], positions: Mapping[Target, int],
         dealt: Callable[[Target], None]):
    """Launch one card at each target, in order. Calls dealt(target) after each card."""
    for target in targets:
        aim(moves, target, positions)
        moves.launch_card()
        dealt(target)
    moves.stop_launcher()


def aim(moves: Movements, target: Target, positions: Mapping[Target, int]):
    moves.set_throw(Throw.BOARD if target == BOARD else Throw.PLAYER)  # speeds up while turning
    moves.turn_base(positions[target])
