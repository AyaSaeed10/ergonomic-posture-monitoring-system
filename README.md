AI-Based Ergonomic Posture Monitoring System

This project aims to develop a system that analyzes users' posture
while working at a computer using computer vision techniques.
The system detects neck and back posture from a side-positioned camera
and provides feedback to help maintain healthy ergonomics.

Technologies:
Python, PyQt5, MediaPipe, InstantHMR, scikit-learn, Firebase, Computer Vision, Machine Learning

## Folders

| Folder | What it is |
|---|---|
| `app/` | The desktop app: the pages (`ui/`, the Admin page too), the services behind them such as Firebase and the posture classifier (`services/`), and the videos, icons and fonts (`assets/`). |
| `shared/` | The camera, body points and features code that both the app and the training use. |
| `models/` | The model files that the app loads. |
| `third_party/` | The code of InstantHMR, the pose model used while monitoring. |
| `training/` | The dataset capture tool and the training of the posture classifier (not needed to run the app). |
| `docs/` | The project book and presentation. |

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

4. **Run the app** from the project folder:
   ```
   python -m app.main
   ```
   The first time the app opens, the person detector (RF-DETR, about 366 MB) downloads once in the
   background, so internet is needed that first time.

## Users and admins

Anyone can use the app with an account, or as a guest (only monitoring, exercises and help; nothing is saved).

**Admins** also see an **Admin** page in the left bar, with two parts:
- **Exercises:** show or hide an exercise, and edit its texts, repetitions and times.
- **Users:** search the users, change a name or a role, delete a picture, block or unblock a user,
  and delete an account.

**The first admin** is made by hand in the Firebase console: open Firestore, then the user's document in
`users`, change `role` to `admin`, and log in to the app again. After that, admins can make other users
admins on the Admin page.

There is no secret key in the project. The data is protected by the Firestore security rules, which are
in the Firebase console.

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
`training/dataset/<class>/<class>_<date>_<time>.jpg`, for example
`training/dataset/neck_bent_left/neck_bent_left_20261204_224512_301.jpg`.
The `training/dataset/` folder is in `.gitignore`, so the pictures are **not** uploaded to GitHub.

## Training

The posture classifier is trained with the scripts in `training/`
(separate training environment, point extraction, training, and the results it saves).
See [`training/README.md`](training/README.md).
