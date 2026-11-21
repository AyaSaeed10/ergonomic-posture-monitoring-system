"""
Camera setup checks - from the pose points, decide if the camera sees the user
the way it saw people in the training recordings. The outline is not used here.

Test alone (from the project root):
    python -m shared.setup_checks
"""

import math

from shared.pose import LEFT_SIDE, MIN_VISIBILITY, RIGHT_SIDE

MAX_SIDE_GAP = 0.25        # largest left/right gap of shoulders and hips, as a share of the torso length
DISTANCE_TOLERANCE = 0.15  # torso size may differ from the target's by up to 15%
EDGE = 0.02                # points must be at least this far inside the picture (share of its width/height)
NAMES = ("Ear", "Shoulder", "Hip", "Knee")


def near_side(points):
    """The ear, shoulder, hip, knee numbers of the side that faces the camera (the more visible one)."""
    return max(LEFT_SIDE, RIGHT_SIDE, key=lambda side: sum(points[i][2] for i in side))


def check(points, target, w, h):
    """points: 33 (x, y, visibility) in pixels, or None if no person.
    target: the saved target pose (fractions of the picture size).
    Returns {"side": (ok, text), "body": (ok, text), "distance": (ok, text)}."""
    if points is None:
        return {row: (False, "No person found") for row in ("side", "body", "distance")}
    near = near_side(points)
    ear, shoulder, hip, knee = (points[i] for i in near)
    torso = math.dist(shoulder[:2], hip[:2])
    result = {}

    # side view: left and right shoulders almost overlap, and so do the hips
    gap = max(abs(points[11][0] - points[12][0]), abs(points[23][0] - points[24][0])) / torso
    result["side"] = (True, "Side view") if gap < MAX_SIDE_GAP else (False, "Turn the camera to see your side")

    # ear, shoulder, hip, knee of the near side are visible
    hidden = [name for name, i in zip(NAMES, near) if points[i][2] <= MIN_VISIBILITY]
    result["body"] = (False, f"{hidden[0]} is hidden") if hidden else (True, "All visible")

    # distance: inside the picture, and the torso about as big as the target's
    t_shoulder, t_hip = (target[i] for i in near_side(target)[1:3])
    target_torso = math.dist((t_shoulder[0] * w, t_shoulder[1] * h), (t_hip[0] * w, t_hip[1] * h))
    size = torso / target_torso
    inside = all(EDGE * w < x < (1 - EDGE) * w and EDGE * h < y < (1 - EDGE) * h for x, y, _ in (ear, shoulder, hip, knee))
    if not inside:
        result["distance"] = (False, "Part of you is outside the picture")
    elif size > 1 + DISTANCE_TOLERANCE:
        result["distance"] = (False, "Too close, move the camera back")
    elif size < 1 - DISTANCE_TOLERANCE:
        result["distance"] = (False, "Too far, move the camera closer")
    else:
        result["distance"] = (True, "Good distance")
    return result


if __name__ == "__main__":
    import cv2
    from shared.camera import Camera
    from shared.pose import Pose, draw_skeleton
    from shared.target_pose import load

    camera = Camera(1)    # 0 = laptop camera, 1 = GoPro
    pose = Pose()         # load the model after the camera is open
    target = load()
    while True:
        frame = camera.read()
        if frame is None:
            break
        points = pose.detect(frame)
        if points:
            draw_skeleton(frame, points)
        h, w = frame.shape[:2]
        for row, (ok, text) in enumerate(check(points, target, w, h).values()):
            cv2.putText(frame, text, (20, 60 + 60 * row), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0) if ok else (0, 0, 255), 3)
        cv2.imshow("setup checks", frame)
        if cv2.waitKey(1) == ord("q") or cv2.getWindowProperty("setup checks", cv2.WND_PROP_VISIBLE) < 1:
            break
    camera.release()
    cv2.destroyAllWindows()
