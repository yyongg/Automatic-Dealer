"""Takes photos with the Raspberry Pi camera."""
from functools import cache

# Exposure and white balance are fixed so that every photo looks the same.
# If you change any of these, run train.py again.
RESOLUTION = (1280, 720)
EXPOSURE_US = 25786  # raise this if the picture is too dark; lower it if a moving card is blurry
GAIN = 1.5
COLOUR_GAINS = (2.5, 1.4)  # red, blue
# Focus, for cameras with autofocus (Camera Module 3): 1 / distance to the card in metres,
# e.g. 10 = 10 cm. Cameras without autofocus ignore this; focus them by turning the lens.
FOCUS = 12.0


@cache  # start the camera once, on the first photo, then leave it running
def start_camera():
    from libcamera import controls  # only installed on the Pi
    from picamera2 import Picamera2

    camera = Picamera2()
    # Picamera2's "RGB888" gives arrays in blue-green-red order, which is what OpenCV uses.
    camera.configure(camera.create_video_configuration(main={"size": RESOLUTION, "format": "RGB888"}))
    settings = {
        "AeEnable": False,
        "AwbEnable": False,
        "ExposureTime": EXPOSURE_US,
        "AnalogueGain": GAIN,
        "ColourGains": COLOUR_GAINS,
    }
    if "LensPosition" in camera.camera_controls:  # the camera has autofocus: fix the focus instead
        settings.update({"AfMode": controls.AfModeEnum.Manual, "LensPosition": FOCUS})
    camera.set_controls(settings)
    camera.start()
    return camera


def capture_photo():
    """Take a photo now and return it as a BGR image (height x width x 3 array)."""
    # flush=True skips frames queued before this call, which could show the previous card.
    with start_camera().captured_request(flush=True) as request:
        return request.make_array("main")
