AI-Based Ergonomic Posture Monitoring System

This project aims to develop a system that analyzes users' posture
while working at a computer using computer vision techniques.
The system detects neck and back posture from a side-positioned camera
and provides feedback to help maintain healthy ergonomics.

Technologies:
Python, MediaPipe, Computer Vision, Machine Learning

## How to run

These steps are for Windows, starting from a freshly downloaded (cloned) copy of the repository.

> **Important:** the project folder path must contain **only English characters**
> (for example `C:\Projects\ergonomic-posture-monitoring-system`).
> Some libraries fail to load files from folders with non-English names.

1. **Install Python 3.14** from python.org (the project is tested on 3.14).

2. **Create and activate a virtual environment** in the project folder:
   ```
   py -3.14 -m venv .venv
   .venv\Scripts\activate
   ```

3. **Install the libraries:**
   ```
   pip install -r requirements.txt
   ```

4. **Add the Firebase configuration file.** It is **not in Git** (it is secret) - get it from the team.
   Put it here: `secrets/firebase_config.json`. It looks like this:
   ```json
   {
     "apiKey": "...",
     "projectId": "..."
   }
   ```

5. **Run the app** from the project folder:
   ```
   python -m user_app.main
   ```
   The first time monitoring starts, the person detector (RF-DETR, about 366 MB) downloads once,
   so internet is needed that first time.

## Admin app

`admin_app/` is a separate app for the team (not for users). It has two screens:
**Unverified accounts** (deletes accounts that never verified their email) and
**Exercises** (show / hide, edit and delete the exercises the users see).

It needs the Firebase **admin key**, which is **not in Git** (it is secret) - get it from the team.
Put it here: `secrets/firebase-admin-key.json`. Then run from the project folder:
```
python -m admin_app.main
```
To upload the exercises from `shared/exercises_data.py` to Firestore (only the ones not there yet):
```
python -m admin_app.seed_exercises
```


## Dataset capture tool

`training/capture_dataset.py` takes the pictures for the training dataset.
It shows the live camera with the same camera setup checks as the setup screen
(side view; ear, shoulder, hip, knee visible; right distance; hold still for 2 s).
A picture is saved **only when all checks are OK**.

**Run it** from the project folder (with the `.venv` active):
```
python -m training.capture_dataset
```

**How to use it:**
1. Choose the camera from the list at the top.
2. Choose the class from the list on the right (or press **1-9**):
   1. Correct pose
   2. Back bent forward
   3. Back bent backward
   4. Back bent to the left
   5. Back bent to the right
   6. Neck bent forward
   7. Neck bent backward
   8. Neck bent to the left
   9. Neck bent to the right
3. Take the pose and press **Space** (or click "Take picture").
   - Saved: the video flashes white with a green border, you hear a beep, a green "SAVED #n" box appears
     and the counter of the class goes up.
   - Not saved: a red box says which check failed.
4. Press **Esc** to quit.

Pictures are saved as clean camera frames (no outline or skeleton) to
`dataset/<class>/<class>_<date>_<time>.jpg`, for example
`dataset/neck_bent_left/neck_bent_left_20261204_224512_301.jpg`.
The `dataset/` folder is in `.gitignore`, so the pictures are **not** uploaded to GitHub.

## Training

The posture classifier is trained with the scripts in `training/`
(separate training environment, point extraction, training, and the results it saves).
See [`training/README.md`](training/README.md).
