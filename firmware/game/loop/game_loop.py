"""Runs the game: decides what happens next, and sends the machine one command at a time.

Everything here runs on the screen's thread and returns straight away. The screen calls tick()
many times a second and the on_...() methods when someone presses something.
"""
from dataclasses import dataclass, field
from queue import Empty, SimpleQueue

from game.loop.dealing_rules import (CardsDealt, board_targets, hole_card_targets, is_hand_over, is_showdown,
                                     mode_of)
from game.loop.phases import AFTER_FAULT, Phase
from game.machine.events import CardDealt, Done, Event, Fault, Progress
from game.machine.machine import Machine
from game.settings import SHUFFLE_PASSES
from game.targets import BOARD, Target
from lcd_screen.lcd import PokerTable
from lcd_screen.rf_receiver import PuckPress

MIN_PLAYERS, MAX_PLAYERS = 2, 8

# What the puck buttons do when nobody is betting, as buttons on the screen.
PUCK_AS_BUTTON = {"CALL": "ok", "RAISE": "right", "FOLD": "left"}

# Shown for a press made while the machine moves; cleared when the machine reports back.
WAIT_NOTICE = "Please wait for the machine"


@dataclass
class PlayerSetup:
    count: int = 4
    names: list[str] = field(default_factory=lambda: [""] * MAX_PLAYERS)


