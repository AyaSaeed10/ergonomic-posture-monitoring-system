"""
Extract points - runs each pose detector on every dataset picture and saves the body points to a CSV file.

Step 1 of training (slow, run once per detector; train.py then reads the CSV files in seconds).

Every picture is cropped with the SAME function the app uses (shared.camera.crop_black_sides),
so the detectors see exactly what they will see during monitoring.

Pictures are found anywhere under dataset/ (the folder name above the picture is its class):
    dataset/<class>/x.jpg                  -> split "train", person "unknown"
    dataset/_test/<class>/x.jpg            -> split "test",  person "unknown"
    dataset/<person>/<class>/x.jpg         -> split "train", person <person>
    dataset/_test/<person>/<class>/x.jpg   -> split "test",  person <person>

Output (one file per detector, one row per picture):
    training/output/points/points_<detector>.csv
    columns: file, class, person, split, width, height, found, then for every point i: p<i>_x, p<i>_y, p<i>_s
    (x, y in pixels of the cropped picture; s = the detector's score for that point, 1.0 if it has none).
    InstantHMR also saves its 3D points: p<i>_x3d, p<i>_y3d, p<i>_z3d (metres, centred on the body,
    camera axes: x right, y down, z away from the camera).
    found = 0 means no person was detected; the point columns are then empty.

Run from the project root, with the training environment active (training\\.venv\\Scripts\\activate):
    python -m training.extract_points                         (all three detectors)
    python -m training.extract_points mediapipe spinepose     (only these)
"""

import csv
import sys
from pathlib import Path

import cv2
import numpy as np
from tqdm import tqdm

from shared.camera import crop_black_sides
from shared.pose import MODEL as MEDIAPIPE_MODEL

ROOT = Path(__file__).resolve().parent.parent
DATASET = Path(__file__).resolve().parent / "dataset"
POINTS = Path(__file__).resolve().parent / "output" / "points"
INSTANTHMR_MODEL = ROOT / "models" / "instanthmr-small-fit1.onnx"   # mhr-body.onnx must be next to it
CLASSES = ["correct_pose", "back_bent_forward", "back_bent_backward", "back_bent_left", "back_bent_right",
           "neck_bent_forward", "neck_bent_backward", "neck_bent_left", "neck_bent_right"]


# ------------------------------------------------------------ detectors
# Each one: load once, then detect(bgr_picture) -> array (number of points, len(columns)), or None.
# Pictures are separate photos, not a video, so no smoothing or tracking between them.
# If several people are found, the biggest one (the user, closest to the camera) is kept.

class MediaPipe:
    points = 33
    columns = ("x", "y", "s")

    def __init__(self):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        self.mp = mp
        self.landmarker = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MEDIAPIPE_MODEL)),   # same heavy model as the app
            running_mode=vision.RunningMode.IMAGE, num_poses=1))

    def detect(self, frame):
        h, w = frame.shape[:2]
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        result = self.landmarker.detect(image)
        if not result.pose_landmarks:
            return None
        return np.array([(p.x * w, p.y * h, p.visibility or 0) for p in result.pose_landmarks[0]])


class SpinePose:
    points = 37
    columns = ("x", "y", "s")

    def __init__(self):
        from spinepose import SpinePoseEstimator
        self.model = SpinePoseEstimator(mode="small", detector="rfdetr", hardware_acceleration=False)  # as tested

    def detect(self, frame):
        keypoints, scores = self.model(frame)          # takes the BGR picture
        if len(keypoints) == 0:
            return None
        i = biggest(keypoints)
        return np.column_stack([keypoints[i], scores[i]])


class InstantHMR:
    points = 70
    columns = ("x", "y", "s", "x3d", "y3d", "z3d")

    def __init__(self):
        from third_party.instanthmr import PosePipeline
        # same settings as chosen for monitoring, but without pose_filter (it smooths between video frames)
        self.pipeline = PosePipeline(str(INSTANTHMR_MODEL), fit=1, device="cpu", detector="nano")

    def detect(self, frame):
        persons = self.pipeline(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).persons
        if not persons:
            return None
        i = biggest([p.joints_2d for p in persons])
        person = persons[i]
        return np.column_stack([person.joints_2d, np.ones(self.points),      # no per-point score
                                person.joints_3d_local])                     # 3D, metres


DETECTORS = {"mediapipe": MediaPipe, "spinepose": SpinePose, "instanthmr": InstantHMR}


def biggest(people):
    """Index of the person whose points cover the largest area."""
    sizes = [np.ptp(np.asarray(k)[:, 0]) * np.ptp(np.asarray(k)[:, 1]) for k in people]
    return int(np.argmax(sizes))


# ------------------------------------------------------------ pictures
def find_pictures():
    """(path, class, person, split) for every picture under dataset/."""
    pictures = []
    for path in sorted(DATASET.rglob("*.jpg")):
        parts = path.relative_to(DATASET).parts[:-1]        # folders between dataset/ and the file
        if not parts or parts[-1] not in CLASSES:
            continue
        split = "test" if parts[0] == "_test" else "train"
        rest = parts[1:-1] if split == "test" else parts[:-1]
        person = rest[0] if rest else "unknown"
        pictures.append((path, parts[-1], person, split))
    return pictures


def extract(name, pictures):
    print(f"\nLoading {name}...")
    detector = DETECTORS[name]()
    n = detector.points
    POINTS.mkdir(parents=True, exist_ok=True)
    out_path = POINTS / f"points_{name}.csv"
    header = ["file", "class", "person", "split", "width", "height", "found"]
    columns = detector.columns
    header += [f"p{i}_{c}" for i in range(n) for c in columns]
    decimals = [4 if c.endswith("3d") else 2 for c in columns] * n     # pixels: 2 decimals, metres: 4
    missed = 0
    with open(out_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for path, label, person, split in tqdm(pictures, desc=name, unit="pic"):
            frame = crop_black_sides(cv2.imread(str(path)))
            h, w = frame.shape[:2]
            points = detector.detect(frame)
            row = [path.relative_to(DATASET).as_posix(), label, person, split, w, h, int(points is not None)]
            if points is None:
                missed += 1
                row += [""] * (n * len(columns))
            else:
                row += [round(float(v), d) for v, d in zip(points.reshape(-1), decimals)]
            writer.writerow(row)
    print(f"{name}: {len(pictures) - missed}/{len(pictures)} pictures with a person -> {out_path}")
    if missed:
        print(f"  {missed} pictures had no person (found = 0); check them before training")


if __name__ == "__main__":
    names = sys.argv[1:] or list(DETECTORS)
    unknown = [n for n in names if n not in DETECTORS]
    if unknown:
        sys.exit(f"Unknown detector(s): {unknown}. Choose from: {list(DETECTORS)}")
    pictures = find_pictures()
    counts = {}
    for _, label, _, split in pictures:
        counts[(split, label)] = counts.get((split, label), 0) + 1
    print(f"Found {len(pictures)} pictures in {DATASET}")
    for label in CLASSES:
        print(f"  {label:20s} train {counts.get(('train', label), 0):4d}   test {counts.get(('test', label), 0):4d}")
    for name in names:
        extract(name, pictures)
