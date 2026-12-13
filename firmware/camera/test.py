"""Shows live video with the recognized card. Press q in the window to quit. Run train.py first."""
from capture import capture_photo
from display import show_video
from recognize import recognize_card

running = True
while running:
    photo = capture_photo()
    running = show_video(photo, recognize_card(photo))
