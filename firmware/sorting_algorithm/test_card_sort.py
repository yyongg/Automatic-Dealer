"""Sort a random deck into standard order and show each step. Run: python test_card_sort.py"""

import random

from card_sort import sort_plan

# Standard order, top first: A-K of spades, then hearts, diamonds, clubs.
STANDARD = [r + s for s in "SHDC" for r in "A 2 3 4 5 6 7 8 9 10 J Q K".split()]


def run_pass(deck: list[str], bins: list[int]) -> list[str]:
    """Model one pass: deal top card first onto stacks, restack with bin 0 on the bottom."""
    stacks: list[list[str]] = [[] for _ in range(7)]  # each stack: bottom ... top
    for card, b in zip(deck, bins, strict=True):
        stacks[b].append(card)
    return [card for stack in stacks for card in stack][::-1]  # top first


def test_random_to_standard():
    deck = random.sample(STANDARD, 52)
    print("input: ", deck)

    plan = sort_plan(deck, STANDARD)
    for p, bins in enumerate(plan, 1):
        print(f"\npass {p} bins:", bins)
        deck = run_pass(deck, bins)
        print(f"after pass {p}:", deck)

    print("\noutput:", deck)
    assert deck == STANDARD


if __name__ == "__main__":
    test_random_to_standard()
    print("\npassed")
