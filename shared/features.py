"""
Posture features - turns ONE picture's body points into the numbers the classifier uses.

Used by training (training/train.py, once per picture) and later by monitoring (once per frame),
so both always compute the features in exactly the same way.

Input: points = array (number of points, 2 or 5) in the detector's own numbering (a missing point is NaN):
       columns x, y in pixels, and for InstantHMR also x3d, y3d, z3d in metres (its 3D points).
Output: a numpy array of numbers, in the order of names(detector, base, extra).

    base  = the 14 features from the 2D points (every detector)
    extra = the detector's own extra features: SpinePose's 5 spine features, InstantHMR's 12 3D features

Everything is an angle (degrees) or a length divided by the torso
(shoulder-to-hip), so the person's size and distance from the camera don't matter.
"Forward" always means the way the person faces (found from knees vs hips), so the features
work whether the person faces left or right in the picture.
"""

import numpy as np

# ------------------------------------------------------------ point numbers per detector
# Same body part names for all detectors; only the numbers differ (from each detector's own docs/code).
MEDIAPIPE = {"nose": 0, "l_eye": 2, "r_eye": 5, "l_ear": 7, "r_ear": 8, "l_shoulder": 11, "r_shoulder": 12,
             "l_hip": 23, "r_hip": 24, "l_knee": 25, "r_knee": 26}
SPINEPOSE = {"nose": 0, "l_eye": 1, "r_eye": 2, "l_ear": 3, "r_ear": 4, "l_shoulder": 5, "r_shoulder": 6,
             "l_hip": 11, "r_hip": 12, "l_knee": 13, "r_knee": 14,
             # spine, bottom to top
             "sacrum": 19, "l5": 26, "l3": 27, "l1": 28, "t8": 29, "t3": 30, "c7": 18, "c4": 35, "c1": 36}
INSTANTHMR = {"nose": 0, "l_eye": 1, "r_eye": 2, "l_ear": 3, "r_ear": 4, "l_shoulder": 5, "r_shoulder": 6,
              "l_hip": 9, "r_hip": 10, "l_knee": 11, "r_knee": 12}
TABLES = {"mediapipe": MEDIAPIPE, "spinepose": SPINEPOSE, "instanthmr": INSTANTHMR}

FEATURES_14 = [
    # neck
    "neck_tilt", "neck_bend", "head_forward", "head_pitch",
    # back
    "back_tilt", "hip_angle", "shoulder_forward",
    # left / right
    "shoulder_height_diff", "shoulder_gap", "torso_thigh_ratio",
    "ear_height_diff", "ear_gap", "ear_shoulder_height", "eye_gap",
]
SPINE_EXTRA = ["cva", "neck_curve", "upper_back", "spine_tilt", "lower_back"]
INSTANTHMR_3D = [
    "trunk_forward_3d", "trunk_side_3d", "neck_forward_3d", "neck_side_3d",
    "neck_forward_rel_3d", "neck_side_rel_3d", "head_forward_3d", "head_pitch_3d",
    "shoulder_tilt_3d", "ear_tilt_3d", "hip_angle_3d", "trunk_twist_3d",
]
EXTRA = {"spinepose": SPINE_EXTRA, "instanthmr": INSTANTHMR_3D}


# ------------------------------------------------------------ small math helpers
# Picture coordinates: x to the right, y DOWN. d = +1 if the person faces right, -1 if left.

def mid(a, b):
    """Point halfway between a and b."""
    return (a + b) / 2


def distance(a, b):
    return float(np.hypot(*(b - a)))


def tilt(a, b, d):
    """Angle of the line a -> b away from straight up, in degrees. Positive = leaning forward."""
    v = b - a
    return float(np.degrees(np.arctan2(v[0] * d, -v[1])))


def angle(a, b, c):
    """Inner angle at b between b -> a and b -> c, in degrees (0 to 180)."""
    u, v = a - b, c - b
    return float(np.degrees(np.arctan2(abs(u[0] * v[1] - u[1] * v[0]), u @ v)))


def bend(a, b, c, d):
    """How much the line a -> b -> c turns at b, in degrees. 0 = straight, positive = bends forward."""
    u, v = b - a, c - b
    return float(np.degrees(np.arctan2((u[0] * v[1] - u[1] * v[0]) * d, u @ v)))


def facing(p):
    """+1 if the person faces right in the picture, -1 if left (sitting: knees are in front of the hips)."""
    dx = mid(p["l_knee"], p["r_knee"])[0] - mid(p["l_hip"], p["r_hip"])[0]
    return -1.0 if dx < 0 else 1.0          # NaN (knees missing) counts as facing right


