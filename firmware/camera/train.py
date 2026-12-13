"""Records the training photos: choose the bounding box, then show each card when asked.

Everything is saved in the data folder. Run this again to add more photos of each card, which
makes recognition more reliable, or to pick up where you left off.
"""
import json

import cv2

from capture import capture_photo
from display import choose_box
from recognize import BOX_FILE, CARDS, DATA, crop, load_box


def photos_of(card):
    return list(DATA.glob(f"{card}_*.png"))


def start_over():
    """Choose a new bounding box and delete the old photos, which only fit the old box."""
    box = None
    while box is None:
        input("Put any card in front of the camera and press Enter.")
        print("In the window, click the four corners of a box around the rank and small suit in the card's")
        print("corner. Follow the card's slant, leave a small gap, and leave out the large suit symbols.")
        print("Click in this order, as if reading the card: top left, top right, bottom right, bottom left.")
        box = choose_box(capture_photo())
    DATA.mkdir(exist_ok=True)
    for card in CARDS:
        for path in photos_of(card):
            path.unlink()
    BOX_FILE.write_text(json.dumps(box))
    load_box.cache_clear()


def record_cards():
    """Ask for each card once, starting with the cards that have the fewest photos."""
    cards = sorted(CARDS, key=lambda card: len(photos_of(card)))
    saved = []  # the photo saved for each card so far, or None if it was skipped
    print("Enter = take photo, s = skip this card, b = go back one card, q = quit")
    while len(saved) < len(cards):
        card = cards[len(saved)]
        choice = input(f"[{len(saved) + 1}/{len(cards)}] Show {card}: ").strip().lower()
        if choice == "":
            path = DATA / f"{card}_{len(photos_of(card))}.png"
            cv2.imwrite(str(path), crop(capture_photo(), load_box()))
            saved.append(path)
        elif choice == "s":
            saved.append(None)
        elif choice == "b" and saved:
            path = saved.pop()
            if path:
                path.unlink()
        elif choice == "q":
            break
    print(f"Saved {sum(path is not None for path in saved)} photos in {DATA}")


def main():
    if not BOX_FILE.exists() or input(
        "Training data already exists. Enter = add more photos, new = delete it and start over: "
    ).strip().lower() == "new":
        start_over()
    record_cards()


if __name__ == "__main__":
    main()
