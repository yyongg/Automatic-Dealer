"""Where a card can be sent: a seat number (0 is Player 1), or the board."""

BOARD = "board"
Target = int | str


def name_of(target: Target) -> str:
    return "the board" if target == BOARD else f"Player {target + 1}"