# ------------------------------------------------------------ features
def features_14(p):
    """The 14 features every detector gets. p = {body part name: np.array([x, y])}."""
    d = facing(p)
    ear, eye = mid(p["l_ear"], p["r_ear"]), mid(p["l_eye"], p["r_eye"])
    shoulder, hip, knee = mid(p["l_shoulder"], p["r_shoulder"]), mid(p["l_hip"], p["r_hip"]), mid(p["l_knee"], p["r_knee"])
    torso = distance(hip, shoulder)          # every length is divided by this
    return [
        # neck
        tilt(shoulder, ear, d),                                   # neck_tilt: shoulder -> ear from vertical
        bend(hip, shoulder, ear, d),                              # neck_bend: hip -> shoulder -> ear turn at the shoulder
        (ear[0] - shoulder[0]) * d / torso,                       # head_forward: ear in front of the shoulder
        float(np.degrees(np.arctan2(ear[1] - eye[1], (eye[0] - ear[0]) * d))),   # head_pitch: eye above the ear = head up
        # back
        tilt(hip, shoulder, d),                                   # back_tilt: hip -> shoulder from vertical
        angle(shoulder, hip, knee),                               # hip_angle: shoulder-hip-knee
        (shoulder[0] - hip[0]) * d / torso,                       # shoulder_forward: shoulder in front of the hip
        # left / right (bending sideways = towards or away from the camera)
        (p["l_shoulder"][1] - p["r_shoulder"][1]) / torso,        # shoulder_height_diff
        (p["l_shoulder"][0] - p["r_shoulder"][0]) * d / torso,    # shoulder_gap
        torso / distance(hip, knee),                              # torso_thigh_ratio
        (p["l_ear"][1] - p["r_ear"][1]) / torso,                  # ear_height_diff
        (p["l_ear"][0] - p["r_ear"][0]) * d / torso,              # ear_gap
        (shoulder[1] - ear[1]) / torso,                           # ear_shoulder_height
        (p["l_eye"][0] - p["r_eye"][0]) * d / torso,              # eye_gap
    ]


def spinepose_extra(p):
    """The 5 spine features, only for SpinePose (only it has spine points)."""
    d = facing(p)
    ear = mid(p["l_ear"], p["r_ear"])
    c7 = p["c7"]
    return [
        float(np.degrees(np.arctan2(c7[1] - ear[1], (ear[0] - c7[0]) * d))),   # cva: C7 -> ear above horizontal (small = head forward)
        bend(p["c7"], p["c4"], p["c1"], d),                       # neck_curve at C4
        bend(p["l1"], p["t8"], p["t3"], d),                       # upper_back at T8
        tilt(p["sacrum"], c7, d),                                 # spine_tilt: sacrum -> C7 from vertical
        bend(p["l5"], p["l3"], p["l1"], d),                       # lower_back at L3
    ]


def instanthmr_extra(p):
    """The 12 3D features, only for InstantHMR. p = {body part name: np.array([x, y, z])} in metres,
    camera axes (x right, y down, z away from the camera). The body's own directions are found from the points:
    up = straight up, forward = from the hips towards the knees, right = the person's right side."""
    ear, eye = mid(p["l_ear"], p["r_ear"]), mid(p["l_eye"], p["r_eye"])
    shoulder, hip, knee = mid(p["l_shoulder"], p["r_shoulder"]), mid(p["l_hip"], p["r_hip"]), mid(p["l_knee"], p["r_knee"])
    up = np.array([0.0, -1.0, 0.0])
    forward = knee - hip
    forward = forward - (forward @ up) * up                    # level it
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, up)

    def lean(v, direction):
        """Angle of v away from straight up, towards direction (degrees)."""
        return float(np.degrees(np.arctan2(v @ direction, v @ up)))

    def tilt_sideways(l, r):
        """Angle of the line between a left and a right point against level: + = left side higher (degrees)."""
        v = l - r
        return float(np.degrees(np.arctan2(v @ up, -(v @ right))))

    trunk, neck = shoulder - hip, ear - shoulder
    shoulders, hips = p["l_shoulder"] - p["r_shoulder"], p["l_hip"] - p["r_hip"]
    shoulders_flat, hips_flat = shoulders - (shoulders @ up) * up, hips - (hips @ up) * up
    twist = np.degrees(np.arctan2(np.cross(hips_flat, shoulders_flat) @ up, hips_flat @ shoulders_flat))
    values = [
        lean(trunk, forward),                                  # trunk_forward_3d
        lean(trunk, right),                                    # trunk_side_3d (+ = to the right)
        lean(neck, forward),                                   # neck_forward_3d
        lean(neck, right),                                     # neck_side_3d
        lean(neck, forward) - lean(trunk, forward),            # neck_forward_rel_3d: neck against the trunk
        lean(neck, right) - lean(trunk, right),                # neck_side_rel_3d
        (neck @ forward) / np.linalg.norm(trunk),              # head_forward_3d: ear in front of the shoulder / torso
        float(np.degrees(np.arctan2((eye - ear) @ up, (eye - ear) @ forward))),   # head_pitch_3d: + = head up
        tilt_sideways(p["l_shoulder"], p["r_shoulder"]),       # shoulder_tilt_3d
        tilt_sideways(p["l_ear"], p["r_ear"]),                 # ear_tilt_3d (head tilted sideways)
        angle(shoulder, hip, knee),                            # hip_angle_3d
        float(twist),                                          # trunk_twist_3d: shoulders turned against hips
    ]
    return values


def features(points, detector, base=True, extra=False):
    """
    One picture's points -> its features.
    detector: "mediapipe", "spinepose" or "instanthmr".
    base:  True = the 14 features from the 2D points.
    extra: True = the detector's own extra features (SpinePose: spine, InstantHMR: 3D; MediaPipe has none).
    """
    table = TABLES[detector]
    points = np.asarray(points, dtype=float)
    p = {name: points[i, :2] for name, i in table.items()}
    values = []
    with np.errstate(divide="ignore", invalid="ignore"):      # a missing point gives NaN, not a crash
        if base:
            values += features_14(p)
        if extra and detector == "spinepose":
            values += spinepose_extra(p)
        if extra and detector == "instanthmr":
            p3 = {name: points[i, 2:5] for name, i in table.items()}
            values += instanthmr_extra(p3)
    return np.array(values, dtype=float)


def names(detector, base=True, extra=False):
    """Column names that go with features(...)."""
    return (FEATURES_14 if base else []) + (EXTRA.get(detector, []) if extra else [])
