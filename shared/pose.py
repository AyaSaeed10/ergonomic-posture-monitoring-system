"""
Pose - finds the body points with MediaPipe (PoseLandmarker, Tasks API) and smooths them.

Used on the camera setup screen (user_app/ui/setup_screen.py) and in the dataset capture tool.
Model: models/pose_landmarker_heavy.task. Every point is smoothed with a One-Euro filter.

Test alone (from the project root):
    python -m shared.pose
"""

import time
from pathlib import Path

import cv2
from OneEuroFilter import OneEuroFilter

MODEL = Path(__file__).resolve().parent.parent / "models" / "pose_landmarker_heavy.task"
MIN_VISIBILITY = 0.3          # a point counts as visible above this score
MIN_CUTOFF, BETA = 1.0, 0.01  # One-Euro smoothing: lower MIN_CUTOFF = steadier, higher BETA = less lag

# ear, shoulder, hip, knee (MediaPipe point numbers)
LEFT_SIDE = (7, 11, 23, 25)
RIGHT_SIDE = (8, 12, 24, 26)


class Pose:
    def __init__(self):
        # imported here, so the camera can be opened first (GoPro black-screen fix)
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        self.mp = mp
        self.landmarker = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL)),
            running_mode=vision.RunningMode.VIDEO))
        self.filters = {}

    def detect(self, frame):
        """BGR frame -> 33 points as (x, y, visibility), x/y in pixels; None if no person."""
        h, w = frame.shape[:2]
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        t = time.perf_counter()
        result = self.landmarker.detect_for_video(image, int(t * 1000))
        if not result.pose_landmarks:
            return None
        points = []
        for i, p in enumerate(result.pose_landmarks[0]):
            x = self._smooth((i, "x"), p.x * w, t)
            y = self._smooth((i, "y"), p.y * h, t)
            points.append((x, y, p.visibility or 0))
        return points

    def _smooth(self, key, value, t):
        if key not in self.filters:
            self.filters[key] = OneEuroFilter(30, mincutoff=MIN_CUTOFF, beta=BETA)
        return self.filters[key](value, t)


def draw_skeleton(frame, points):
    """Draws the visible ear, shoulder, hip and knee of both sides on the frame, in green."""
    for side in (LEFT_SIDE, RIGHT_SIDE):
        visible = [points[i] for i in side if points[i][2] > MIN_VISIBILITY]
        for x, y, _ in visible:
            cv2.circle(frame, (int(x), int(y)), 6, (0, 255, 0), -1)
        for a, b in zip(visible, visible[1:]):
            cv2.line(frame, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (0, 255, 0), 2)


if __name__ == "__main__":
    from shared.camera import Camera

    camera = Camera(1)    # 0 = laptop camera, 1 = GoPro
    pose = Pose()         # load the model after the camera is open
    while True:
        frame = camera.read()
        if frame is None:
            break
        points = pose.detect(frame)
        if points:
            draw_skeleton(frame, points)
        cv2.imshow("pose test", frame)
        if cv2.waitKey(1) == ord("q") or cv2.getWindowProperty("pose test", cv2.WND_PROP_VISIBLE) < 1:
            break
    camera.release()
    cv2.destroyAllWindows()