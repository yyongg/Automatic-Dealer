"""Moves the shuffled deck from lift 1 into the dealer, then sends lift 1 back up."""
from game.movements import Movements
from game.parts.interfaces import Level


def transfer(moves: Movements):
    moves.move_lift(Level.BOTTOM)
    moves.open_gate()
    moves.push_deck_into_dealer()
    moves.close_gate()
    moves.move_lift(Level.TOP)
