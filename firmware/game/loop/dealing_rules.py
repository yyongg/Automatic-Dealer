"""Works out which cards the poker table needs. The table handles the betting and knows nothing of cards."""
from dataclasses import dataclass

from game.settings import BOARD_CARDS, DECK_SIZE, HOLE_CARDS
from game.targets import BOARD, Target
from lcd_screen.lcd import PokerTable


@dataclass
class CardsDealt:
    """Counts the cards dealt in this hand."""
    total: int = 0
    board: int = 0

    def add(self, target: Target, count: int = 1):
        self.total += count
        if target == BOARD:
            self.board += count

    @property
    def left_in_dealer(self) -> int:
        return DECK_SIZE - self.total


def mode_of(table: PokerTable) -> str:
    """The table's mode, ignoring that someone may be looking at the stacks."""
    return table.return_mode if table.mode == "stacks" else table.mode


def is_showdown(table: PokerTable) -> bool:
    return mode_of(table) in ("winner", "confirm_winner")


def is_hand_over(table: PokerTable) -> bool:
    return mode_of(table) == "done"


def hole_card_targets(table: PokerTable) -> list[Target]:
    """One card each around the table, starting left of the dealer button, then again."""
    seats = len(table.players)
    order = [(table.dealer + offset) % seats for offset in range(1, seats + 1)]
    return [seat for seat in order if seat in table.active] * HOLE_CARDS


def board_targets(table: PokerTable, dealt: CardsDealt) -> list[Target]:
    """The board cards still missing. An all-in hand skips to the showdown, which needs the full board."""
    if is_hand_over(table):
        return []
    needed = BOARD_CARDS[-1] if is_showdown(table) else BOARD_CARDS[table.street]
    return [BOARD] * (needed - dealt.board)
