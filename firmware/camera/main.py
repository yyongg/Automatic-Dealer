"""Reads a card each time you press Enter. Run train.py first."""
from capture import capture_photo
from recognize import recognize_card

while input("Enter = read a card, q = quit: ").strip().lower() != "q":
    photo = capture_photo()
    print(recognize_card(photo) or "No card recognized")
