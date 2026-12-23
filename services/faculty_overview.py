"""Faculty overview calculations from existing EduPredict records."""

from datetime import timedelta

from sqlalchemy import or_

from models import (
    AssignmentDefinition,
    AssignmentEvaluation,
    AssignmentSubmission,
    Attendance,
    Mark,
    Student,
    TimetableSession,
)


def average(values):
    return round(sum(values) / len(values), 1) if values else None


def risk_level(mark_average):
    if mark_average is None:
        return "N/A"
    if mark_average >= 75:
        return "Low"
    if mark_average >= 60:
        return "Medium"
    return "High"


def student_row(student):
    marks = [
        mark.marks / mark.max_marks * 100
        for mark in student.marks
        if mark.max_marks
    ]
    attendance_records = student.attendance_records
    attendance = (
        sum((record.status or "").lower() in ("present", "on time") for record in attendance_records)
        / len(attendance_records) * 100
        if attendance_records else None
    )
    mark_average = average(marks)
    return {
        "student": student,
        "section": student.section or "Not assigned",
        "year": student.year,
        "attendance": round(attendance, 1) if attendance is not None else None,
        "average_marks": mark_average,
        "risk": risk_level(mark_average),
        "subject_marks": [
            {
                "subject": mark.subject.name if mark.subject else "Subject unavailable",
                "score": round(mark.marks / mark.max_marks * 100, 1) if mark.max_marks else None,
            }
            for mark in student.marks
        ],
    }


def filter_student_rows(rows, args):
    section = args.get("section", "").strip()
    year = args.get("year", "").strip()
    attendance = args.get("attendance", "").strip()
    subject = args.get("subject", "").strip()
    risk = args.get("risk", "").strip().lower()

    filtered = rows
    if section:
        filtered = [row for row in filtered if (row["student"].section or "") == section]
    if year:
        filtered = [row for row in filtered if str(row["year"] or "") == year]
    if attendance:
        filtered = [
            row for row in filtered
            if (
                (attendance == "below75" and row["attendance"] is not None and row["attendance"] < 75)
                or (attendance == "75to85" and row["attendance"] is not None and 75 <= row["attendance"] <= 85)
                or (attendance == "above85" and row["attendance"] is not None and row["attendance"] > 85)
            )
        ]
    if subject:
        filtered = [
            row for row in filtered
            if any(mark["subject"] == subject for mark in row["subject_marks"])
        ]
    if risk:
        filtered = [row for row in filtered if row["risk"].lower() == risk]
    return filtered


def faculty_workload(user, faculty, today):
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=5)
    faculty_name = faculty.name if faculty else user.username
    instructor_filter = or_(
        TimetableSession.instructor == user.username,
        TimetableSession.instructor == faculty_name,
    )
    weekly_sessions = TimetableSession.query.filter(
        instructor_filter,
        TimetableSession.session_date >= week_start,
        TimetableSession.session_date <= week_end,
    ).all()
    today_sessions = [
        session for session in weekly_sessions
        if session.session_date == today
    ]
    weekly_minutes = sum(
        (session.end_time.hour * 60 + session.end_time.minute)
        - (session.start_time.hour * 60 + session.start_time.minute)
        for session in weekly_sessions
    )
    today_minutes = sum(
        (session.end_time.hour * 60 + session.end_time.minute)
        - (session.start_time.hour * 60 + session.start_time.minute)
        for session in today_sessions
    )
    workload_percentage = min(100, round(weekly_minutes / (40 * 60) * 100, 1))
    status = "Low" if workload_percentage < 50 else ("Moderate" if workload_percentage < 80 else "High")
    available_minutes = max(0, 480 - today_minutes)
    return {
        "weekly_sessions": weekly_sessions,
        "today_sessions": today_sessions,
        "weekly_minutes": weekly_minutes,
        "weekly_hours": round(weekly_minutes / 60, 1),
        "today_minutes": today_minutes,
        "available_minutes": available_minutes,
        "available_hours": round(available_minutes / 60, 1),
        "workload_percentage": workload_percentage,
        "workload_status": status,
    }


def pending_evaluations(faculty_id):
    return AssignmentEvaluation.query.join(
        AssignmentSubmission,
        AssignmentEvaluation.submission_id == AssignmentSubmission.id,
    ).join(
        AssignmentDefinition,
        AssignmentSubmission.assignment_id == AssignmentDefinition.id,
    ).filter(
        AssignmentDefinition.faculty_id == faculty_id,
        AssignmentEvaluation.status.in_(["suggested", "approved"]),
        AssignmentEvaluation.published_at.is_(None),
    ).order_by(AssignmentEvaluation.created_at.desc()).all()


def weekly_chart_data(faculty_id, user, faculty, today):
    week_start = today - timedelta(days=today.weekday())
    faculty_name = faculty.name if faculty else user.username
    instructor_filter = or_(
        TimetableSession.instructor == user.username,
        TimetableSession.instructor == faculty_name,
    )
    sessions = TimetableSession.query.filter(
        instructor_filter,
        TimetableSession.session_date >= week_start,
        TimetableSession.session_date <= week_start + timedelta(days=5),
    ).all()
    due_assignments = AssignmentDefinition.query.filter(
        AssignmentDefinition.faculty_id == faculty_id,
        AssignmentDefinition.deadline >= week_start,
        AssignmentDefinition.deadline <= week_start + timedelta(days=5),
    ).all()
    labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    periods = [0] * 6
    due_tasks = [0] * 6
    for session in sessions:
        offset = session.session_date.weekday()
        if 0 <= offset < 6:
            periods[offset] += 1
    for assignment in due_assignments:
        offset = assignment.deadline.weekday()
        if 0 <= offset < 6:
            due_tasks[offset] += 1
    return {"labels": labels, "periods": periods, "due_tasks": due_tasks}
