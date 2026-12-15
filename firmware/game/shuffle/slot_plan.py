"""Chooses a slot for every card. This is the part that makes the shuffle random."""
from random import SystemRandom


def random_slots(cards: int, slots: int, capacity: int, rng=SystemRandom()) -> list[int]:
    """Return a random slot for each card, never putting more than `capacity` cards in one slot."""
    if cards > slots * capacity:
        raise ValueError(f"{cards} cards don't fit in {slots} slots of {capacity}")
    space = [capacity] * slots
    plan = []
    for _ in range(cards):
        slot = rng.choice([s for s in range(slots) if space[s]])
        space[slot] -= 1
        plan.append(slot)
    return plan
