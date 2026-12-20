"""
Camera service - runs the camera and the pose detection in a background thread (QThread),
so the window never freezes. Sends every frame with its body points to the screen.
Also gives the screens list_cameras (the camera names for the dropdown).

Test alone (from the project root):
    python -m user_app.services.camera_service
"""

from PyQt5.QtCore import QThread, pyqtSignal

from shared.camera import Camera, list_cameras
from shared.pose import Pose

class CameraService(QThread):
    frame_ready = pyqtSignal(object, object)   # sends each new frame and its body points (None = no person)
    error = pyqtSignal(str)            # "not_found", "busy" or "disconnected"
    opened = pyqtSignal()              # the camera opened and works
    
    def __init__(self, index, rotation=0):
        super().__init__()
        self.index = index
        self.rotation = rotation
        self.running = True

    def run(self):
        camera = Camera(self.index, self.rotation)
        if camera.error:
            self.error.emit(camera.error)
            return
        self.opened.emit()
        pose = Pose()
        while self.running:
            frame = camera.read()
            if frame is None:
                self.error.emit("disconnected")
                break
            self.frame_ready.emit(frame, pose.detect(frame))
        camera.release()

    def stop(self):
        self.running = False
        self.wait()


if __name__ == "__main__":
    import sys
    from PyQt5.QtCore import QCoreApplication, QTimer

    app = QCoreApplication(sys.argv)
    service = CameraService(0)
    service.frame_ready.connect(lambda frame, points: print(frame.shape, "person" if points else "no person"))
    service.error.connect(print)
    service.start()
    QTimer.singleShot(8000, lambda: (service.stop(), app.quit()))
    app.exec_()