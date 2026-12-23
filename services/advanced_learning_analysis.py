"""Transparent subject-level learning analysis from EduPredict records."""


HIGH_PERFORMANCE_THRESHOLD = 60
MEDIUM_PERFORMANCE_THRESHOLD = 75
DECLINING_CHANGE_THRESHOLD = -5
IMPROVING_CHANGE_THRESHOLD = 5


def _split_earlier_recent(values):
    if len(values) < 2:
        return None, None
    midpoint = max(1, len(values) // 2)
    earlier = values[:midpoint]
    recent = values[midpoint:]
    if not recent:
        recent = earlier
    average = lambda items: sum(items) / len(items) if items else None
    return average(earlier), average(recent)


def subject_analysis(student):
    subjects = {}
    for mark in student.marks:
        if mark.subject is None:
            continue
        subjects.setdefault(mark.subject.id, {
            "subject": mark.subject,
            "mark": mark.marks / mark.max_marks * 100 if mark.max_marks else None,
            "assessments": [],
            "assignments": [],
        })

    for assessment in student.assessments:
        if assessment.subject is None or not assessment.max_score:
            continue
        subjects.setdefault(assessment.subject.id, {
            "subject": assessment.subject,
            "mark": None,
            "assessments": [],
            "assignments": [],
        })["assessments"].append({
            "date": assessment.assessment_date,
            "title": assessment.title,
            "score": assessment.score / assessment.max_score * 100,
        })

    for assignment in student.assignments:
        if assignment.subject is None or assignment.score is None:
            continue
        subjects.setdefault(assignment.subject.id, {
            "subject": assignment.subject,
            "mark": None,
            "assessments": [],
            "assignments": [],
        })["assignments"].append(assignment.score)

    result = []
    for item in subjects.values():
        assessments = sorted(item["assessments"], key=lambda record: record["date"])
        scores = [record["score"] for record in assessments]
        earlier, recent = _split_earlier_recent(scores)
        change = recent - earlier if earlier is not None and recent is not None else None
        if change is not None and change <= DECLINING_CHANGE_THRESHOLD:
            trend = "Declining"
        elif change is not None and change >= IMPROVING_CHANGE_THRESHOLD:
            trend = "Improving"
        elif change is not None:
            trend = "Stable"
        else:
            trend = "Insufficient history"

        evidence = [value for value in [item["mark"]] if value is not None]
        evidence += scores
        evidence += item["assignments"]
        evidence = [value for value in evidence if value is not None]
        overall = sum(evidence) / len(evidence) if evidence else None

        if overall is not None and (overall < HIGH_PERFORMANCE_THRESHOLD or trend == "Declining"):
            priority = "HIGH"
        elif overall is not None and overall < MEDIUM_PERFORMANCE_THRESHOLD:
            priority = "MEDIUM"
        elif trend == "Declining" or (overall is not None and overall < MEDIUM_PERFORMANCE_THRESHOLD):
            priority = "MEDIUM"
        elif overall is not None:
            priority = "LOW"
        else:
            priority = "MEDIUM"

        if trend == "Declining" and change is not None:
            explanation = (
                f"Recent performance ({recent:.1f}%) is {abs(change):.1f} percentage points "
                f"below earlier performance ({earlier:.1f}%)."
            )
        elif trend == "Improving" and change is not None:
            explanation = (
                f"Recent performance ({recent:.1f}%) is {change:.1f} percentage points "
                f"above earlier performance ({earlier:.1f}%)."
            )
        elif trend == "Stable":
            explanation = f"Recent and earlier averages are stable (change: {change:.1f} points)."
        elif overall is not None:
            explanation = f"Insufficient assessment history is available; recorded evidence averages {overall:.1f}%."
        else:
            explanation = "No scored evidence is available for this subject."

        result.append({
            "subject": item["subject"],
            "code": item["subject"].code,
            "assessment_count": len(assessments),
            "assignment_count": len(item["assignments"]),
            "overall": round(overall, 1) if overall is not None else None,
            "priority": priority,
            "trend": trend,
            "change": round(change, 1) if change is not None else None,
            "recent": round(recent, 1) if recent is not None else None,
            "earlier": round(earlier, 1) if earlier is not None else None,
            "explanation": explanation,
            "assessment_scores": scores,
        })

    return sorted(result, key=lambda item: ({"HIGH": 0, "MEDIUM": 1, "LOW": 2}[item["priority"]], item["subject"].name))
