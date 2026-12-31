"""
Camera service - runs the camera and the body analysis in a background thread (QThread),
so the window never freezes. ONE camera for the whole app: it stays open while the user moves
between pages, and set_mode() decides what is done with each frame:

    "setup"       MediaPipe (shared/pose.py)          -> frame_ready(frame, points)     the setup screen
    "monitoring"  PostureClassifier (app/services/classifier.py) -> posture_ready(frame, result)  the monitoring screen
    "idle"        nothing: the camera only stays open (no analysis, nothing sent)

MediaPipe is loaded the first time setup mode is used; the posture classifier is loaded once per app run,
in the background when the app opens (preload_classifier), and shared by every camera.
Monitoring needs onnxruntime imported BEFORE PyQt5
(else Windows crashes): app/main.py imports it first. Also gives the screens list_cameras
(the camera names for the dropdown).

Test alone (from the project root): setup 5 s, idle 3 s, setup 3 s (monitoring is tested with app/services/classifier.py,
because this test loads PyQt5 first):
    python -m app.services.camera_service [camera number]
"""

import threading

from PyQt5.QtCore import QThread, pyqtSignal

from shared.camera import Camera, list_cameras
from shared.pose import Pose

MODES = ("setup", "monitoring", "idle")
_classifier = None                 # the posture classifier, loaded ONCE per app run and shared
_classifier_lock = threading.Lock()


def get_classifier():
    """The shared PostureClassifier. Loads it the first time; if it is still loading, waits for it."""
    global _classifier
    with _classifier_lock:
        if _classifier is None:
            from app.services.classifier import PostureClassifier
            _classifier = PostureClassifier()
        return _classifier


def preload_classifier():
    """Start loading the classifier in the background (called once when the app opens)."""
    threading.Thread(target=get_classifier, daemon=True).start()


class CameraService(QThread):
    frame_ready = pyqtSignal(object, object)     # setup: each frame and its MediaPipe points (None = no person)
    posture_ready = pyqtSignal(object, object)   # monitoring: each frame and its posture Result (None = no person)
    error = pyqtSignal(str)            # "not_found", "busy" or "disconnected"
    opened = pyqtSignal()              # the camera opened and works

    def __init__(self, index, rotation=0):
        super().__init__()
        self.index = index
        self.rotation = rotation
        self.running = True
        self.mode = "setup"            # what to do with each frame (see set_mode)
        self.flip = False              # monitoring: True if the user faces right (the model knows left only)

    def set_mode(self, mode, flip=False):
        """Change what is done with the frames, from the next frame on (the camera stays open)."""
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.flip = flip
        self.mode = mode

    def run(self):
        camera = Camera(self.index, self.rotation, cancelled=lambda: not self.running)
        if camera.error == "cancelled":    # stopped while opening (sign out, another camera): nothing to say
            return
        if camera.error:
            self.error.emit(camera.error)
            return
        self.opened.emit()
        pose = classifier = None       # loaded the first time they are needed
        while self.running:
            frame = camera.read()
            if frame is None:
                self.error.emit("disconnected")
                break
            if self.mode == "setup":
                pose = pose or Pose()
                self.frame_ready.emit(frame, pose.detect(frame))
            elif self.mode == "monitoring":
                classifier = classifier or get_classifier()   # shared: loaded at app start (waits if still loading)
                self.posture_ready.emit(frame, classifier.analyze(frame, self.flip))
            # "idle": the frame is read (keeps the camera alive) and dropped
        camera.release()

    def stop(self):
        self.running = False
        self.wait()


if __name__ == "__main__":
    import sys
    from PyQt5.QtCore import QCoreApplication, QTimer

    app = QCoreApplication(sys.argv)
    service = CameraService(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    service.frame_ready.connect(lambda frame, points: print("setup", frame.shape, "person" if points else "no person"))
    service.error.connect(print)
    service.start()
    QTimer.singleShot(5000, lambda: (print("-> idle (nothing printed now)"), service.set_mode("idle")))
    QTimer.singleShot(8000, lambda: (print("-> setup"), service.set_mode("setup")))
    QTimer.singleShot(11000, lambda: (service.stop(), app.quit()))
    app.exec_()
