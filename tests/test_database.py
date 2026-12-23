import unittest
from datetime import date, time

from app import create_app
from models import (
    Assignment,
    Assessment,
    Attendance,
    Feedback,
    GeneratedFeedback,
    Intervention,
    Mark,
    Prediction,
    ProgressRecord,
    Student,
    Subject,
    TimetableSession,
    StudyAvailability,
    Exam,
    User,
    db,
)


class EduPredictDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SECRET_KEY": "test-secret",
            }
        )
        self.client = self.app.test_client()
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()

    def login_faculty(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["username"] = "FAC001"
            session["role"] = "faculty"

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_password_hashing(self):
        user = User(username="hash-user", email="hash@example.com", role="student")
        user.set_password("StrongPass123")
        db.session.add(user)
        db.session.commit()

        saved = db.session.get(User, user.id)
        self.assertNotEqual(saved.password_hash, "StrongPass123")
        self.assertTrue(saved.check_password("StrongPass123"))
        self.assertFalse(saved.check_password("wrong-password"))

    def test_all_models_create_read_update_delete(self):
        user = User(username="tester", email="tester@example.com", role="student")
        user.set_password("StrongPass123")
        student = Student(
            student_number="STU-001",
            name="Test Student",
            email="student@example.com",
            grade="10",
            active=True,
        )
        subject = Subject(name="Mathematics", code="MATH101")
        db.session.add_all([user, student, subject])
        db.session.flush()
        student.user_id = user.id

        assessment = Assessment(
            student_id=student.id,
            subject_id=subject.id,
            title="Midterm",
            assessment_type="exam",
            score=80,
            max_score=100,
            assessment_date=date(2026, 1, 15),
        )
        attendance = Attendance(
            student_id=student.id,
            subject_id=subject.id,
            attendance_date=date(2026, 1, 15),
            status="present",
        )
        assignment = Assignment(
            student_id=student.id,
            subject_id=subject.id,
            title="Algebra",
            status="pending",
            due_date=date(2026, 1, 20),
        )
        prediction = Prediction(
            student_id=student.id,
            subject_id=subject.id,
            prediction_type="final_grade",
            predicted_value="A",
            confidence=0.91,
        )
        timetable = TimetableSession(
            subject_id=subject.id,
            day_of_week="Monday",
            start_time=time(9, 0),
            end_time=time(10, 0),
        )
        intervention = Intervention(
            student_id=student.id,
            title="Extra tutoring",
            status="open",
            priority="high",
        )
        feedback = Feedback(
            student_id=student.id,
            subject_id=subject.id,
            user_id=user.id,
            rating=5,
            comments="Good progress",
        )
        progress = ProgressRecord(
            student_id=student.id,
            subject_id=subject.id,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            score=82,
            attendance_percentage=95,
        )
        db.session.add_all(
            [assessment, attendance, assignment, prediction, timetable, intervention, feedback, progress]
        )
        db.session.commit()

        self.assertIsNotNone(db.session.get(User, user.id))
        self.assertIsNotNone(db.session.get(Student, student.id))
        self.assertIsNotNone(db.session.get(Subject, subject.id))

        user.username = "tester-updated"
        student.name = "Updated Student"
        subject.name = "Advanced Mathematics"
        assessment.score = 85
        attendance.status = "late"
        assignment.status = "submitted"
        prediction.predicted_value = "A+"
        timetable.room = "Room 201"
        intervention.status = "in_progress"
        feedback.comments = "Improved"
        progress.score = 88
        db.session.commit()

        self.assertEqual(db.session.get(User, user.id).username, "tester-updated")
        self.assertEqual(db.session.get(Student, student.id).name, "Updated Student")
        self.assertEqual(db.session.get(Subject, subject.id).name, "Advanced Mathematics")

        for record in [
            assessment,
            attendance,
            assignment,
            prediction,
            timetable,
            intervention,
            feedback,
            progress,
        ]:
            db.session.delete(record)
        db.session.commit()

        for model in [
            Assessment,
            Attendance,
            Assignment,
            Prediction,
            TimetableSession,
            Intervention,
            Feedback,
            ProgressRecord,
        ]:
            self.assertEqual(model.query.count(), 0)

        db.session.delete(student)
        db.session.commit()
        self.assertIsNone(db.session.get(Student, student.id))

        db.session.delete(subject)
        db.session.commit()
        self.assertIsNone(db.session.get(Subject, subject.id))

        db.session.delete(user)
        db.session.commit()
        self.assertIsNone(db.session.get(User, user.id))

    def test_student_routes_create_edit_profile_filter_and_delete(self):
        self.login_faculty()
        response = self.client.post(
            "/students/add",
            data={
                "student_number": "STU-100",
                "name": "Route Student",
                "email": "route@example.com",
                "grade": "11",
                "section": "A",
                "date_of_birth": "2010-05-10",
                "active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        student = Student.query.filter_by(student_number="STU-100").one()

        response = self.client.get("/students?search=Route&grade=11&status=active")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Route Student", response.data)

        response = self.client.get(f"/students/{student.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Route Student", response.data)

        response = self.client.post(
            f"/students/{student.id}/edit",
            data={
                "student_number": "STU-100",
                "name": "Route Student Updated",
                "email": "route@example.com",
                "grade": "12",
                "section": "B",
                "date_of_birth": "2010-05-10",
                "active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(db.session.get(Student, student.id).name, "Route Student Updated")

        response = self.client.post(f"/students/{student.id}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(db.session.get(Student, student.id))

    def test_registration_and_login(self):
        response = self.client.post(
            "/register",
            data={
                "username": "registered",
                "email": "registered@example.com",
                "password": "StrongPass123",
                "confirmation": "StrongPass123",
                "name": "Registered Student",
                "student_number": "STU-200",
                "grade": "9",
            },
        )
        self.assertEqual(response.status_code, 302)
        user = User.query.filter_by(username="registered").one()
        self.assertTrue(user.check_password("StrongPass123"))
        self.assertIsNotNone(user.student)

        self.client.get("/logout")
        response = self.client.post(
            "/login",
            data={"login": "registered@example.com", "password": "StrongPass123"},
        )
        self.assertEqual(response.status_code, 302)

    def test_dashboard_uses_database_backed_data(self):
        subject = Subject(name="Science", code="SCI101")
        student = Student(
            student_number="STU-DASH",
            name="Dashboard Student",
            email="dashboard@example.com",
            grade="10",
            active=True,
        )
        db.session.add_all([subject, student])
        db.session.flush()
        db.session.add_all([
            Assessment(
                student_id=student.id,
                subject_id=subject.id,
                title="Quiz",
                assessment_type="quiz",
                score=72,
                max_score=100,
                assessment_date=date(2026, 1, 15),
            ),
            Attendance(
                student_id=student.id,
                subject_id=subject.id,
                attendance_date=date(2026, 1, 15),
                status="present",
            ),
            Assignment(
                student_id=student.id,
                subject_id=subject.id,
                title="Lab",
                status="completed",
            ),
        ])
        db.session.commit()

        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'"total_students": 1', response.data)
        self.assertIn(b'"average_marks": 72.0', response.data)
        self.assertIn(b'"attendance": 100.0', response.data)
        self.assertIn(b'"assignment_completion": 100.0', response.data)

    def test_learning_gaps_uses_only_recorded_subject_scores(self):
        self.login_faculty()
        subject = Subject(name="Physics", code="PHY101")
        student = Student(
            student_number="STU-GAPS",
            name="Gaps Student",
            email="gaps@example.com",
            grade="10",
            active=True,
        )
        db.session.add_all([subject, student])
        db.session.flush()
        db.session.add_all([
            Assessment(
                student_id=student.id,
                subject_id=subject.id,
                title="Forces",
                assessment_type="quiz",
                score=45,
                max_score=100,
                assessment_date=date(2026, 1, 10),
            ),
            Assessment(
                student_id=student.id,
                subject_id=subject.id,
                title="Motion",
                assessment_type="quiz",
                score=55,
                max_score=100,
                assessment_date=date(2026, 2, 10),
            ),
        ])
        db.session.commit()

        response = self.client.get(f"/students/{student.id}/learning-gaps")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Physics", response.data)
        self.assertIn(b"Weak subjects", response.data)
        self.assertIn(b"50.0%", response.data)

    def test_learning_gaps_handles_missing_subject_data(self):
        self.login_faculty()
        student = Student(
            student_number="STU-NODATA",
            name="No Data Student",
            email="nodata@example.com",
            grade="10",
            active=True,
        )
        db.session.add(student)
        db.session.commit()

        response = self.client.get(f"/students/{student.id}/learning-gaps")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Subject analysis unavailable", response.data)

    def test_timetable_generation_and_persistence(self):
        self.login_faculty()
        subject = Subject(name="Physics", code="PHY-T")
        student = Student(
            student_number="STU-TT",
            name="Timetable Student",
            email="timetable@example.com",
            grade="10",
            active=True,
        )
        db.session.add_all([subject, student])
        db.session.flush()
        db.session.add_all([
            Assessment(
                student_id=student.id,
                subject_id=subject.id,
                title="Forces",
                assessment_type="quiz",
                score=40,
                max_score=100,
                assessment_date=date(2026, 1, 10),
            ),
            StudyAvailability(
                student_id=student.id,
                day_of_week="Monday",
                start_time=time(16, 0),
                end_time=time(18, 0),
                preferred=True,
            ),
        ])
        db.session.commit()

        response = self.client.post(
            f"/students/{student.id}/timetable",
            data={"action": "generate"},
        )
        self.assertEqual(response.status_code, 302)
        sessions = TimetableSession.query.filter_by(student_id=student.id).all()
        self.assertTrue(sessions)
        for session in sessions:
            self.assertLess(session.start_time, session.end_time)
        response = self.client.get(f"/students/{student.id}/timetable")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Weekly study timetable", response.data)

    def test_intervention_tracker_operations(self):
        subject = Subject(name="Physics", code="PHY-INT")
        student = Student(
            student_number="STU-INT",
            name="Intervention Student",
            email="intervention@example.com",
            grade="10",
            active=True,
        )
        db.session.add_all([subject, student])
        db.session.flush()
        before = Assessment(
            student_id=student.id,
            subject_id=subject.id,
            title="Forces before",
            assessment_type="quiz",
            score=40,
            max_score=100,
            assessment_date=date(2026, 1, 10),
        )
        after = Assessment(
            student_id=student.id,
            subject_id=subject.id,
            title="Forces after",
            assessment_type="quiz",
            score=70,
            max_score=100,
            assessment_date=date(2026, 2, 10),
        )
        db.session.add_all([before, after])
        db.session.commit()

        with self.client.session_transaction() as logged_in:
            logged_in["user_id"] = 1
            logged_in["role"] = "faculty"

        dashboard = self.client.get("/interventions")
        self.assertEqual(dashboard.status_code, 200)
        student_page = self.client.get(f"/students/{student.id}/interventions")
        self.assertEqual(student_page.status_code, 200)

        created = self.client.post(
            f"/students/{student.id}/interventions/new",
            data={
                "title": "Practice forces",
                "description": "Complete recorded force practice.",
                "subject_id": str(subject.id),
                "topic": "Forces",
                "deadline": "2026-12-31",
                "priority": "high",
                "assigned_to": "Teacher A",
                "before_assessment_id": str(before.id),
            },
        )
        self.assertEqual(created.status_code, 302)
        task = Intervention.query.filter_by(title="Practice forces").one()

        self.client.post(
            f"/interventions/{task.id}/compare",
            data={
                "before_assessment_id": str(before.id),
                "after_assessment_id": str(after.id),
            },
        )
        db.session.refresh(task)
        self.assertEqual(task.before_assessment_id, before.id)
        self.assertEqual(task.after_assessment_id, after.id)

        self.client.post(
            f"/interventions/{task.id}/feedback",
            data={"feedback": "Good effort; review equations again."},
        )
        db.session.refresh(task)
        self.assertEqual(task.teacher_feedback, "Good effort; review equations again.")

        completed = self.client.post(f"/interventions/{task.id}/complete")
        self.assertEqual(completed.status_code, 302)
        db.session.refresh(task)
        self.assertEqual(task.status, "completed")
        self.assertIsNotNone(task.completed_at)

    def test_feedback_template_generation_and_approval(self):
        subject = Subject(name="Physics", code="PHY-FB")
        student = Student(
            student_number="STU-FB",
            name="Feedback Student",
            email="feedback@example.com",
            grade="10",
            active=True,
        )
        db.session.add_all([subject, student])
        db.session.flush()
        db.session.add_all([
            Assessment(
                student_id=student.id,
                subject_id=subject.id,
                title="Forces",
                assessment_type="quiz",
                score=55,
                max_score=100,
                assessment_date=date(2026, 1, 10),
            ),
            Attendance(
                student_id=student.id,
                subject_id=subject.id,
                attendance_date=date(2026, 1, 10),
                status="present",
            ),
        ])
        db.session.commit()

        with self.client.session_transaction() as logged_in:
            logged_in["user_id"] = 1
            logged_in["role"] = "faculty"

        response = self.client.post(
            f"/students/{student.id}/feedback/generate",
            data={"feedback_type": "weekly", "subject_id": str(subject.id)},
        )
        self.assertEqual(response.status_code, 302)
        record = GeneratedFeedback.query.filter_by(student_id=student.id).one()
        self.assertEqual(record.generation_source, "template")
        self.assertIn("Supporting indicators", record.content)

        self.client.post(f"/feedback/{record.id}/approve")
        db.session.refresh(record)
        self.assertEqual(record.status, "approved")
        self.client.post(f"/feedback/{record.id}/publish")
        db.session.refresh(record)
        self.assertEqual(record.status, "published")

        student_view = self.client.get(f"/students/{student.id}/feedback")
        self.assertEqual(student_view.status_code, 200)
        self.assertIn(b"Supporting indicators", student_view.data)

    def test_faculty_feedback_generator_bulk_and_summary(self):
        subject = Subject(name="Physics", code="PHY-FG")
        student_one = Student(
            student_number="STU-FG1",
            name="Feedback One",
            email="feedback-one@example.com",
            grade="10",
            active=True,
        )
        student_two = Student(
            student_number="STU-FG2",
            name="Feedback Two",
            email="feedback-two@example.com",
            grade="10",
            active=True,
        )
        db.session.add_all([subject, student_one, student_two])
        db.session.flush()
        db.session.add_all([
            Mark(
                student_id=student_one.id,
                subject_id=subject.id,
                marks=82,
                max_marks=100,
            ),
            Mark(
                student_id=student_two.id,
                subject_id=subject.id,
                marks=55,
                max_marks=100,
            ),
            Attendance(
                student_id=student_one.id,
                subject_id=subject.id,
                attendance_date=date(2026, 1, 10),
                status="present",
            ),
            Attendance(
                student_id=student_two.id,
                subject_id=subject.id,
                attendance_date=date(2026, 1, 10),
                status="absent",
            ),
        ])
        db.session.commit()

        with self.client.session_transaction() as logged_in:
            logged_in["user_id"] = 1
            logged_in["role"] = "faculty"

        response = self.client.get(
            f"/faculty/feedback-generator/student/{student_one.id}/summary"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["average_marks"], 82.0)
        self.assertEqual(response.json["attendance"], 100.0)

        response = self.client.post(
            "/faculty/feedback-generator",
            data={
                "student_ids": [str(student_one.id), str(student_two.id)],
                "feedback_type": "General Academic Feedback",
                "tone": "Encouraging",
                "length": "Medium",
                "subject_id": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GeneratedFeedback.query.count(), 2)

        history = self.client.get("/faculty/feedback-history")
        self.assertEqual(history.status_code, 200)


if __name__ == "__main__":
    unittest.main()
