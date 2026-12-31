"""
Camera - opens the camera the user chose in the list and reads frames from it.

Works for any camera:
  1. DirectShow, by its position in the list (works for most cameras).
  2. If DirectShow cannot give a picture: Media Foundation, the camera with the SAME NAME.
     Newer virtual cameras (e.g. DroidCam 7) open only there, and Media Foundation
     numbers the cameras in a different order - so we look them up by name, not by number.

Each way gets up to TRIES tries. Each try opens the camera and keeps reading frames for up
to WARM_UP_SECONDS, until 3 frames in a row are less than half pure black (a real picture).
Some cameras need a few tries (the GoPro), others need a few seconds to warm up (DroidCam).
Opening can be cancelled (`cancelled`, e.g. the user signs out or picks another camera while it opens):
it is checked between tries and while waiting, so the camera closes within about a second.
"""

import math
import time

import cv2
import numpy as np
from cv2_enumerate_cameras import enumerate_cameras
from pygrabber.dshow_graph import FilterGraph

TRIES = 3              # tries per way of opening (the GoPro needs a few)
WARM_UP_SECONDS = 2    # in each try: keep reading frames this long, waiting for a real picture
SETTLE_SECONDS = 1     # after each open, wait this long before reading frames
MIN_BAR = 0.10         # cut black side bars only if BOTH are at least 10% of the width (vertical GoPro)
ROTATIONS = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


class Camera:
    def __init__(self, index, rotation=0, cancelled=lambda: False):
        self.rotation = rotation          # degrees clockwise: 0, 90, 180 or 270 (e.g. a phone held upright)
        self.cancelled = cancelled        # returns True when opening should stop
        self.error = None
        self.cap = None
        opened_any = False
        for backend, backend_index in self._candidates(index):
            for _ in range(TRIES):
                if cancelled():
                    self.error = "cancelled"
                    return
                cap = cv2.VideoCapture(backend_index, backend)
                if not cap.isOpened():
                    cap.release()
                    break                      # this way can't open it -> try the next way
                opened_any = True
                if self._warm_up(cap) and not cancelled():
                    self.cap = cap
                    return
                cap.release()                  # no picture yet -> close and try again
        # it opened but never sent a picture -> another app uses it; it never opened -> not found
        self.error = "busy" if opened_any else "not_found"

    @staticmethod
    def _candidates(index):
        """The ways to open camera number `index` of list_cameras(), in order."""
        yield cv2.CAP_DSHOW, index
        names = list_cameras()
        if 0 <= index < len(names):
            wanted = names[index].strip().lower()
            for info in enumerate_cameras(cv2.CAP_MSMF):
                if info.name.strip().lower() == wanted:
                    yield cv2.CAP_MSMF, info.index

    def _warm_up(self, cap):
        """Keep reading frames (up to WARM_UP_SECONDS) until 3 in a row are real pictures.
        A camera that is ready passes in a moment; a slow one gets the time it needs."""
        Camera._has_image(cap)
        settle_end = time.time() + SETTLE_SECONDS   # let the camera start before we judge its picture
        while time.time() < settle_end and not self.cancelled():
            time.sleep(0.05)
        good, deadline = 0, time.time() + WARM_UP_SECONDS
        while time.time() < deadline and not self.cancelled():
            good = good + 1 if Camera._has_image(cap) else 0
            if good >= 3:
                return True
        return False

    @staticmethod
    def _has_image(cap):
        """A real picture = less than half of it is pure black."""
        ok, frame = cap.read()
        return ok and (frame == 0).mean() < 0.5

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            return None
        if self.rotation in ROTATIONS:
            frame = cv2.rotate(frame, ROTATIONS[self.rotation])
        return crop_black_sides(frame)

    def release(self):
        if self.cap is not None:
            self.cap.release()


def list_cameras():
    """The names of the cameras, in DirectShow order (shown in the camera dropdown)."""
    return FilterGraph().get_input_devices()


def crop_black_sides(frame):
    """Cuts fully black bars on the left and right (vertical camera); any other frame stays as it is."""
    dark = (frame[::10].max(axis=2) < 10).all(axis=0)   # every 10th row is enough, and fast
    cols = np.where(~dark)[0]
    if len(cols) == 0:
        return frame
    left, right = cols[0], frame.shape[1] - 1 - cols[-1]
    if min(left, right) < MIN_BAR * frame.shape[1]:
        return frame
    if abs(int(left) - int(right)) > 0.02 * frame.shape[1] or max(left, right) > 0.40 * frame.shape[1]:
        return frame                                   # not real camera bars (e.g. a hand) -> keep the full picture
    bar = max(left, right) / frame.shape[1] * 100                  # widest bar, in % of the width
    cut = int(math.ceil((bar + 0.1) * 2) / 2 / 100 * frame.shape[1])   # small margin, rounded up to 0.5% -> steady
    return np.ascontiguousarray(frame[:, cut:frame.shape[1] - cut])   # a real copy, so Qt and OpenCV can draw on it


if __name__ == "__main__":
    camera = Camera(0)
    print("error:", camera.error)
    while camera.error is None:
        frame = camera.read()
        if frame is None:
            break
        cv2.imshow("test", frame)
        if cv2.waitKey(1) == ord("q") or cv2.getWindowProperty("test", cv2.WND_PROP_VISIBLE) < 1:
            break
    camera.release()
    cv2.destroyAllWindows()