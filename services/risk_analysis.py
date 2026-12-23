"""Honest risk support estimates for existing EduPredict demo records."""

from datetime import date


def student_indicators(student):
    marks = {mark.subject.code: mark.marks for mark in student.marks if mark.subject}
    mark_values = [mark.marks for mark in student.marks]
    average = sum(mark_values) / len(mark_values) if mark_values else None
    attendance_rows = student.attendance_records
    attendance = (
        sum((row.status or "").lower() in ("present", "on time") for row in attendance_rows)
        / len(attendance_rows) * 100
        if attendance_rows else None
    )
    assignments = student.assignments
    completion = (
        sum((row.status or "").lower() in ("completed", "submitted", "complete") for row in assignments)
        / len(assignments) * 100
        if assignments else None
    )
    assessments = sorted(
        [row for row in student.assessments if row.max_score and row.max_score > 0],
        key=lambda row: row.assessment_date,
    )
    assessment_scores = [row.score / row.max_score * 100 for row in assessments]
    trend = None
    if len(assessment_scores) >= 2:
        change = assessment_scores[-1] - assessment_scores[0]
        trend = "improving" if change >= 5 else ("declining" if change <= -5 else "stable")
    return {
        "marks": marks,
        "average_marks": round(average, 1) if average is not None else None,
        "attendance": round(attendance, 1) if attendance is not None else None,
        "assignment_completion": round(completion, 1) if completion is not None else None,
        "assessment_average": round(sum(assessment_scores) / len(assessment_scores), 1) if assessment_scores else None,
        "trend": trend,
        "learning_activity": None,
    }


def demo_support_category(indicators):
    """Documented non-ML demo thresholds; this is not a calibrated model result."""
    average = indicators["average_marks"]
    attendance = indicators["attendance"]
    completion = indicators["assignment_completion"]
    low_values = [value for value in (average, attendance, completion) if value is not None]
    if not low_values:
        return "MEDIUM", "Insufficient recorded indicators."
    concern_count = sum(
        1 for value, threshold in (
            (average, 60),
            (attendance, 75),
            (completion, 75),
        )
        if value is not None and value < threshold
    )
    if indicators["trend"] == "declining":
        concern_count += 1
    if concern_count >= 2:
        return "HIGH", "Multiple documented indicators are below support thresholds."
    if concern_count == 1:
        return "MEDIUM", "One documented indicator suggests extra monitoring."
    if average is not None and average < 75:
        return "MEDIUM", "Average is below the documented monitoring threshold."
    return "LOW", "Available indicators are at or above documented thresholds."


def support_actions(indicators):
    actions = []
    if indicators["marks"]:
        weak = sorted(indicators["marks"].items(), key=lambda item: item[1])[:2]
        actions.append("Review weak subject(s): " + ", ".join(name for name, _ in weak) + ".")
    if indicators["attendance"] is not None and indicators["attendance"] < 75:
        actions.append("Review attendance barriers and schedule faculty follow-up.")
    if indicators["assignment_completion"] is not None and indicators["assignment_completion"] < 75:
        actions.append("Create assignment completion milestones in the intervention tracker.")
    if indicators["trend"] == "declining":
        actions.append("Arrange a review session and reassessment for recent decline.")
    if not actions:
        actions.append("Maintain current study routine and continue spaced revision.")
    return actions
