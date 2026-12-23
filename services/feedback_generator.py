"""Transparent template feedback and optional OpenAI-compatible LLM adapter."""

import json
import urllib.request
from urllib.error import HTTPError, URLError


def collect_indicators(student, subject=None):
    assessments = [
        item for item in student.assessments
        if item.max_score and item.max_score > 0
        and (subject is None or item.subject_id == subject.id)
    ]
    assessments.sort(key=lambda item: item.assessment_date)
    scores = [(item.assessment_date, item.score / item.max_score * 100) for item in assessments]

    attendance = [
        item for item in student.attendance_records
        if subject is None or item.subject_id == subject.id
    ]
    attendance_rate = (
        sum((item.status or "").lower() in ("present", "on time") for item in attendance)
        / len(attendance) * 100 if attendance else None
    )

    assignments = [
        item for item in student.assignments
        if subject is None or item.subject_id == subject.id
    ]
    completed_statuses = ("completed", "submitted", "complete")
    assignment_completion = (
        sum((item.status or "").lower() in completed_statuses for item in assignments)
        / len(assignments) * 100 if assignments else None
    )

    average = sum(score for _, score in scores) / len(scores) if scores else None
    trend = None
    if len(scores) >= 2:
        change = scores[-1][1] - scores[0][1]
        trend = "improving" if change >= 5 else ("declining" if change <= -5 else "stable")

    subject_rows = {}
    for item in student.assessments:
        if item.subject is None or not item.max_score:
            continue
        subject_rows.setdefault(item.subject.name, []).append(item.score / item.max_score * 100)
    subject_averages = {
        name: round(sum(values) / len(values), 1)
        for name, values in subject_rows.items()
    }

    weak = sorted(subject_averages, key=subject_averages.get)[:3]
    strong = sorted(subject_averages, key=subject_averages.get, reverse=True)[:3]
    weak = [name for name in weak if subject_averages[name] < 60]
    strong = [name for name in strong if subject_averages[name] >= 75]
    return {
        "assessment_count": len(scores),
        "assessment_average": round(average, 1) if average is not None else None,
        "assessment_scores": [
            {"date": day.isoformat(), "score": round(score, 1)}
            for day, score in scores
        ],
        "trend": trend,
        "attendance_rate": round(attendance_rate, 1) if attendance_rate is not None else None,
        "assignment_completion": round(assignment_completion, 1) if assignment_completion is not None else None,
        "subject_averages": subject_averages,
        "weak_subjects": weak,
        "strong_subjects": strong,
    }


def template_feedback(student, indicators, feedback_type, subject=None, tone="Professional", length="Medium"):
    scope = subject.name if subject else "overall learning"
    avg = indicators["assessment_average"]
    average_text = f"{avg:.1f}% average" if avg is not None else "no recorded assessment average"
    trend = indicators["trend"] or "insufficient trend data"
    strengths = indicators["strong_subjects"]
    weak = indicators["weak_subjects"]

    strength_text = ", ".join(strengths) if strengths else "no subject currently meets the strong range"
    attention_text = ", ".join(weak) if weak else "no subject currently meets the weak range"
    attendance_text = (
        f"{indicators['attendance_rate']:.1f}% attendance"
        if indicators["attendance_rate"] is not None else "attendance is not recorded"
    )
    assignment_text = (
        f"{indicators['assignment_completion']:.1f}% assignment completion"
        if indicators["assignment_completion"] is not None else "assignment completion is not recorded"
    )

    feedback = [
        f"{feedback_type.title()} feedback for {student.name} — {scope}.",
        f"Tone: {tone}. Length: {length}.",
        f"Supporting indicators: {average_text} from {indicators['assessment_count']} assessment(s); "
        f"assessment trend is {trend}; {attendance_text}; {assignment_text}.",
        f"Strengths: {strength_text}.",
        f"Areas needing attention: {attention_text}.",
        "Actionable recommendations:",
    ]
    if weak:
        feedback.append(
            f"- Prioritize focused timetable sessions for {', '.join(weak)} and link relevant weak-subject interventions."
        )
    if indicators["attendance_rate"] is not None and indicators["attendance_rate"] < 75:
        feedback.append("- Review attendance barriers and schedule catch-up support.")
    if indicators["assignment_completion"] is not None and indicators["assignment_completion"] < 75:
        feedback.append("- Break assignments into smaller deadlines and review completion in the intervention tracker.")
    if indicators["trend"] == "declining":
        feedback.append("- Investigate recent assessment results and arrange a review session before the next assessment.")
    elif indicators["trend"] == "improving":
        feedback.append("- Maintain the current revision routine and add a gradual increase in challenge.")
    elif indicators["trend"] in (None, "insufficient trend data"):
        feedback.append("- Record more dated assessments to establish a reliable performance trend.")
    if not weak and avg is not None and avg >= 75:
        feedback.append("- Maintain strengths with spaced review and continue to monitor consistency.")
    feedback.append("- Use the personalised timetable and intervention tracker to assign and monitor these actions.")
    return "\n".join(feedback)


def optional_llm_feedback(
    student,
    indicators,
    feedback_type,
    subject,
    app_config,
    tone="Professional",
    length="Medium",
):
    api_url = app_config.get("FEEDBACK_LLM_API_URL")
    api_key = app_config.get("FEEDBACK_LLM_API_KEY")
    model = app_config.get("FEEDBACK_LLM_MODEL")
    if not api_url or not api_key:
        return None, "Template fallback used: no LLM URL/key configured."

    prompt = (
        "Generate concise, supportive educational feedback. "
        "Use only these indicators; do not invent data. "
        f"Student: {student.name}. Type: {feedback_type}. Subject: {subject.name if subject else 'Overall'}. "
        f"Tone: {tone}. Length: {length}. "
        f"Indicators JSON: {json.dumps(indicators)}"
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an educational feedback assistant. Report only supplied data and clearly state missing data."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }
    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"].strip()
        return content, "LLM API returned content."
    except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError) as exc:
        return None, f"Template fallback used: LLM request failed ({type(exc).__name__})."
