"""Train and compare EduPredict risk classifiers.

Usage:
  python -m ml.train_model --synthetic-demo
  python -m ml.train_model --oulad data/raw/OULAD

Synthetic demo mode is for UI testing only and must not be presented as a
validated real-world model.
"""

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

from ml.evaluate import evaluate_binary
from ml.feature_engineering import engineer_oulad_features, engineer_synthetic_demo
from ml.preprocessing import FEATURE_COLUMNS, load_oulad, load_synthetic_demo


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = PROJECT_ROOT / "saved_models"


def student_separated_split(data, seed=42):
    students = data["student_id"].drop_duplicates()
    train_students, remaining = train_test_split(students, test_size=0.4, random_state=seed)
    validation_students, test_students = train_test_split(
        remaining, test_size=0.5, random_state=seed
    )
    train = data[data.student_id.isin(train_students)].copy()
    validation = data[data.student_id.isin(validation_students)].copy()
    test = data[data.student_id.isin(test_students)].copy()
    return train, validation, test


def make_preprocessor():
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    return ColumnTransformer([("numeric", numeric, FEATURE_COLUMNS)])


def make_models():
    return {
        "logistic_regression": LogisticRegression(max_iter=1000, random_state=42),
        "random_forest": RandomForestClassifier(
            n_estimators=300, random_state=42, n_jobs=-1, class_weight="balanced"
        ),
    }


def generate_synthetic_demo(path, rows=600, seed=42):
    rng = np.random.default_rng(seed)
    assessment_mean = rng.normal(68, 16, rows).clip(0, 100)
    attendance = rng.normal(82, 13, rows).clip(0, 100)
    completion = rng.normal(78, 18, rows).clip(0, 100)
    activity = rng.normal(55, 25, rows).clip(0, 200)
    assessment_count = rng.integers(1, 8, rows)
    risk_score = (
        (60 - assessment_mean) * 0.035 +
        (75 - attendance) * 0.025 +
        (70 - completion) * 0.02 +
        (50 - activity) * 0.012 +
        rng.normal(0, 0.55, rows)
    )
    at_risk = (risk_score > 0).astype(int)
    data = pd.DataFrame({
        "student_id": [f"DEMO-{i + 1:04d}" for i in range(rows)],
        "assessment_mean": assessment_mean,
        "assessment_count": assessment_count,
        "attendance_rate": attendance,
        "assignment_completion": completion,
        "learning_activity": activity,
        "at_risk": at_risk,
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False)
    return data


def train(data, source):
    if data["student_id"].nunique() < 10:
        raise ValueError("Student-separated training needs at least 10 distinct students.")
    train_data, validation_data, test_data = student_separated_split(data)
    if train_data.empty or validation_data.empty or test_data.empty:
        raise ValueError("Student split produced an empty partition.")

    dev_data = pd.concat([train_data, validation_data], ignore_index=True)
    preprocessor = make_preprocessor()
    preprocessor.fit(dev_data[FEATURE_COLUMNS])

    x_train = preprocessor.transform(train_data[FEATURE_COLUMNS])
    y_train = train_data["at_risk"].astype(int)
    x_validation = preprocessor.transform(validation_data[FEATURE_COLUMNS])
    y_validation = validation_data["at_risk"].astype(int)

    comparison = {}
    fitted = {}
    for name, model in make_models().items():
        model.fit(x_train, y_train)
        prediction = model.predict(x_validation)
        comparison[name] = {
            "validation_f1": float(f1_score(y_validation, prediction, zero_division=0)),
        }
        fitted[name] = model

    best_name = max(comparison, key=lambda name: comparison[name]["validation_f1"])
    final_preprocessor = make_preprocessor()
    final_preprocessor.fit(dev_data[FEATURE_COLUMNS])
    x_dev = final_preprocessor.transform(dev_data[FEATURE_COLUMNS])
    y_dev = dev_data["at_risk"].astype(int)
    final_model = make_models()[best_name]
    final_model.fit(x_dev, y_dev)

    x_test = final_preprocessor.transform(test_data[FEATURE_COLUMNS])
    y_test = test_data["at_risk"].astype(int)
    test_prediction = final_model.predict(x_test)
    test_probability = (
        final_model.predict_proba(x_test)[:, 1]
        if hasattr(final_model, "predict_proba")
        else None
    )

    final_pipeline = Pipeline([
        ("preprocessor", make_preprocessor()),
        ("model", make_models()[best_name]),
    ])
    final_pipeline.fit(dev_data[FEATURE_COLUMNS], y_dev)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_model, MODEL_DIR / "edupredict_model.joblib")
    joblib.dump(final_preprocessor, MODEL_DIR / "preprocessing.joblib")
    joblib.dump(final_pipeline, MODEL_DIR / "edupredict_pipeline.joblib")

    metadata = {
        "source": source,
        "synthetic_demo": source == "SYNTHETIC_DEMO",
        "features": FEATURE_COLUMNS,
        "cutoff": "Only records available before the configured prediction cutoff were used.",
        "student_separated_splits": {
            "train": int(train_data.student_id.nunique()),
            "validation": int(validation_data.student_id.nunique()),
            "test": int(test_data.student_id.nunique()),
        },
        "model_comparison_validation_f1": comparison,
        "selected_model": best_name,
        "test_evaluation": evaluate_binary(y_test, test_prediction, test_probability),
    }
    (MODEL_DIR / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic-demo", action="store_true")
    parser.add_argument("--oulad", type=Path)
    args = parser.parse_args()

    if args.synthetic_demo:
        demo_path = PROJECT_ROOT / "data" / "raw" / "synthetic_demo.csv"
        if not demo_path.exists():
            generate_synthetic_demo(demo_path)
        data = engineer_synthetic_demo(load_synthetic_demo(demo_path))
        metadata = train(data, "SYNTHETIC_DEMO")
    elif args.oulad:
        frames = load_oulad(args.oulad)
        data = engineer_oulad_features(frames)
        metadata = train(data, "OULAD")
    else:
        raise SystemExit("Choose --synthetic-demo or --oulad <OULAD directory>")

    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
