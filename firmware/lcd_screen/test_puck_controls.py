"""Check the RF message parsing and puck controls without hardware.

Run: python3 test_puck_controls.py   (or pytest)
"""

from lcd import BET_STEP, STARTING_STACK, PokerTable
from rf_receiver import Packet, PuckPress, parse_message, parse_rcv


def test_parse_rcv():
    assert parse_rcv("+RCV=0,11,puck3:RAISE,-42,11\r\n") == Packet(0, "puck3:RAISE", -42, 11)
    # The data is cut by its length, so commas inside it are kept.
    assert parse_rcv("+RCV=5,3,a,b,-10,-2") == Packet(5, "a,b", -10, -2)
    for line in ("+OK", "+READY", "+ERR=4", "+RCV=0,20,short,-1,1", "+RCV=x,1,a,-1,1", ""):
        assert parse_rcv(line) is None, line


def test_parse_message():
    assert parse_message("puck0:CALL") == PuckPress(0, "CALL")
    assert parse_message("puck7:deal", rssi=-50) == PuckPress(7, "DEAL", -50)
    assert parse_message("puck2 FOLD") == PuckPress(2, "FOLD")
    for data in ("puck8:CALL", "puck12:CALL", "puck1:JUMP", "button 1 pressed", "puck:CALL"):
        assert parse_message(data) is None, data


def test_turn_order_and_call():
    table = PokerTable(3)
    first = table.turn
    other = (first + 1) % 3
    table.puck(other, "CALL")
    assert table.turn == first and "Not your turn" in table.notice
    table.puck(first, "CALL")  # Nothing bet yet, so this is a check.
    assert table.turn == other and table.last.endswith("Check")


def test_raise_with_steps_then_call():
    table = PokerTable(2)
    bettor = table.turn
    caller = 1 - bettor
    table.puck(bettor, "RAISE")
    assert table.mode == "amount" and table.amount == BET_STEP
    table.puck(bettor, "RAISE")
    table.puck(bettor, "RAISE")
    table.puck(bettor, "FOLD")  # In amount entry, FOLD lowers the bet.
    assert table.amount == 2 * BET_STEP
    table.puck(bettor, "CALL")  # Confirm.
    assert table.players[bettor].stack == STARTING_STACK - 2 * BET_STEP
    assert table.turn == caller
    table.puck(caller, "CALL")
    assert table.pot == 4 * BET_STEP and table.street == 1


def test_raise_prompt_shows_puck_controls():
    table = PokerTable(2)
    seat = table.turn
    table.puck(seat, "CALL")  # Check, so the next player faces no bet...
    table.puck(table.turn, "RAISE")  # ...and bets.
    assert table.lines()[1].endswith(f"bet by {BET_STEP}?")
    assert table.lines()[3] == f"RAISE +{BET_STEP}   FOLD -{BET_STEP}   CALL Submit"
    table.puck(table.turn, "CALL")
    table.puck(table.turn, "RAISE")  # Facing a bet, so this is a raise.
    table.puck(table.turn, "RAISE")
    assert table.raise_by == 2 * BET_STEP
    assert table.lines()[1].endswith(f"raise by {2 * BET_STEP}?")
    assert table.lines()[2].startswith(f"To {3 * BET_STEP}, you pay {3 * BET_STEP}")


def test_fold_below_minimum_then_call_cancels_bet():
    table = PokerTable(2)
    seat = table.turn
    table.puck(seat, "RAISE")
    table.puck(seat, "FOLD")  # Below the minimum: raise by 0.
    assert table.mode == "amount" and table.raise_by == 0
    assert table.lines()[3].startswith("CALL Cancel")
    table.puck(seat, "CALL")
    assert table.mode == "play" and table.pot == 0 and table.turn == seat
    assert "cancelled" in table.notice


def test_extra_fold_presses_never_fold_the_hand():
    table = PokerTable(2)
    seat = table.turn
    table.puck(seat, "RAISE")
    table.puck(seat, "RAISE")
    for _ in range(6):
        table.puck(seat, "FOLD")
    assert table.mode == "amount" and table.raise_by == 0
    assert not table.players[seat].folded
    table.puck(seat, "RAISE")  # Back to the minimum.
    assert table.raise_by == BET_STEP


def test_raise_stops_at_what_everyone_can_match():
    table = PokerTable(2)
    seat = table.turn
    table.players[1 - seat].stack = 3 * BET_STEP
    for _ in range(5):
        table.puck(seat, "RAISE")
    assert table.amount == 3 * BET_STEP and "most every player" in table.notice
    table.puck(seat, "CALL")
    assert table.players[seat].stack == STARTING_STACK - 3 * BET_STEP


def test_fold_needs_second_press():
    table = PokerTable(3)
    seat = table.turn
    table.puck(seat, "FOLD")
    assert table.mode == "confirm_fold"
    table.puck(seat, "CALL")  # Cancel.
    assert table.mode == "play" and not table.players[seat].folded
    table.puck(seat, "FOLD")
    table.puck(seat, "FOLD")
    assert table.players[seat].folded and table.turn != seat


def test_showdown_claim_needs_another_player():
    table = PokerTable(2)
    for _ in range(4):  # Check down all four streets.
        table.puck(table.turn, "CALL")
        table.puck(table.turn, "CALL")
    assert table.mode == "winner"
    table.puck(1, "CALL")
    assert table.mode == "confirm_winner"
    table.puck(1, "CALL")
    assert table.mode == "confirm_winner" and "Another player" in table.notice
    table.puck(0, "FOLD")
    assert table.mode == "winner"  # Claim rejected.
    table.puck(1, "CALL")
    table.puck(0, "CALL")
    assert table.mode == "done" and table.last.startswith("P2 wins")
    table.puck(0, "CALL")
    assert table.mode == "play" and table.hand == 2


def test_deal_and_bad_seat():
    table = PokerTable(3)
    assert table.puck(2, "DEAL") is True
    assert table.puck(5, "CALL") is False and "no seat" in table.notice
    seat = table.turn
    table.puck(seat, "FOLD")
    table.puck(seat, "FOLD")
    assert table.puck(seat, "DEAL") is False


def test_puck_closes_stack_view():
    table = PokerTable(2)
    seat = table.turn
    table.press("back")
    assert table.mode == "stacks"
    table.puck(seat, "CALL")
    assert table.mode == "play" and table.turn != seat


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok  {name}")
