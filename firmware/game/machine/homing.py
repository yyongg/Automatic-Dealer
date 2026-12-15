"""Puts every part in a known position. The order matters: pushers get out of the way first."""
from game.movements import Movements
from game.parts.interfaces import Level


def home(moves: Movements):
    moves.retract_pushers()
    moves.close_gate()
    moves.park_feeders()
    moves.home_slots()
    moves.home_lift()
    moves.move_lift(Level.TOP)