class GameLoop:
    def __init__(self, machine: Machine, puck_presses: SimpleQueue[PuckPress]):
        self.setup = PlayerSetup()
        self.table: PokerTable | None = None
        self.fault: Fault | None = None
        self.progress = ""
        self.notice = ""  # why the last press did nothing, or something players have to do
        self.betting_started = False  # in this round; until then, Button 4 reports a missing card

        self._machine = machine
        self._puck_presses = puck_presses
        self._busy = False  # a command is running and its Done or Fault has not been read yet
        self._recovering = False  # homing after a fault
        self._seats_to_learn: list[Target] = []
        self._dealt = CardsDealt()
        self._to_deal: list[Target] = []

        self._on_enter = {
            Phase.HOME: lambda: self._command(self._machine.home),
            Phase.PLAYERS: self._forget_table,
            Phase.SEATS: lambda: self._command(self._machine.learn_position, self.target),
            Phase.SHUFFLE: lambda: self._command(self._machine.shuffle, SHUFFLE_PASSES),
            Phase.TRANSFER: lambda: self._command(self._machine.transfer),
            Phase.DEAL_HOLE: lambda: self._command(self._machine.deal, self._to_deal),
            Phase.DEAL_BOARD: lambda: self._command(self._machine.deal, self._to_deal),
            Phase.COLLECT: lambda: self._command(self._machine.eject, self._dealt.left_in_dealer),
        }
        self._on_done = {
            Phase.HOME: lambda: self._enter(Phase.PLAYERS),
            Phase.SEATS: self._seat_learned,
            Phase.SHUFFLE: lambda: self._enter(Phase.TRANSFER),
            Phase.TRANSFER: self._start_hand,
            Phase.DEAL_HOLE: self._follow_table,
            Phase.DEAL_BOARD: self._board_dealt,
            Phase.COLLECT: self._hand_finished,
        }
        self._enter(Phase.HOME)

    # Called by the screen

    @property
    def target(self) -> Target | None:
        """Who the machine is dealing to, or looking for."""
        waiting = self._seats_to_learn if self.phase == Phase.SEATS else self._to_deal
        return waiting[0] if waiting else None

    @property
    def recovering(self) -> bool:
        return self._recovering

    def tick(self):
        for event in _drain(self._machine.events):
            self._on_event(event)
        for press in _drain(self._puck_presses):
            self._on_puck(press)

    def on_button(self, button: str):
        """A press on the screen: left, right, ok or back."""
        self.notice = ""
        if self.fault:
            if button == "ok":
                self._recover()
        elif self.phase == Phase.SEATS and not self._recovering:
            if button == "ok":
                self._machine.target_found()
        elif self._busy:
            self.notice = WAIT_NOTICE
        elif self.phase == Phase.PLAYERS:
            self._choose_players(button)
        elif self.phase == Phase.LOAD:
            if button == "ok":
                self._enter(Phase.SHUFFLE)
            elif button == "back":
                self._learn_seats()
        elif self.phase == Phase.GAME_OVER:
            if button == "ok":
                self._enter(Phase.PLAYERS)
        else:
            self._bet(lambda: self.table.press(button))

    def on_stop(self):
        if self._busy:
            self._machine.stop()
        else:
            self.notice = "Nothing is moving"

    # Presses

    def _on_puck(self, press: PuckPress):
        self.notice = ""
        if self.fault:
            self.notice = "Fix the machine, then press OK on the screen"
        elif self.phase == Phase.SEATS and not self._recovering:
            # Player 1 also confirms the board. A second press by the last player can't do it by accident.
            if press.puck == (0 if self.target == BOARD else self.target):
                self._machine.target_found()
        elif self._busy:
            self.notice = WAIT_NOTICE
        elif self.phase in (Phase.BET, Phase.SHOWDOWN):
            if press.action == "DEAL":
                self._card_missing(press.puck)
            else:
                self._bet(lambda: self.table.puck(press.puck, press.action))
        elif press.action in PUCK_AS_BUTTON:
            self.on_button(PUCK_AS_BUTTON[press.action])

    def _bet(self, press):
        """Pass a press to the poker table, then do whatever it leads to."""
        self.table.notice = ""
        before = self._betting_state()
        press()
        self.notice = self.table.notice
        if self._betting_state() != before:
            self.betting_started = True
            self._follow_table()

    def _betting_state(self):
        return mode_of(self.table), self.table.turn, self.table.street, self.table.pot

    def _card_missing(self, seat: int):
        """Deal again a card that never came out. It was counted as dealt, so uncount it first."""
        if self.betting_started:
            self.notice = "Too late to ask for a missing card: betting has started"
            return
        if not self.table.puck(seat, "DEAL"):
            self.notice = self.table.notice
            return
        target = BOARD if self._dealt.board else seat
        self._dealt.add(target, -1)
        self._to_deal = [target]
        self._enter(Phase.DEAL_BOARD if target == BOARD else Phase.DEAL_HOLE)

    def _choose_players(self, button: str):
        if button == "ok":
            names = self.setup.names[:self.setup.count]
            self.table = PokerTable(self.setup.count, names)
            self._learn_seats()
        else:
            step = {"left": -1, "right": 1}.get(button, 0)
            self.setup.count = max(MIN_PLAYERS, min(MAX_PLAYERS, self.setup.count + step))

    # Machine events

    def _on_event(self, event: Event):
        match event:
            case Progress(text):
                self.progress = text
            case CardDealt(target):
                self._dealt.add(target)
                self._to_deal.pop(0)
            case Fault():
                self._busy = self._recovering = False
                self.fault = event
            case Done():
                self._busy = False
                if self.notice == WAIT_NOTICE:
                    self.notice = ""
                if self._recovering:
                    self._recovering = False
                    self._enter(AFTER_FAULT.get(self.phase, self.phase))
                else:
                    self._on_done[self.phase]()

    def _recover(self):
        """Home every part again, then continue from where the fault happened."""
        self.fault = None
        self._recovering = True
        self._command(self._machine.home)

    # Moving between phases

    def _enter(self, phase: Phase):
        self.phase = phase
        if phase in self._on_enter:
            self._on_enter[phase]()

    def _command(self, command, *args):
        self.progress = ""
        self._busy = True
        command(*args)

    def _forget_table(self):
        self.table = None

    def _learn_seats(self):
        self._seats_to_learn = [*range(len(self.table.players)), BOARD]
        self._enter(Phase.SEATS)

    def _seat_learned(self):
        self._seats_to_learn.pop(0)
        self._enter(Phase.SEATS if self._seats_to_learn else Phase.LOAD)

    def _start_hand(self):
        if is_hand_over(self.table):  # a new table has already started its first hand
            self.table.new_hand()
        self._dealt = CardsDealt()
        self._to_deal = hole_card_targets(self.table)
        self.betting_started = False
        self._enter(Phase.DEAL_HOLE)

    def _board_dealt(self):
        self.notice = "Turn over the new cards on the board"
        self._follow_table()

    def _follow_table(self):
        """Go where the poker table is: more board cards, betting, the showdown, or the end of the hand."""
        self._to_deal = board_targets(self.table, self._dealt)
        if self._to_deal:
            self.betting_started = False
            self._enter(Phase.DEAL_BOARD)
        elif is_hand_over(self.table):
            self._enter(Phase.COLLECT)
        else:
            self._enter(Phase.SHOWDOWN if is_showdown(self.table) else Phase.BET)

    def _hand_finished(self):
        players_with_chips = sum(player.stack > 0 for player in self.table.players)
        self._enter(Phase.LOAD if players_with_chips > 1 else Phase.GAME_OVER)


def _drain(queue: SimpleQueue):
    while True:
        try:
            yield queue.get_nowait()
        except Empty:
            return
