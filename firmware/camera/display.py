"""Windows on the Pi's screen: choosing the bounding box, and the live video."""
import cv2
import numpy as np

from recognize import load_box

RED = (0, 0, 255)
MIN_SIDE = 20  # pixels


def draw(photo, points, text):
    """Return a copy of the photo with the points joined up and text at the top."""
    frame = photo.copy()
    cv2.polylines(frame, [np.array(points, np.int32).reshape(-1, 1, 2)], len(points) == 4, RED, 2)
    for x, y in points:
        cv2.circle(frame, (x, y), 4, RED, -1)
    cv2.putText(frame, text, (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, RED, 2)
    return frame


def is_valid_box(points):
    """Four corners that go around the box without crossing over, and are not too close together."""
    if len(points) != 4:
        return False
    corners = np.array(points, np.int32)
    sides = np.linalg.norm(corners - np.roll(corners, -1, axis=0), axis=1)
    return sides.min() >= MIN_SIDE and cv2.isContourConvex(corners)


def choose_box(photo):
    """Let the user click the box's four corners. Return them as [x, y] points, or None to retake the photo."""
    window = "Choose box"
    names = ["top left", "top right", "bottom right", "bottom left"]
    points = []

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
            points.append([x, y])

    while True:
        if len(points) < 4:
            text = f"Click the {names[len(points)]} corner"
        elif is_valid_box(points):
            text = "Enter = save"
        else:
            text = "Box is too small or its sides cross"
        cv2.imshow(window, draw(photo, points, text + "  (r = redo, t = retake photo)"))
        cv2.setMouseCallback(window, on_mouse)  # every time, in case the window was closed and reopened
        key = cv2.waitKey(20) & 0xFF
        if key == ord("r"):
            points.clear()
        elif key == ord("t") or (key in (10, 13) and is_valid_box(points)):
            break
    cv2.destroyAllWindows()
    cv2.waitKey(1)  # lets the window actually close
    return None if key == ord("t") else points


def show_video(photo, card):
    """Show one frame of video with the box and the recognized card. Return False once the user presses q."""
    cv2.imshow("Card recognition (q = quit)", draw(photo, load_box(), card or "No card"))
    return cv2.waitKey(1) & 0xFF != ord("q")
