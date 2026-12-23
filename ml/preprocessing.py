"""Loading and preprocessing for OULAD and tabular EduPredict datasets."""

from pathlib import Path

import pandas as pd


FEATURE_COLUMNS = [
    "assessment_mean",
    "assessment_count",
    "attendance_rate",
    "assignment_completion",
    "learning_activity",
]


def load_oulad(data_dir):
    data_dir = Path(data_dir)
    required = ["studentInfo.csv", "studentAssessment.csv", "assessments.csv"]
    missing = [name for name in required if not (data_dir / name).exists()]
    if missing:
        raise FileNotFoundError("OULAD data is incomplete; missing: " + ", ".join(missing))

    frames = {
        "student_info": pd.read_csv(data_dir / "studentInfo.csv"),
        "student_assessment": pd.read_csv(data_dir / "studentAssessment.csv"),
        "assessments": pd.read_csv(data_dir / "assessments.csv"),
    }
    if (data_dir / "studentVle.csv").exists():
        frames["student_vle"] = pd.read_csv(data_dir / "studentVle.csv")
    if (data_dir / "vle.csv").exists():
        frames["vle"] = pd.read_csv(data_dir / "vle.csv")
    return frames


def load_synthetic_demo(path):
    data = pd.read_csv(path)
    required = set(FEATURE_COLUMNS + ["at_risk"])
    missing = required - set(data.columns)
    if missing:
        raise ValueError("Synthetic demo data missing columns: " + ", ".join(sorted(missing)))
    if "student_id" not in data:
        data["student_id"] = range(len(data))
    return data
