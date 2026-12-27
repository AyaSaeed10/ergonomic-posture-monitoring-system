"""
Target pose - the ideal sitting pose that the camera setup compares every user to.

Record it once (from the project root):
    python -m shared.target_pose
Sit in the ideal spot and press s. Your points are averaged over 2 seconds
and saved to models/target_pose.json. The app reads them with load().
"""

import json
import time
from pathlib import Path

import cv2
import numpy as np

from shared.pose import MIN_VISIBILITY, Pose, draw_skeleton

FILE = Path(__file__).resolve().parent.parent / "models" / "target_pose.json"
RECORD_SECONDS = 2


def load():
    """33 points as (x, y, visibility) in picture heights: x from the picture's centre, y from the top.
    So the outline keeps its shape on any camera. None if not recorded yet."""
    if not FILE.exists():
        return None
    data = json.loads(FILE.read_text())
    rec_w, rec_h = data["image_size"]
    return [[(x - 0.5) * rec_w / rec_h, y, v] for x, y, v in data["points"]]


def to_pixels(x, y, w, h):
    """A target point -> pixels on a w x h frame."""
    return w / 2 + x * h, y * h


def save(samples, w, h):
    """samples: the points of each recorded frame (pixels). Saves their average as fractions of the image size."""
    average = np.mean(samples, axis=0)
    points = [[round(x / w, 4), round(y / h, 4), round(v, 3)] for x, y, v in average]
    FILE.write_text(json.dumps({"image_size": [w, h], "points": points}, indent=1))


def facing(points):
    """+1 if the user faces the right of the picture, -1 if the left (sitting: the knees are in front of the hips)."""
    knees = (points[25][0] + points[26][0]) / 2
    hips = (points[23][0] + points[24][0]) / 2
    return 1 if knees > hips else -1


def mirrored(target):
    """The target pose flipped left-right around the picture's centre (x -> -x)."""
    return [[-x, y, v] for x, y, v in target]


# MediaPipe point numbers of each side
LEFT = {"ear": 7, "shoulder": 11, "elbow": 13, "wrist": 15, "hand": 19, "hip": 23, "knee": 25, "ankle": 27, "heel": 29, "toe": 31}
RIGHT = {"ear": 8, "shoulder": 12, "elbow": 14, "wrist": 16, "hand": 20, "hip": 24, "knee": 26, "ankle": 28, "heel": 30, "toe": 32}
# body parts: (from, to, thickness as a share of the torso length)
PARTS = [("head", "ear", 0.55), ("head", "shoulder", 0.30), ("shoulder", "hip", 0.55),
         ("shoulder", "elbow", 0.22), ("elbow", "wrist", 0.18), ("wrist", "hand", 0.16),
         ("hip", "knee", 0.38), ("knee", "ankle", 0.24), ("heel", "toe", 0.16)]
SCALE = 4   # the shape is built at 1/4 size (faster), then scaled back up


def draw_outline(frame, target):
    """Draws the green body silhouette of the target pose on the frame."""
    h, w = frame.shape[:2]
    # use the side that faces the camera (the more visible one)
    side = LEFT if sum(target[i][2] for i in LEFT.values()) > sum(target[i][2] for i in RIGHT.values()) else RIGHT
    p = {name: np.array(to_pixels(*target[i][:2], w, h)) / SCALE for name, i in side.items()}
    p["head"] = (np.array(to_pixels(*target[0][:2], w, h)) / SCALE + p["ear"]) / 2   # between nose and ear
    torso = np.linalg.norm(p["shoulder"] - p["hip"])

    # draw each body part as a thick bar, then take the outer border of the whole shape
    mask = np.zeros((h // SCALE, w // SCALE), np.uint8)
    for a, b, size in PARTS:
        cv2.line(mask, tuple(p[a].astype(int)), tuple(p[b].astype(int)), 255, max(1, int(size * torso)))
    mask = cv2.GaussianBlur(mask, (0, 0), torso * 0.06)
    contours, _ = cv2.findContours((mask > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    outline = max(contours, key=len)[:, 0].astype(float)
    k = 6   # smooth the border: average each point with its neighbours
    outline = sum(np.roll(outline, i, axis=0) for i in range(-k, k + 1)) / (2 * k + 1)
    cv2.polylines(frame, [(outline * SCALE).astype(np.int32)], True, (0, 255, 0), max(2, w // 300), cv2.LINE_AA)

if __name__ == "__main__":
    from shared.camera import Camera

    camera = Camera(1)    # 0 = laptop camera, 1 = GoPro
    pose = Pose()         # load the model after the camera is open
    samples, end = [], None   # end = when the recording stops (None = not recording)
    target = load()           # the saved pose, drawn in blue
    while True:
        frame = camera.read()
        if frame is None:
            break
        points = pose.detect(frame)
        if points:
            draw_skeleton(frame, points)
        if target:
            h, w = frame.shape[:2]
            draw_outline(frame, target)
            for x, y, v in target:
                if v > MIN_VISIBILITY:
                    cv2.circle(frame, tuple(int(c) for c in to_pixels(x, y, w, h)), 6, (255, 0, 0), -1)
        if end is None:
            text = "Press s to save, q to quit"
        elif time.time() < end:
            text = "Recording... hold still"
            if points:
                samples.append(points)
        else:
            if samples:
                h, w = frame.shape[:2]
                save(samples, w, h)
                target = load()
                print(f"Saved the average of {len(samples)} frames to {FILE}")
            else:
                print("No person found, nothing saved")
            samples, end = [], None
            continue
        cv2.putText(frame, text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

        cv2.imshow("target pose", frame)
        key = cv2.waitKey(1)
        if key == ord("s") and end is None:
            end = time.time() + RECORD_SECONDS
        if key == ord("q") or cv2.getWindowProperty("target pose", cv2.WND_PROP_VISIBLE) < 1:
            break
    camera.release()
    cv2.destroyAllWindows()

    