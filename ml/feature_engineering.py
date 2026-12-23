"""Cutoff-safe feature engineering for OULAD and demo data."""

import numpy as np
import pandas as pd

from ml.preprocessing import FEATURE_COLUMNS


def engineer_oulad_features(frames, cutoff_day=60, at_risk_threshold=40):
    info = frames["student_info"].copy()
    sa = frames["student_assessment"].copy()
    assessments = frames["assessments"].copy()
    sa = sa.merge(
        assessments[["id", "date", "weight"]],
        left_on="id_assessment",
        right_on="id",
        how="left",
    )
    sa = sa[(sa["date"].isna()) | (sa["date"] <= cutoff_day)].copy()
    sa["normalized_score"] = pd.to_numeric(sa["score"], errors="coerce").clip(0, 100)
    assessment_features = sa.groupby(
        ["code_module", "code_presentation", "id_student"], sort=False
    ).agg(assessment_mean=("normalized_score", "mean"), assessment_count=("normalized_score", "count"))

    if "student_vle" in frames:
        vle = frames["student_vle"].copy()
        if "date" in vle:
            vle = vle[vle["date"] <= cutoff_day]
        activity = vle.groupby(["code_module", "code_presentation", "id_student"], sort=False).agg(
            learning_activity=("sum_click", "sum")
        )
    else:
        activity = pd.DataFrame(columns=["code_module", "code_presentation", "id_student", "learning_activity"])

    rows = info[["code_module", "code_presentation", "id_student", "final_result"]].copy()
    rows = rows.merge(
        assessment_features.reset_index(),
        on=["code_module", "code_presentation", "id_student"],
        how="left",
    )
    rows = rows.merge(
        activity.reset_index(),
        on=["code_module", "code_presentation", "id_student"],
        how="left",
    )
    rows["attendance_rate"] = np.nan
    rows["assignment_completion"] = rows["assessment_count"].fillna(0)
    rows["learning_activity"] = rows["learning_activity"].fillna(0)
    rows["assessment_mean"] = rows["assessment_mean"].fillna(rows["assessment_mean"].median())
    rows["assessment_count"] = rows["assessment_count"].fillna(0)
    rows["at_risk"] = (
        rows["final_result"].isin(["Fail", "Withdrawn"]) |
        (rows["assessment_mean"] < at_risk_threshold)
    ).astype(int)
    # OULAD does not provide a canonical attendance table.
    rows["attendance_rate"] = rows["attendance_rate"].fillna(0)
    rows = rows.rename(columns={"id_student": "student_id"})
    rows["source"] = "OULAD"
    return rows[["student_id", "source"] + FEATURE_COLUMNS + ["at_risk"]]


def engineer_synthetic_demo(data):
    result = data.copy()
    for column in FEATURE_COLUMNS:
        result[column] = pd.to_numeric(result[column], errors="coerce")
    result["at_risk"] = pd.to_numeric(result["at_risk"], errors="raise").clip(0, 1)
    result["source"] = "SYNTHETIC_DEMO"
    return result
