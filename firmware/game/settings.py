"""Numbers we choose. Numbers that have to be measured belong in the files in parts/."""

DECK_SIZE = 52
HOLE_CARDS = 2
BOARD_CARDS = (0, 3, 4, 5)  # cards on the board at preflop, flop, turn and river

SHUFFLE_PASSES = 3  # 1 is quick but leaves patterns; 3 is close to random
EXTRA_FEEDS = 3  # extra tries at the end of a pass or an eject, in case a feed missed
