# Training the posture classifier

Everything needed to train the classifier that recognizes the 9 postures.
The app itself does not need anything in this folder, except the trained model that is later copied to `models/`.

```
dataset pictures -> crop black side bars -> pose detector (body points)   [extract_points.py]
                 -> features (shared/features.py)                        [train.py]
                 -> classifier (Random Forest / Gradient Boosting)       [train.py]
```

`shared/camera.py` (crop) and `shared/features.py` (features) are the **same code the app uses**,
so training and monitoring always prepare the input the same way.

## Files

| File | What it is |
|---|---|
| `capture_dataset.py` | Takes the dataset pictures (see the main README). |
| `extract_points.py` | Step 1: runs a pose detector on every picture and saves the body points. |
| `train.py` | Step 2: computes the features, trains and tests the models, saves the results. |
| `requirements-training.txt` | Extra libraries for training only (not shipped with the app). |
| `output/` | Everything the two steps create. |

## Dataset layout

```
dataset/<class>/<class>_<date>_<time>.jpg          training pictures
dataset/_test/<class>/<class>_<date>_<time>.jpg    test pictures (chosen by hand before training, never trained on)
```
The 9 classes: `correct_pose`, `back_bent_forward`, `back_bent_backward`, `back_bent_left`, `back_bent_right`,
`neck_bent_forward`, `neck_bent_backward`, `neck_bent_left`, `neck_bent_right`.
A person folder is also supported: `dataset/<person>/<class>/...` and `dataset/_test/<person>/<class>/...`.

## One-time setup: the training environment

**InstantHMR first (not on pip).** Download its code once, somewhere outside the project, for example:
```
cd D:\PoseModelsTest
git clone https://github.com/Naturalpad-studio/InstantHMR
```
Its model files download automatically from Hugging Face the first time it runs. Its weights are for non-commercial use only (`LICENSE-SAM` in that folder).

Training uses its own environment, `training\.venv` (the app's `.venv` stays clean). From the project folder,
**not** inside the app's `.venv` (run `deactivate` first if the line starts with `(.venv)`):
```
py -3.14 -m venv training\.venv
training\.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r training\requirements-training.txt
pip install --no-deps spinepose==2.1.0
python -c "import sysconfig; open(sysconfig.get_paths()['purelib'] + r'\instanthmr.pth', 'w').write(r'D:\PoseModelsTest\InstantHMR')"
```
- SpinePose is installed with `--no-deps` because it asks for `opencv-python`, which clashes with `opencv-contrib-python`.
- InstantHMR has no pip package: the last line links the folder you cloned above, `D:\PoseModelsTest\InstantHMR`,
  so `import instanthmr` works in this environment. If you cloned it somewhere else, put that path instead.

Check: this should print `ALL OK`, and the list should show only `opencv-contrib-python`:
```
python -c "import mediapipe, spinepose, instanthmr, sklearn, pandas, matplotlib, cv2; print('ALL OK', cv2.__version__)"
pip list | findstr /i opencv
```

## Step 1 - extract the points (slow, once per detector)

With `training\.venv` active, from the project folder:
```
python -m training.extract_points                        (all three detectors)
python -m training.extract_points instanthmr             (only the ones you name)
```
Detectors: `mediapipe` (33 points), `spinepose` (37, with spine points), `instanthmr` (70, also 3D).
Each picture is cropped first (black side bars of a vertical camera). If several people are found, the biggest is kept.

Output: `output/points/points_<detector>.csv`, one row per picture:
`file, class, person, split, width, height, found`, then for every point `p<i>_x, p<i>_y` (pixels), `p<i>_s` (score);
InstantHMR also `p<i>_x3d, p<i>_y3d, p<i>_z3d` (metres). `found = 0` means no person was detected (skipped in training).

Run it again only when the pictures or a detector change.

## Step 2 - train and test (about a minute)

```
python -m training.train
```
Trains every setup with two models, Random Forest (`rf`) and Gradient Boosting (`gb`), on the training pictures,
and tests them on `dataset/_test`:

| Setup | Features |
|---|---|
| `mediapipe_14` | the 14 2D features |
| `instanthmr_14` | the 14 2D features |
| `instanthmr_3d` | 12 features from InstantHMR's 3D points only |
| `instanthmr_14+3d` | 14 2D + 12 3D |
| `spinepose_14` | the 14 2D features |
| `spinepose_19` | 14 2D + 5 spine features |

The features are explained in `shared/features.py`.

## Output (`training/output/`)

| Folder | Files |
|---|---|
| `points/` | `points_<detector>.csv` (step 1) |
| `results/` | `results.csv` (accuracy and macro F1 of every model), `per_class.csv` (accuracy of every class in every model). Both are also printed. |
| `reports/` | `report_<setup>_<model>.txt`: per-class scores, confusion matrix, skipped pictures, feature importance |
| `confusion/` | `confusion_<setup>_<model>.png`: the confusion matrix as a picture |
| `models/` | `<setup>_<model>.joblib`: the trained model with its detector and feature names |

Each run overwrites the files of the same name. The chosen model is later copied to `models/` for the app.
