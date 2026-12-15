"""The words on the screen at each moment."""
from dataclasses import dataclass

from game.loop.game_loop import GameLoop
from game.loop.phases import AFTER_FAULT, Phase
from game.targets import BOARD, name_of


@dataclass(frozen=True)
class View:
    title: str
    main: str
    detail: str
    buttons: str  # what the buttons do
    notice: str = ""


def describe(loop: GameLoop) -> View:
    if loop.fault:
        cards = "Take out all the cards" if AFTER_FAULT.get(loop.phase) == Phase.LOAD else "Clear the problem"
        return View(loop.fault.step, loop.fault.reason, f"{cards}, keep hands clear, then press OK",
                    "OK Continue", loop.notice)
    if loop.recovering:
        return View("Recovering", "Keep hands clear", "Finding starting positions", "", loop.notice)
    return View(*_PHASES[loop.phase](loop), loop.notice)


def _seats(loop):
    if loop.target == BOARD:
        return ("Finding the board", "Player 1: press a button",
                "when the machine faces the middle of the table", "OK It faces the board")
    name = loop.table.players[loop.target].name
    return "Finding seats", f"{name}: press a button", "when the machine faces you", f"OK It faces {name}"


def _dealing(loop):
    if loop.target is None:
        target = ""
    elif loop.target == BOARD:
        target = name_of(BOARD)
    else:
        target = loop.table.players[loop.target].name
    return "Dealing", f"Card for {target}" if target else "", "Cards stay face down", ""


def _betting(loop):
    title, main, detail, buttons = loop.table.lines()
    # The table's text offers "4 Card" at any time, but here it only reports a missing card.
    help_text = loop.table.puck_help().replace("    4 Card", "")
    missing = "" if loop.betting_started else "    4 Missing card"
    return title, main, detail, f"{buttons}\n{help_text}{missing}"


def _collecting(loop):
    return loop.table.last, "Collect all the cards", f"Ejecting the rest of the deck. {loop.progress}", ""


def _game_over(loop):
    winner = max(loop.table.players, key=lambda player: player.stack)
    return "Game over", f"{winner.name} wins", f"{winner.stack} chips", "OK New game"


_PHASES = {
    Phase.HOME: lambda loop: ("Starting", "Keep hands clear", "Finding starting positions", ""),
    Phase.PLAYERS: lambda loop: ("The House", f"{loop.setup.count} players", "", "< > Change    OK Start"),
    Phase.SEATS: _seats,
    Phase.LOAD: lambda loop: ("Ready", "Insert all 52 cards", "then press Button 1 or OK",
                              "OK Shuffle    Back Find seats again"),
    Phase.SHUFFLE: lambda loop: ("Shuffling", "Keep hands clear", loop.progress, ""),
    Phase.TRANSFER: lambda loop: ("Loading the dealer", "Keep hands clear", "", ""),
    Phase.DEAL_HOLE: _dealing,
    Phase.DEAL_BOARD: _dealing,
    Phase.BET: _betting,
    Phase.SHOWDOWN: _betting,
    Phase.COLLECT: _collecting,
    Phase.GAME_OVER: _game_over,
}
