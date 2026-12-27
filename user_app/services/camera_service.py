"""
Camera service - runs the camera and the body analysis in a background thread (QThread),
so the window never freezes. ONE camera for the whole app: it stays open while the user moves
between pages, and set_mode() decides what is done with each frame:

    "setup"       MediaPipe (shared/pose.py)          -> frame_ready(frame, points)     the setup screen
    "monitoring"  PostureClassifier (shared/classifier.py) -> posture_ready(frame, result)  the monitoring screen
    "idle"        nothing: the camera only stays open (no analysis, nothing sent)

Each model is loaded the first time its mode is used. Monitoring needs onnxruntime imported BEFORE PyQt5
(else Windows crashes): user_app/main.py imports it first. Also gives the screens list_cameras
(the camera names for the dropdown).

Test alone (from the project root): setup 5 s, idle 3 s, setup 3 s (monitoring is tested with shared/classifier.py,
because this test loads PyQt5 first):
    python -m user_app.services.camera_service [camera number]
"""

from PyQt5.QtCore import QThread, pyqtSignal

from shared.camera import Camera, list_cameras
from shared.pose import Pose

MODES = ("setup", "monitoring", "idle")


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
        camera = Camera(self.index, self.rotation)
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
                if classifier is None:     # loaded here, so screens that never monitor never load onnxruntime
                    from shared.classifier import PostureClassifier   # (onnxruntime must be imported before PyQt5:
                    classifier = PostureClassifier()                  #  user_app/main.py does it; takes a few seconds)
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
