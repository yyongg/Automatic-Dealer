"""Windows on the Pi's screen: choosing the bounding box, and the live video."""
import cv2

from recognize import load_box

RED = (0, 0, 255)
MIN_BOX = 20  # pixels


def choose_box(photo):
    """Let the user drag a box on the photo. Return [x, y, width, height], or None if they cancelled."""
    box = [int(value) for value in cv2.selectROI("Choose box", photo)]
    cv2.destroyAllWindows()
    cv2.waitKey(1)  # lets the window actually close
    return box if min(box[2:]) >= MIN_BOX else None


def show_video(photo, card):
    """Show one frame of video with the box and the recognized card. Return False once the user presses q."""
    x, y, w, h = load_box()
    frame = photo.copy()
    cv2.rectangle(frame, (x, y), (x + w, y + h), RED, 2)
    cv2.putText(frame, card or "No card", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, RED, 3)
    cv2.imshow("Card recognition (q = quit)", frame)
    return cv2.waitKey(1) & 0xFF != ord("q")
