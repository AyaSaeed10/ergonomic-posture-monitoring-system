"""
Train - step 2 of training. Reads the points CSV files (from extract_points.py), turns each picture's
points into features (shared.features, the same code monitoring will use), trains the classifiers
and tests them on the held-out test pictures (dataset/_test).

Compares 6 setups x 2 models = 12 results:
    setups: MediaPipe 14, InstantHMR 14 (2D), InstantHMR 3D (12 3D features only), InstantHMR 14+3D,
            SpinePose 14, SpinePose 19 (14 + 5 spine features)
    models: Random Forest, Gradient Boosting (HistGradientBoostingClassifier)

Run from the project root, with the training environment active (training\\.venv\\Scripts\\activate):
    python -m training.train

Reads training/output/points/points_<detector>.csv. Output in training/output/:
    results/results.csv                     the 12 results (accuracy, macro F1), also printed
    results/per_class.csv                   accuracy of every class in every model, also printed
    reports/report_<setup>_<model>.txt      per-class scores, confusion matrix, feature importance
    confusion/confusion_<setup>_<model>.png confusion matrix as a picture
    models/<setup>_<model>.joblib           the trained model (for monitoring later)
Pictures where the detector found no person are skipped (and counted in the report).
"""

from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")                     # save pictures only, no windows
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import ConfusionMatrixDisplay, accuracy_score, classification_report, confusion_matrix, f1_score

from shared.features import TABLES, features, names

OUTPUT = Path(__file__).resolve().parent / "output"
POINTS, RESULTS, REPORTS, CONFUSION, MODELS_DIR = (OUTPUT / d for d in ("points", "results", "reports", "confusion", "models"))
CLASSES = ["correct_pose", "back_bent_forward", "back_bent_backward", "back_bent_left", "back_bent_right",
           "neck_bent_forward", "neck_bent_backward", "neck_bent_left", "neck_bent_right"]

# (name, detector, base = the 14 2D features, extra = the detector's own extra features)
SETUPS = [
    ("mediapipe_14", "mediapipe", True, False),
    ("instanthmr_14", "instanthmr", True, False),
    ("instanthmr_3d", "instanthmr", False, True),
    ("instanthmr_14+3d", "instanthmr", True, True),
    ("spinepose_14", "spinepose", True, False),
    ("spinepose_19", "spinepose", True, True),
]

MODELS = {
    "rf": lambda: RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, n_jobs=-1),
    "gb": lambda: HistGradientBoostingClassifier(class_weight="balanced", random_state=42),
}


def load(detector, base, extra):
    """Points CSV -> features table X, classes y, split (train/test). Skips pictures with no person.
    Returns None if the CSV has no 3D columns but 3D features are asked for."""
    df = pd.read_csv(POINTS / f"points_{detector}.csv")
    missed = df[df["found"] == 0]["file"].tolist()
    df = df[df["found"] == 1].reset_index(drop=True)
    count = max(TABLES[detector].values()) + 1
    columns = ["x", "y"]
    if detector == "instanthmr" and extra:
        if "p0_x3d" not in df.columns:
            return None
        columns += ["x3d", "y3d", "z3d"]
    cols = [f"p{i}_{c}" for i in range(count) for c in columns]
    points = df[cols].to_numpy(float).reshape(len(df), count, len(columns))
    X = np.array([features(p, detector, base, extra) for p in points])   # one picture at a time, like monitoring
    return X, df["class"].to_numpy(), df["split"].to_numpy(), missed


def report(name, model_name, model, X_test, y_test, prediction, columns, missed):
    """Writes the text report and the confusion matrix picture for one result."""
    matrix = confusion_matrix(y_test, prediction, labels=CLASSES)
    importance = permutation_importance(model, X_test, y_test, n_repeats=20, random_state=42, n_jobs=-1)
    order = np.argsort(-importance.importances_mean)
    lines = [f"{name} - {model_name}", "",
             f"accuracy: {accuracy_score(y_test, prediction):.3f}",
             f"macro F1: {f1_score(y_test, prediction, average='macro'):.3f}",
             f"pictures skipped (no person found): {len(missed)} {missed}", "",
             classification_report(y_test, prediction, labels=CLASSES, zero_division=0), "",
             "confusion matrix (rows = true class, columns = predicted):",
             pd.DataFrame(matrix, index=CLASSES, columns=[c[:12] for c in CLASSES]).to_string(), "",
             "feature importance (accuracy lost when the feature is shuffled):"]
    lines += [f"  {columns[i]:22s} {importance.importances_mean[i]:+.3f}" for i in order]
    (REPORTS / f"report_{name}_{model_name}.txt").write_text("\n".join(lines), encoding="utf-8")

    figure, axis = plt.subplots(figsize=(9, 8))
    ConfusionMatrixDisplay(matrix, display_labels=CLASSES).plot(ax=axis, xticks_rotation=45, colorbar=False)
    axis.set_title(f"{name} - {model_name}")
    figure.tight_layout()
    figure.savefig(CONFUSION / f"confusion_{name}_{model_name}.png", dpi=120)
    plt.close(figure)


def main():
    for folder in (RESULTS, REPORTS, CONFUSION, MODELS_DIR):
        folder.mkdir(parents=True, exist_ok=True)
    results = []
    per_class = {}                        # "<setup> <model>" -> accuracy of each class
    for name, detector, base, extra in SETUPS:
        if not (POINTS / f"points_{detector}.csv").exists():
            print(f"skipping {name}: no points/points_{detector}.csv (run training.extract_points first)")
            continue
        loaded = load(detector, base, extra)
        if loaded is None:
            print(f"skipping {name}: points_{detector}.csv has no 3D columns (run: python -m training.extract_points {detector})")
            continue
        X, y, split, missed = loaded
        columns = names(detector, base, extra)
        train, test = split == "train", split == "test"
        for model_name, make in MODELS.items():
            model = make().fit(X[train], y[train])
            prediction = model.predict(X[test])
            results.append({"setup": name, "model": model_name, "train": int(train.sum()), "test": int(test.sum()),
                            "accuracy": round(accuracy_score(y[test], prediction), 3),
                            "macro_f1": round(f1_score(y[test], prediction, average="macro"), 3)})
            per_class[f"{name} {model_name}"] = {c: round(float((prediction[y[test] == c] == c).mean()), 2) for c in CLASSES}
            report(name, model_name, model, X[test], y[test], prediction, columns, missed)
            joblib.dump({"model": model, "detector": detector, "base": base, "extra": extra, "features": columns},
                        MODELS_DIR / f"{name}_{model_name}.joblib")
            print(f"{name:17s} {model_name}  accuracy {results[-1]['accuracy']:.3f}  macro F1 {results[-1]['macro_f1']:.3f}")

    table = pd.DataFrame(results)
    table.to_csv(RESULTS / "results.csv", index=False)
    print()
    print(table.pivot(index="setup", columns="model", values="accuracy").to_string())
    classes = pd.DataFrame(per_class)
    classes.to_csv(RESULTS / "per_class.csv")
    print("\naccuracy per class (share of each class's test pictures guessed right):")
    print(classes.to_string())
    print(f"\nreports, confusion matrices and models saved in {OUTPUT}")


if __name__ == "__main__":
    main()
