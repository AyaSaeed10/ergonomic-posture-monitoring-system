"""
Exercises - the physiotherapist's exercises for computer work.

Every exercise is   reps x seconds (x 2 when both_sides).
  hold=True  -> the user holds the position for `seconds` in every rep ("Hold 5 s")
  hold=False -> `seconds` is just the pace of one rep (or one timed block)
`art` is the video in app/assets/exercises: <art>.mp4, and its picture <art>_still.png (None -> an icon).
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
        "summary": "Chin towards your chest, until you feel a stretch at the back of your neck.",
        "steps": ["Sit up straight and look forward.",
                  "Slowly lower your chin towards your chest, until you feel a stretch at the back of your neck.",
                  "Hold for 5 seconds, then slowly lift your head back up."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": False,
        "instructions_he": "כופף את הראש קדימה עד שתרגיש מתח מאחורי הצוואר. החזק 5 שניות.",
    },
    {
        "id": "neck_back", "group": "neck", "art": "neck_back",
        "title": "Bend your head back",
        "summary": "Look up, only as far as is comfortable for you.",
        "steps": ["Sit up straight and look forward.",
                  "Slowly tilt your head back and look up, only as far as is comfortable for you.",
                  "Hold for 5 seconds, then slowly bring your head back to the center."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": False,
        "instructions_he": "כופף את הראש אחורנית, עד המקסימום הנוח לך. החזק 5 שניות.",
    },
    {
        "id": "neck_tilt", "group": "neck", "art": "neck_tilt",
        "title": "Tilt your head to the side",
        "summary": "Ear towards the shoulder, until you feel a stretch on the other side.",
        "steps": ["Sit up straight and keep your shoulders down.",
                  "Slowly tilt your head so your ear moves towards one shoulder, until you feel a stretch on the other side of your neck.",
                  "Hold for 5 seconds, then bring your head back to the center.",
                  "Do the same towards the other shoulder."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": True,
        "instructions_he": "הטה את הראש לכיוון כתף אחת עד שתרגיש מתיחה בצד הנגדי. החזק 5 שניות, ואז לצד השני.",
    },
    {
        "id": "neck_rotate", "group": "neck", "art": "neck_rotate",
        "title": "Turn your head to the side",
        "summary": "Look over your shoulder, until you feel a stretch.",
        "steps": ["Sit up straight and look forward.",
                  "Slowly turn your head to look over one shoulder, until you feel a stretch.",
                  "Hold for 5 seconds, then turn back to the center.",
                  "Do the same to the other side."],
        "reps": 5, "seconds": 5, "hold": True, "both_sides": True,
        "instructions_he": "סובב את הראש לצד אחד עד שתרגיש מתיחה. החזק 5 שניות, ואז לצד השני.",
    },
    # ------------------------------------------------------------ shoulders & upper back
    {
        "id": "shoulder_blades", "group": "shoulders", "art": "shoulder_blades",
        "title": "Squeeze your shoulder blades",
        "summary": "Shoulders back, shoulder blades together, thumbs up.",
        "steps": ["Let your arms hang by your sides.",
                  "Pull your shoulders back and squeeze your shoulder blades together.",
                  "At the same time, turn your palms outwards, with your thumbs pointing to the ceiling.",
                  "Relax and let your shoulders go back to normal."],
        "reps": 3, "seconds": 5, "hold": False, "both_sides": False,
        "instructions_he": "משוך את הכתפיים אחורנית וקרב את השכמות. סובב כפות ידיים החוצה, אגודל לתקרה.",
    },
    {
        "id": "shrug", "group": "shoulders", "art": "shrug",
        "title": "Shoulder shrugs",
        "summary": "Lift your shoulders to your ears, then let them drop.",
        "steps": ["Lift both shoulders up towards your ears.",
                  "Then let them drop down and relax."],
        "reps": 5, "seconds": 3, "hold": False, "both_sides": False,
        "instructions_he": "הרם את הכתפיים, הרפה.",
    },
    {
        "id": "arms_behind", "group": "shoulders", "art": "arms_behind",
        "title": "Hands behind your neck and back",
        "summary": "One hand behind your neck, one behind your back, then switch.",
        "steps": ["Put one hand behind your neck and the other hand behind your lower back.",
                  "Then switch: the top hand goes down behind your back, and the bottom hand goes up behind your neck.",
                  "Keep switching slowly."],
        "reps": 5, "seconds": 4, "hold": False, "both_sides": False,
        "instructions_he": "הבא את הידיים לסירוגין, מאחורי הצוואר ומאחורי הגב.",
    },
    # ------------------------------------------------------------ hands & wrists
    {
        "id": "fingers", "group": "hands", "art": "fingers",
        "title": "Make a fist and stretch your fingers",
        "summary": "Make a fist, then open your hand and spread your fingers wide.",
        "steps": ["Put your elbow on the desk and keep your wrist straight.",
                  "Make a fist with your thumb on top.",
                  "Then open your hand: straighten your fingers and spread them wide apart."],
        "reps": 10, "seconds": 3, "hold": False, "both_sides": False,
        "instructions_he": "מרפק על השולחן, שורש כף היד ישר. אגרף, אגודל מעל. ישר את האצבעות ומתח לצדדים.",
    },
    {
        "id": "wrists", "group": "hands", "art": "wrists",
        "title": "Relax your wrists",
        "summary": "Turn your forearms, then shake your wrists loosely.",
        "steps": ["Hold your arms in front of you with your elbows bent.",
                  "Turn your forearms so your palms face up, then down, again and again.",
                  "Then let your hands hang loose and gently shake your wrists."],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "סיבוב אמת היד ונפנוף פרקי הידיים.",
    },
    # ------------------------------------------------------------ eyes
    {
        "id": "eye_squeeze", "group": "eyes", "art": "eye_squeeze",
        "title": "Squeeze your eyes",
        "summary": "Squeeze your eyes shut tightly, then relax.",
        "steps": ["Close your eyes and squeeze them tightly shut.",
                  "Then open your eyes and relax them."],
        "reps": 5, "seconds": 3, "hold": False, "both_sides": False,
        "instructions_he": "כווץ את העיניים, הרפה.",
    },
    {
        "id": "eyes_relax", "group": "eyes", "art": "eyes_relax",
        "title": "Relax your eyes",
        "summary": "Close your eyes and breathe, then look far away and blink.",
        "steps": ["Close your eyes and take a slow, deep breath.",
                  "Open your eyes and look at something far away, like a window or the end of the room.",
                  "Blink a few times."],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "עצמו עיניים, קחו נשימה עמוקה. התבוננו למרחק, מצמצו מספר פעמים.",
    },
    # ------------------------------------------------------------ active breaks
    {
        "id": "arms_shake", "group": "breaks", "art": "arms_shake",
        "title": "Loosen your arms",
        "summary": "Shake your arms, then draw a big sideways 8 in the air.",
        "steps": ["Let your arms hang loosely by your sides and shake them gently.",
                  "Then lift your hands in front of you and slowly draw a big sideways 8 (∞) in the air."],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "ניעור הזרועות, ציור שמיניות באוויר.",
    },
    {
        "id": "stand_breathe", "group": "breaks", "art": "stand_breathe",
        "title": "Stand up and breathe",
        "summary": "Stand up, open your arms wide and breathe deeply.",
        "steps": ["Stand up from your chair.",
                  "Open your arms wide to the sides and take a slow, deep breath in.",
                  "Lower your arms while you breathe out.",
                  "And smile :)"],
        "reps": 1, "seconds": 30, "hold": False, "both_sides": False,
        "instructions_he": "לקום, לפתוח זרועות ולנשום עמוק... ולחייך.",
    },
]

EXERCISES_BY_ID = {exercise["id"]: exercise for exercise in EXERCISES}


def dose_text(exercise):
    """Short text for the card, e.g. "5 × 5 s · both sides", "5 reps" or "30 s"."""
    if exercise["reps"] == 1:
        text = f"{exercise['seconds']} s"                      # one timed block
    elif exercise["hold"]:
        text = f"{exercise['reps']} × {exercise['seconds']} s"  # reps x seconds of holding
    else:
        text = f"{exercise['reps']} reps"                       # just repeat it
    return text + (" · both sides" if exercise["both_sides"] else "")
