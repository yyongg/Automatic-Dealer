"""The steps of a game. docs/game_loop.md has the diagram."""
from enum import Enum, auto


class Phase(Enum):
    HOME = auto()  # every part finds its starting position
    PLAYERS = auto()  # choose the number of players and their names
    SEATS = auto()  # learn where each player sits
    LOAD = auto()  # wait for someone to insert the deck
    SHUFFLE = auto()
    TRANSFER = auto()  # deck moves into the dealer
    DEAL_HOLE = auto()  # two cards to each player
    BET = auto()
    DEAL_BOARD = auto()  # flop, turn or river
    SHOWDOWN = auto()  # players agree on who won
    COLLECT = auto()  # eject the rest of the deck
    GAME_OVER = auto()  # only one player has chips left


# Where to continue after a fault, once everything is homed again. Other phases continue where they were.
AFTER_FAULT = {
    Phase.HOME: Phase.PLAYERS,
    Phase.SHUFFLE: Phase.LOAD,  # cards are all over the machine, so start again with the full deck
    Phase.TRANSFER: Phase.LOAD,
}
