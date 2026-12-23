"""Personalized seven-day study-plan rules."""

from datetime import date


DAY_LABELS = ["Day 1", "Day 2", "Day 3", "Day 4", "Day 5", "Day 6", "Day 7"]


def average_marks(student):
    values = []
    for mark in student.marks:
        if mark.max_marks:
            values.append(mark.marks / mark.max_marks * 100)
    return sum(values) / len(values) if values else None


def subject_mark(student, subject):
    values = [
        mark.marks / mark.max_marks * 100
        for mark in student.marks
        if mark.subject_id == subject.id and mark.max_marks
    ]
    return sum(values) / len(values) if values else None


def subject_attendance(student, subject):
    records = [
        record for record in student.attendance_records
        if record.subject_id == subject.id
    ]
    if not records:
        return None
    present = sum((record.status or "").lower() in ("present", "on time") for record in records)
    return present / len(records) * 100


def subject_priority(student, subject):
    marks = subject_mark(student, subject)
    attendance = subject_attendance(student, subject)
    pending = [
        assignment for assignment in student.assignments
        if assignment.subject_id == subject.id
        and (assignment.status or "").lower() not in ("completed", "submitted", "complete")
    ]
    marks_score = 100 - marks if marks is not None else 50
    attendance_score = 100 - attendance if attendance is not None else 50
    pending_score = len(pending) * 8
    return marks_score + attendance_score + pending_score, pending


def subjects_for_student(student):
    subjects = []
    for mark in student.marks:
        if mark.subject and mark.subject not in subjects:
            subjects.append(mark.subject)
    if subjects:
        return subjects
    from models import Subject
    return Subject.query.order_by(Subject.name).all()


def _priority_for_subject(student, subject):
    score, pending = subject_priority(student, subject)
    if score >= 75:
        return "High"
    if score >= 45:
        return "Medium"
    return "Low"


def generate_personalized_study_plan(student, today=None):
    today = today or date.today()
    subjects = subjects_for_student(student)

    scored = [(subject_priority(student, subject)[0], subject) for subject in subjects]
    scored.sort(key=lambda item: (-item[0], item[1].name))

    if not scored:
        return []

    selected = []
    for index in range(7):
        selected.append(scored[index % len(scored)][1])

    tasks = []
    for index, subject in enumerate(selected):
        day_number = index + 1
        marks = subject_mark(student, subject)
        attendance = subject_attendance(student, subject)
        pending = [
            assignment for assignment in student.assignments
            if assignment.subject_id == subject.id
            and (assignment.status or "").lower() not in ("completed", "submitted", "complete")
        ]
        pending.sort(key=lambda assignment: assignment.due_date or date.max)

        if pending:
            assignment = pending[0]
            due = assignment.due_date
            due_text = due.isoformat() if due else "no recorded due date"
            topic = "Break the next deliverable into a first completable section."
            duration = 40
            priority = "High"
            reason = f"Pending assignment '{assignment.title}' is due {due_text}; start with the nearest deliverable."
        elif marks is not None and marks < 70:
            topic = "Review lowest-scoring concepts and explain one corrected example."
            duration = 45
            priority = "High"
            reason = f"Recorded subject average is {marks:.1f}% (below 70%)."
        elif attendance is not None and attendance < 75:
            topic = "Reconstruct missed class context from notes and list two questions."
            duration = 35
            priority = "High"
            reason = f"Recorded attendance is {attendance:.1f}% (below 75%)."
        elif day_number == 7 and (student.career_goal or "").strip():
            topic = f"Connect one {subject.name} concept to the career goal: {student.career_goal.strip()}."
            duration = 30
            priority = "Low"
            reason = "Day 7 career-goal connection applied because no pending assignment, low-mark, or low-attendance condition applied."
        else:
            topic = "Complete one focused practice set and write down remaining questions."
            duration = 35
            priority = "Medium"
            reason = "No urgent assignment, low-mark, or low-attendance condition applied; regular focused practice is recommended."

        tasks.append({
            "day_number": day_number,
            "day_label": DAY_LABELS[index],
            "subject": subject,
            "topic": topic,
            "duration_minutes": duration,
            "priority": priority,
            "reason": reason,
        })
    return tasks
