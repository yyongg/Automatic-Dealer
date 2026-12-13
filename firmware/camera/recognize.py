"""Recognizes the card in a photo by comparing it with the photos saved by train.py.

The data folder holds box.json (the four corners of the bounding box) and one image per
training photo, cropped to the box, straightened, and named <card>_<number>.png, e.g. 4H_0.png.
"""
import json
from functools import cache
from pathlib import Path

import cv2
import numpy as np

DATA = Path(__file__).parent / "data"
BOX_FILE = DATA / "box.json"
CARDS = [rank + suit for suit in "SHDC" for rank in "A 2 3 4 5 6 7 8 9 10 J Q K".split()]

MIN_SCORE = 0.7  # a match below this (1 is perfect) counts as no card
MATCH_SIZE = 96  # images are shrunk to this many pixels on their longest side, for speed
TRIM = 0.2  # fraction cut off each edge of a training photo, so it can slide around to find its match


@cache  # read the file once
def load_box():
    """Return the bounding box chosen in train.py, as four [x, y] corners in order around the box."""
    if not BOX_FILE.exists():
        raise SystemExit("No training data yet. Run train.py first.")
    return json.loads(BOX_FILE.read_text())


def crop(photo, box):
    """Cut the four-cornered box out of the photo and straighten it into an upright rectangle."""
    corners = np.array(box, np.float32)
    top, right, bottom, left = np.linalg.norm(corners - np.roll(corners, -1, axis=0), axis=1)
    w, h = round(max(top, bottom)), round(max(left, right))
    rectangle = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    return cv2.warpPerspective(photo, cv2.getPerspectiveTransform(corners, rectangle), (w, h))


def shrink(image):
    scale = min(1, MATCH_SIZE / max(image.shape[:2]))
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA).astype(np.float32)


@cache  # read the files once
def load_training_photos():
    """Return a list of (card, trimmed image)."""
    photos = []
    for path in sorted(DATA.glob("*_*.png")):
        image = shrink(cv2.imread(str(path)))
        dy, dx = (round(side * TRIM) for side in image.shape[:2])
        photos.append((path.stem.split("_")[0], image[dy:-dy, dx:-dx]))
    if not photos:
        raise SystemExit("No training data yet. Run train.py first.")
    return photos


def recognize_card(photo):
    """Return the card in a photo from capture_photo(), e.g. "4H" or "10S", or None if there is no match."""
    image = shrink(crop(photo, load_box()))
    # OpenCV scores a perfectly flat area (all black or all white) as a perfect match. Faint noise prevents that.
    image += np.random.default_rng(0).normal(0, 2, image.shape).astype(np.float32)
    # Matching in colour also helps to tell red suits from black ones.
    score, card = max(
        (cv2.matchTemplate(image, known, cv2.TM_CCOEFF_NORMED).max(), card)
        for card, known in load_training_photos()
    )
    return card if score >= MIN_SCORE else None
