"""A pretend machine, for running the game without any hardware.

It moves pretend cards around, so the tests can check that none get lost. Each movement takes
`pace` seconds.
"""
from game.parts.faults import StopSignal
from game.parts.hardware import Hardware
from game.parts.interfaces import Level, Throw
from game.settings import DECK_SIZE


class Cards:
    """Where every card is. Each list is a stack, bottom card first."""

    def __init__(self, slots: int):
        self._slots = slots
        self.insert_deck()

    def insert_deck(self):
        """Someone gathers all the cards and puts them on lift 1."""
        self.on_lift = list(range(DECK_SIZE))
        self.in_slots: list[list[int]] = [[] for _ in range(self._slots)]
        self.in_dealer: list[int] = []
        self.launched: list[tuple[int, int, Throw | None]] = []  # card, base position, throw


class SimulatedPart:
    def __init__(self, stop: StopSignal, pace: float, cards: Cards):
        self._stop = stop
        self._pace = pace
        self._cards = cards

    def _move(self):
        self._stop.sleep(self._pace)

    def stop(self):
        pass


class SimulatedLift(SimulatedPart):
    level: Level | None = None

    def home(self):
        self.move_to(Level.BOTTOM)

    def move_to(self, level):
        if self.level == Level.TOP and level == Level.SLOTS:
            self._cards.insert_deck()
        self.level = None
        self._move()
        self.level = level


class SimulatedSlots(SimulatedPart):
    count = 7
    capacity = 12
    push_stops = (0,)
    slot = 0

    def home(self):
        self.move_to(0)

    def move_to(self, slot):
        self._move()
        self.slot = slot


class SimulatedShuffler(SimulatedPart):
    is_parked = False

    def __init__(self, *args, slots: SimulatedSlots):
        super().__init__(*args)
        self._slots = slots

    def park(self):
        self._move()
        self.is_parked = True

    def start_roller(self):
        self._move()

    def feed_card(self):
        self.is_parked = False
        self._move()
        if self._cards.on_lift:
            self._cards.in_slots[self._slots.slot].append(self._cards.on_lift.pop())


class SimulatedPusher(SimulatedPart):
    is_home = False

    def push(self):
        self.is_home = False
        self._move()
        self._push_cards()

    def retract(self):
        self._move()
        self.is_home = True


class SimulatedSlotPusher(SimulatedPusher):
    def _push_cards(self):
        for slot in self._cards.in_slots:
            self._cards.on_lift.extend(slot)
            slot.clear()


class SimulatedLiftPusher(SimulatedPusher):
    def _push_cards(self):
        self._cards.in_dealer, self._cards.on_lift = self._cards.on_lift, []


class SimulatedGate(SimulatedPart):
    is_open = True

    def open(self):
        self._move()
        self.is_open = True

    def close(self):
        self._move()
        self.is_open = False


class SimulatedBase(SimulatedPart):
    position = 0

    def turn_to(self, position):
        self._move()
        self.position = position

    def turn_until(self, found):
        while not found():
            self._stop.sleep(max(self._pace, 0.001))
            self.position += 1
        return self.position


class SimulatedLauncher(SimulatedPart):
    is_parked = False
    throw: Throw | None = None
    misses = 0  # how many of the next launches fail to grab a card

    def __init__(self, *args, base: SimulatedBase):
        super().__init__(*args)
        self._base = base

    def park(self):
        self._move()
        self.is_parked = True

    def set_throw(self, throw):
        self.throw = throw

    def launch_card(self):
        self._move()
        if self.misses:
            self.misses -= 1
        elif self._cards.in_dealer:
            self._cards.launched.append((self._cards.in_dealer.pop(), self._base.position, self.throw))

    def stop(self):
        self.throw = None


def simulate(stop: StopSignal, pace: float = 0.03) -> tuple[Hardware, Cards]:
    cards = Cards(SimulatedSlots.count)
    common = (stop, pace, cards)
    slots = SimulatedSlots(*common)
    base = SimulatedBase(*common)
    return Hardware(
        lift=SimulatedLift(*common),
        slots=slots,
        shuffler=SimulatedShuffler(*common, slots=slots),
        slot_pusher=SimulatedSlotPusher(*common),
        lift_pusher=SimulatedLiftPusher(*common),
        gate=SimulatedGate(*common),
        launcher=SimulatedLauncher(*common, base=base),
        base=base,
    ), cards
