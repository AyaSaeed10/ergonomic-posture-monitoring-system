"""
Exercises - the physiotherapist's exercises for computer work.

Every exercise is   reps x seconds (x 2 when both_sides).
  hold=True  -> the user holds the position for `seconds` in every rep ("Hold 5 s")
  hold=False -> `seconds` is just the pace of one rep (or one timed block)
`art` is the drawing in user_app/assets/exercises/<art>.png (None -> the group's icon).
`instructions_he` keeps the physiotherapist's original Hebrew words.
"""

GROUPS = {
    "neck": "Neck",
    "shoulders": "Shoulders & back",
    "hands": "Hands & wrists",
    "eyes": "Eyes",
    "breaks": "Active breaks",
}

EXERCISES = [
    # ------------------------------------------------------------ neck
    {
        "id": "neck_forward", "group": "neck", "art": "neck_forward",
        "title": "Bend your head forward",
        "summary": "Until you feel a stretch at the back of your neck.",
        "steps": ["Bend your head forward until you feel a stretch at the back of your neck.",
                  "Hold for 5 seconds."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": False,
        "instructions_he": "כופף את הראש קדימה עד שתרגיש מתח מאחורי הצוואר. החזק 5 שניות.",
    },
    {
        "id": "neck_back", "group": "neck", "art": "neck_back",
        "title": "Bend your head back",
        "summary": "As far as is comfortable for you.",
        "steps": ["Bend your head back, as far as is comfortable for you.",
                  "Hold for 5 seconds."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": False,
        "instructions_he": "כופף את הראש אחורנית, עד המקסימום הנוח לך. החזק 5 שניות.",
    },
    {
        "id": "neck_tilt", "group": "neck", "art": "neck_tilt",
        "title": "Tilt your head to the side",
        "summary": "Towards one shoulder, until you feel a stretch on the other side.",
        "steps": ["Tilt your head towards one shoulder until you feel a stretch on the opposite side.",
                  "Hold for 5 seconds.",
                  "Repeat on the other side."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": True,
        "instructions_he": "הטה את הראש לכיוון כתף אחת עד שתרגיש מתיחה בצד הנגדי. החזק 5 שניות, ואז לצד השני.",
    },
    {
        "id": "neck_rotate", "group": "neck", "art": "neck_rotate",
        "title": "Turn your head to the side",
        "summary": "Turn to one side until you feel a stretch.",
        "steps": ["Turn your head to one side until you feel a stretch.",
                  "Hold for 5 seconds.",
                  "Repeat on the other side."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": True,
        "instructions_he": "סובב את הראש לצד אחד עד שתרגיש מתיחה. החזק 5 שניות, ואז לצד השני.",
    },
    # ------------------------------------------------------------ shoulders & upper back
    {
        "id": "shoulder_blades", "group": "shoulders", "art": "shoulder_blades",
        "title": "Squeeze your shoulder blades",
        "summary": "Pull your shoulders back, palms out, thumbs up.",
        "steps": ["Pull your shoulders back and bring your shoulder blades together.",
                  "Turn your palms outwards, thumbs pointing to the ceiling."],
        "reps": 3, "seconds": 5, "hold": False, "both_sides": False,
        "instructions_he": "משוך את הכתפיים אחורנית וקרב את השכמות. סובב כפות ידיים החוצה, אגודל לתקרה.",
    },
    {
        "id": "shrug", "group": "shoulders", "art": "shrug",
        "title": "Shoulder shrugs",
        "summary": "Lift your shoulders, then relax.",
        "steps": ["Lift your shoulders up.", "Relax them down."],
        "reps": 5, "seconds": 3, "hold": False, "both_sides": False,
        "instructions_he": "הרם את הכתפיים, הרפה.",
    },
    {
        "id": "arms_behind", "group": "shoulders", "art": "arms_behind",
        "title": "Hands behind your neck and back",
        "summary": "Bring your hands behind your neck, then behind your back.",
        "steps": ["Bring your hands behind your neck.",
                  "Then bring them behind your back. Keep alternating."],
        "reps": 5, "seconds": 4, "hold": False, "both_sides": False,
        "instructions_he": "הבא את הידיים לסירוגין, מאחורי הצוואר ומאחורי הגב.",
    },
    # ------------------------------------------------------------ hands & wrists
    {
        "id": "fingers", "group": "hands", "art": "fingers",
        "title": "Make a fist and stretch your fingers",
        "summary": "Elbow on the desk, wrist straight.",
        "steps": ["Put your elbow on the desk and keep your wrist straight.",
                  "Make a fist, thumb on top.",
                  "Straighten your fingers and spread them apart."],
        "reps": 10, "seconds": 3, "hold": False, "both_sides": False,
        "instructions_he": "מרפק על השולחן, שורש כף היד ישר. אגרף, אגודל מעל. ישר את האצבעות ומתח לצדדים.",
    },
    {
        "id": "wrists", "group": "hands", "art": "wrists",
        "title": "Relax your wrists",
        "summary": "Rotate your forearms and shake your wrists.",
        "steps": ["Rotate your forearms.", "Shake your wrists loosely."],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "סיבוב אמת היד ונפנוף פרקי הידיים.",
    },
    # ------------------------------------------------------------ eyes
    {
        "id": "eye_squeeze", "group": "eyes", "art": "eye_squeeze",
        "title": "Squeeze your eyes",
        "summary": "Squeeze your eyes shut, then relax.",
        "steps": ["Squeeze your eyes shut.", "Relax."],
        "reps": 5, "seconds": 3, "hold": False, "both_sides": False,
        "instructions_he": "כווץ את העיניים, הרפה.",
    },
    {
        "id": "eyes_relax", "group": "eyes", "art": "eyes_relax",
        "title": "Relax your eyes",
        "summary": "Close your eyes, breathe, look far away and blink.",
        "steps": ["Close your eyes and take a deep breath.",
                  "Look into the distance.",
                  "Blink a few times."],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "עצמו עיניים, קחו נשימה עמוקה. התבוננו למרחק, מצמצו מספר פעמים.",
    },
    # ------------------------------------------------------------ active breaks
    {
        "id": "arms_shake", "group": "breaks", "art": "arms_shake",
        "title": "Loosen your arms",
        "summary": "Shake your arms and draw figure eights in the air.",
        "steps": ["Shake your arms.", "Draw figure eights in the air."],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "ניעור הזרועות, ציור שמיניות באוויר.",
    },
    {
        "id": "stand_breathe", "group": "breaks", "art": "stand_breathe",
        "title": "Stand up and breathe",
        "summary": "Stand up, open your arms and breathe deeply.",
        "steps": ["Stand up.", "Open your arms and take a deep breath.", "And smile :)"],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "לקום, לפתוח זרועות ולנשום עמוק... ולחייך.",
    },
]

# ready-made routines: several exercises one after the other
ROUTINES = {
    "neck": {"title": "Neck routine",
             "exercises": ["neck_forward", "neck_back", "neck_tilt", "neck_rotate"]},
}

EXERCISES_BY_ID = {exercise["id"]: exercise for exercise in EXERCISES}


def total_seconds(exercise):
    """How long the whole exercise takes (all reps, both sides)."""
    sides = 2 if exercise["both_sides"] else 1
    return exercise["reps"] * exercise["seconds"] * sides


def dose_text(exercise):
    """Short text for the card, e.g. "5 × 5 s · both sides", "5 reps" or "30 s"."""
    if exercise["reps"] == 1:
        text = f"{exercise['seconds']} s"                      # one timed block
    elif exercise["hold"]:
        text = f"{exercise['reps']} × {exercise['seconds']} s"  # reps x seconds of holding
    else:
        text = f"{exercise['reps']} reps"                       # just repeat it
    return text + (" · both sides" if exercise["both_sides"] else "")