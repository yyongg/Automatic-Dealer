"""Single movements of the machine, each refused if it could jam or break something.

The shuffle and deal steps move the machine only through this class, so the safety rules are all here.
"""
from collections.abc import Callable

from game.parts.faults import MachineFault
from game.parts.hardware import Hardware
from game.parts.interfaces import Level, Throw


def _require(ok: bool, step: str, reason: str):
    if not ok:
        raise MachineFault(step, f"Not safe to move: {reason}")


class Movements:
    def __init__(self, hardware: Hardware):
        self._hw = hardware

    # Lift 1

    def home_lift(self):
        self._require_pushers_home("Lift 1")
        self._hw.lift.home()

    def move_lift(self, level: Level):
        self._require_pushers_home("Lift 1")
        self._hw.lift.move_to(level)

    # Slots

    @property
    def slot_count(self) -> int:
        return self._hw.slots.count

    @property
    def slot_capacity(self) -> int:
        return self._hw.slots.capacity

    @property
    def slot_push_stops(self):
        return self._hw.slots.push_stops

    def home_slots(self):
        _require(self._hw.slot_pusher.is_home, "Slots", "the slot pusher is out")
        self._hw.slots.home()

    def move_slots(self, slot: int):
        _require(self._hw.slot_pusher.is_home, "Slots", "the slot pusher is out")
        self._hw.slots.move_to(slot)

    # Shuffler

    def start_shuffler(self):
        self._hw.shuffler.start_roller()

    def throw_card_into_slot(self):
        _require(self._hw.lift.level == Level.SLOTS, "Shuffler", "lift 1 is not level with the slots")
        _require(self._hw.slot_pusher.is_home, "Shuffler", "the slot pusher is out")
        self._hw.shuffler.feed_card()

    def stop_shuffler(self):
        self._hw.shuffler.stop()
        self._hw.shuffler.park()

    # Pushers and gate

    def retract_pushers(self):
        self._hw.slot_pusher.retract()
        self._hw.lift_pusher.retract()

    def push_slots_onto_lift(self):
        _require(self._hw.lift.level == Level.SLOTS, "Slot pusher", "lift 1 is not level with the slots")
        _require(self._hw.shuffler.is_parked, "Slot pusher", "the shuffler's feeder is in the way")
        self._hw.slot_pusher.push()
        self._hw.slot_pusher.retract()

    def push_deck_into_dealer(self):
        _require(self._hw.lift.level == Level.BOTTOM, "Lift pusher", "lift 1 is not at the bottom")
        _require(self._hw.gate.is_open, "Lift pusher", "the gate is closed")
        _require(self._hw.launcher.is_parked, "Lift pusher", "the dealer's weight or feeder is in the way")
        self._hw.lift_pusher.push()
        self._hw.lift_pusher.retract()

    def open_gate(self):
        self._hw.gate.open()

    def close_gate(self):
        _require(self._hw.lift_pusher.is_home, "Gate", "the lift pusher is in the way")
        self._hw.gate.close()

    # Dealer and base

    def park_feeders(self):
        self._hw.shuffler.park()
        self._hw.launcher.park()

    def set_throw(self, throw: Throw):
        self._hw.launcher.set_throw(throw)

    def launch_card(self):
        _require(not self._hw.gate.is_open, "Dealer", "the gate is open")
        self._hw.launcher.launch_card()

    def stop_launcher(self):
        self._hw.launcher.stop()

    def turn_base(self, position: int):
        self._require_launcher_parked()
        self._hw.base.turn_to(position)

    def turn_base_until(self, found: Callable[[], bool]) -> int:
        self._require_launcher_parked()
        return self._hw.base.turn_until(found)

    # Rules used more than once

    def _require_pushers_home(self, step: str):
        _require(self._hw.slot_pusher.is_home, step, "the slot pusher is out")
        _require(self._hw.lift_pusher.is_home, step, "the lift pusher is out")

    def _require_launcher_parked(self):
        _require(self._hw.launcher.is_parked, "Base", "the dealer is launching a card")
