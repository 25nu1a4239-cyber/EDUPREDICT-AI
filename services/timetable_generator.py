"""Cutoff-safe weekly timetable generation from recorded student performance."""

from datetime import date, timedelta

from models import Assessment, Exam, ProgressRecord


def _time_minutes(value):
    return value.hour * 60 + value.minute


def _minutes_time(minutes):
    from datetime import time
    return time(minutes // 60, minutes % 60)


def subject_performance(student_id):
    assessments = (
        Assessment.query
        .filter(Assessment.student_id == student_id, Assessment.max_score > 0)
        .order_by(Assessment.assessment_date, Assessment.id)
        .all()
    )
    grouped = {}
    for assessment in assessments:
        if assessment.subject is None:
            continue
        score = (assessment.score / assessment.max_score) * 100
        entry = grouped.setdefault(
            assessment.subject_id,
            {"subject": assessment.subject, "scores": [], "titles": []},
        )
        entry["scores"].append(score)
        if assessment.title and assessment.title not in entry["titles"]:
            entry["titles"].append(assessment.title)

    result = []
    for subject_id, entry in grouped.items():
        average = sum(entry["scores"]) / len(entry["scores"])
        if average < 60:
            level = "weak"
        elif average >= 75:
            level = "strong"
        else:
            level = "developing"
        result.append({
            "subject_id": subject_id,
            "subject": entry["subject"],
            "average": average,
            "level": level,
            "titles": entry["titles"],
        })
    return sorted(result, key=lambda item: item["average"])


def generate_timetable(db, student, availability, start_date=None, week_days=7):
    """Generate non-overlapping sessions within student availability."""
    start_date = start_date or date.today()
    performances = subject_performance(student.id)
    if not performances:
        return []

    exams = (
        Exam.query
        .filter(Exam.student_id == student.id, Exam.exam_date >= start_date)
        .all()
    )
    exam_subjects = {exam.subject_id for exam in exams if exam.subject_id}

    availability_by_day = {}
    for slot in availability:
        availability_by_day.setdefault(slot.day_of_week, []).append(slot)
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    if not availability:
        availability_by_day = {
            "Monday": [],
            "Tuesday": [],
            "Wednesday": [],
            "Thursday": [],
            "Friday": [],
            "Saturday": [],
            "Sunday": [],
        }

    schedule_queue = []
    for item in performances:
        weight = 3 if item["level"] == "weak" else (2 if item["level"] == "developing" else 1)
        if item["subject_id"] in exam_subjects:
            weight += 2
        schedule_queue.extend([item] * weight)

    sessions = []
    performance_index = 0
    for offset in range(week_days):
        session_date = start_date + timedelta(days=offset)
        day_name = day_names[session_date.weekday()]
        slots = availability_by_day.get(day_name, [])
        if not availability:
            slots = [None]

        day_minutes = 0
        for slot in slots:
            if slot is None:
                cursor = 16 * 60
                limit = 18 * 60
            else:
                cursor = _time_minutes(slot.start_time)
                limit = min(_time_minutes(slot.end_time), cursor + 180)

            while cursor + 50 <= limit and day_minutes < 180:
                item = schedule_queue[performance_index % len(schedule_queue)]

                title = item["titles"][0] if item["titles"] else None
                topic = title or "Subject review"
                if item["level"] == "weak":
                    priority = "high"
                    objective = (
                        f"Address recorded subject difficulty using available assessment evidence"
                        + (f" (assessment/title: {title})" if title else "")
                        + "."
                    )
                elif item["subject_id"] in exam_subjects:
                    priority = "high"
                    objective = f"Revision for an upcoming recorded exam; use existing {item['subject'].name} materials."
                elif item["level"] == "strong":
                    priority = "low"
                    objective = f"Maintain recorded {item['subject'].name} strength through revision."
                else:
                    priority = "medium"
                    objective = f"Continue developing recorded {item['subject'].name} performance."

                sessions.append({
                    "session_date": session_date,
                    "day_of_week": day_name,
                    "start_time": _minutes_time(cursor),
                    "end_time": _minutes_time(cursor + 50),
                    "subject_id": item["subject_id"],
                    "subject": item["subject"],
                    "topic": topic,
                    "priority": priority,
                    "learning_objective": objective,
                })
                cursor += 60
                day_minutes += 50
                performance_index += 1

    return sessions
