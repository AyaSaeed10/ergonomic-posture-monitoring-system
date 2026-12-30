"""
Classifier - decides the user's posture from one camera frame (used while monitoring).

    frame -> InstantHMR (body points, 2D + 3D) -> features (shared/features.py) -> trained model
          -> the posture class + the probability of each of the 9 classes

Uses exactly what the model was trained with (see training/README.md):
    model:      models/instanthmr_14+3d_gb.joblib (also says which detector and features it needs)
    InstantHMR: models/instanthmr-small-fit1.onnx (+ mhr-body.onnx next to it), fit 1, CPU, nano detector,
                no smoothing between frames (training used single pictures)
The frame must come from Camera.read() (already cropped, like the training pictures).
All training pictures show the user facing LEFT, so a user facing right is analysed on a mirrored frame (flip=True).

Test alone (from the project root):
    python -m app.services.classifier          (camera 1)
    python -m app.services.classifier 0        (camera 0)
    keys: f = flip on/off, q = quit
"""

import onnxruntime  # noqa: F401 - before PyQt5 (the test below uses it), else Windows crashes
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import joblib
import numpy as np

from shared.features import TABLES, features

MODELS = Path(__file__).resolve().parent.parent.parent / "models"
CLASSIFIER_MODEL = MODELS / "instanthmr_14+3d_gb.joblib"
INSTANTHMR_MODEL = MODELS / "instanthmr-small-fit1.onnx"   # mhr-body.onnx must be next to it


@dataclass
class Result:
    label: str              # the most likely class, e.g. "neck_bent_forward"
    probability: float      # how likely that class is (0-1)
    probabilities: dict     # {class: probability} for all 9 classes
    points: np.ndarray      # the 70 body points (x, y) in pixels of the frame that was given (not mirrored)


class PostureClassifier:
    def __init__(self):
        saved = joblib.load(CLASSIFIER_MODEL)
        self.model = saved["model"]
        self.detector = saved["detector"]          # "instanthmr"
        self.base, self.extra = saved["base"], saved["extra"]
        self.classes = list(self.model.classes_)
        # imported here, so the camera can be opened first (like shared/pose.py)
        from third_party.instanthmr import PosePipeline
        self.pipeline = PosePipeline(str(INSTANTHMR_MODEL), fit=1, device="cpu", detector="nano")

    def analyze(self, frame, flip=False):
        """BGR frame -> Result, or None if no person was found.
        flip=True: the user faces right, so the frame is mirrored first (the model only knows left-facing users)."""
        h, w = frame.shape[:2]
        image = cv2.cvtColor(cv2.flip(frame, 1) if flip else frame, cv2.COLOR_BGR2RGB)
        persons = self.pipeline(image).persons
        if not persons:
            return None
        person = max(persons, key=lambda p: np.ptp(p.joints_2d[:, 0]) * np.ptp(p.joints_2d[:, 1]))  # the biggest = the user
        points = np.column_stack([person.joints_2d, person.joints_3d_local])      # x, y, x3d, y3d, z3d
        values = features(points, self.detector, self.base, self.extra)
        probabilities = self.model.predict_proba(values.reshape(1, -1))[0]
        best = int(np.argmax(probabilities))
        points_2d = person.joints_2d.astype(float)
        if flip:                                    # back to the frame the caller gave (for drawing)
            points_2d[:, 0] = w - 1 - points_2d[:, 0]
        return Result(self.classes[best], float(probabilities[best]),
                      dict(zip(self.classes, map(float, probabilities))), points_2d)


if __name__ == "__main__":
    import sys
    from PyQt5.QtCore import QSettings
    from shared.camera import Camera, list_cameras

    index = int(sys.argv[1]) if len(sys.argv) > 1 else 1      # 0 = laptop camera, 1 = GoPro
    names = list_cameras()
    name = names[index] if index < len(names) else ""
    rotation = int(QSettings("ErgoMon", "UserApp").value(f"rotation/{name}", 0))   # the app's rotate button
    print("Loading the models...")
    classifier = PostureClassifier()      # load the models BEFORE opening the camera (test: does the order matter?)
    print(f"Opening camera {index} ({name}), rotation {rotation}...")
    camera = Camera(index, rotation)
    if camera.error:
        sys.exit(f"Camera {index}: {camera.error}")
    flip = False
    seen_open = False                     # the "what the model sees" window (only while flip is on)
    used = TABLES["instanthmr"].values()  # the points the features use
    while True:
        frame = camera.read()
        if frame is None:
            print("The camera stopped sending pictures.")
            break
        start = time.perf_counter()
        result = classifier.analyze(frame, flip)
        ms = (time.perf_counter() - start) * 1000
        lines = [f"{ms:.0f} ms ({1000 / ms:.1f} FPS)  flip={'on' if flip else 'off'}"]
        if flip:   # what the model sees: the mirrored frame, with the points where InstantHMR found them in it
            seen = cv2.flip(frame, 1)
            for i in used if result is not None else []:
                x = frame.shape[1] - 1 - result.points[i][0]
                cv2.circle(seen, (int(x), int(result.points[i][1])), 5, (0, 255, 0), -1)
            cv2.imshow("what the model sees", seen)
            seen_open = True
        elif seen_open:
            cv2.destroyWindow("what the model sees")
            seen_open = False
        if result is None:
            lines.append("no person")
        else:
            for i in used:
                cv2.circle(frame, (int(result.points[i][0]), int(result.points[i][1])), 5, (0, 255, 0), -1)
            top = sorted(result.probabilities.items(), key=lambda kv: -kv[1])[:3]
            lines += [f"{label}  {p:.2f}" for label, p in top]
        for n, text in enumerate(lines):
            y = 30 + n * 30
            cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
            cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("classifier test", frame)
        key = cv2.waitKey(1)
        if key == ord("f"):
            flip = not flip
        if key == ord("q") or cv2.getWindowProperty("classifier test", cv2.WND_PROP_VISIBLE) < 1:
            break
    camera.release()
    cv2.destroyAllWindows()
