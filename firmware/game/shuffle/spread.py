"""First half of a shuffle pass: throw the cards from lift 1 into the slots."""
from collections.abc import Callable, Sequence

from game.movements import Movements


def spread(moves: Movements, plan: Sequence[int], report: Callable[[str], None]):
    """Throw one card into each slot of the plan, in order."""
    moves.start_shuffler()
    for number, slot in enumerate(plan, 1):
        report(f"Card {number} of {len(plan)}")
        moves.move_slots(slot)
        moves.throw_card_into_slot()
    moves.stop_shuffler()
