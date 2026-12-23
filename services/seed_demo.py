"""Idempotent fictional demo accounts and academic records."""

from datetime import date, datetime, time, timedelta
import json
import random

from models import (
    Assessment,
    Assignment,
    AssignmentDefinition,
    AssignmentEvaluation,
    AssignmentSubmission,
    Attendance,
    Faculty,
    Feedback,
    GeneratedFeedback,
    Intervention,
    Mark,
    ProgressRecord,
    Student,
    Subject,
    TimetableSession,
    User,
    db,
)


FACULTY = [
    ("Ananya Sharma", "FAC001", "Fac@123", "CSE"),
    ("Rahul Verma", "FAC002", "Fac@456", "ECE"),
]

STUDENTS = [
    ("Arjun Kumar", "STU001", "CSE", [82, 78, 85, 74, 80], 88, 82),
    ("Priya Reddy", "STU002", "CSE", [91, 88, 94, 89, 87], 96, 95),
    ("Kiran Teja", "STU003", "IT", [68, 72, 65, 70, 63], 78, 74),
    ("Sneha Patel", "STU004", "ECE", [76, 69, 73, 81, 78], 84, 80),
    ("Vikram Singh", "STU005", "CSE", [52, 48, 55, 61, 58], 67, 55),
    ("Divya Sharma", "STU006", "IT", [86, 90, 84, 88, 92], 93, 91),
    ("Rohit Verma", "STU007", "EEE", [64, 58, 62, 71, 66], 73, 68),
    ("Anjali Rao", "STU008", "CSE", [79, 83, 76, 85, 81], 90, 86),
    ("Sai Charan", "STU009", "ECE", [45, 52, 49, 57, 54], 62, 49),
    ("Meghana Das", "STU010", "IT", [73, 77, 71, 69, 75], 82, 78),
    ("Rahul Nair", "STU011", "CSE", [88, 92, 86, 90, 84], 95, 94),
    ("Pooja Rani", "STU012", "EEE", [61, 67, 59, 64, 70], 75, 72),
    ("Naveen Kumar", "STU013", "ECE", [55, 63, 58, 67, 60], 70, 64),
    ("Kavya Reddy", "STU014", "CSE", [94, 89, 96, 92, 90], 97, 98),
    ("Aditya Raj", "STU015", "IT", [70, 74, 68, 72, 76], 80, 77),
    ("Harika Devi", "STU016", "CSE", [42, 50, 47, 55, 51], 58, 45),
    ("Manoj Kumar", "STU017", "EEE", [75, 71, 78, 68, 73], 83, 81),
    ("Ishita Gupta", "STU018", "ECE", [84, 79, 87, 82, 85], 91, 89),
    ("Tarun Sai", "STU019", "CSE", [66, 61, 64, 70, 63], 76, 71),
    ("Nandini Rao", "STU020", "IT", [89, 85, 91, 87, 93], 94, 92),
]

SUBJECTS = [
    ("Python", "PY"),
    ("Data Structures", "DS"),
    ("DBMS", "DBMS"),
    ("Mathematics", "MATH"),
    ("Computer Networks", "CN"),
]


