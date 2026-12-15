"""Takes photos with the Raspberry Pi camera."""
from functools import cache

# Exposure and white balance are fixed so that every photo looks the same.
# If you change any of these, run train.py again.
RESOLUTION = (1280, 720)
EXPOSURE_US = 25786  # raise this if the picture is too dark; lower it if a moving card is blurry
GAIN = 1.5
COLOUR_GAINS = (2.5, 1.4)  # red, blue


@cache  # start the camera once, on the first photo, then leave it running
def start_camera():
    from picamera2 import Picamera2  # only installed on the Pi

    camera = Picamera2()
    # Picamera2's "RGB888" gives arrays in blue-green-red order, which is what OpenCV uses.
    camera.configure(camera.create_video_configuration(main={"size": RESOLUTION, "format": "RGB888"}))
    camera.set_controls({
        "AeEnable": False,
        "AwbEnable": False,
        "ExposureTime": EXPOSURE_US,
        "AnalogueGain": GAIN,
        "ColourGains": COLOUR_GAINS,
    })
    camera.start()
    return camera


def capture_photo():
    """Take a photo now and return it as a BGR image (height x width x 3 array)."""
    # flush=True skips frames queued before this call, which could show the previous card.
    with start_camera().captured_request(flush=True) as request:
        return request.make_array("main")
