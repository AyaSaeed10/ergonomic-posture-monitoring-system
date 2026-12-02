"""
Camera - opens the camera the user chose in the list and reads frames from it.

Works for any camera:
  1. DirectShow, by its position in the list (works for most cameras).
  2. If DirectShow cannot give a picture: Media Foundation, the camera with the SAME NAME.
     Newer virtual cameras (e.g. DroidCam 7) open only there, and Media Foundation
     numbers the cameras in a different order - so we look them up by name, not by number.
"""

import time

import cv2
from cv2_enumerate_cameras import enumerate_cameras
from pygrabber.dshow_graph import FilterGraph

WARM_UP_SECONDS = 3      # how long a camera may take to send a real picture
MIN_BRIGHTNESS = 10      # darker than this = a black frame (the camera is not ready / busy)


class Camera:
    def __init__(self, index):
        self.error = None
        self.cap = None
        opened_any = False
        for backend, backend_index in self._candidates(index):
            cap = cv2.VideoCapture(backend_index, backend)
            if not cap.isOpened():
                cap.release()
                continue
            opened_any = True
            if self._warm_up(cap):
                self.cap = cap
                return
            cap.release()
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

    @staticmethod
    def _warm_up(cap):
        """Read frames for up to WARM_UP_SECONDS, until 3 in a row are real pictures."""
        good, deadline = 0, time.time() + WARM_UP_SECONDS
        while time.time() < deadline:
            ok, frame = cap.read()
            good = good + 1 if ok and frame.mean() > MIN_BRIGHTNESS else 0
            if good >= 3:
                return True
            time.sleep(0.05)
        return False

    def read(self):
        ok, frame = self.cap.read()
        return frame if ok else None

    def release(self):
        if self.cap is not None:
            self.cap.release()


def list_cameras():
    """The names of the cameras, in DirectShow order (shown in the camera dropdown)."""
    return FilterGraph().get_input_devices()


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