def seed_demo_data():
    for name, code in SUBJECTS:
        if not Subject.query.filter_by(code=code).first():
            db.session.add(Subject(name=name, code=code))
    db.session.flush()
    subjects = {subject.code: subject for subject in Subject.query.all()}

    for name, login_id, password, department in FACULTY:
        user = User.query.filter_by(username=login_id).first()
        if not user:
            user = User(username=login_id, email=f"{login_id.lower()}@edupredict.demo", role="faculty")
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
        if not Faculty.query.filter_by(employee_id=login_id).first():
            db.session.add(Faculty(user_id=user.id, name=name, employee_id=login_id, department=department))

    for index, (name, login_id, department, marks, attendance, completion) in enumerate(STUDENTS, start=1):
        user = User.query.filter_by(username=login_id).first()
        if not user:
            user = User(username=login_id, email=f"{login_id.lower()}@edupredict.demo", role="student")
            user.set_password("Stu@123")
            db.session.add(user)
            db.session.flush()
        student = Student.query.filter_by(student_number=login_id).first()
        if not student:
            student = Student(
                user_id=user.id,
                student_number=login_id,
                name=name,
                email=f"{login_id.lower()}@edupredict.demo",
                grade="Year 2",
                department=department,
                year=2,
                semester=4,
                active=True,
            )
            db.session.add(student)
            db.session.flush()
        section_letter = ("A", "B", "C")[index % 3]
        student.section = f"{department}-{section_letter}"

        for code, score in zip(("PY", "DS", "DBMS", "MATH", "CN"), marks):
            subject = subjects[code]
            if not Mark.query.filter_by(student_id=student.id, subject_id=subject.id).first():
                db.session.add(Mark(
                    student_id=student.id,
                    subject_id=subject.id,
                    marks=score,
                    max_marks=100,
                    assessment_label="Semester 4 recorded mark",
                ))
            if not Assessment.query.filter_by(student_id=student.id, subject_id=subject.id, title=f"{subject.name} assessment").first():
                db.session.add(Assessment(
                    student_id=student.id,
                    subject_id=subject.id,
                    title=f"{subject.name} assessment",
                    assessment_type="demo",
                    score=score,
                    max_score=100,
                    assessment_date=date.today() - timedelta(days=(index % 5)),
                ))

        if not Attendance.query.filter_by(student_id=student.id).first():
            db.session.add(Attendance(
                student_id=student.id,
                subject_id=subjects["PY"].id,
                attendance_date=date.today(),
                status="present" if attendance >= 75 else "late",
            ))
        else:
            subject_code = ("PY", "DS", "DBMS", "MATH", "CN")[index % 5]
            for record in Attendance.query.filter_by(student_id=student.id).filter(Attendance.subject_id.is_(None)).all():
                record.subject_id = subjects[subject_code].id

        if not Assignment.query.filter_by(student_id=student.id).first():
            db.session.add(Assignment(
                student_id=student.id,
                subject_id=subjects["PY"].id,
                title="Semester 4 assignment portfolio",
                status="completed" if completion >= 75 else "pending",
                score=completion,
                due_date=date.today(),
            ))
        else:
            subject_code = ("PY", "DS", "DBMS", "MATH", "CN")[index % 5]
            for record in Assignment.query.filter_by(student_id=student.id).filter(Assignment.subject_id.is_(None)).all():
                record.subject_id = subjects[subject_code].id

    # Expand the fictional dataset idempotently. Existing records are preserved;
    # only records marked as demo seed records are added or identified below.
    demo_random = random.Random(2026)
    for index, (name, login_id, department, marks, attendance, completion) in enumerate(STUDENTS, start=1):
        student = Student.query.filter_by(student_number=login_id).first()
        if not student:
            continue

        for code, score in zip(("PY", "DS", "DBMS", "MATH", "CN"), marks):
            subject = subjects[code]
            for history_number in (1, 2):
                title = f"Fictional demo history {subject.code}-{history_number}"
                if not Assessment.query.filter_by(student_id=student.id, subject_id=subject.id, title=title).first():
                    variance = (history_number * 3) - (index % 5)
                    db.session.add(Assessment(
                        student_id=student.id,
                        subject_id=subject.id,
                        title=title,
                        assessment_type="fictional demo",
                        score=max(0, min(100, score - 8 + variance)),
                        max_score=100,
                        assessment_date=date.today() - timedelta(days=35 - history_number * 10),
                    ))

        # Add a reproducible attendance history across subjects.
        for day_offset in range(1, 16):
            subject_code = ("PY", "DS", "DBMS", "MATH", "CN")[(day_offset + index) % 5]
            subject = subjects[subject_code]
            record_date = date.today() - timedelta(days=day_offset)
            if not Attendance.query.filter_by(
                student_id=student.id,
                subject_id=subject.id,
                attendance_date=record_date,
            ).first():
                threshold = attendance
                status = "present" if (demo_random.randint(1, 100) <= threshold) else ("absent" if day_offset % 4 else "leave")
                db.session.add(Attendance(
                    student_id=student.id,
                    subject_id=subject.id,
                    attendance_date=record_date,
                    status=status,
                    notes="Fictional demo attendance record",
                ))

        # Add varied assignment records; statuses remain consistent with the demo profile.
        assignment_templates = [
            ("Fictional demo assignment", "Practice and submit the assigned exercise.", 10),
            ("Fictional demo quiz", "Complete the subject quiz.", 5),
            ("Fictional demo project milestone", "Submit one project milestone.", 14),
        ]
        for subject_offset, (title_prefix, description, due_offset) in enumerate(assignment_templates):
            subject_code = ("PY", "DS", "DBMS", "MATH", "CN")[(index + subject_offset) % 5]
            subject = subjects[subject_code]
            title = f"{title_prefix}: {subject.name}"
            if not Assignment.query.filter_by(student_id=student.id, subject_id=subject.id, title=title).first():
                if completion >= 85:
                    status = "completed"
                elif completion >= 65:
                    status = "completed" if subject_offset != 2 else "pending"
                else:
                    status = "completed" if subject_offset == 0 else ("pending" if subject_offset < 2 else "in_progress")
                db.session.add(Assignment(
                    student_id=student.id,
                    subject_id=subject.id,
                    title=title,
                    description=description,
                    due_date=date.today() + timedelta(days=due_offset - 7),
                    status=status,
                    score=min(100, completion + subject_offset * 2 - 3),
                ))

        # Add demo timetable sessions.
        for day_offset in range(7):
            subject_code = ("PY", "DS", "DBMS", "MATH", "CN")[(index + day_offset) % 5]
            subject = subjects[subject_code]
            session_date = date.today() + timedelta(days=day_offset)
            topic = f"Fictional demo review: {subject.name}"
            if not TimetableSession.query.filter_by(student_id=student.id, session_date=session_date, subject_id=subject.id).first():
                db.session.add(TimetableSession(
                    student_id=student.id,
                    subject_id=subject.id,
                    session_date=session_date,
                    day_of_week=session_date.strftime("%A"),
                    start_time=time(16 + (day_offset % 2), 0),
                    end_time=time(17 + (day_offset % 2), 0),
                    topic=topic,
                    priority="high" if marks[(index + day_offset) % 5] < 65 else "medium",
                    learning_objective=f"Fictional demo practice for {subject.name}.",
                    generated=True,
                    completion_status="completed" if day_offset < (completion // 20) else "scheduled",
                ))

        # Add one intervention and one direct feedback record per student.
        weakest_code = ("PY", "DS", "DBMS", "MATH", "CN")[marks.index(min(marks))]
        weakest_subject = subjects[weakest_code]
        if not Intervention.query.filter_by(student_id=student.id, title=f"Fictional demo support: {weakest_subject.name}").first():
            db.session.add(Intervention(
                student_id=student.id,
                subject_id=weakest_subject.id,
                title=f"Fictional demo support: {weakest_subject.name}",
                description="Fictional demo intervention focused on recorded weak-subject review.",
                topic=weakest_subject.name,
                status="open" if completion < 80 else "in_progress",
                priority="high" if completion < 60 else "medium",
                deadline=date.today() + timedelta(days=14),
            ))

        faculty = User.query.filter_by(username="FAC001").first()
        if faculty and not Feedback.query.filter_by(student_id=student.id, comments="Fictional demo faculty feedback").first():
            db.session.add(Feedback(
                student_id=student.id,
                subject_id=weakest_subject.id,
                user_id=faculty.id,
                rating=4 if completion >= 70 else 3,
                comments="Fictional demo faculty feedback",
            ))

        if not GeneratedFeedback.query.filter_by(student_id=student.id, feedback_type="weekly").first():
            db.session.add(GeneratedFeedback(
                student_id=student.id,
                subject_id=weakest_subject.id,
                feedback_type="weekly",
                content="Fictional demo weekly feedback: maintain strengths, review weak subjects, complete pending assignments and follow the study plan.",
                supporting_indicators="Fictional demo records",
                generation_source="template",
                status="published",
                created_by=faculty.id if faculty else None,
                published_at=datetime.utcnow(),
            ))

        if not ProgressRecord.query.filter_by(student_id=student.id).first():
            for period in range(3):
                subject_code = ("PY", "DS", "DBMS", "MATH", "CN")[(index + period) % 5]
                subject = subjects[subject_code]
                db.session.add(ProgressRecord(
                    student_id=student.id,
                    subject_id=subject.id,
                    period_start=date.today() - timedelta(days=90 - period * 30),
                    period_end=date.today() - timedelta(days=60 - period * 30),
                    score=max(0, min(100, marks[("PY", "DS", "DBMS", "MATH", "CN").index(subject_code)] - (2 - period) * 3)),
                    attendance_percentage=attendance,
                    notes="Fictional demo progress record",
                ))

    faculty_user = User.query.filter_by(username="FAC001").first()
    if faculty_user:
        # Add faculty schedule periods for the current week.
        week_start = date.today() - timedelta(days=date.today().weekday())
        schedule_specs = [
            (0, time(9, 0), time(10, 0), "CSE-A"),
            (0, time(10, 0), time(11, 0), "CSE-B"),
            (0, time(11, 0), time(12, 0), "CSE-C"),
            (1, time(9, 0), time(10, 0), "CSE-A"),
            (1, time(14, 0), time(15, 0), "CSE-B"),
            (2, time(10, 0), time(11, 0), "CSE-C"),
            (3, time(9, 0), time(10, 0), "CSE-A"),
            (4, time(14, 0), time(15, 0), "CSE-B"),
            (5, time(10, 0), time(11, 0), "CSE-C"),
        ]
        for day_offset, start, end, section in schedule_specs:
            session_date = week_start + timedelta(days=day_offset)
            if not TimetableSession.query.filter_by(
                student_id=None,
                session_date=session_date,
                start_time=start,
                instructor="FAC001",
            ).first():
                db.session.add(TimetableSession(
                    student_id=None,
                    subject_id=subjects["PY"].id,
                    session_date=session_date,
                    day_of_week=session_date.strftime("%A"),
                    start_time=start,
                    end_time=end,
                    room=f"Room {section}",
                    instructor="FAC001",
                    topic=f"Faculty schedule: {section}",
                    priority="medium",
                    learning_objective="Fictional demo faculty teaching period.",
                    generated=True,
                    completion_status="scheduled",
                ))

        # Create realistic faculty assignment definitions and student submissions.
        definition_specs = [
            ("Python Problem Solving", "PY", "CSE-A", "Programming", "Intermediate", 2),
            ("Data Structures Mini Project", "DS", "CSE-B", "Programming", "Advanced", 4),
            ("DBMS Case Study", "DBMS", "CSE-C", "Case Study", "Intermediate", 1),
            ("Mathematics Practice Set", "MATH", "CSE-A", "Theory", "Beginner", 5),
        ]
        for title, code, section, assignment_type, difficulty, deadline_offset in definition_specs:
            definition = AssignmentDefinition.query.filter_by(
                faculty_id=faculty_user.id,
                title=title,
            ).first()
            if definition is None:
                definition = AssignmentDefinition(
                    faculty_id=faculty_user.id,
                    subject_id=subjects[code].id,
                    title=title,
                    description=f"Fictional demo {assignment_type.lower()} assignment for {subjects[code].name}.",
                    questions=json.dumps([
                        f"Explain one core {subjects[code].name} concept.",
                        "Apply the concept to a practical example.",
                        "Identify one common misconception and correct it.",
                    ]),
                    instructions="Answer clearly with examples and step-by-step reasoning.",
                    reference_answer="Fictional demo reference answer for faculty review.",
                    rubric=json.dumps([
                        {"name": "Correctness", "description": "Accuracy of answer.", "weight": 40},
                        {"name": "Concept Understanding", "description": "Understanding of concepts.", "weight": 30},
                        {"name": "Presentation", "description": "Clarity and structure.", "weight": 30},
                    ]),
                    branch="CSE",
                    semester="4",
                    section=section,
                    assignment_type=assignment_type,
                    difficulty=difficulty,
                    programming_language="Python" if code == "PY" else "None",
                    max_marks=100,
                    deadline=date.today() + timedelta(days=deadline_offset),
                )
                db.session.add(definition)
                db.session.flush()

            matching_students = Student.query.filter_by(
                department="CSE",
                section=section,
                active=True,
            ).limit(4).all()
            for student_index, student in enumerate(matching_students):
                submission = AssignmentSubmission.query.filter_by(
                    assignment_id=definition.id,
                    student_id=student.id,
                ).first()
                if submission is None:
                    submission = AssignmentSubmission(
                        assignment_id=definition.id,
                        student_id=student.id,
                        submission_text=f"Fictional demo submission for {title}.",
                        status="submitted",
                        submitted_at=datetime.utcnow() - timedelta(days=student_index),
                    )
                    db.session.add(submission)
                    db.session.flush()
                evaluation = AssignmentEvaluation.query.filter_by(submission_id=submission.id).first()
                if evaluation is None:
                    evaluation = AssignmentEvaluation(
                        submission_id=submission.id,
                        suggested_marks=72 + student_index * 4,
                        criterion_marks=json.dumps({
                            "Correctness": 30,
                            "Concept Understanding": 22,
                            "Presentation": 20,
                        }),
                        correctness="Fictional demo correctness evidence.",
                        concept_understanding="Fictional demo concept evidence.",
                        missing_concepts="Fictional demo missing concepts.",
                        strengths="Fictional demo strengths.",
                        improvement_suggestions="Fictional demo improvement suggestions.",
                        personalized_remarks="Fictional demo personalized remarks.",
                        faculty_marks=72 + student_index * 4 if student_index % 2 == 0 else None,
                        status="published" if student_index % 2 == 0 else "suggested",
                        approved_by=faculty_user.id if student_index % 2 == 0 else None,
                        published_at=datetime.utcnow() if student_index % 2 == 0 else None,
                    )
                    db.session.add(evaluation)

    db.session.commit()
