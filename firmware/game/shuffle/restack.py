"""Second half of a shuffle pass: push the cards from the slots back onto lift 1."""
from game.movements import Movements


def restack(moves: Movements):
    for slot in moves.slot_push_stops:
        moves.move_slots(slot)
        moves.push_slots_onto_lift()
