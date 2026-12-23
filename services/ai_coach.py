"""Context-aware AI Coach response helpers with transparent fallback."""

import json
import urllib.request
from urllib.error import HTTPError, URLError


def student_context(student):
    marks = [
        {
            "subject": mark.subject.name if mark.subject else "Subject unavailable",
            "score": round(mark.marks / mark.max_marks * 100, 1) if mark.max_marks else None,
        }
        for mark in student.marks
    ]
    attendance = student.attendance_records
    attendance_rate = (
        round(sum((record.status or "").lower() in ("present", "on time") for record in attendance) / len(attendance) * 100, 1)
        if attendance else None
    )
    pending = [
        assignment.title for assignment in student.assignments
        if (assignment.status or "").lower() not in ("completed", "submitted", "complete")
    ]
    weak = sorted(marks, key=lambda item: item["score"] if item["score"] is not None else 101)
    strong = sorted(marks, key=lambda item: item["score"] if item["score"] is not None else -1, reverse=True)
    return {
        "name": student.name,
        "department": student.department,
        "year": student.year,
        "semester": student.semester,
        "career_goal": student.career_goal,
        "marks": marks,
        "attendance": attendance_rate,
        "pending_assignments": pending,
        "weak_subjects": [item["subject"] for item in weak if item["score"] is not None and item["score"] < 70][:3],
        "strong_subjects": [item["subject"] for item in strong if item["score"] is not None and item["score"] >= 75][:3],
    }


def fallback_response(message, context):
    lowered = (message or "").lower()
    if "exam" in lowered or "6 marks" in lowered or "12 marks" in lowered:
        intro = "For exam preparation, use a structured answer with a definition, key points, an example and a concise conclusion."
    elif "practice" in lowered or "mcq" in lowered:
        intro = "Use a short practice cycle: recall, solve, check and explain the reason."
    elif "code" in lowered or "program" in lowered or "error" in lowered:
        intro = "For programming questions, identify the expected output, inspect the error location, and test with a small example."
    elif "career" in lowered:
        intro = "Career guidance should connect your current subject strengths to a realistic next learning step."
    else:
        intro = "I can explain this concept with a simple introduction, key points and a practical example."

    weak = ", ".join(context["weak_subjects"]) if context["weak_subjects"] else "no weak subject currently identified"
    strong = ", ".join(context["strong_subjects"]) if context["strong_subjects"] else "no strong subject currently identified"
    pending = ", ".join(context["pending_assignments"]) if context["pending_assignments"] else "no pending assignment currently recorded"
    attendance = f"{context['attendance']}%" if context["attendance"] is not None else "not recorded"
    return (
        f"{intro}\n\n"
        f"**Your available context:** {context['name']} · {context['department'] or 'department unavailable'} · "
        f"Year {context['year'] or 'N/A'}, Semester {context['semester'] or 'N/A'}.\n"
        f"Attendance: {attendance}. Weak subjects: {weak}. Strong subjects: {strong}. "
        f"Pending assignments: {pending}.\n\n"
        "**Key points**\n"
        "- Start with the definition or core concept.\n"
        "- Use one worked example.\n"
        "- Explain why the example works.\n"
        "- Finish with a short summary and practice question.\n\n"
        "**Suggested next step**\n"
        "Ask me to explain this step by step, give an example, or prepare an exam-oriented answer."
    )


def optional_api_response(message, context, config):
    url = config.get("COACH_LLM_API_URL")
    key = config.get("COACH_LLM_API_KEY")
    model = config.get("COACH_LLM_MODEL")
    if not url or not key:
        return None
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are an educational AI Coach. Use only supplied student context. Never invent marks, attendance or academic records. Give clear structured explanations."},
            {"role": "user", "content": json.dumps({"message": message, "student_context": context})},
        ],
        "temperature": 0.3,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"].strip()
    except (HTTPError, URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return None


def coach_response(message, student, config):
    context = student_context(student)
    api_response = optional_api_response(message, context, config)
    if api_response:
        return api_response, "api", context
    return fallback_response(message, context), "template", context
