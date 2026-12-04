"""
Radix sort that uses the machine's bins as buckets.

Deck lists are written top card first, e.g. ["1A", "5S", "8H", "3D", ...].
Machine assumptions: the dispenser deals the top card first, each bin is a stack
(new cards land on top), and the bins are collected with bin 0 on the bottom and
bin 6 on top.
"""


def sort_plan(deck: list[str], target: list[str], n_bins: int = 7) -> list[list[int]]:
    """Return the bin for every card, pass by pass, to turn `deck` into `target`.

    Result: one list per pass of bin numbers, in the order the cards are dealt.
    Between passes, stack the bins back into a deck (bin 0 on the bottom).
    """
    if sorted(deck) != sorted(target) or len(set(target)) != len(target):
        raise ValueError("deck and target must contain the same unique cards")

    n = len(target)
    passes = 1
    while n_bins ** passes < n:
        passes += 1

    # Each card's address: its target position spread evenly over n_bins**passes.
    address = {card: t * n_bins ** passes // n for t, card in enumerate(target)}

    plan: list[list[int]] = []
    for p in range(passes):
        bins: list[list[str]] = [[] for _ in range(n_bins)]
        moves: list[int] = []
        for card in deck:
            digit = address[card] // n_bins ** p % n_bins
            # Bins reverse the cards, so flip the numbering every pass (last pass flipped).
            b = digit if (passes - 1 - p) % 2 else n_bins - 1 - digit
            bins[b].append(card)
            moves.append(b)
        plan.append(moves)
        # New deck, top first: bin 6 (top card first), then bin 5, ... bin 0.
        deck = [card for stack in reversed(bins) for card in reversed(stack)]

    assert deck == list(target)
    return plan


if __name__ == "__main__":
    import random

    full = [r + s for s in "SHDC" for r in "A 2 3 4 5 6 7 8 9 10 J Q K".split()]
    for _ in range(1000):
        sort_plan(random.sample(full, 52), random.sample(full, 52))  # raises if a plan is wrong
    plan = sort_plan(random.sample(full, 52), random.sample(full, 52))
    print(f"1000 random decks sorted in {len(plan)} passes")
    for p, bins in enumerate(plan, 1):
        print(f"pass {p}:", bins)
