"""EduPredict AI Flask application entry point."""

import os
import json
import csv
import io
import uuid
import re
from datetime import date, datetime, time, timedelta

from flask import Flask, Response, flash, jsonify, redirect, render_template, request, send_file, session, url_for
from sqlalchemy import Float, func, inspect, or_, text
from werkzeug.utils import secure_filename
from pypdf import PdfReader
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from io import BytesIO

from config import Config
from models import (
    Assignment,
    AssignmentDefinition,
    AssignmentSubmission,
    AssignmentEvaluation,
    AssignmentEvaluationAudit,
    Assessment,
    Attendance,
    Feedback,
    Intervention,
    Prediction,
    ProgressRecord,
    Student,
    Subject,
    TimetableSession,
    StudyAvailability,
    Exam,
    GeneratedFeedback,
    Faculty,
    Mark,
    RiskAlert,
    LearningTopic,
    PracticeAttempt,
    PracticeReassessment,
    StudyPlanTask,
    InterviewSession,
    InterviewResponse,
    CoachConversation,
    CoachMessage,
    QuestionPaper,
    QuestionBankItem,
    User,
    db,
)
from services.timetable_generator import generate_timetable, subject_performance
from services.feedback_generator import collect_indicators, optional_llm_feedback, template_feedback
from services.seed_demo import seed_demo_data
from services.risk_analysis import demo_support_category, student_indicators, support_actions
from services.learning_path import build_learning_path
from services.study_planner import generate_personalized_study_plan, subject_priority, subjects_for_student
from services.faculty_overview import (
    faculty_workload,
    filter_student_rows,
    pending_evaluations,
    risk_level,
    student_row,
    weekly_chart_data,
)
from services.assignment_evaluator import (
    evaluate_submission,
    generate_assignment_content,
)
from services.question_paper_generator import generate_question_paper
from services.ai_coach import coach_response
from services.mock_interview import (
    generate_questions,
    evaluate_answer,
    build_report,
)
from services.study_planner import generate_personalized_study_plan
from services.advanced_learning_analysis import (
    DECLINING_CHANGE_THRESHOLD,
    IMPROVING_CHANGE_THRESHOLD,
    HIGH_PERFORMANCE_THRESHOLD,
    MEDIUM_PERFORMANCE_THRESHOLD,
    subject_analysis,
)
from services.practice_bank import questions_for_subject, score_answer
from services.pdf_quiz_generator import extract_pdf, generate_with_llm, extractive_fallback
from ml.predict import explain_risk, model_status, predict_risk


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)

    def login_required(view):
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        wrapped.__name__ = view.__name__
        return wrapped

    def parse_date(value, field_name):
        if not value:
            return None
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            flash(f"{field_name} must use YYYY-MM-DD.", "danger")
            return None

    def validate_student(form, require_number=True):
        errors = []
        student_number = form.get("student_number", "").strip()
        name = form.get("name", "").strip()
        email = form.get("email", "").strip()
        grade = form.get("grade", "").strip()

        if require_number and not student_number:
            errors.append("Student number is required.")
        if not name:
            errors.append("Student name is required.")
        if not email or "@" not in email or "." not in email:
            errors.append("A valid email address is required.")
        if not grade:
            errors.append("Grade is required.")
        if len(name) > 120:
            errors.append("Name must be 120 characters or fewer.")
        if len(email) > 120:
            errors.append("Email must be 120 characters or fewer.")
        return errors

    @app.route("/")
    def home():
        if session.get("role") == "faculty":
            return redirect(url_for("faculty_dashboard"))
        if session.get("role") == "student":
            return redirect(url_for("student_dashboard"))
        return redirect(url_for("login"))

    @app.route("/faculty/dashboard")
    def faculty_dashboard():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        faculty = Faculty.query.filter_by(user_id=user.id).first()
        department = faculty.department if faculty else None
        students = Student.query.filter_by(active=True)
        if department:
            students = students.filter(Student.department == department)
        students = students.order_by(Student.name).all()
        student_ids = [student.id for student in students]
        assessment_rows = Assessment.query.filter(Assessment.student_id.in_(student_ids)).all() if student_ids else []
        average_marks = (
            round(sum((row.score / row.max_score * 100) for row in assessment_rows if row.max_score) / len(assessment_rows), 1)
            if assessment_rows else 0
        )
        attendance_rows = Attendance.query.filter(Attendance.student_id.in_(student_ids)).all() if student_ids else []
        average_attendance = (
            round(sum((row.status or "").lower() in ("present", "on time") for row in attendance_rows) / len(attendance_rows) * 100, 1)
            if attendance_rows else 0
        )
        assignments = Assignment.query.filter(Assignment.student_id.in_(student_ids)).all() if student_ids else []
        assignment_completion = (
            round(sum((row.status or "").lower() in ("completed", "submitted", "complete") for row in assignments) / len(assignments) * 100, 1)
            if assignments else 0
        )
        risk_counts = {"Low": 0, "Medium": 0, "High": 0}
        subject_totals = {}
        for student in students:
            scores = [mark.marks for mark in student.marks]
            average = sum(scores) / len(scores) if scores else 0
            if average >= 75:
                risk_counts["Low"] += 1
            elif average >= 60:
                risk_counts["Medium"] += 1
            else:
                risk_counts["High"] += 1
            for mark in student.marks:
                subject_totals.setdefault(mark.subject.name if mark.subject else "Subject unavailable", []).append(mark.marks)
        subject_performance = {
            name: round(sum(values) / len(values), 1)
            for name, values in subject_totals.items()
        }
        subject_attendance = {}
        for row in attendance_rows:
            if row.subject:
                subject_attendance.setdefault(row.subject.name, []).append(
                    1 if (row.status or "").lower() in ("present", "on time") else 0
                )
        subject_attendance = {
            name: round(sum(values) / len(values) * 100, 1)
            for name, values in subject_attendance.items()
        }
        subject_assignments = {}
        for row in assignments:
            if row.subject:
                subject_assignments.setdefault(row.subject.name, []).append(
                    1 if (row.status or "").lower() in ("completed", "submitted", "complete") else 0
                )
        subject_assignments = {
            name: round(sum(values) / len(values) * 100, 1)
            for name, values in subject_assignments.items()
        }
        present_count = sum((row.status or "").lower() in ("present", "on time") for row in attendance_rows)
        absent_count = sum((row.status or "").lower() in ("absent", "leave") for row in attendance_rows)
        assignment_total = len(assignments)
        assignment_completed = sum((row.status or "").lower() in ("completed", "submitted", "complete") for row in assignments)
        assignment_pending = sum((row.status or "").lower() in ("pending", "in_progress") for row in assignments)
        assignment_overdue = sum(
            row.due_date is not None
            and row.due_date < date.today()
            and (row.status or "").lower() not in ("completed", "submitted", "complete")
            for row in assignments
        )
        all_student_rows = [student_row(student) for student in students]
        filtered_rows = filter_student_rows(all_student_rows, request.args)
        sections = sorted({
            row["section"] for row in all_student_rows
            if row["section"] != "Not assigned"
        })
        assigned_sections = sorted({
            definition.section
            for definition in AssignmentDefinition.query.filter_by(faculty_id=user.id).all()
            if definition.section
        })
        if assigned_sections:
            sections = sorted(set(sections) | set(assigned_sections))
        today = date.today()
        greeting = "morning" if datetime.now().hour < 12 else "afternoon"
        workload = faculty_workload(user, faculty, today)
        pending = pending_evaluations(user.id)
        pending_tasks = []
        for evaluation in pending[:8]:
            submission = db.session.get(AssignmentSubmission, evaluation.submission_id)
            assignment = db.session.get(AssignmentDefinition, submission.assignment_id) if submission else None
            student = db.session.get(Student, submission.student_id) if submission else None
            pending_tasks.append({
                "evaluation": evaluation,
                "submission": submission,
                "assignment": assignment,
                "student": student,
                "priority": "High" if assignment and assignment.deadline and assignment.deadline < today else "Medium",
            })
        weekly_chart = weekly_chart_data(user.id, user, faculty, today)
        completed_evaluations = AssignmentEvaluation.query.join(
            AssignmentSubmission,
            AssignmentEvaluation.submission_id == AssignmentSubmission.id,
        ).join(
            AssignmentDefinition,
            AssignmentSubmission.assignment_id == AssignmentDefinition.id,
        ).filter(
            AssignmentDefinition.faculty_id == user.id,
            AssignmentEvaluation.status == "published",
        ).count()
        pending_plan = [
            {
                "title": f"Review {task['assignment'].title if task['assignment'] else 'assignment'}",
                "student": task["student"].name if task["student"] else "Student unavailable",
                "priority": task["priority"],
            }
            for task in pending_tasks[:5]
        ]
        completed_plan = [
            {"title": "Published evaluation", "priority": "Completed"}
            for _ in range(min(completed_evaluations, 5))
        ]
        next_step = (
            f"Review {len(pending_tasks)} pending assignment evaluation(s) before the next teaching period."
            if pending_tasks
            else "No urgent evaluation task is pending. Use available periods for planning or feedback review."
        )
        return render_template(
            "faculty/dashboard.html",
            user=user,
            students=students,
            faculty_count=Faculty.query.count(),
            average_marks=average_marks,
            average_attendance=average_attendance,
            assignment_completion=assignment_completion,
            risk_counts=risk_counts,
            subject_performance=subject_performance,
            subject_attendance=subject_attendance,
            subject_assignments=subject_assignments,
            present_count=present_count,
            absent_count=absent_count,
            assignment_total=assignment_total,
            assignment_completed=assignment_completed,
            assignment_pending=assignment_pending,
            assignment_overdue=assignment_overdue,
            faculty=faculty,
            today=today,
            greeting=greeting,
            workload=workload,
            assigned_sections=assigned_sections,
            sections=sections,
            filtered_rows=filtered_rows,
            filters=request.args,
            pending_tasks=pending_tasks,
            weekly_chart=weekly_chart,
            pending_plan=pending_plan,
            completed_plan=completed_plan,
            next_step=next_step,
        )

    @app.route("/student/dashboard")
    def student_dashboard():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student
        if not student:
            flash("Student profile is not linked.", "danger")
            return redirect(url_for("logout"))
        marks = Mark.query.filter_by(student_id=student.id).all()
        attendance = Attendance.query.filter_by(student_id=student.id).all()
        attendance_rate = (
            round(sum((row.status or "").lower() in ("present", "on time") for row in attendance) / len(attendance) * 100, 1)
            if attendance else 0
        )
        assignments = Assignment.query.filter_by(student_id=student.id).all()
        assignment_completion = (
            round(sum((row.status or "").lower() in ("completed", "submitted", "complete") for row in assignments) / len(assignments) * 100, 1)
            if assignments else 0
        )
        status = model_status()
        risk = None
        assessment_mean = (
            round(sum(mark.marks / mark.max_marks * 100 for mark in marks if mark.max_marks) / len(marks), 1)
            if marks else 0
        )
        if status["available"]:
            try:
                features = {
                    "assessment_mean": assessment_mean,
                    "assessment_count": len(marks),
                    "attendance_rate": attendance_rate,
                    "assignment_completion": assignment_completion,
                    "learning_activity": 0,
                }
                prediction, probability = predict_risk(features)
                risk = {
                    "prediction": "At risk" if prediction else "Not at risk",
                    "probability": round(probability * 100, 1),
                    "source": status["source"],
                    "synthetic_demo": status["synthetic_demo"],
                    "model": status["selected_model"],
                }
            except Exception as exc:
                risk = {"error": f"Model could not run: {exc}"}
        subject_attendance = {}
        for row in attendance:
            if row.subject:
                subject_attendance.setdefault(row.subject.name, []).append(
                    1 if (row.status or "").lower() in ("present", "on time") else 0
                )
        subject_attendance = {
            name: round(sum(values) / len(values) * 100, 1)
            for name, values in subject_attendance.items()
        }
        subject_assignments = {}
        for row in assignments:
            if row.subject:
                subject_assignments.setdefault(row.subject.name, []).append(
                    1 if (row.status or "").lower() in ("completed", "submitted", "complete") else 0
                )
        subject_assignments = {
            name: round(sum(values) / len(values) * 100, 1)
            for name, values in subject_assignments.items()
        }
        return render_template(
            "student/dashboard.html",
            student=student,
            marks=marks,
            attendance_rate=attendance_rate,
            assignment_completion=assignment_completion,
            risk=risk,
            model_status=status,
            subject_attendance=subject_attendance,
            subject_assignments=subject_assignments,
        )

    def calculate_risk_rows():
        rows = []
        saved_status = model_status()
        for student in Student.query.filter_by(active=True).order_by(Student.name).all():
            indicators = student_indicators(student)
            category, rationale = demo_support_category(indicators)
            synthetic_score = None
            if saved_status["available"]:
                try:
                    features = {
                        "assessment_mean": indicators["assessment_average"] or indicators["average_marks"] or 0,
                        "assessment_count": len(indicators["marks"]),
                        "attendance_rate": indicators["attendance"] or 0,
                        "assignment_completion": indicators["assignment_completion"] or 0,
                        "learning_activity": 0,
                    }
                    _, synthetic_score = predict_risk(features)
                    synthetic_score = round(synthetic_score * 100, 1)
                except Exception:
                    synthetic_score = None
            rows.append({
                "student": student,
                "indicators": indicators,
                "category": category,
                "rationale": rationale,
                "actions": support_actions(indicators),
                "synthetic_score": synthetic_score,
            })
        priority = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        return sorted(rows, key=lambda row: (priority[row["category"]], row["student"].name)), saved_status

    @app.route("/faculty/risk")
    def faculty_risk():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        rows, saved_status = calculate_risk_rows()
        search = request.args.get("search", "").strip().lower()
        department = request.args.get("department", "").strip()
        category = request.args.get("category", "").strip().upper()
        if search:
            rows = [row for row in rows if search in row["student"].name.lower() or search in row["student"].student_number.lower()]
        if department:
            rows = [row for row in rows if (row["student"].department or "") == department]
        if category:
            rows = [row for row in rows if row["category"] == category]
        counts = {name: sum(1 for row in calculate_risk_rows()[0] if row["category"] == name) for name in ("LOW", "MEDIUM", "HIGH")}
        return render_template(
            "faculty/risk.html",
            rows=rows,
            counts=counts,
            model_status=saved_status,
        )

    @app.route("/faculty/risk/<int:student_id>")
    def faculty_risk_detail(student_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        student = db.get_or_404(Student, student_id)
        rows, saved_status = calculate_risk_rows()
        row = next((item for item in rows if item["student"].id == student.id), None)
        alerts = RiskAlert.query.filter_by(student_id=student.id).order_by(RiskAlert.created_at.desc()).all()
        return render_template(
            "faculty/risk_detail.html",
            student=student,
            row=row,
            alerts=alerts,
            model_status=saved_status,
        )

    @app.route("/faculty/risk/alerts/generate", methods=["POST"])
    def generate_risk_alerts():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        created = 0
        for student in Student.query.filter_by(active=True).all():
            indicators = student_indicators(student)
            candidates = []
            if indicators["attendance"] is not None and indicators["attendance"] < 75:
                candidates.append(("LOW_ATTENDANCE", f"Attendance is {indicators['attendance']}%, below 75%.", "high"))
            if indicators["assignment_completion"] is not None and indicators["assignment_completion"] < 75:
                candidates.append(("ASSIGNMENT_COMPLETION", f"Assignment completion is {indicators['assignment_completion']}%, below 75%.", "high"))
            if indicators["trend"] == "declining":
                candidates.append(("DECLINING_TREND", "Available assessment history shows a declining trend.", "medium"))
            for alert_type, reason, severity in candidates:
                exists = RiskAlert.query.filter_by(
                    student_id=student.id,
                    alert_type=alert_type,
                    reviewed=False,
                ).first()
                if not exists:
                    db.session.add(RiskAlert(
                        student_id=student.id,
                        alert_type=alert_type,
                        reason=reason,
                        severity=severity,
                    ))
                    created += 1
        db.session.commit()
        flash(f"Generated {created} new deduplicated early-warning alerts.", "success")
        return redirect(url_for("faculty_risk"))

    @app.route("/faculty/alerts/<int:alert_id>/review", methods=["POST"])
    def review_risk_alert(alert_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        alert = db.get_or_404(RiskAlert, alert_id)
        alert.reviewed = True
        alert.reviewed_at = datetime.utcnow()
        db.session.commit()
        flash("Alert marked reviewed.", "success")
        return redirect(url_for("faculty_risk_detail", student_id=alert.student_id))

    @app.route("/faculty/alerts/<int:alert_id>/assign", methods=["POST"])
    def assign_risk_alert(alert_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        alert = db.get_or_404(RiskAlert, alert_id)
        if alert.intervention_id:
            flash("An intervention is already assigned.", "warning")
            return redirect(url_for("faculty_risk_detail", student_id=alert.student_id))
        intervention = Intervention(
            student_id=alert.student_id,
            subject_id=None,
            title=f"Academic support: {alert.alert_type.replace('_', ' ').title()}",
            description=alert.reason,
            status="open",
            priority="high" if alert.severity == "high" else "medium",
            deadline=date.today() + timedelta(days=14),
            created_by=session["user_id"],
        )
        db.session.add(intervention)
        db.session.flush()
        alert.intervention_id = intervention.id
        alert.reviewed = True
        alert.reviewed_at = datetime.utcnow()
        db.session.commit()
        flash("Reviewed alert assigned to the intervention tracker.", "success")
        return redirect(url_for("faculty_risk_detail", student_id=alert.student_id))

    @app.route("/student/risk")
    def student_risk():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        indicators = student_indicators(student)
        category, rationale = demo_support_category(indicators)
        saved_status = model_status()
        synthetic_score = None
        if saved_status["available"]:
            try:
                _, synthetic_score = predict_risk({
                    "assessment_mean": indicators["assessment_average"] or indicators["average_marks"] or 0,
                    "assessment_count": len(indicators["marks"]),
                    "attendance_rate": indicators["attendance"] or 0,
                    "assignment_completion": indicators["assignment_completion"] or 0,
                    "learning_activity": 0,
                })
                synthetic_score = round(synthetic_score * 100, 1)
            except Exception:
                synthetic_score = None
        alerts = RiskAlert.query.filter_by(student_id=student.id).order_by(RiskAlert.created_at.desc()).all()
        return render_template(
            "student/risk.html",
            student=student,
            indicators=indicators,
            category=category,
            rationale=rationale,
            actions=support_actions(indicators),
            synthetic_score=synthetic_score,
            model_status=saved_status,
            alerts=alerts,
        )

    @app.route("/student/overview")
    def student_overview():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student
        if not student:
            flash("Student profile is not linked.", "danger")
            return redirect(url_for("logout"))

        marks = Mark.query.filter_by(student_id=student.id).all()
        mark_data = [
            {
                "subject": mark.subject.name if mark.subject else "Subject unavailable",
                "marks": round(mark.marks, 1),
            }
            for mark in marks
        ]
        average_marks = (
            round(sum(mark.marks for mark in marks) / len(marks), 1)
            if marks else None
        )

        attendance_rows = Attendance.query.filter_by(student_id=student.id).all()
        attendance_percentage = (
            round(
                sum((row.status or "").lower() in ("present", "on time") for row in attendance_rows)
                / len(attendance_rows) * 100,
                1,
            )
            if attendance_rows else None
        )

        assignments = Assignment.query.filter_by(student_id=student.id).all()
        assignment_completion = (
            round(
                sum((row.status or "").lower() in ("completed", "submitted", "complete") for row in assignments)
                / len(assignments) * 100,
                1,
            )
            if assignments else None
        )

        indicators = student_indicators(student)
        risk_category, risk_rationale = demo_support_category(indicators)
        strongest = max(mark_data, key=lambda item: item["marks"]) if mark_data else None
        needing_attention = min(mark_data, key=lambda item: item["marks"]) if mark_data else None

        assessments = (
            Assessment.query.filter_by(student_id=student.id)
            .order_by(Assessment.assessment_date.desc())
            .limit(6)
            .all()
        )
        recent_activities = [
            {
                "date": assessment.assessment_date,
                "title": assessment.title,
                "subject": assessment.subject.name if assessment.subject else None,
                "score": round(assessment.score / assessment.max_score * 100, 1)
                if assessment.max_score else None,
            }
            for assessment in assessments
        ]
        today = date.today()
        upcoming_assignments = [
            assignment for assignment in assignments
            if assignment.due_date and assignment.due_date >= today
            and (assignment.status or "").lower() not in ("completed", "submitted", "complete")
        ]
        upcoming_tasks = [
            {
                "date": assignment.due_date,
                "title": assignment.title,
                "subject": assignment.subject.name if assignment.subject else None,
                "status": assignment.status,
            }
            for assignment in sorted(upcoming_assignments, key=lambda item: item.due_date)[:6]
        ]

        if not upcoming_tasks:
            upcoming_sessions = (
                TimetableSession.query.filter(
                    TimetableSession.student_id == student.id,
                    TimetableSession.session_date >= today,
                )
                .order_by(TimetableSession.session_date, TimetableSession.start_time)
                .limit(6)
                .all()
            )
            upcoming_tasks = [
                {
                    "date": session.session_date,
                    "title": session.topic or "Study session",
                    "subject": session.subject.name if session.subject else None,
                    "status": session.completion_status,
                }
                for session in upcoming_sessions
            ]

        return render_template(
            "student/overview.html",
            student=student,
            mark_data=mark_data,
            average_marks=average_marks,
            attendance_percentage=attendance_percentage,
            assignment_completion=assignment_completion,
            risk_category=risk_category,
            risk_rationale=risk_rationale,
            strongest=strongest,
            needing_attention=needing_attention,
            recent_activities=recent_activities,
            upcoming_tasks=upcoming_tasks,
        )

    def performance_analytics(student):
        marks = (
            Mark.query.filter_by(student_id=student.id)
            .join(Subject)
            .order_by(Subject.name)
            .all()
        )
        subject_marks = [
            {
                "subject": mark.subject.name if mark.subject else "Subject unavailable",
                "marks": round(mark.marks, 1),
                "percentage": round(mark.marks / mark.max_marks * 100, 1) if mark.max_marks else None,
            }
            for mark in marks
        ]
        average = (
            round(sum(item["marks"] for item in subject_marks) / len(subject_marks), 1)
            if subject_marks else None
        )
        strongest = max(subject_marks, key=lambda item: item["percentage"] or 0) if subject_marks else None
        weakest = min(subject_marks, key=lambda item: item["percentage"] or 0) if subject_marks else None

        assessments = (
            Assessment.query.filter_by(student_id=student.id)
            .order_by(Assessment.assessment_date, Assessment.id)
            .all()
        )
        history = [
            {
                "date": assessment.assessment_date.isoformat(),
                "subject": assessment.subject.name if assessment.subject else "Subject unavailable",
                "title": assessment.title,
                "percentage": round(assessment.score / assessment.max_score * 100, 1)
                if assessment.max_score else None,
            }
            for assessment in assessments
            if assessment.max_score
        ]
        trends = {}
        for item in history:
            if item["percentage"] is not None:
                trends.setdefault(item["subject"], []).append(item)

        explanations = []
        if strongest:
            explanations.append(f"{strongest['subject']} is the strongest recorded subject at {strongest['percentage']}%.")
        if weakest:
            explanations.append(f"{weakest['subject']} is the lowest recorded subject at {weakest['percentage']}%.")
        if average is not None:
            explanations.append(f"The recorded subject-mark average is {average}%.")
        if weakest:
            explanations.append(
                f"Suggested next step: schedule focused practice and revision for {weakest['subject']}."
            )
        if not subject_marks:
            explanations.append("No subject marks are recorded, so strengths and weaknesses cannot be determined.")

        return {
            "subject_marks": subject_marks,
            "average": average,
            "strongest": strongest,
            "weakest": weakest,
            "history": history,
            "trends": trends,
            "explanations": explanations,
        }

    @app.route("/student/performance-analytics")
    def student_performance_analytics():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        if not student:
            return redirect(url_for("logout"))
        return render_template(
            "student/performance_analytics.html",
            student=student,
            analytics=performance_analytics(student),
        )

    @app.route("/faculty/performance-analytics")
    def faculty_performance_analytics():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        selected_id = request.args.get("student_id", "").strip()
        students = Student.query.filter_by(active=True).order_by(Student.name).all()
        selected = None
        analytics = None
        if selected_id:
            selected = db.session.get(Student, int(selected_id)) if selected_id.isdigit() else None
        if selected is None and students:
            selected = students[0]
        if selected:
            analytics = performance_analytics(selected)
        return render_template(
            "faculty/performance_analytics.html",
            students=students,
            selected=selected,
            analytics=analytics,
        )

    @app.route("/student/learning-path", methods=["GET", "POST"])
    def student_learning_path():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student
        if not student:
            return redirect(url_for("logout"))
        return redirect(url_for("student_weakness_learning_path"))

    @app.route("/student/learning-path/topics/<int:topic_id>/complete", methods=["POST"])
    def complete_learning_topic(topic_id):
        topic = db.get_or_404(LearningTopic, topic_id)
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        if topic.student.user_id != session["user_id"]:
            flash("You can only update your own learning topics.", "warning")
            return redirect(url_for("student_dashboard"))
        topic.completed = True
        topic.completed_at = datetime.utcnow()
        db.session.commit()
        flash("Learning topic marked completed.", "success")
        return redirect(url_for("student_weakness_learning_path"))

    @app.route("/faculty/learning-progress")
    def faculty_learning_progress():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        selected_id = request.args.get("student_id", "").strip()
        students = Student.query.filter_by(active=True).order_by(Student.name).all()
        selected = db.session.get(Student, int(selected_id)) if selected_id.isdigit() else (students[0] if students else None)
        rows = []
        if selected:
            topics = LearningTopic.query.filter_by(student_id=selected.id).all()
            completed = sum(topic.completed for topic in topics)
            progress = round(completed / len(topics) * 100, 1) if topics else 0
            rows = {"topics": topics, "completed": completed, "progress": progress}
        return render_template(
            "faculty/learning_progress.html",
            students=students,
            selected=selected,
            progress=rows,
        )

    @app.route("/student/weakness-learning-path", methods=["GET", "POST"])
    def student_weakness_learning_path():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        if not student:
            return redirect(url_for("logout"))
        if request.method == "POST" and request.form.get("action") == "career_goal":
            student.career_goal = request.form.get("career_goal", "").strip() or None
            db.session.commit()
            flash("Career goal saved.", "success")
            return redirect(url_for("student_weakness_learning_path"))
        analysis = subject_analysis(student)
        attempts = PracticeAttempt.query.filter_by(student_id=student.id).order_by(
            PracticeAttempt.created_at.desc()
        ).limit(10).all()
        reassessments = PracticeReassessment.query.filter_by(student_id=student.id).order_by(
            PracticeReassessment.created_at.desc()
        ).limit(10).all()
        completed_learning = LearningTopic.query.filter_by(student_id=student.id, completed=True).count()
        pending_learning = LearningTopic.query.filter_by(student_id=student.id, completed=False).count()
        practice_completed = len(attempts)
        return render_template(
            "student/weakness_learning_path.html",
            student=student,
            analysis=analysis,
            thresholds={
                "high_performance": HIGH_PERFORMANCE_THRESHOLD,
                "medium_performance": MEDIUM_PERFORMANCE_THRESHOLD,
                "declining": DECLINING_CHANGE_THRESHOLD,
                "improving": IMPROVING_CHANGE_THRESHOLD,
            },
            attempts=attempts,
            reassessments=reassessments,
            completed_learning=completed_learning,
            pending_learning=pending_learning,
            practice_completed=practice_completed,
        )

    @app.route("/student/weakness-learning-path/practice", methods=["GET", "POST"])
    def submit_advanced_practice():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        if request.method == "POST":
            subject_id = request.form.get("subject_id", "").strip()
            if not subject_id:
                flash("Select a subject.", "danger")
                return redirect(url_for("submit_advanced_practice"))
            subject = db.session.get(Subject, int(subject_id))
            if subject is None:
                flash("Selected subject is unavailable.", "danger")
                return redirect(url_for("submit_advanced_practice"))
            questions = questions_for_subject(subject)
            correct = 0
            objective_total = 0
            for question in questions:
                if question.get("answer") is not None or question.get("accepted"):
                    objective_total += 1
                    if score_answer(question, request.form.get(f"answer_{question['id']}", "")):
                        correct += 1
            score = round(correct / objective_total * 100, 1) if objective_total else None
            db.session.add(PracticeAttempt(
                student_id=student.id,
                subject_id=subject.id,
                learning_topic_id=None,
                exercise_type="mixed",
                prompt="Mixed objective practice set",
                submitted_answer=str({question["id"]: request.form.get(f"answer_{question['id']}", "") for question in questions}),
                score=score,
                max_score=100 if score is not None else None,
                feedback=f"Objectively scored {correct}/{objective_total} fixed-answer questions." if objective_total else "General practice; no fixed-answer rubric.",
            ))
            db.session.commit()
            flash("Practice submitted and stored separately from official academic marks.", "success")
            return redirect(url_for("student_weakness_learning_path"))

        analysis = subject_analysis(student)
        subject_options = [
            {"subject": item["subject"], "questions": questions_for_subject(item["subject"])}
            for item in analysis
        ]
        selected_id = request.args.get("subject_id")
        selected = db.session.get(Subject, int(selected_id)) if selected_id and selected_id.isdigit() else (subject_options[0]["subject"] if subject_options else None)
        questions = questions_for_subject(selected) if selected else []
        return render_template(
            "student/practice.html",
            student=student,
            subject_options=subject_options,
            selected=selected,
            questions=questions,
        )

    @app.route("/student/weakness-learning-path/reassess", methods=["POST"])
    def submit_advanced_reassessment():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        try:
            subject_id = int(request.form["subject_id"])
            practice_score = float(request.form["practice_score"])
        except (KeyError, TypeError, ValueError):
            flash("Subject and a numeric practice score are required.", "danger")
            return redirect(url_for("student_weakness_learning_path"))
        if not 0 <= practice_score <= 100:
            flash("Practice score must be between 0 and 100.", "danger")
            return redirect(url_for("student_weakness_learning_path"))
        subject = db.session.get(Subject, subject_id)
        previous = next(
            (item["overall"] for item in subject_analysis(student) if item["subject"].id == subject_id),
            None,
        )
        improvement = practice_score - previous if previous is not None else None
        next_action = "Continue focused practice and repeat reassessment." if improvement is None or improvement < 5 else "Continue with a more advanced practice set."
        db.session.add(PracticeReassessment(
            student_id=student.id,
            subject_id=subject_id,
            previous_performance=previous,
            practice_score=practice_score,
            improvement=improvement,
            next_action=next_action,
        ))
        db.session.commit()
        flash("Practice reassessment saved.", "success")
        return redirect(url_for("student_weakness_learning_path"))

    @app.route("/student/weakness-learning-path/reassess-practice", methods=["GET", "POST"])
    def reassess_practice():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        if request.method == "POST":
            subject_id = request.form.get("subject_id", "").strip()
            subject = db.session.get(Subject, int(subject_id)) if subject_id.isdigit() else None
            if subject is None:
                flash("Select a subject.", "danger")
                return redirect(url_for("reassess_practice"))
            questions = questions_for_subject(subject)
            correct = 0
            objective_total = 0
            for question in questions:
                if question.get("answer") is not None or question.get("accepted"):
                    objective_total += 1
                    if score_answer(question, request.form.get(f"answer_{question['id']}", "")):
                        correct += 1
            practice_score = round(correct / objective_total * 100, 1) if objective_total else 0
            previous = next(
                (item["overall"] for item in subject_analysis(student) if item["subject"].id == subject.id),
                None,
            )
            improvement = practice_score - previous if previous is not None else None
            next_action = "Continue focused practice and repeat reassessment." if improvement is None or improvement < 5 else "Continue with a more advanced practice set."
            db.session.add(PracticeReassessment(
                student_id=student.id,
                subject_id=subject.id,
                previous_performance=previous,
                practice_score=practice_score,
                improvement=improvement,
                next_action=next_action,
            ))
            db.session.commit()
            flash(f"Practice reassessment saved: {practice_score}%.", "success")
            return redirect(url_for("student_weakness_learning_path"))

        analysis = subject_analysis(student)
        subject_options = [item["subject"] for item in analysis]
        selected_id = request.args.get("subject_id")
        selected = db.session.get(Subject, int(selected_id)) if selected_id and selected_id.isdigit() else (subject_options[0] if subject_options else None)
        questions = questions_for_subject(selected) if selected else []
        previous = next(
            (item["overall"] for item in analysis if selected and item["subject"].id == selected.id),
            None,
        )
        return render_template(
            "student/reassess_practice.html",
            student=student,
            subject_options=subject_options,
            selected=selected,
            questions=questions,
            previous=previous,
        )

    @app.route("/faculty/weakness-learning-path")
    def faculty_weakness_learning_path():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        selected_id = request.args.get("student_id", "").strip()
        students = Student.query.filter_by(active=True).order_by(Student.name).all()
        selected = db.session.get(Student, int(selected_id)) if selected_id.isdigit() else (students[0] if students else None)
        analysis = subject_analysis(selected) if selected else []
        return render_template(
            "faculty/weakness_learning_path.html",
            students=students,
            selected=selected,
            analysis=analysis,
        )

    @app.route("/faculty/weakness-learning-path/assign", methods=["POST"])
    def assign_weakness_intervention():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        try:
            student_id = int(request.form["student_id"])
            subject_id = int(request.form["subject_id"])
        except (KeyError, TypeError, ValueError):
            flash("Student and subject are required.", "danger")
            return redirect(url_for("faculty_weakness_learning_path"))
        student = db.get_or_404(Student, student_id)
        subject = db.get_or_404(Subject, subject_id)
        title = f"Learning support: {subject.name}"
        if not Intervention.query.filter_by(student_id=student.id, subject_id=subject.id, title=title).first():
            db.session.add(Intervention(
                student_id=student.id,
                subject_id=subject.id,
                title=title,
                description=request.form.get("description", "").strip() or f"Additional learning activities for {subject.name}.",
                topic=subject.name,
                status="open",
                priority=request.form.get("priority", "medium"),
                deadline=date.today() + timedelta(days=14),
                created_by=session["user_id"],
            ))
            db.session.commit()
            flash("Learning intervention assigned.", "success")
        else:
            flash("A matching learning intervention is already assigned.", "warning")
        return redirect(url_for("faculty_weakness_learning_path", student_id=student.id))

    def attendance_summary(student_id, subject_id=None):
        query = Attendance.query.filter_by(student_id=student_id)
        if subject_id is not None:
            query = query.filter_by(subject_id=subject_id)
        records = query.order_by(Attendance.attendance_date, Attendance.id).all()
        present = sum((record.status or "").lower() in ("present", "on time") for record in records)
        absent = sum((record.status or "").lower() in ("absent", "leave") for record in records)
        percentage = round(present / len(records) * 100, 1) if records else None
        return records, present, absent, percentage

    @app.route("/student/attendance")
    def student_attendance():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        records, present, absent, percentage = attendance_summary(student.id)
        subject_rows = []
        for subject in Subject.query.order_by(Subject.name).all():
            _, subject_present, subject_absent, subject_percentage = attendance_summary(student.id, subject.id)
            if subject_present + subject_absent:
                subject_rows.append({
                    "subject": subject,
                    "present": subject_present,
                    "absent": subject_absent,
                    "percentage": subject_percentage,
                })

        month_rows = {}
        for record in records:
            key = record.attendance_date.strftime("%Y-%m")
            month_rows.setdefault(key, {"total": 0, "present": 0})
            month_rows[key]["total"] += 1
            if (record.status or "").lower() in ("present", "on time"):
                month_rows[key]["present"] += 1
        monthly = [
            {
                "month": month,
                "percentage": round(values["present"] / values["total"] * 100, 1),
            }
            for month, values in sorted(month_rows.items())
        ]

        threshold = app.config["ATTENDANCE_WARNING_THRESHOLD"]
        warning = percentage is not None and percentage < threshold
        suggestions = []
        if warning:
            suggestions.append(f"Attendance is below the configured {threshold:.0f}% warning threshold.")
            suggestions.append("Review missed classes and agree a catch-up plan with faculty.")
        if percentage is not None and percentage >= threshold:
            suggestions.append("Maintain the current attendance routine.")
        if not records:
            suggestions.append("No attendance records are available yet.")
        if warning:
            existing = RiskAlert.query.filter_by(
                student_id=student.id,
                alert_type="LOW_ATTENDANCE",
                reviewed=False,
            ).first()
            if not existing:
                db.session.add(RiskAlert(
                    student_id=student.id,
                    alert_type="LOW_ATTENDANCE",
                    reason=f"Attendance is {percentage:.1f}%, below the configured {threshold:.0f}% threshold.",
                    severity="high",
                ))
                db.session.commit()

        return render_template(
            "student/attendance.html",
            student=student,
            records=records,
            present=present,
            absent=absent,
            percentage=percentage,
            subject_rows=subject_rows,
            monthly=monthly,
            warning=warning,
            threshold=threshold,
            suggestions=suggestions,
        )

    @app.route("/faculty/attendance", methods=["GET", "POST"])
    def faculty_attendance():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        if request.method == "POST":
            try:
                student_id = int(request.form["student_id"])
                subject_id = int(request.form["subject_id"])
                attendance_date = datetime.strptime(request.form["attendance_date"], "%Y-%m-%d").date()
                status_value = request.form["status"].strip().lower()
            except (KeyError, ValueError, TypeError):
                flash("Student, subject, date and status are required.", "danger")
                return redirect(url_for("faculty_attendance"))
            if status_value not in ("present", "absent", "late", "leave"):
                flash("Invalid attendance status.", "danger")
                return redirect(url_for("faculty_attendance"))
            record = Attendance.query.filter_by(
                student_id=student_id,
                subject_id=subject_id,
                attendance_date=attendance_date,
            ).first()
            if record:
                record.status = status_value
                record.notes = request.form.get("notes", "").strip() or None
                flash("Attendance record updated.", "success")
            else:
                db.session.add(Attendance(
                    student_id=student_id,
                    subject_id=subject_id,
                    attendance_date=attendance_date,
                    status=status_value,
                    notes=request.form.get("notes", "").strip() or None,
                ))
                flash("Attendance record added.", "success")
            db.session.commit()
            return redirect(url_for("faculty_attendance", student_id=student_id))

        selected_id = request.args.get("student_id", "").strip()
        students = Student.query.filter_by(active=True).order_by(Student.name).all()
        subjects = Subject.query.order_by(Subject.name).all()
        selected = db.session.get(Student, int(selected_id)) if selected_id.isdigit() else (students[0] if students else None)
        records = (
            Attendance.query.filter_by(student_id=selected.id).order_by(
                Attendance.attendance_date.desc(), Attendance.id.desc()
            ).all()
            if selected else []
        )
        _, present, absent, percentage = attendance_summary(selected.id) if selected else ([], 0, 0, None)
        threshold = app.config["ATTENDANCE_WARNING_THRESHOLD"]
        return render_template(
            "faculty/attendance.html",
            students=students,
            subjects=subjects,
            selected=selected,
            records=records,
            present=present,
            absent=absent,
            percentage=percentage,
            threshold=threshold,
            warning=percentage is not None and percentage < threshold,
        )

    @app.route("/dashboard")
    def dashboard():
        total_students = Student.query.count()

        intervention_student_ids = [
            row[0]
            for row in db.session.query(Intervention.student_id)
            .filter(Intervention.status.in_(["open", "in_progress"]))
            .distinct()
            .all()
        ]

        assessment_averages = (
            db.session.query(
                Assessment.student_id,
                func.avg(
                    func.cast(Assessment.score, Float) * 100.0
                    / func.nullif(Assessment.max_score, 0)
                ),
            )
            .group_by(Assessment.student_id)
            .all()
        )
        low_assessment_student_ids = [
            student_id
            for student_id, average in assessment_averages
            if average is not None and average < 60
        ]
        support_student_ids = set(intervention_student_ids) | set(low_assessment_student_ids)

        assessment_rows = (
            db.session.query(Assessment.score, Assessment.max_score).filter(
                Assessment.max_score > 0
            ).all()
        )
        average_marks = (
            sum((row.score / row.max_score) * 100 for row in assessment_rows)
            / len(assessment_rows)
            if assessment_rows
            else 0
        )

        attendance_total = Attendance.query.count()
        attendance_present = Attendance.query.filter(
            func.lower(Attendance.status).in_(["present", "on time"])
        ).count()
        attendance_percentage = (
            (attendance_present / attendance_total * 100) if attendance_total else 0
        )

        assignment_total = Assignment.query.count()
        assignment_completed = Assignment.query.filter(
            func.lower(Assignment.status).in_(["completed", "submitted", "complete"])
        ).count()
        assignment_completion = (
            (assignment_completed / assignment_total * 100) if assignment_total else 0
        )

        risk_counts = {"Low": 0, "Medium": 0, "High": 0}
        for _student_id, average in assessment_averages:
            if average is None:
                continue
            if average >= 75:
                risk_counts["Low"] += 1
            elif average >= 60:
                risk_counts["Medium"] += 1
            else:
                risk_counts["High"] += 1

        subject_performance = (
            db.session.query(
                Subject.name,
                func.avg(
                    func.cast(Assessment.score, Float) * 100.0
                    / func.nullif(Assessment.max_score, 0)
                ),
            )
            .join(Assessment, Assessment.subject_id == Subject.id)
            .filter(Assessment.max_score > 0)
            .group_by(Subject.id, Subject.name)
            .order_by(Subject.name)
            .all()
        )

        alerts = (
            Intervention.query.filter(
                Intervention.status.in_(["open", "in_progress"])
            )
            .order_by(Intervention.created_at.desc())
            .limit(6)
            .all()
        )

        dashboard_data = {
            "stats": {
                "total_students": total_students,
                "support_students": len(support_student_ids),
                "average_marks": round(average_marks, 1),
                "attendance": round(attendance_percentage, 1),
                "assignment_completion": round(assignment_completion, 1),
            },
            "risk": {
                "labels": list(risk_counts.keys()),
                "values": list(risk_counts.values()),
            },
            "subjects": {
                "labels": [row[0] for row in subject_performance],
                "values": [round(row[1], 1) if row[1] is not None else 0 for row in subject_performance],
            },
        }

        return render_template(
            "dashboard.html",
            dashboard_data=dashboard_data,
            alerts=alerts,
        )

    @app.route("/modules")
    @app.route("/all-features")
    def modules():
        if "user_id" not in session:
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student if user and session.get("role") == "student" else None
        return render_template(
            "modules.html",
            role=session.get("role"),
            student=student,
        )

    @app.route("/faculty/question-papers", methods=["GET"])
    def faculty_question_papers_page():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        subjects = Subject.query.order_by(Subject.name).all()
        papers = QuestionPaper.query.filter_by(faculty_id=session["user_id"]).order_by(
            QuestionPaper.created_at.desc()
        ).all()
        bank = QuestionBankItem.query.filter_by(faculty_id=session["user_id"]).order_by(
            QuestionBankItem.created_at.desc()
        ).all()
        return render_template(
            "faculty/question_papers.html",
            subjects=subjects,
            papers=papers,
            bank=bank,
        )

    @app.route("/faculty/question-papers/generate", methods=["POST"])
    def faculty_question_papers_generate():
        if "user_id" not in session or session.get("role") != "faculty":
            return jsonify({"error": "Faculty login required"}), 403
        subject_id = request.form.get("subject_id", "").strip()
        subject = db.session.get(Subject, int(subject_id)) if subject_id.isdigit() else None
        subject_name = request.form.get("subject_name", "").strip() or (subject.name if subject else "")
        course_code = request.form.get("course_code", "").strip() or (subject.code if subject else "")
        units = [unit for unit in request.form.getlist("units") if unit]
        topics = request.form.get("topics", "").strip()
        exam_type = request.form.get("exam_type", "").strip()
        duration = request.form.get("duration", "").strip()
        total_marks = request.form.get("custom_marks", "").strip() or request.form.get("total_marks", "").strip()
        question_count = request.form.get("question_count", "").strip()
        difficulty = request.form.get("difficulty", "").strip()
        bloom_level = request.form.get("bloom_level", "").strip()
        question_types = [item for item in request.form.getlist("question_types") if item]
        instructions = request.form.get("instructions", "").strip() or "Answer all questions where applicable. Draw diagrams wherever necessary."

        try:
            total_marks_value = float(total_marks)
            question_count_value = int(question_count)
        except (TypeError, ValueError):
            return jsonify({"error": "Total marks and question count are required"}), 400
        if not subject_name or not exam_type or not duration or not difficulty or not bloom_level:
            return jsonify({"error": "Complete the required paper settings"}), 400
        if not units:
            return jsonify({"error": "Select at least one unit"}), 400
        if not question_types:
            return jsonify({"error": "Select at least one question type"}), 400

        names = request.form.getlist("section_name")
        counts = request.form.getlist("section_count")
        marks = request.form.getlist("section_marks")
        distribution = []
        for name, count, section_marks in zip(names, counts, marks):
            if name and count and section_marks:
                distribution.append({"name": name, "count": int(count), "marks": float(section_marks)})
        if distribution:
            calculated = round(sum(section["count"] * section["marks"] for section in distribution), 1)
            if calculated != total_marks_value:
                return jsonify({"error": f"Marks distribution totals {calculated}; expected {total_marks_value}.", "calculated": calculated}), 400

        paper, source = generate_question_paper(
            app.config,
            subject_name,
            course_code,
            units,
            topics,
            exam_type,
            duration,
            total_marks_value,
            question_count_value,
            difficulty,
            bloom_level,
            question_types,
            distribution,
            instructions,
        )
        record = QuestionPaper(
            faculty_id=session["user_id"],
            subject_id=subject.id if subject else None,
            subject_name=subject_name,
            course_code=course_code,
            units=json.dumps(units),
            topics=topics,
            exam_type=exam_type,
            duration=duration,
            total_marks=total_marks_value,
            custom_marks=float(request.form["custom_marks"]) if request.form.get("custom_marks") else None,
            question_count=question_count_value,
            difficulty=difficulty,
            bloom_level=bloom_level,
            question_types=json.dumps(question_types),
            marks_distribution=json.dumps(distribution),
            instructions=instructions,
            questions=json.dumps(paper),
            answer_key=json.dumps(paper.get("answer_key", [])),
            generation_source=source,
        )
        db.session.add(record)
        db.session.commit()
        return jsonify({"paper_id": record.id, "paper": paper, "source": source})

    @app.route("/faculty/question-papers/<int:paper_id>")
    def faculty_question_paper_view(paper_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        paper = db.get_or_404(QuestionPaper, paper_id)
        if paper.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_question_papers_page"))
        return render_template("faculty/question_paper_view.html", paper=paper)

    @app.route("/faculty/question-papers/<int:paper_id>/pdf")
    def faculty_question_paper_pdf(paper_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        paper = db.get_or_404(QuestionPaper, paper_id)
        if paper.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_question_papers_page"))
        paper_data = json.loads(paper.questions) if paper.questions else {}
        output = BytesIO()
        pdf = canvas.Canvas(output, pagesize=letter)
        y = 750
        pdf.drawString(72, y, paper_data.get("institution", "CampusMind ECAP")); y -= 24
        pdf.drawString(72, y, f"{paper.subject_name} ({paper.course_code or ''})"); y -= 20
        pdf.drawString(72, y, f"{paper.exam_type} · {paper.duration} · {paper.total_marks} marks"); y -= 25
        for section in paper_data.get("sections", []):
            if y < 80:
                pdf.showPage(); y = 750
            pdf.drawString(72, y, section.get("name", "Section")); y -= 18
            for index, question in enumerate(section.get("questions", []), 1):
                text = f"{index}. {question.get('text', '')} ({question.get('marks', '')} marks)"
                for line in [text[i:i+85] for i in range(0, len(text), 85)]:
                    if y < 80:
                        pdf.showPage(); y = 750
                    pdf.drawString(72, y, line); y -= 14
                y -= 8
        pdf.save()
        output.seek(0)
        return send_file(output, as_attachment=True, download_name=f"{paper.subject_name}_question_paper.pdf", mimetype="application/pdf")

    @app.route("/faculty/question-papers/<int:paper_id>/docx")
    def faculty_question_paper_docx(paper_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        paper = db.get_or_404(QuestionPaper, paper_id)
        if paper.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_question_papers_page"))
        paper_data = json.loads(paper.questions) if paper.questions else {}
        document = Document()
        document.add_heading(paper_data.get("institution", "CampusMind ECAP"), 0)
        document.add_heading(f"{paper.subject_name} ({paper.course_code or ''})", 1)
        document.add_paragraph(f"{paper.exam_type} · {paper.duration} · {paper.total_marks} marks")
        document.add_paragraph(f"Instructions: {paper.instructions or ''}")
        for section in paper_data.get("sections", []):
            document.add_heading(section.get("name", "Section"), 2)
            for index, question in enumerate(section.get("questions", []), 1):
                document.add_paragraph(f"{index}. {question.get('text', '')} ({question.get('marks', '')} marks)")
        output = BytesIO()
        document.save(output)
        output.seek(0)
        return send_file(output, as_attachment=True, download_name=f"{paper.subject_name}_question_paper.docx", mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    @app.route("/faculty/question-papers/<int:paper_id>/delete", methods=["POST"])
    def faculty_question_paper_delete(paper_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        paper = db.get_or_404(QuestionPaper, paper_id)
        if paper.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_question_papers_page"))
        db.session.delete(paper)
        db.session.commit()
        flash("Question paper deleted.", "success")
        return redirect(url_for("faculty_question_papers_page"))

    @app.route("/faculty/question-bank/add", methods=["POST"])
    def faculty_question_bank_add():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        subject_id = request.form.get("subject_id", "").strip()
        question_text = request.form.get("question_text", "").strip()
        if not question_text:
            flash("Question text is required.", "danger")
            return redirect(url_for("faculty_question_papers_page"))
        db.session.add(QuestionBankItem(
            faculty_id=session["user_id"],
            subject_id=int(subject_id) if subject_id.isdigit() else None,
            unit=request.form.get("unit", "").strip(),
            difficulty=request.form.get("difficulty", "Medium").strip(),
            question_type=request.form.get("question_type", "Short Answer").strip(),
            bloom_level=request.form.get("bloom_level", "").strip(),
            question_text=question_text,
            answer_text=request.form.get("answer_text", "").strip(),
            marks=float(request.form.get("marks", "1") or 1),
        ))
        db.session.commit()
        flash("Question saved to bank.", "success")
        return redirect(url_for("faculty_question_papers_page"))

    @app.route("/faculty/question-bank/<int:item_id>/delete", methods=["POST"])
    def faculty_question_bank_delete(item_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        item = db.get_or_404(QuestionBankItem, item_id)
        if item.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_question_papers_page"))
        db.session.delete(item)
        db.session.commit()
        flash("Question removed.", "success")
        return redirect(url_for("faculty_question_papers_page"))

    @app.route("/faculty/assignments", methods=["GET", "POST"])
    def faculty_assignments():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        subjects = Subject.query.order_by(Subject.name).all()
        branches = sorted({student.department for student in Student.query.all() if student.department})
        sections = sorted({student.section for student in Student.query.all() if student.section}) or ["A", "B", "C"]

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            subject_id = request.form.get("subject_id", "").strip()
            branch = request.form.get("branch", "").strip()
            semester = request.form.get("semester", "").strip()
            section = request.form.get("section", "").strip()
            assignment_type = request.form.get("assignment_type", "").strip()
            difficulty = request.form.get("difficulty", "").strip()
            language = request.form.get("programming_language", "").strip()
            description = request.form.get("description", "").strip()
            instructions = request.form.get("instructions", "").strip()
            reference_answer = request.form.get("reference_answer", "").strip()
            questions_text = request.form.get("questions", "").strip()
            rubric_text = request.form.get("rubric_json", "").strip()
            academic_year = request.form.get("academic_year", "").strip()
            try:
                max_marks = float(request.form.get("max_marks", "100"))
                deadline = datetime.strptime(request.form["deadline"], "%Y-%m-%d").date()
                rubric = json.loads(rubric_text) if rubric_text else []
                questions = json.loads(questions_text) if questions_text.startswith("[") else [
                    line.strip() for line in questions_text.splitlines() if line.strip()
                ]
            except (KeyError, ValueError, json.JSONDecodeError):
                flash("Check deadline, maximum marks, questions and rubric JSON.", "danger")
                return redirect(url_for("faculty_assignments"))

            if not title or not subject_id or not branch or not semester or not section or not assignment_type or not difficulty:
                flash("Title, subject, branch, semester, section, type and difficulty are required.", "danger")
                return redirect(url_for("faculty_assignments"))
            if max_marks <= 0:
                flash("Maximum marks must be greater than zero.", "danger")
                return redirect(url_for("faculty_assignments"))
            if not rubric or round(sum(float(item.get("weight", 0)) for item in rubric), 1) != 100:
                flash("Rubric weights must total exactly 100%.", "danger")
                return redirect(url_for("faculty_assignments"))

            attachment = request.files.get("attachment")
            attachment_name = None
            attachment_path = None
            if attachment and attachment.filename:
                attachment_name = secure_filename(attachment.filename)
                attachment_folder = app.config["ASSIGNMENT_UPLOAD_FOLDER"]
                os.makedirs(attachment_folder, exist_ok=True)
                attachment_path = os.path.join(
                    attachment_folder,
                    f"faculty_{session['user_id']}_{attachment_name}",
                )
                attachment.save(attachment_path)

            definition = AssignmentDefinition(
                faculty_id=session["user_id"],
                subject_id=int(subject_id),
                title=title,
                description=description,
                questions=json.dumps(questions),
                instructions=instructions,
                reference_answer=reference_answer or None,
                rubric=json.dumps(rubric),
                branch=branch,
                semester=semester,
                section=section,
                assignment_type=assignment_type,
                difficulty=difficulty,
                programming_language=language or None,
                max_marks=max_marks,
                deadline=deadline,
                academic_year=academic_year or None,
                attachment_name=attachment_name,
                attachment_path=attachment_path,
            )
            db.session.add(definition)
            db.session.commit()
            flash("Assignment created.", "success")
            return redirect(url_for("faculty_assignments"))

        assignments = AssignmentDefinition.query.filter_by(faculty_id=session["user_id"]).order_by(
            AssignmentDefinition.created_at.desc()
        ).all()
        submission_counts = {
            assignment.id: AssignmentSubmission.query.filter_by(assignment_id=assignment.id).count()
            for assignment in assignments
        }
        return render_template(
            "faculty/assignments.html",
            assignments=assignments,
            subjects=subjects,
            branches=branches,
            sections=sections,
            submission_counts=submission_counts,
            now=date.today(),
        )

    @app.route("/faculty/assignments/generate", methods=["POST"])
    def faculty_assignment_generate():
        if "user_id" not in session or session.get("role") != "faculty":
            return jsonify({"error": "Faculty login required"}), 403
        subject_id = request.form.get("subject_id", "").strip()
        subject = db.session.get(Subject, int(subject_id)) if subject_id else None
        if subject is None:
            return jsonify({"error": "Select a valid subject"}), 400
        content, source = generate_assignment_content(
            subject.name,
            request.form.get("difficulty", "Intermediate"),
            request.form.get("assignment_type", "Theory"),
            request.form.get("semester", ""),
            request.form.get("programming_language", "None"),
            app.config,
        )
        return jsonify({"content": content, "source": source})

    @app.route("/faculty/assignments/<int:assignment_id>/submissions")
    def faculty_assignment_submissions(assignment_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        assignment = db.get_or_404(AssignmentDefinition, assignment_id)
        if assignment.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_assignments"))
        submissions = AssignmentSubmission.query.filter_by(assignment_id=assignment.id).order_by(
            AssignmentSubmission.submitted_at.desc()
        ).all()
        return render_template(
            "faculty/assignment_submissions.html",
            assignment=assignment,
            submissions=submissions,
            submission_evaluations={
                submission.id: AssignmentEvaluation.query.filter_by(submission_id=submission.id).first()
                for submission in submissions
            },
        )

    @app.route("/faculty/submissions/<int:submission_id>/evaluate", methods=["POST"])
    def faculty_evaluate_submission(submission_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        submission = db.get_or_404(AssignmentSubmission, submission_id)
        assignment = db.get_or_404(AssignmentDefinition, submission.assignment_id)
        if assignment.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_assignments"))
        rubric = json.loads(assignment.rubric) if assignment.rubric else []
        answer = submission.submission_text or ""
        result, source = evaluate_submission(assignment, answer, rubric, app.config)
        evaluation = AssignmentEvaluation.query.filter_by(submission_id=submission.id).first()
        if evaluation is None:
            evaluation = AssignmentEvaluation(submission_id=submission.id)
            db.session.add(evaluation)
            db.session.flush()
        db.session.add(AssignmentEvaluationAudit(
            evaluation_id=evaluation.id,
            faculty_id=session["user_id"],
            action="ai_evaluation",
            old_marks=evaluation.faculty_marks,
            new_marks=result.get("suggested_marks"),
            remarks="AI suggested evaluation generated.",
        ))
        evaluation.suggested_marks = result.get("suggested_marks")
        evaluation.criterion_marks = json.dumps(result.get("criterion_marks", {}))
        evaluation.correctness = result.get("correctness")
        evaluation.concept_understanding = result.get("concept_understanding")
        evaluation.missing_concepts = result.get("missing_concepts")
        evaluation.strengths = result.get("strengths")
        evaluation.improvement_suggestions = result.get("improvement_suggestions")
        evaluation.personalized_remarks = result.get("personalized_remarks")
        evaluation.status = "suggested"
        evaluation.published_at = None
        db.session.commit()
        flash(f"AI evaluation generated ({source}). Faculty approval is required.", "success" if source == "llm" else "warning")
        return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))

    @app.route("/faculty/submissions/bulk-evaluate", methods=["POST"])
    def faculty_bulk_evaluate():
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        ids = request.form.getlist("submission_ids")
        evaluated = 0
        failed = 0
        for submission_id in ids:
            submission = db.session.get(AssignmentSubmission, int(submission_id))
            if submission is None:
                failed += 1
                continue
            assignment = db.session.get(AssignmentDefinition, submission.assignment_id)
            if assignment is None or assignment.faculty_id != session["user_id"]:
                failed += 1
                continue
            rubric = json.loads(assignment.rubric) if assignment.rubric else []
            result, _source = evaluate_submission(
                assignment,
                submission.submission_text or "",
                rubric,
                app.config,
            )
            evaluation = AssignmentEvaluation.query.filter_by(submission_id=submission.id).first()
            if evaluation is None:
                evaluation = AssignmentEvaluation(submission_id=submission.id)
                db.session.add(evaluation)
                db.session.flush()
            evaluation.suggested_marks = result.get("suggested_marks")
            evaluation.criterion_marks = json.dumps(result.get("criterion_marks", {}))
            evaluation.correctness = result.get("correctness")
            evaluation.concept_understanding = result.get("concept_understanding")
            evaluation.missing_concepts = result.get("missing_concepts")
            evaluation.strengths = result.get("strengths")
            evaluation.improvement_suggestions = result.get("improvement_suggestions")
            evaluation.personalized_remarks = result.get("personalized_remarks")
            evaluation.status = "suggested"
            evaluated += 1
        db.session.commit()
        flash(f"Bulk evaluation complete: {evaluated} evaluated, {failed} failed.", "success" if failed == 0 else "warning")
        return redirect(request.referrer or url_for("faculty_assignments"))

    @app.route("/faculty/submissions/<int:submission_id>/approve", methods=["POST"])
    def faculty_approve_submission(submission_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        submission = db.get_or_404(AssignmentSubmission, submission_id)
        assignment = db.get_or_404(AssignmentDefinition, submission.assignment_id)
        if assignment.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_assignments"))
        evaluation = AssignmentEvaluation.query.filter_by(submission_id=submission.id).first()
        if evaluation is None:
            flash("Evaluate the submission first.", "warning")
            return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))
        try:
            evaluation.faculty_marks = float(request.form.get("faculty_marks", evaluation.suggested_marks or 0))
        except (TypeError, ValueError):
            flash("Faculty marks must be numeric.", "danger")
            return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))
        evaluation.faculty_remarks = request.form.get("faculty_remarks", "").strip()
        evaluation.status = "approved"
        evaluation.approved_by = session["user_id"]
        db.session.add(AssignmentEvaluationAudit(
            evaluation_id=evaluation.id,
            faculty_id=session["user_id"],
            action="approved",
            old_marks=evaluation.suggested_marks,
            new_marks=evaluation.faculty_marks,
            remarks=evaluation.faculty_remarks,
        ))
        db.session.commit()
        flash("Evaluation approved.", "success")
        return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))

    @app.route("/faculty/submissions/<int:submission_id>/publish", methods=["POST"])
    def faculty_publish_submission(submission_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        submission = db.get_or_404(AssignmentSubmission, submission_id)
        assignment = db.get_or_404(AssignmentDefinition, submission.assignment_id)
        if assignment.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_assignments"))
        evaluation = AssignmentEvaluation.query.filter_by(submission_id=submission.id).first()
        if evaluation is None or evaluation.status != "approved":
            flash("Approve the evaluation before publishing.", "warning")
            return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))
        evaluation.status = "published"
        evaluation.published_at = datetime.utcnow()
        db.session.add(AssignmentEvaluationAudit(
            evaluation_id=evaluation.id,
            faculty_id=session["user_id"],
            action="published",
            old_marks=evaluation.faculty_marks,
            new_marks=evaluation.faculty_marks,
            remarks="Published to student.",
        ))
        db.session.commit()
        flash("Evaluation published to the student.", "success")
        return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))

    @app.route("/faculty/submissions/<int:submission_id>/resubmission", methods=["POST"])
    def faculty_request_resubmission(submission_id):
        if "user_id" not in session or session.get("role") != "faculty":
            return redirect(url_for("login"))
        submission = db.get_or_404(AssignmentSubmission, submission_id)
        assignment = db.get_or_404(AssignmentDefinition, submission.assignment_id)
        if assignment.faculty_id != session["user_id"]:
            return redirect(url_for("faculty_assignments"))
        submission.status = "resubmission_required"
        db.session.commit()
        flash("Resubmission has been requested.", "success")
        return redirect(url_for("faculty_assignment_submissions", assignment_id=assignment.id))

    @app.route("/submissions/<int:submission_id>/download")
    def download_assignment_submission(submission_id):
        if "user_id" not in session:
            return redirect(url_for("login"))
        submission = db.get_or_404(AssignmentSubmission, submission_id)
        assignment = db.get_or_404(AssignmentDefinition, submission.assignment_id)
        if session.get("role") == "student":
            student = db.session.get(User, session["user_id"]).student
            if submission.student_id != student.id:
                return redirect(url_for("student_assignments"))
        elif session.get("role") == "faculty":
            if assignment.faculty_id != session["user_id"]:
                return redirect(url_for("faculty_assignments"))
        else:
            return redirect(url_for("login"))
        if not submission.file_path or not os.path.exists(submission.file_path):
            flash("Submission file is unavailable.", "warning")
            return redirect(url_for("student_assignments") if session.get("role") == "student" else url_for("faculty_assignments"))
        return send_file(submission.file_path, as_attachment=True, download_name=submission.file_name)

    @app.route("/assignments/<int:assignment_id>/attachment")
    def download_assignment_attachment(assignment_id):
        if "user_id" not in session:
            return redirect(url_for("login"))
        assignment = db.get_or_404(AssignmentDefinition, assignment_id)
        if session.get("role") == "student":
            student = db.session.get(User, session["user_id"]).student
            if (
                assignment.branch != student.department
                or str(assignment.semester) != str(student.semester)
                or (student.section and assignment.section != student.section)
            ):
                return redirect(url_for("student_assignments"))
        elif session.get("role") != "faculty" or assignment.faculty_id != session["user_id"]:
            return redirect(url_for("login"))
        if not assignment.attachment_path or not os.path.exists(assignment.attachment_path):
            flash("Faculty attachment is unavailable.", "warning")
            return redirect(url_for("student_assignments"))
        return send_file(
            assignment.attachment_path,
            as_attachment=True,
            download_name=assignment.attachment_name,
        )

    @app.route("/student/study-plan", methods=["GET", "POST"])
    def student_study_plan():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student
        if request.method == "POST":
            StudyPlanTask.query.filter_by(student_id=student.id).delete()
            tasks = generate_personalized_study_plan(student)
            for task in tasks:
                db.session.add(StudyPlanTask(
                    student_id=student.id,
                    subject_id=task["subject"].id,
                    day_number=task["day_number"],
                    day_label=task["day_label"],
                    topic=task["topic"],
                    duration_minutes=task["duration_minutes"],
                    priority=task["priority"],
                    reason=task["reason"],
                    completed=False,
                ))
            db.session.commit()
            flash(f"Generated {len(tasks)}-day personalized study plan.", "success")
            return redirect(url_for("student_study_plan"))

        tasks = StudyPlanTask.query.filter_by(student_id=student.id).order_by(
            StudyPlanTask.day_number
        ).all()
        if not tasks:
            tasks = []
        subject_scores = []
        for subject in subjects_for_student(student):
            score, pending = subject_priority(student, subject)
            subject_scores.append({
                "subject": subject,
                "score": round(score, 1),
                "pending": len(pending),
            })
        subject_scores.sort(key=lambda item: (-item["score"], item["subject"].name))
        completed = sum(task.completed for task in tasks)
        progress = round(completed / len(tasks) * 100, 1) if tasks else 0
        total_minutes = sum(task.duration_minutes for task in tasks)
        return render_template(
            "student/study_plan.html",
            student=student,
            tasks=tasks,
            subject_scores=subject_scores,
            completed=completed,
            progress=progress,
            total_minutes=total_minutes,
        )

    @app.route("/student/study-plan/tasks/<int:task_id>/complete", methods=["POST"])
    def complete_study_plan_task(task_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        task = db.get_or_404(StudyPlanTask, task_id)
        student = db.session.get(User, session["user_id"]).student
        if task.student_id != student.id:
            flash("You can only update your own study plan.", "warning")
            return redirect(url_for("student_study_plan"))
        task.completed = True
        task.completed_at = datetime.utcnow()
        db.session.commit()
        flash("Study task marked completed.", "success")
        return redirect(url_for("student_study_plan"))

    @app.route("/student/assignments")
    def student_assignments():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student
        assigned_subject_ids = [subject.id for subject in subjects_for_student(student)]
        definition_query = AssignmentDefinition.query.filter(
            AssignmentDefinition.branch == student.department,
            AssignmentDefinition.semester == str(student.semester),
        )
        if assigned_subject_ids:
            definition_query = definition_query.filter(
                AssignmentDefinition.subject_id.in_(assigned_subject_ids)
            )
        else:
            definition_query = definition_query.filter(text("0 = 1"))
        if student.year:
            definition_query = definition_query.filter(
                or_(AssignmentDefinition.academic_year.is_(None),
                    AssignmentDefinition.academic_year == str(student.year),
                    AssignmentDefinition.academic_year.like(f"{student.year}%"))
            )
        if student.section:
            definition_query = definition_query.filter(AssignmentDefinition.section == student.section)
        definitions = definition_query.order_by(AssignmentDefinition.deadline.asc()).all()
        submissions = AssignmentSubmission.query.filter_by(student_id=student.id).all()
        submission_map = {submission.assignment_id: submission for submission in submissions}
        evaluation_map = {
            submission.assignment_id: AssignmentEvaluation.query.filter_by(
                submission_id=submission.id
            ).first()
            for submission in submissions
        }
        question_map = {
            assignment.id: json.loads(assignment.questions) if assignment.questions else []
            for assignment in definitions
        }
        faculty_map = {
            assignment.id: (
                Faculty.query.filter_by(user_id=assignment.faculty_id).first()
                or db.session.get(User, assignment.faculty_id)
            )
            for assignment in definitions
        }
        status_map = {}
        today = date.today()
        for assignment in definitions:
            submission = submission_map.get(assignment.id)
            evaluation = evaluation_map.get(assignment.id)
            if submission and (submission.status or "").lower() == "resubmission_required":
                status_map[assignment.id] = "RESUBMISSION REQUIRED"
            elif not submission and assignment.deadline and assignment.deadline < today:
                status_map[assignment.id] = "OVERDUE"
            elif evaluation and evaluation.status == "published":
                status_map[assignment.id] = "FACULTY REVIEWED"
            elif evaluation and evaluation.status in ("suggested", "approved"):
                status_map[assignment.id] = "AI EVALUATED"
            elif submission:
                status_map[assignment.id] = "SUBMITTED"
            else:
                status_map[assignment.id] = "PENDING"
        selected_assignment = None
        selected_id = request.args.get("assignment", type=int)
        if selected_id:
            selected_assignment = next((item for item in definitions if item.id == selected_id), None)
        return render_template(
            "student/assignments.html",
            student=student,
            assignments=definitions,
            submission_map=submission_map,
            evaluation_map=evaluation_map,
            question_map=question_map,
            status_map=status_map,
            faculty_map=faculty_map,
            selected_assignment=selected_assignment,
        )

    @app.route("/student/assignments/<int:assignment_id>/submit", methods=["POST"])
    def student_assignment_submit(assignment_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        assignment = db.get_or_404(AssignmentDefinition, assignment_id)
        existing = AssignmentSubmission.query.filter_by(
            assignment_id=assignment.id,
            student_id=student.id,
        ).first()
        submission_text = request.form.get("submission_text", "").strip()
        file = request.files.get("submission_file")
        file_name = None
        file_path = None
        if file and file.filename:
            allowed = {"txt", "pdf", "docx"}
            extension = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
            if extension not in allowed:
                flash("Upload TXT, PDF or DOCX files only.", "danger")
                return redirect(url_for("student_assignments"))
            upload_folder = app.config["ASSIGNMENT_UPLOAD_FOLDER"]
            os.makedirs(upload_folder, exist_ok=True)
            file_name = secure_filename(file.filename)
            file_path = os.path.join(upload_folder, f"{student.id}_{assignment.id}_{file_name}")
            file.save(file_path)
            if extension == "txt":
                with open(file_path, "r", encoding="utf-8", errors="ignore") as text_file:
                    submission_text = text_file.read()
            elif extension == "pdf":
                reader = PdfReader(file_path)
                submission_text = "\n".join(page.extract_text() or "" for page in reader.pages)
            elif extension == "docx":
                document = Document(file_path)
                submission_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        if not submission_text and not file_path:
            flash("Enter text or upload a file.", "danger")
            return redirect(url_for("student_assignments"))

        if existing:
            if (existing.status or "").lower() != "resubmission_required":
                flash("This submission cannot be updated unless faculty requests resubmission.", "warning")
                return redirect(url_for("student_assignments"))
            existing.submission_text = submission_text or existing.submission_text
            existing.comments = request.form.get("comments", "").strip() or existing.comments
            existing.file_name = file_name or existing.file_name
            existing.file_path = file_path or existing.file_path
            existing.status = "submitted"
            existing.submitted_at = datetime.utcnow()
        else:
            db.session.add(AssignmentSubmission(
                assignment_id=assignment.id,
                student_id=student.id,
                submission_text=submission_text or None,
                comments=request.form.get("comments", "").strip() or None,
                file_name=file_name,
                file_path=file_path,
                status="submitted",
            ))
        db.session.commit()
        flash("Assignment submitted.", "success")
        return redirect(url_for("student_assignments"))

    @app.route("/student/pdf-quiz", methods=["GET"])
    def student_pdf_quiz():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        upload = session.get("pdf_quiz_upload")
        return render_template("student/pdf_quiz.html", upload=upload)

    @app.route("/student/pdf-quiz/upload", methods=["POST"])
    def student_pdf_quiz_upload():
        if "user_id" not in session or session.get("role") != "student":
            return jsonify({"error": "Authentication required"}), 401
        pdf = request.files.get("pdf")
        if not pdf or not pdf.filename:
            return jsonify({"error": "Choose a PDF file."}), 400
        if not pdf.filename.lower().endswith(".pdf"):
            return jsonify({"error": "Only PDF files are accepted."}), 400
        folder = app.config["PDF_QUIZ_FOLDER"]
        os.makedirs(folder, exist_ok=True)
        old_path = (session.get("pdf_quiz_upload") or {}).get("path")
        if old_path and os.path.exists(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass
        filename = f"{session['user_id']}_{uuid.uuid4().hex}_{secure_filename(pdf.filename)}"
        path = os.path.join(folder, filename)
        pdf.save(path)
        try:
            _text, chapters, topics = extract_pdf(path)
        except Exception as exc:
            try:
                os.remove(path)
            except OSError:
                pass
            return jsonify({"error": f"PDF could not be read: {exc}"}), 400
        size = os.path.getsize(path)
        session["pdf_quiz_upload"] = {"path": path, "name": pdf.filename, "size": size}
        return jsonify({"name": pdf.filename, "size": size, "chapters": chapters, "topics": topics})

    @app.route("/student/pdf-quiz/remove", methods=["POST"])
    def student_pdf_quiz_remove():
        upload = session.pop("pdf_quiz_upload", None)
        if upload and upload.get("path") and os.path.exists(upload["path"]):
            try:
                os.remove(upload["path"])
            except OSError:
                pass
        return jsonify({"ok": True})

    @app.route("/student/pdf-quiz/generate", methods=["POST"])
    def student_pdf_quiz_generate():
        if "user_id" not in session or session.get("role") != "student":
            return jsonify({"error": "Authentication required"}), 401
        upload = session.get("pdf_quiz_upload")
        if not upload or not os.path.exists(upload.get("path", "")):
            return jsonify({"error": "PDF must be uploaded."}), 400
        try:
            count = int(request.form.get("question_count", "0"))
        except (TypeError, ValueError):
            count = 0
        if count <= 0:
            return jsonify({"error": "Select a valid number of questions."}), 400
        difficulty = request.form.get("difficulty", "")
        types = request.form.getlist("question_types")
        time_limit = request.form.get("time_limit", "")
        if not difficulty:
            return jsonify({"error": "Select a difficulty level."}), 400
        if not types:
            return jsonify({"error": "Select at least one question type."}), 400
        if not time_limit:
            return jsonify({"error": "Select a quiz time."}), 400
        try:
            pdf_text, _chapters, _topics = extract_pdf(upload["path"])
        except Exception as exc:
            return jsonify({"error": f"PDF could not be read: {exc}"}), 400
        selection = request.form.get("content_selection", "Entire PDF")
        selections = request.form.getlist("content_items")
        if selection != "Entire PDF" and selections:
            markers = "|".join(re.escape(item) for item in selections)
            matched = re.search(markers, pdf_text, flags=re.I)
            if matched:
                pdf_text = pdf_text[matched.start():]
        llm_questions = generate_with_llm(pdf_text, count, difficulty, types, app.config)
        questions = llm_questions or extractive_fallback(pdf_text, count, types)
        if len(questions) > count:
            questions = questions[:count]
        if request.form.get("shuffle_questions") == "on":
            import random
            random.shuffle(questions)
        if request.form.get("shuffle_options") == "on":
            import random
            for question in questions:
                if question.get("options"):
                    random.shuffle(question["options"])
        quiz_id = uuid.uuid4().hex
        folder = os.path.join(app.config["PDF_QUIZ_FOLDER"], "results")
        os.makedirs(folder, exist_ok=True)
        result_path = os.path.join(folder, f"{quiz_id}.json")
        quiz = {
            "title": f"{upload['name'].rsplit('.', 1)[0]} · AI PDF Quiz",
            "questions": questions,
            "time_limit": time_limit,
            "difficulty": difficulty,
            "show_explanations": request.form.get("show_explanations") == "on",
            "allow_navigation": request.form.get("allow_navigation") == "on",
            "source": "llm" if llm_questions else "extractive",
        }
        with open(result_path, "w", encoding="utf-8") as quiz_file:
            json.dump(quiz, quiz_file)
        session["pdf_quiz_result"] = result_path
        return jsonify({"quiz_url": url_for("student_pdf_quiz_take")})

    @app.route("/student/pdf-quiz/take")
    def student_pdf_quiz_take():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        path = session.get("pdf_quiz_result")
        if not path or not os.path.exists(path):
            return redirect(url_for("student_pdf_quiz"))
        with open(path, "r", encoding="utf-8") as quiz_file:
            quiz = json.load(quiz_file)
        return render_template("student/pdf_quiz_take.html", quiz=quiz)

    @app.route("/student/pdf-quiz/submit", methods=["POST"])
    def student_pdf_quiz_submit():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        path = session.get("pdf_quiz_result")
        if not path or not os.path.exists(path):
            return redirect(url_for("student_pdf_quiz"))
        with open(path, "r", encoding="utf-8") as quiz_file:
            quiz = json.load(quiz_file)
        answers = request.form
        score = 0
        review = []
        for index, question in enumerate(quiz["questions"]):
            selected = answers.getlist(f"answer_{index}")
            answer = ", ".join(selected) if selected else answers.get(f"answer_{index}", "")
            correct = str(answer).strip().lower() == str(question.get("answer", "")).strip().lower()
            if correct:
                score += 1
            review.append({
                "question": question["question"],
                "answer": answer,
                "correct_answer": question.get("answer", ""),
                "correct": correct,
                "explanation": question.get("explanation", ""),
            })
        return render_template(
            "student/pdf_quiz_result.html",
            quiz=quiz,
            score=score,
            total=len(quiz["questions"]),
            review=review,
        )

    @app.route("/student/mock-interview", methods=["GET", "POST"])
    def student_mock_interview():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        student = user.student
        if request.method == "POST":
            target_role = request.form.get("target_role", "Software Developer").strip()
            interview_type = request.form.get("interview_type", "Technical").strip()
            difficulty = request.form.get("difficulty", "Beginner").strip()
            question_count = int(request.form.get("question_count", "5"))
            mode = request.form.get("mode", "Practice").strip()
            duration = int(request.form.get("duration", "15"))
            language = request.form.get("language", "Python").strip()
            adaptive = request.form.get("adaptive") == "on"
            context = {
                "career_goal": student.career_goal,
                "department": student.department,
                "year": student.year,
                "semester": student.semester,
                "subjects": [mark.subject.name for mark in student.marks if mark.subject],
            }
            questions = generate_questions(
                target_role,
                interview_type,
                difficulty,
                question_count,
                language,
                adaptive,
                app.config,
                context,
            )
            interview = InterviewSession(
                student_id=student.id,
                target_role=target_role,
                interview_type=interview_type,
                difficulty=difficulty,
                question_count=question_count,
                mode=mode,
                duration_minutes=duration,
                programming_language=language,
                adaptive=adaptive,
                status="in_progress",
                current_index=0,
            )
            db.session.add(interview)
            db.session.commit()
            for index, question in enumerate(questions):
                db.session.add(InterviewResponse(
                    interview_session_id=interview.id,
                    question_index=index,
                    question=question,
                    answer=None,
                    category=interview_type,
                ))
            db.session.commit()
            return redirect(url_for("student_mock_interview_live", interview_id=interview.id))

        recent = InterviewSession.query.filter_by(student_id=student.id).order_by(
            InterviewSession.started_at.desc()
        ).limit(5).all()
        skills = [mark.subject.name for mark in student.marks if mark.subject][:6]
        return render_template(
            "student/mock_interview.html",
            student=student,
            skills=skills,
            recent=recent,
        )

    @app.route("/student/mock-interview/<int:interview_id>")
    def student_mock_interview_live(interview_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        interview = db.get_or_404(InterviewSession, interview_id)
        student = db.session.get(User, session["user_id"]).student
        if interview.student_id != student.id:
            return redirect(url_for("student_mock_interview"))
        if interview.status == "completed":
            return redirect(url_for("student_mock_interview_report", interview_id=interview.id))
        responses = InterviewResponse.query.filter_by(
            interview_session_id=interview.id
        ).order_by(InterviewResponse.question_index).all()
        current = next((row for row in responses if row.answer is None), None)
        if current is None:
            current_index = len(responses)
        else:
            current_index = current.question_index
        return render_template(
            "student/mock_interview_live.html",
            student=student,
            interview=interview,
            responses=responses,
            current=current,
            current_index=current_index,
        )

    @app.route("/student/mock-interview/<int:interview_id>/answer", methods=["POST"])
    def student_mock_interview_answer(interview_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        interview = db.get_or_404(InterviewSession, interview_id)
        student = db.session.get(User, session["user_id"]).student
        if interview.student_id != student.id:
            return redirect(url_for("student_mock_interview"))
        answer = request.form.get("answer", "").strip()
        if not answer:
            flash("Please enter an answer.", "danger")
            return redirect(url_for("student_mock_interview_live", interview_id=interview.id))
        response = InterviewResponse.query.filter_by(
            interview_session_id=interview.id,
            answer=None,
        ).order_by(InterviewResponse.question_index).first()
        if response is None:
            return redirect(url_for("student_mock_interview_live", interview_id=interview.id))
        evaluation = evaluate_answer(
            response.question,
            answer,
            interview.interview_type,
            app.config,
        )
        response.answer = answer
        response.score = evaluation["score"]
        response.feedback = evaluation["feedback"]
        response.category_scores = json.dumps(evaluation.get("category_scores", {}))
        interview.current_index = response.question_index + 1
        if interview.adaptive:
            next_response = InterviewResponse.query.filter_by(
                interview_session_id=interview.id,
                answer=None,
            ).order_by(InterviewResponse.question_index).first()
            if next_response:
                if evaluation["score"] < 50:
                    next_response.question = "Follow-up: Explain the same topic step-by-step, starting with the fundamental concept and one concrete example."
                elif evaluation["score"] < 75:
                    next_response.question = "Follow-up: Clarify your reasoning and add one concrete example or trade-off."
                else:
                    next_response.question = "Deeper follow-up: Extend your answer to include one trade-off, edge case, or practical application."
        db.session.commit()

        responses = InterviewResponse.query.filter_by(interview_session_id=interview.id).order_by(
            InterviewResponse.question_index
        ).all()
        if interview.current_index >= interview.question_count:
            report_responses = []
            for row in responses:
                report_responses.append({
                    "score": row.score or 0,
                    "category_scores": json.loads(row.category_scores) if row.category_scores else {},
                    "feedback": row.feedback,
                })
            report = build_report(report_responses, interview.mode)
            interview.overall_score = report["overall"]
            interview.category_scores = json.dumps(report["category_scores"])
            interview.report = json.dumps(report)
            interview.status = "completed"
            interview.completed_at = datetime.utcnow()
            db.session.commit()
            return redirect(url_for("student_mock_interview_report", interview_id=interview.id))
        flash(evaluation["feedback"] if interview.mode == "Practice" else "Answer saved.", "success" if interview.mode == "Practice" else "info")
        return redirect(url_for("student_mock_interview_live", interview_id=interview.id))

    @app.route("/student/mock-interview/<int:interview_id>/report")
    def student_mock_interview_report(interview_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        interview = db.get_or_404(InterviewSession, interview_id)
        student = db.session.get(User, session["user_id"]).student
        if interview.student_id != student.id:
            return redirect(url_for("student_mock_interview"))
        report = json.loads(interview.report) if interview.report else {}
        category_scores = json.loads(interview.category_scores) if interview.category_scores else {}
        responses = InterviewResponse.query.filter_by(interview_session_id=interview.id).order_by(
            InterviewResponse.question_index
        ).all()
        return render_template(
            "student/mock_interview_report.html",
            student=student,
            interview=interview,
            report=report,
            category_scores=category_scores,
            responses=responses,
        )

    @app.route("/student/mock-interview/history")
    def student_mock_interview_history():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        interviews = InterviewSession.query.filter_by(student_id=student.id).order_by(
            InterviewSession.started_at.desc()
        ).all()
        return render_template("student/mock_interview_history.html", student=student, interviews=interviews)

    @app.route("/student/ai-coach", methods=["GET", "POST"])
    def student_ai_coach():
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        if request.method == "POST":
            first_message = request.form.get("message", "").strip()
            if not first_message:
                flash("Enter a question for the AI Coach.", "danger")
                return redirect(url_for("student_ai_coach"))
            conversation = CoachConversation(student_id=student.id, title=first_message[:60])
            db.session.add(conversation)
            db.session.flush()
            db.session.add(CoachMessage(
                conversation_id=conversation.id,
                role="user",
                content=first_message,
                source="student",
            ))
            reply, source, _context = coach_response(first_message, student, app.config)
            db.session.add(CoachMessage(
                conversation_id=conversation.id,
                role="assistant",
                content=reply,
                source=source,
            ))
            db.session.commit()
            return redirect(url_for("student_ai_coach_conversation", conversation_id=conversation.id))

        conversations = CoachConversation.query.filter_by(student_id=student.id).order_by(
            CoachConversation.updated_at.desc()
        ).all()
        return render_template(
            "student/ai_coach.html",
            student=student,
            conversations=conversations,
            conversation=None,
            messages=[],
        )

    @app.route("/student/ai-coach/conversations/<int:conversation_id>")
    def student_ai_coach_conversation(conversation_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        conversation = db.get_or_404(CoachConversation, conversation_id)
        if conversation.student_id != student.id:
            return redirect(url_for("student_ai_coach"))
        conversations = CoachConversation.query.filter_by(student_id=student.id).order_by(
            CoachConversation.updated_at.desc()
        ).all()
        messages = CoachMessage.query.filter_by(conversation_id=conversation.id).order_by(
            CoachMessage.created_at
        ).all()
        return render_template(
            "student/ai_coach.html",
            student=student,
            conversations=conversations,
            conversation=conversation,
            messages=messages,
        )

    @app.route("/student/ai-coach/conversations/<int:conversation_id>/message", methods=["POST"])
    def student_ai_coach_message(conversation_id):
        if "user_id" not in session or session.get("role") != "student":
            return jsonify({"error": "Login required"}), 401
        student = db.session.get(User, session["user_id"]).student
        conversation = db.get_or_404(CoachConversation, conversation_id)
        if conversation.student_id != student.id:
            return jsonify({"error": "Conversation access denied"}), 403
        message = request.form.get("message", request.json.get("message", "") if request.is_json else "").strip()
        if not message:
            return jsonify({"error": "Message is required"}), 400
        db.session.add(CoachMessage(
            conversation_id=conversation.id,
            role="user",
            content=message,
            source="student",
        ))
        reply, source, _context = coach_response(message, student, app.config)
        db.session.add(CoachMessage(
            conversation_id=conversation.id,
            role="assistant",
            content=reply,
            source=source,
        ))
        conversation.updated_at = datetime.utcnow()
        db.session.commit()
        return jsonify({"reply": reply, "source": source})

    @app.route("/student/ai-coach/conversations/<int:conversation_id>/delete", methods=["POST"])
    def student_ai_coach_delete(conversation_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        conversation = db.get_or_404(CoachConversation, conversation_id)
        if conversation.student_id != student.id:
            return redirect(url_for("student_ai_coach"))
        db.session.delete(conversation)
        db.session.commit()
        flash("Conversation deleted.", "success")
        return redirect(url_for("student_ai_coach"))

    @app.route("/student/ai-coach/conversations/<int:conversation_id>/clear", methods=["POST"])
    def student_ai_coach_clear(conversation_id):
        if "user_id" not in session or session.get("role") != "student":
            return redirect(url_for("login"))
        student = db.session.get(User, session["user_id"]).student
        conversation = db.get_or_404(CoachConversation, conversation_id)
        if conversation.student_id != student.id:
            return redirect(url_for("student_ai_coach"))
        CoachMessage.query.filter_by(conversation_id=conversation.id).delete()
        db.session.commit()
        flash("Conversation cleared.", "success")
        return redirect(url_for("student_ai_coach_conversation", conversation_id=conversation.id))

    @app.route("/test")
    def test_page():
        return render_template("test.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip()
            password = request.form.get("password", "")
            confirmation = request.form.get("confirmation", "")
            name = request.form.get("name", "").strip()
            student_number = request.form.get("student_number", "").strip()
            grade = request.form.get("grade", "").strip()

            errors = []
            if not username or len(username) < 3:
                errors.append("Username must be at least 3 characters.")
            if not email or "@" not in email or "." not in email:
                errors.append("A valid email address is required.")
            if len(password) < 8:
                errors.append("Password must be at least 8 characters.")
            if password != confirmation:
                errors.append("Password confirmation does not match.")
            if not name:
                errors.append("Student name is required.")
            if not student_number:
                errors.append("Student number is required.")
            if not grade:
                errors.append("Grade is required.")
            if User.query.filter((User.username == username) | (User.email == email)).first():
                errors.append("Username or email already exists.")
            if Student.query.filter(
                (Student.student_number == student_number) | (Student.email == email)
            ).first():
                errors.append("Student number or email already exists.")

            if errors:
                for error in errors:
                    flash(error, "danger")
            else:
                date_of_birth = parse_date(request.form.get("date_of_birth"), "Date of birth")
                if request.form.get("date_of_birth") and date_of_birth is None:
                    return render_template("register.html")
                user = User(username=username, email=email, role="student")
                user.set_password(password)
                db.session.add(user)
                db.session.flush()
                student = Student(
                    user_id=user.id,
                    student_number=student_number,
                    name=name,
                    email=email,
                    grade=grade,
                    section=request.form.get("section", "").strip() or None,
                    phone=request.form.get("phone", "").strip() or None,
                    address=request.form.get("address", "").strip() or None,
                )
                student.date_of_birth = date_of_birth
                db.session.add(student)
                db.session.commit()
                session["user_id"] = user.id
                session["username"] = user.username
                session["role"] = user.role
                flash("Registration completed.", "success")
                return redirect(url_for("student_profile", student_id=student.id))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            login_name = request.form.get("login", request.form.get("login_id", "")).strip()
            password = request.form.get("password", "")
            selected_role = request.form.get("role", "").lower()
            user = User.query.filter(or_(User.username == login_name, User.email == login_name)).first()
            if user and user.check_password(password) and (not selected_role or user.role == selected_role):
                session.permanent = True
                session["user_id"] = user.id
                session["username"] = user.username
                session["email"] = user.email
                session["role"] = user.role
                flash("Logged in successfully.", "success")
                if user.role == "faculty":
                    return redirect(url_for("faculty_dashboard"))
                if user.role == "student":
                    return redirect(url_for("student_dashboard"))
            else:
                flash("Invalid login credentials or role.", "danger")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("Logged out.", "success")
        response = redirect(url_for("login"))
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    @app.route("/profile")
    def profile():
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student":
            user = db.session.get(User, session["user_id"])
            if user and user.student:
                return redirect(url_for("student_profile", student_id=user.student.id))
        return redirect(url_for("account_settings"))

    @app.route("/account-settings")
    def account_settings():
        if "user_id" not in session:
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        if not user:
            session.clear()
            return redirect(url_for("login"))
        return render_template("account_settings.html", user=user)

    @app.route("/students")
    def students():
        if "user_id" not in session or session.get("role") != "faculty":
            flash("Faculty login is required.", "warning")
            return redirect(url_for("login"))
        search = request.args.get("search", "").strip()
        grade = request.args.get("grade", "").strip()
        status = request.args.get("status", "").strip()
        department = request.args.get("department", "").strip()

        query = Student.query
        if search:
            pattern = f"%{search}%"
            query = query.filter(or_(Student.name.ilike(pattern), Student.email.ilike(pattern), Student.student_number.ilike(pattern)))
        if grade:
            query = query.filter(Student.grade == grade)
        if department:
            query = query.filter(Student.department == department)
        if status == "active":
            query = query.filter(Student.active.is_(True))
        elif status == "inactive":
            query = query.filter(Student.active.is_(False))

        student_list = query.order_by(Student.name).all()
        grades = [row[0] for row in db.session.query(Student.grade).distinct().order_by(Student.grade).all()]
        student_rows = []
        for student in student_list:
            ms = [mark.marks for mark in student.marks]
            avg = round(sum(ms) / len(ms), 1) if ms else 0
            attendance_rows = student.attendance_records
            attendance = (
                round(sum((row.status or "").lower() in ("present", "on time") for row in attendance_rows) / len(attendance_rows) * 100, 1)
                if attendance_rows else 0
            )
            student_rows.append({"student": student, "average": avg, "attendance": attendance})
        return render_template("faculty/students.html", student_rows=student_rows, grades=grades)

    @app.route("/students/add", methods=["GET", "POST"])
    def add_student():
        if request.method == "POST":
            errors = validate_student(request.form)
            if errors:
                for error in errors:
                    flash(error, "danger")
            elif Student.query.filter(
                (Student.student_number == request.form["student_number"].strip())
                | (Student.email == request.form["email"].strip())
            ).first():
                flash("Student number or email already exists.", "danger")
            else:
                date_of_birth = parse_date(request.form.get("date_of_birth"), "Date of birth")
                if request.form.get("date_of_birth") and date_of_birth is None:
                    return render_template("students/form.html", student=None)
                student = Student(
                    student_number=request.form["student_number"].strip(),
                    name=request.form["name"].strip(),
                    email=request.form["email"].strip(),
                    grade=request.form["grade"].strip(),
                    section=request.form.get("section", "").strip() or None,
                    date_of_birth=date_of_birth,
                    phone=request.form.get("phone", "").strip() or None,
                    address=request.form.get("address", "").strip() or None,
                    active=request.form.get("active") == "on",
                )
                db.session.add(student)
                db.session.commit()
                flash("Student added.", "success")
                return redirect(url_for("student_profile", student_id=student.id))
        return render_template("students/form.html", student=None)

    @app.route("/students/<int:student_id>")
    def student_profile(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own profile.", "warning")
            return redirect(url_for("student_dashboard"))
        if session.get("role") not in ("faculty", "student"):
            return redirect(url_for("login"))
        assessment_scores = [
            (item.score / item.max_score * 100)
            for item in student.assessments
            if item.max_score
        ]
        attendance_rows = student.attendance_records
        attendance_percentage = (
            round(
                sum((row.status or "").lower() in ("present", "on time") for row in attendance_rows)
                / len(attendance_rows) * 100,
                1,
            )
            if attendance_rows else None
        )
        assignments = student.assignments
        assignment_completion = (
            round(
                sum((row.status or "").lower() in ("completed", "submitted", "complete") for row in assignments)
                / len(assignments) * 100,
                1,
            )
            if assignments else None
        )
        summary = {
            "assessment_average": round(sum(assessment_scores) / len(assessment_scores), 1) if assessment_scores else None,
            "attendance": attendance_percentage,
            "assignment_completion": assignment_completion,
            "assessment_count": len(student.assessments),
            "attendance_count": len(attendance_rows),
            "open_interventions": sum((item.status or "").lower() not in ("completed", "closed") for item in student.interventions),
        }
        return render_template("students/profile.html", student=student, summary=summary)

    @app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
    def edit_student(student_id):
        student = db.get_or_404(Student, student_id)
        if request.method == "POST":
            errors = validate_student(request.form)
            if errors:
                for error in errors:
                    flash(error, "danger")
            else:
                duplicate = Student.query.filter(
                    Student.id != student.id,
                    or_(Student.student_number == request.form["student_number"].strip(), Student.email == request.form["email"].strip()),
                ).first()
                if duplicate:
                    flash("Another student uses that student number or email.", "danger")
                else:
                    date_of_birth = parse_date(request.form.get("date_of_birth"), "Date of birth")
                    if request.form.get("date_of_birth") and date_of_birth is None:
                        return render_template("students/form.html", student=student)
                    student.student_number = request.form["student_number"].strip()
                    student.name = request.form["name"].strip()
                    student.email = request.form["email"].strip()
                    student.grade = request.form["grade"].strip()
                    student.section = request.form.get("section", "").strip() or None
                    student.date_of_birth = date_of_birth
                    student.phone = request.form.get("phone", "").strip() or None
                    student.address = request.form.get("address", "").strip() or None
                    student.active = request.form.get("active") == "on"
                    db.session.commit()
                    flash("Student updated.", "success")
                    return redirect(url_for("student_profile", student_id=student.id))
        return render_template("students/form.html", student=student)

    @app.route("/students/<int:student_id>/delete", methods=["POST"])
    def delete_student(student_id):
        student = db.get_or_404(Student, student_id)
        db.session.delete(student)
        db.session.commit()
        flash("Student deleted.", "success")
        return redirect(url_for("students"))

    @app.route("/students/<int:student_id>/learning-gaps")
    def learning_gaps(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own learning analysis.", "warning")
            return redirect(url_for("student_dashboard"))
        if session.get("role") not in ("faculty", "student"):
            return redirect(url_for("login"))
        assessments = (
            Assessment.query.filter(
                Assessment.student_id == student.id,
                Assessment.max_score > 0,
            )
            .order_by(Assessment.assessment_date, Assessment.id)
            .all()
        )

        subject_data = {}
        unassigned_assessments = []
        for assessment in assessments:
            score = (assessment.score / assessment.max_score) * 100
            if assessment.subject is None:
                unassigned_assessments.append((assessment, score))
                continue
            subject_data.setdefault(
                assessment.subject_id,
                {
                    "subject": assessment.subject,
                    "scores": [],
                    "assessments": [],
                },
            )
            subject_data[assessment.subject_id]["scores"].append(score)
            subject_data[assessment.subject_id]["assessments"].append(assessment)

        subject_analysis = []
        for item in subject_data.values():
            scores = item["scores"]
            average = sum(scores) / len(scores)
            if average < 60:
                classification = "Weak"
            elif average >= 75:
                classification = "Strong"
            else:
                classification = "Developing"

            dated_scores = [
                (assessment.assessment_date, (assessment.score / assessment.max_score) * 100)
                for assessment in item["assessments"]
            ]
            trend = "Not enough data"
            if len(dated_scores) >= 2:
                first = dated_scores[0][1]
                last = dated_scores[-1][1]
                difference = last - first
                if difference >= 5:
                    trend = "Improving"
                elif difference <= -5:
                    trend = "Declining"
                else:
                    trend = "Stable"

            subject_analysis.append({
                "name": item["subject"].name,
                "code": item["subject"].code,
                "average": round(average, 1),
                "count": len(scores),
                "classification": classification,
                "trend": trend,
                "assessments": [
                    {
                        "title": assessment.title,
                        "date": assessment.assessment_date.isoformat(),
                        "score": round((assessment.score / assessment.max_score) * 100, 1),
                    }
                    for assessment in item["assessments"]
                ],
            })

        subject_analysis.sort(key=lambda item: item["average"])

        weak_subjects = [item for item in subject_analysis if item["classification"] == "Weak"]
        strong_subjects = [item for item in subject_analysis if item["classification"] == "Strong"]

        topic_analysis = {}
        for assessment in assessments:
            if not assessment.title:
                continue
            label = assessment.title.strip()
            if not label:
                continue
            topic_analysis.setdefault(label, []).append(
                (assessment.score / assessment.max_score) * 100
            )
        assessment_labels = [
            {
                "title": title,
                "average": round(sum(scores) / len(scores), 1),
                "count": len(scores),
            }
            for title, scores in topic_analysis.items()
        ]
        assessment_labels.sort(key=lambda item: item["average"])

        progress_records = (
            ProgressRecord.query.filter_by(student_id=student.id)
            .order_by(ProgressRecord.period_start)
            .all()
        )
        historical = []
        for record in progress_records:
            historical.append({
                "subject": record.subject.name if record.subject else "Subject not recorded",
                "period": record.period_start.isoformat() + " to " + record.period_end.isoformat(),
                "score": round(record.score, 1) if record.score is not None else None,
            })

        explanations = []
        for subject in weak_subjects:
            explanations.append(
                f"{subject['name']} is in the weak range, with an actual recorded "
                f"average of {subject['average']}% across {subject['count']} assessment(s). "
                f"The available trend is {subject['trend'].lower()}."
            )
        for subject in strong_subjects:
            explanations.append(
                f"{subject['name']} is in the strong range, with an actual recorded "
                f"average of {subject['average']}% across {subject['count']} assessment(s). "
                f"The available trend is {subject['trend'].lower()}."
            )
        if not subject_analysis:
            explanations.append(
                "No subject-linked assessment scores are available for this student. "
                "Weak and strong subjects cannot be determined yet."
            )

        analysis_data = {
            "labels": [item["name"] for item in subject_analysis],
            "scores": [item["average"] for item in subject_analysis],
            "assessment_labels": [item["title"] for item in assessment_labels],
            "assessment_scores": [item["average"] for item in assessment_labels],
        }

        return render_template(
            "learning_gaps.html",
            student=student,
            subject_analysis=subject_analysis,
            weak_subjects=weak_subjects,
            strong_subjects=strong_subjects,
            assessment_labels=assessment_labels,
            historical=historical,
            explanations=explanations,
            unassigned_count=len(unassigned_assessments),
            analysis_data=analysis_data,
        )

    @app.route("/predictions/<int:student_id>", methods=["GET", "POST"])
    def student_prediction(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own predictions.", "warning")
            return redirect(url_for("student_dashboard"))
        if session.get("role") not in ("faculty", "student"):
            return redirect(url_for("login"))
        status = model_status()
        result = None

        assessments = Assessment.query.filter_by(student_id=student.id).all()
        assessment_values = [
            (item.score / item.max_score * 100)
            for item in assessments
            if item.max_score and item.max_score > 0
        ]
        assessment_mean = sum(assessment_values) / len(assessment_values) if assessment_values else 0

        attendance_records = Attendance.query.filter_by(student_id=student.id).all()
        attendance_rate = (
            sum(
                1 for item in attendance_records
                if (item.status or "").lower() in ("present", "on time")
            ) / len(attendance_records) * 100
            if attendance_records
            else 0
        )
        assignments = Assignment.query.filter_by(student_id=student.id).all()
        assignment_completion = (
            sum(
                1 for item in assignments
                if (item.status or "").lower() in ("completed", "submitted", "complete")
            ) / len(assignments) * 100
            if assignments
            else 0
        )

        features = {
            "assessment_mean": assessment_mean,
            "assessment_count": len(assessment_values),
            "attendance_rate": attendance_rate,
            "assignment_completion": assignment_completion,
            "learning_activity": 0,
        }

        if request.method == "POST":
            if not status["available"]:
                flash(status["reason"], "warning")
            else:
                try:
                    at_risk, probability = predict_risk(features)
                    explanation = explain_risk(features)
                    result = {
                        "at_risk": at_risk,
                        "probability": probability,
                        "synthetic_demo": status["synthetic_demo"],
                        "source": status["source"],
                        "explanation": explanation,
                    }
                    db.session.add(Prediction(
                        student_id=student.id,
                        prediction_type="early_course_at_risk",
                        predicted_value="At risk" if at_risk else "Not at risk",
                        confidence=probability,
                        model_version=status["selected_model"] or "unknown",
                    ))
                    db.session.commit()
                except Exception as exc:
                    db.session.rollback()
                    flash(f"Prediction could not be generated: {exc}", "danger")

        return render_template(
            "predictions/detail.html",
            student=student,
            features=features,
            status=status,
            result=result,
        )

    @app.route("/predictions/<int:student_id>/what-if", methods=["GET", "POST"])
    def prediction_what_if(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own what-if simulator.", "warning")
            return redirect(url_for("student_dashboard"))
        if session.get("role") not in ("faculty", "student"):
            return redirect(url_for("login"))
        status = model_status()
        assessments = Assessment.query.filter_by(student_id=student.id).all()
        assessment_values = [
            item.score / item.max_score * 100
            for item in assessments
            if item.max_score and item.max_score > 0
        ]
        attendance_records = Attendance.query.filter_by(student_id=student.id).all()
        attendance_rate = (
            sum((item.status or "").lower() in ("present", "on time") for item in attendance_records)
            / len(attendance_records) * 100
            if attendance_records else 0
        )
        assignments = Assignment.query.filter_by(student_id=student.id).all()
        assignment_completion = (
            sum((item.status or "").lower() in ("completed", "submitted", "complete") for item in assignments)
            / len(assignments) * 100
            if assignments else 0
        )
        baseline = {
            "assessment_mean": round(sum(assessment_values) / len(assessment_values), 1) if assessment_values else 0,
            "assessment_count": len(assessment_values),
            "attendance_rate": round(attendance_rate, 1),
            "assignment_completion": round(assignment_completion, 1),
            "learning_activity": 0,
        }
        hypothetical = dict(baseline)
        baseline_result = None
        hypothetical_result = None
        explanation = None

        if status["available"]:
            try:
                baseline_prediction, baseline_probability = predict_risk(baseline)
                baseline_result = {
                    "at_risk": baseline_prediction,
                    "probability": baseline_probability,
                }
                explanation = explain_risk(baseline)
            except (FileNotFoundError, ValueError, AttributeError) as exc:
                flash(f"Baseline prediction unavailable: {exc}", "warning")

        if request.method == "POST":
            try:
                hypothetical = {
                    "assessment_mean": float(request.form.get("assessment_mean", baseline["assessment_mean"])),
                    "assessment_count": int(request.form.get("assessment_count", baseline["assessment_count"])),
                    "attendance_rate": float(request.form.get("attendance_rate", baseline["attendance_rate"])),
                    "assignment_completion": float(request.form.get("assignment_completion", baseline["assignment_completion"])),
                    "learning_activity": float(request.form.get("learning_activity", baseline["learning_activity"])),
                }
                for field in ("assessment_mean", "attendance_rate", "assignment_completion"):
                    if not 0 <= hypothetical[field] <= 100:
                        raise ValueError(f"{field} must be between 0 and 100.")
                if hypothetical["assessment_count"] < 0:
                    raise ValueError("assessment_count cannot be negative.")
                if status["available"]:
                    prediction, probability = predict_risk(hypothetical)
                    hypothetical_result = {"at_risk": prediction, "probability": probability}
                else:
                    flash(status["reason"], "warning")
            except (TypeError, ValueError) as exc:
                flash(str(exc), "danger")

        return render_template(
            "predictions/what_if.html",
            student=student,
            status=status,
            baseline=baseline,
            hypothetical=hypothetical,
            baseline_result=baseline_result,
            hypothetical_result=hypothetical_result,
            explanation=explanation,
        )

    def intervention_effective_status(task):
        if (task.status or "").lower() == "completed" or task.completed_at is not None:
            return "completed"
        if task.deadline and task.deadline < date.today():
            return "overdue"
        return "pending"

    def weak_subject_suggestions(student_id):
        grouped = {}
        assessments = Assessment.query.filter(
            Assessment.student_id == student_id,
            Assessment.max_score > 0,
        ).all()
        for assessment in assessments:
            if assessment.subject is None:
                continue
            percentage = (assessment.score / assessment.max_score) * 100
            item = grouped.setdefault(
                assessment.subject_id,
                {"subject": assessment.subject, "scores": [], "topics": []},
            )
            item["scores"].append(percentage)
            if assessment.title and assessment.title not in item["topics"]:
                item["topics"].append(assessment.title)
        return [
            {
                "subject_id": subject_id,
                "subject": item["subject"],
                "average": round(sum(item["scores"]) / len(item["scores"]), 1),
                "topics": item["topics"],
            }
            for subject_id, item in grouped.items()
        ]

    @app.route("/interventions")
    def intervention_dashboard():
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login", next=request.path))
        status_filter = request.args.get("status", "all").lower()
        tasks = Intervention.query.order_by(Intervention.deadline.asc(), Intervention.created_at.desc()).all()
        filtered = [
            task for task in tasks
            if status_filter == "all" or intervention_effective_status(task) == status_filter
        ]

        pending = sum(intervention_effective_status(task) == "pending" for task in tasks)
        completed = sum(intervention_effective_status(task) == "completed" for task in tasks)
        overdue = sum(intervention_effective_status(task) == "overdue" for task in tasks)

        week_start = date.today() - timedelta(days=6)
        weekly_tasks = [
            task for task in tasks
            if (
                (task.deadline and week_start <= task.deadline <= date.today())
                or (task.created_at and task.created_at.date() >= week_start)
            )
        ]
        weekly_completed = sum(
            intervention_effective_status(task) == "completed"
            and task.completed_at
            and week_start <= task.completed_at.date() <= date.today()
            for task in tasks
        )
        weekly_completion = (
            round(weekly_completed / len(weekly_tasks) * 100, 1)
            if weekly_tasks else 0
        )

        history = [
            task for task in tasks
            if intervention_effective_status(task) == "completed"
        ]
        history.sort(key=lambda task: task.completed_at or task.created_at, reverse=True)

        return render_template(
            "interventions/dashboard.html",
            tasks=filtered,
            status_filter=status_filter,
            counts={"pending": pending, "completed": completed, "overdue": overdue, "all": len(tasks)},
            weekly_completion=weekly_completion,
            history=history[:12],
            now=date.today(),
        )

    @app.route("/students/<int:student_id>/interventions")
    def student_interventions(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            flash("Login is required.", "warning")
            return redirect(url_for("login", next=request.path))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own interventions.", "warning")
            return redirect(url_for("home"))
        status_filter = request.args.get("status", "all").lower()
        tasks = Intervention.query.filter_by(student_id=student.id).order_by(
            Intervention.deadline.asc(), Intervention.created_at.desc()
        ).all()
        filtered = [
            task for task in tasks
            if status_filter == "all" or intervention_effective_status(task) == status_filter
        ]
        assessments = Assessment.query.filter_by(student_id=student.id).order_by(
            Assessment.assessment_date.desc()
        ).all()
        task_views = []
        for task in filtered:
            before = db.session.get(Assessment, task.before_assessment_id) if task.before_assessment_id else None
            after = db.session.get(Assessment, task.after_assessment_id) if task.after_assessment_id else None
            before_score = (
                round(before.score / before.max_score * 100, 1)
                if before and before.max_score > 0 else None
            )
            after_score = (
                round(after.score / after.max_score * 100, 1)
                if after and after.max_score > 0 else None
            )
            task_views.append({
                "task": task,
                "before": before,
                "after": after,
                "before_score": before_score,
                "after_score": after_score,
                "progress": (
                    round(after_score - before_score, 1)
                    if before_score is not None and after_score is not None else None
                ),
            })
        return render_template(
            "interventions/student.html",
            student=student,
            tasks=task_views,
            assessments=assessments,
            status_filter=status_filter,
            counts={
                "pending": sum(intervention_effective_status(task) == "pending" for task in tasks),
                "completed": sum(intervention_effective_status(task) == "completed" for task in tasks),
                "overdue": sum(intervention_effective_status(task) == "overdue" for task in tasks),
                "all": len(tasks),
            },
            now=date.today(),
        )

    @app.route("/students/<int:student_id>/interventions/new", methods=["GET", "POST"])
    def create_intervention(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login", next=request.path))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            deadline_value = request.form.get("deadline", "").strip()
            subject_id = request.form.get("subject_id", "").strip()
            try:
                deadline = datetime.strptime(deadline_value, "%Y-%m-%d").date()
            except ValueError:
                deadline = None
            if not title or not deadline or not subject_id:
                flash("Title, subject and deadline are required.", "danger")
            else:
                timetable_session_id = request.form.get("timetable_session_id", "").strip()
                before_assessment_id = request.form.get("before_assessment_id", "").strip()
                task = Intervention(
                    student_id=student.id,
                    subject_id=int(subject_id),
                    timetable_session_id=int(timetable_session_id) if timetable_session_id else None,
                    title=title,
                    description=request.form.get("description", "").strip() or None,
                    topic=request.form.get("topic", "").strip() or None,
                    status="open",
                    priority=request.form.get("priority", "medium"),
                    assigned_to=request.form.get("assigned_to", "").strip() or None,
                    deadline=deadline,
                    before_assessment_id=int(before_assessment_id) if before_assessment_id else None,
                    created_by=session["user_id"],
                )
                db.session.add(task)
                db.session.commit()
                flash("Intervention task created.", "success")
                return redirect(url_for("student_interventions", student_id=student.id))

        subjects = Subject.query.order_by(Subject.name).all()
        timetable_sessions = TimetableSession.query.filter_by(student_id=student.id).order_by(
            TimetableSession.session_date, TimetableSession.start_time
        ).all()
        assessments = Assessment.query.filter_by(student_id=student.id).order_by(
            Assessment.assessment_date.desc()
        ).all()
        suggestions = weak_subject_suggestions(student.id)
        return render_template(
            "interventions/form.html",
            student=student,
            task=None,
            subjects=subjects,
            timetable_sessions=timetable_sessions,
            assessments=assessments,
            suggestions=suggestions,
        )

    @app.route("/interventions/<int:task_id>/edit", methods=["GET", "POST"])
    def edit_intervention(task_id):
        task = db.get_or_404(Intervention, task_id)
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))

        if request.method == "POST":
            try:
                task.deadline = datetime.strptime(request.form["deadline"], "%Y-%m-%d").date()
            except (KeyError, ValueError):
                flash("Deadline must use YYYY-MM-DD.", "danger")
                return redirect(url_for("edit_intervention", task_id=task.id))
            task.title = request.form.get("title", "").strip() or task.title
            task.description = request.form.get("description", "").strip() or None
            task.topic = request.form.get("topic", "").strip() or None
            task.priority = request.form.get("priority", task.priority)
            task.assigned_to = request.form.get("assigned_to", "").strip() or None
            db.session.commit()
            flash("Intervention task updated.", "success")
            return redirect(url_for("student_interventions", student_id=task.student_id))

        return render_template(
            "interventions/form.html",
            student=task.student,
            task=task,
            subjects=Subject.query.order_by(Subject.name).all(),
            timetable_sessions=TimetableSession.query.filter_by(student_id=task.student_id).all(),
            assessments=Assessment.query.filter_by(student_id=task.student_id).all(),
            suggestions=weak_subject_suggestions(task.student_id),
        )

    @app.route("/interventions/<int:task_id>/complete", methods=["POST"])
    def complete_intervention(task_id):
        task = db.get_or_404(Intervention, task_id)
        if "user_id" not in session:
            flash("Student login is required.", "warning")
            return redirect(url_for("login", next=request.path))
        if session.get("role") == "student" and task.student.user_id != session["user_id"]:
            flash("You can only complete your own intervention tasks.", "warning")
            return redirect(url_for("home"))
        if task.completed_at is None:
            task.status = "completed"
            task.completed_at = datetime.utcnow()
            db.session.commit()
            flash("Task marked completed.", "success")
        return redirect(url_for("student_interventions", student_id=task.student_id))

    @app.route("/interventions/<int:task_id>/feedback", methods=["POST"])
    def intervention_feedback(task_id):
        task = db.get_or_404(Intervention, task_id)
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        task.teacher_feedback = request.form.get("feedback", "").strip() or None
        db.session.commit()
        flash("Teacher feedback saved.", "success")
        return redirect(url_for("student_interventions", student_id=task.student_id))

    @app.route("/interventions/<int:task_id>/compare", methods=["POST"])
    def intervention_compare(task_id):
        task = db.get_or_404(Intervention, task_id)
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        before_id = request.form.get("before_assessment_id", "").strip()
        after_id = request.form.get("after_assessment_id", "").strip()
        task.before_assessment_id = int(before_id) if before_id else None
        task.after_assessment_id = int(after_id) if after_id else None
        db.session.commit()
        flash("Before-and-after assessments updated.", "success")
        return redirect(url_for("student_interventions", student_id=task.student_id))

    @app.route("/interventions/<int:task_id>/delete", methods=["POST"])
    def delete_intervention(task_id):
        task = db.get_or_404(Intervention, task_id)
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        student_id = task.student_id
        db.session.delete(task)
        db.session.commit()
        flash("Intervention task deleted.", "success")
        return redirect(url_for("student_interventions", student_id=student_id))

    @app.route("/students/<int:student_id>/timetable", methods=["GET", "POST"])
    def student_timetable(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own timetable.", "warning")
            return redirect(url_for("student_dashboard"))
        if session.get("role") not in ("faculty", "student"):
            return redirect(url_for("login"))
        if request.method == "POST" and request.form.get("action") == "generate":
            TimetableSession.query.filter_by(student_id=student.id, generated=True).delete()
            availability = StudyAvailability.query.filter_by(student_id=student.id).all()
            generated = generate_timetable(db, student, availability)
            for item in generated:
                db.session.add(TimetableSession(
                    student_id=student.id,
                    subject_id=item["subject_id"],
                    session_date=item["session_date"],
                    day_of_week=item["day_of_week"],
                    start_time=item["start_time"],
                    end_time=item["end_time"],
                    topic=item["topic"],
                    priority=item["priority"],
                    learning_objective=item["learning_objective"],
                    generated=True,
                ))
            db.session.commit()
            if not generated:
                flash("No subject-linked assessment data is available, so no timetable could be generated.", "warning")
            else:
                flash(f"Generated {len(generated)} non-overlapping sessions.", "success")
            return redirect(url_for("student_timetable", student_id=student.id))

        sessions = (
            TimetableSession.query.filter_by(student_id=student.id)
            .order_by(TimetableSession.session_date, TimetableSession.start_time)
            .all()
        )
        availability = StudyAvailability.query.filter_by(student_id=student.id).order_by(
            StudyAvailability.day_of_week, StudyAvailability.start_time
        ).all()
        exams = Exam.query.filter_by(student_id=student.id).order_by(Exam.exam_date).all()
        performances = subject_performance(student.id)
        grouped = {}
        for item in sessions:
            key = item.session_date.isoformat() if item.session_date else item.day_of_week
            grouped.setdefault(key, []).append(item)
        return render_template(
            "timetable.html",
            student=student,
            sessions=sessions,
            grouped_sessions=grouped,
            availability=availability,
            exams=exams,
            performances=performances,
        )

    @app.route("/students/<int:student_id>/timetable/availability", methods=["POST"])
    def update_timetable_availability(student_id):
        student = db.get_or_404(Student, student_id)
        StudyAvailability.query.filter_by(student_id=student.id).delete()
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        for day in day_names:
            start = request.form.get(f"{day.lower()}_start", "").strip()
            end = request.form.get(f"{day.lower()}_end", "").strip()
            if not start or not end:
                continue
            try:
                start_time = datetime.strptime(start, "%H:%M").time()
                end_time = datetime.strptime(end, "%H:%M").time()
            except ValueError:
                flash(f"{day} availability has an invalid time.", "danger")
                continue
            if end_time <= start_time:
                flash(f"{day} end time must be after its start time.", "danger")
                continue
            db.session.add(StudyAvailability(
                student_id=student.id,
                day_of_week=day,
                start_time=start_time,
                end_time=end_time,
                preferred=request.form.get(f"{day.lower()}_preferred") == "on",
            ))
        db.session.commit()
        flash("Availability updated.", "success")
        return redirect(url_for("student_timetable", student_id=student.id))

    @app.route("/timetable/sessions/<int:session_id>/edit", methods=["POST"])
    def edit_timetable_session(session_id):
        timetable_session = db.get_or_404(TimetableSession, session_id)
        try:
            start = datetime.strptime(request.form["start_time"], "%H:%M").time()
            end = datetime.strptime(request.form["end_time"], "%H:%M").time()
        except (KeyError, ValueError):
            flash("Session times must use HH:MM.", "danger")
            return redirect(url_for("student_timetable", student_id=timetable_session.student_id))
        if end <= start:
            flash("Session end time must be after start time.", "danger")
            return redirect(url_for("student_timetable", student_id=timetable_session.student_id))

        conflict = TimetableSession.query.filter(
            TimetableSession.id != timetable_session.id,
            TimetableSession.student_id == timetable_session.student_id,
            TimetableSession.session_date == timetable_session.session_date,
            TimetableSession.start_time < end,
            TimetableSession.end_time > start,
        ).first()
        if conflict:
            flash("This session overlaps another timetable session.", "danger")
            return redirect(url_for("student_timetable", student_id=timetable_session.student_id))

        timetable_session.start_time = start
        timetable_session.end_time = end
        timetable_session.topic = request.form.get("topic", "").strip() or timetable_session.topic
        timetable_session.priority = request.form.get("priority", timetable_session.priority)
        timetable_session.learning_objective = request.form.get("learning_objective", "").strip() or timetable_session.learning_objective
        db.session.commit()
        flash("Session updated.", "success")
        return redirect(url_for("student_timetable", student_id=timetable_session.student_id))

    @app.route("/timetable/sessions/<int:session_id>/delete", methods=["POST"])
    def delete_timetable_session(session_id):
        timetable_session = db.get_or_404(TimetableSession, session_id)
        student_id = timetable_session.student_id
        db.session.delete(timetable_session)
        db.session.commit()
        flash("Session deleted.", "success")
        return redirect(url_for("student_timetable", student_id=student_id))

    @app.route("/students/<int:student_id>/exams", methods=["POST"])
    def add_student_exam(student_id):
        student = db.get_or_404(Student, student_id)
        try:
            exam_date = datetime.strptime(request.form["exam_date"], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            flash("Exam date must use YYYY-MM-DD.", "danger")
            return redirect(url_for("student_timetable", student_id=student.id))
        subject_id = request.form.get("subject_id")
        title = request.form.get("title", "").strip()
        if not title or not subject_id:
            flash("Exam title and subject are required.", "danger")
            return redirect(url_for("student_timetable", student_id=student.id))
        db.session.add(Exam(
            student_id=student.id,
            subject_id=int(subject_id),
            exam_date=exam_date,
            title=title,
            priority=request.form.get("priority", "medium"),
        ))
        db.session.commit()
        flash("Exam added.", "success")
        return redirect(url_for("student_timetable", student_id=student.id))

    @app.route("/exams/<int:exam_id>/delete", methods=["POST"])
    def delete_student_exam(exam_id):
        exam = db.get_or_404(Exam, exam_id)
        student_id = exam.student_id
        db.session.delete(exam)
        db.session.commit()
        flash("Exam deleted.", "success")
        return redirect(url_for("student_timetable", student_id=student_id))

    def in_date_range(value, start_date, end_date):
        if value is None:
            return True
        if hasattr(value, "date"):
            value = value.date()
        return (start_date is None or value >= start_date) and (end_date is None or value <= end_date)

    def report_rows(student_ids=None, subject_id=None, start_date=None, end_date=None):
        students = Student.query
        if student_ids:
            students = students.filter(Student.id.in_(student_ids))
        students = students.order_by(Student.name).all()
        rows = []
        for student in students:
            assessments = [
                item for item in student.assessments
                if item.max_score and item.max_score > 0
                and (subject_id is None or item.subject_id == subject_id)
                and in_date_range(item.assessment_date, start_date, end_date)
            ]
            assessments.sort(key=lambda item: item.assessment_date)
            scores = [
                round(item.score / item.max_score * 100, 1)
                for item in assessments
            ]
            previous_latest = (
                {"previous": scores[-2] if len(scores) >= 2 else None, "latest": scores[-1]}
                if scores else {"previous": None, "latest": None}
            )

            attendance = [
                item for item in student.attendance_records
                if (subject_id is None or item.subject_id == subject_id)
                and in_date_range(item.attendance_date, start_date, end_date)
            ]
            attendance_rate = (
                round(sum((item.status or "").lower() in ("present", "on time") for item in attendance) / len(attendance) * 100, 1)
                if attendance else None
            )

            assignments = [
                item for item in student.assignments
                if (subject_id is None or item.subject_id == subject_id)
                and item.due_date is not None
                and in_date_range(item.due_date, start_date, end_date)
            ]
            assignment_completion = (
                round(sum((item.status or "").lower() in ("completed", "submitted", "complete") for item in assignments) / len(assignments) * 100, 1)
                if assignments else None
            )

            sessions = [
                item for item in student.timetable_sessions
                if (subject_id is None or item.subject_id == subject_id)
                and in_date_range(item.session_date, start_date, end_date)
            ]
            completed_sessions = sum(
                (item.completion_status or "").lower() == "completed"
                or item.completed_at is not None
                for item in sessions
            )
            timetable_completion = (
                round(completed_sessions / len(sessions) * 100, 1)
                if sessions else None
            )

            interventions = [
                item for item in student.interventions
                if (subject_id is None or item.subject_id == subject_id)
                and in_date_range(item.created_at, start_date, end_date)
            ]
            completed_interventions = sum(
                (item.status or "").lower() == "completed" or item.completed_at is not None
                for item in interventions
            )

            feedback_records = [
                item for item in GeneratedFeedback.query.filter_by(student_id=student.id).all()
                if (subject_id is None or item.subject_id == subject_id)
                and in_date_range(item.created_at, start_date, end_date)
            ]

            subject_scores = {}
            for assessment in assessments:
                name = assessment.subject.name if assessment.subject else "Subject not recorded"
                subject_scores.setdefault(name, []).append(
                    assessment.score / assessment.max_score * 100
                )
            subject_scores = {
                name: round(sum(values) / len(values), 1)
                for name, values in subject_scores.items()
            }

            progress = []
            for record in student.progress_records:
                if subject_id is not None and record.subject_id != subject_id:
                    continue
                if not in_date_range(record.period_end, start_date, end_date):
                    continue
                progress.append({
                    "period": record.period_end.isoformat(),
                    "score": record.score,
                })

            rows.append({
                "student_id": student.id,
                "student_name": student.name,
                "assessment_count": len(assessments),
                "assessment_average": round(sum(scores) / len(scores), 1) if scores else None,
                "previous_assessment": previous_latest["previous"],
                "latest_assessment": previous_latest["latest"],
                "attendance_rate": attendance_rate,
                "assignment_completion": assignment_completion,
                "timetable_completion": timetable_completion,
                "timetable_sessions": len(sessions),
                "completed_timetable_sessions": completed_sessions,
                "interventions": len(interventions),
                "completed_interventions": completed_interventions,
                "feedback_history": len(feedback_records),
                "subject_scores": subject_scores,
                "progress": progress,
                "assessment_history": [
                    {"date": item.assessment_date.isoformat(), "score": round(item.score / item.max_score * 100, 1)}
                    for item in assessments
                ],
            })
        return rows

    def parse_report_filters():
        student_id = request.args.get("student_id", "").strip()
        subject_id = request.args.get("subject_id", "").strip()
        start_value = request.args.get("start_date", "").strip()
        end_value = request.args.get("end_date", "").strip()
        try:
            start_date = datetime.strptime(start_value, "%Y-%m-%d").date() if start_value else None
            end_date = datetime.strptime(end_value, "%Y-%m-%d").date() if end_value else None
        except ValueError:
            raise ValueError("Dates must use YYYY-MM-DD.")
        if start_date and end_date and start_date > end_date:
            raise ValueError("Start date cannot be after end date.")
        student_ids = [int(student_id)] if student_id else None
        subject_id = int(subject_id) if subject_id else None
        return student_ids, subject_id, start_date, end_date

    @app.route("/reports")
    def reports():
        if "user_id" not in session:
            return redirect(url_for("login"))
        return render_template(
            "reports/dashboard.html",
            students=([db.session.get(Student, db.session.get(User, session["user_id"]).student.id)] if session.get("role") == "student" else Student.query.order_by(Student.name).all()),
            subjects=Subject.query.order_by(Subject.name).all(),
        )

    @app.route("/api/reports")
    def reports_api():
        if "user_id" not in session:
            return jsonify({"error": "Login required"}), 401
        try:
            student_ids, subject_id, start_date, end_date = parse_report_filters()
            if session.get("role") == "student":
                own = db.session.get(User, session["user_id"]).student
                if not own:
                    return jsonify({"error": "Student profile unavailable"}), 403
                student_ids = [own.id]
            rows = report_rows(student_ids, subject_id, start_date, end_date)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

        class_rows = []
        if rows:
            def class_average(field):
                values = [row[field] for row in rows if row[field] is not None]
                return round(sum(values) / len(values), 1) if values else None

            class_rows = {
                "student_count": len(rows),
                "assessment_average": class_average("assessment_average"),
                "attendance_rate": class_average("attendance_rate"),
                "assignment_completion": class_average("assignment_completion"),
                "timetable_completion": class_average("timetable_completion"),
            }

        return jsonify({
            "students": rows,
            "class_summary": class_rows,
            "filters": {
                "student_id": request.args.get("student_id") or None,
                "subject_id": request.args.get("subject_id") or None,
                "start_date": request.args.get("start_date") or None,
                "end_date": request.args.get("end_date") or None,
            },
            "data_notice": "Reported values are derived only from records stored in SQLite.",
        })

    @app.route("/reports/csv")
    def reports_csv():
        if "user_id" not in session:
            return jsonify({"error": "Login required"}), 401
        try:
            student_ids, subject_id, start_date, end_date = parse_report_filters()
            if session.get("role") == "student":
                student_ids = [db.session.get(User, session["user_id"]).student.id]
            rows = report_rows(student_ids, subject_id, start_date, end_date)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        output = io.StringIO()
        fieldnames = [
            "student_id", "student_name", "assessment_count", "assessment_average",
            "previous_assessment", "latest_assessment", "attendance_rate",
            "assignment_completion", "timetable_completion", "timetable_sessions",
            "completed_timetable_sessions", "interventions", "completed_interventions",
            "feedback_history",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=edupredict-progress-report.csv"},
        )

    @app.route("/timetable/sessions/<int:session_id>/complete", methods=["POST"])
    def complete_timetable_session(session_id):
        timetable_session = db.get_or_404(TimetableSession, session_id)
        timetable_session.completion_status = "completed"
        timetable_session.completed_at = datetime.utcnow()
        db.session.commit()
        flash("Timetable session marked completed.", "success")
        return redirect(url_for("student_timetable", student_id=timetable_session.student_id))

    @app.route("/students/<int:student_id>/feedback")
    def student_feedback(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") == "student" and student.user_id != session["user_id"]:
            flash("You can only view your own feedback.", "warning")
            return redirect(url_for("student_dashboard"))
        if session.get("role") not in ("faculty", "student"):
            return redirect(url_for("login"))
        records = (
            GeneratedFeedback.query.filter_by(student_id=student.id)
            .filter(GeneratedFeedback.status == "published")
            .order_by(GeneratedFeedback.created_at.desc())
            .all()
        )
        indicators = collect_indicators(student)
        timetable_count = TimetableSession.query.filter_by(student_id=student.id).count()
        intervention_counts = {
            "pending": sum(
                (task.status or "").lower() not in ("completed",)
                for task in student.interventions
            ),
            "completed": sum(
                (task.status or "").lower() == "completed" or task.completed_at is not None
                for task in student.interventions
            ),
        }
        return render_template(
            "feedback/student.html",
            student=student,
            records=records,
            indicators=indicators,
            timetable_count=timetable_count,
            intervention_counts=intervention_counts,
        )

    @app.route("/feedback")
    def feedback_dashboard():
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login", next=request.path))
        records = GeneratedFeedback.query.order_by(GeneratedFeedback.created_at.desc()).all()
        counts = {
            "draft": sum(record.status == "draft" for record in records),
            "approved": sum(record.status == "approved" for record in records),
            "published": sum(record.status == "published" for record in records),
        }
        return render_template("feedback/dashboard.html", records=records, counts=counts)

    @app.route("/faculty/feedback-generator", methods=["GET", "POST"])
    def faculty_feedback_generator():
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Faculty login is required.", "warning")
            return redirect(url_for("login", next=request.path))

        students = Student.query.filter_by(active=True).order_by(Student.name).all()
        subjects = Subject.query.order_by(Subject.name).all()
        generated_records = []

        if request.method == "POST":
            selected_ids = request.form.getlist("student_ids")
            if request.form.get("select_all") == "on":
                selected_ids = [str(student.id) for student in students]
            if not selected_ids:
                flash("Select at least one student.", "danger")
                return render_template(
                    "faculty/feedback_generator.html",
                    students=students,
                    subjects=subjects,
                    generated_records=[],
                    llm_configured=bool(app.config.get("FEEDBACK_LLM_API_URL") and app.config.get("FEEDBACK_LLM_API_KEY")),
                )

            feedback_type = request.form.get("feedback_type", "General Academic Feedback")
            tone = request.form.get("tone", "Professional")
            length = request.form.get("length", "Medium")
            subject_id = request.form.get("subject_id", "").strip()
            subject = db.session.get(Subject, int(subject_id)) if subject_id else None
            for student_id in selected_ids:
                student = db.session.get(Student, int(student_id))
                if student is None:
                    continue
                indicators = collect_indicators(student, subject)
                llm_content, llm_note = optional_llm_feedback(
                    student,
                    indicators,
                    feedback_type,
                    subject,
                    app.config,
                    tone=tone,
                    length=length,
                )
                content = llm_content or template_feedback(
                    student,
                    indicators,
                    feedback_type,
                    subject,
                    tone=tone,
                    length=length,
                )
                record = GeneratedFeedback(
                    student_id=student.id,
                    subject_id=subject.id if subject else None,
                    feedback_type=feedback_type,
                    content=content,
                    supporting_indicators=json.dumps(indicators),
                    generation_source="llm" if llm_content else "template",
                    status="draft",
                    created_by=session["user_id"],
                )
                db.session.add(record)
                db.session.flush()
                generated_records.append(record)
            db.session.commit()
            flash(f"Generated {len(generated_records)} feedback draft(s).", "success")

        return render_template(
            "faculty/feedback_generator.html",
            students=students,
            subjects=subjects,
            generated_records=generated_records,
            llm_configured=bool(app.config.get("FEEDBACK_LLM_API_URL") and app.config.get("FEEDBACK_LLM_API_KEY")),
        )

    @app.route("/faculty/feedback-generator/student/<int:student_id>/summary")
    def faculty_feedback_student_summary(student_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            return jsonify({"error": "Faculty login required"}), 403
        student = db.get_or_404(Student, student_id)
        indicators = collect_indicators(student)
        marks = [
            mark.marks / mark.max_marks * 100
            for mark in student.marks
            if mark.max_marks
        ]
        average_marks = round(sum(marks) / len(marks), 1) if marks else None
        strongest = indicators["strong_subjects"][0] if indicators["strong_subjects"] else None
        attention = indicators["weak_subjects"][0] if indicators["weak_subjects"] else None
        return jsonify({
            "student": {
                "name": student.name,
                "roll_number": student.student_number,
                "department": student.department,
                "semester": student.semester,
            },
            "attendance": indicators["attendance_rate"],
            "average_marks": average_marks,
            "assignment_completion": indicators["assignment_completion"],
            "performance_trend": indicators["trend"],
            "strongest_subject": strongest,
            "attention_subject": attention,
            "data_available": {
                "attendance": indicators["attendance_rate"] is not None,
                "marks": average_marks is not None,
                "assignments": indicators["assignment_completion"] is not None,
                "trend": indicators["trend"] is not None,
            },
        })

    @app.route("/faculty/feedback-history")
    def faculty_feedback_history():
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Faculty login is required.", "warning")
            return redirect(url_for("login"))
        records = GeneratedFeedback.query.order_by(GeneratedFeedback.created_at.desc()).all()
        history = []
        for record in records:
            faculty_user = db.session.get(User, record.created_by) if record.created_by else None
            history.append({
                "record": record,
                "faculty_name": faculty_user.username if faculty_user else "Unknown faculty",
            })
        return render_template("faculty/feedback_history.html", history=history)

    @app.route("/students/<int:student_id>/feedback/generate", methods=["GET", "POST"])
    def generate_feedback(student_id):
        student = db.get_or_404(Student, student_id)
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login", next=request.path))

        if request.method == "POST":
            feedback_type = request.form.get("feedback_type", "weekly")
            subject_id = request.form.get("subject_id", "").strip()
            subject = db.session.get(Subject, int(subject_id)) if subject_id else None
            indicators = collect_indicators(student, subject)
            llm_content, llm_note = optional_llm_feedback(
                student, indicators, feedback_type, subject, app.config
            )
            content = llm_content or template_feedback(student, indicators, feedback_type, subject)
            source = "llm" if llm_content else "template"
            record = GeneratedFeedback(
                student_id=student.id,
                subject_id=subject.id if subject else None,
                feedback_type=feedback_type,
                content=content,
                supporting_indicators=json.dumps(indicators),
                generation_source=source,
                status="draft",
                created_by=session["user_id"],
            )
            db.session.add(record)
            db.session.commit()
            flash(llm_note if source == "template" else llm_note, "success" if source == "llm" else "warning")
            return redirect(url_for("review_feedback", record_id=record.id))

        subjects = Subject.query.order_by(Subject.name).all()
        indicators = collect_indicators(student)
        return render_template(
            "feedback/generate.html",
            student=student,
            subjects=subjects,
            indicators=indicators,
            llm_configured=bool(app.config.get("FEEDBACK_LLM_API_URL") and app.config.get("FEEDBACK_LLM_API_KEY")),
        )

    @app.route("/feedback/<int:record_id>")
    def review_feedback(record_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login", next=request.path))
        record = db.get_or_404(GeneratedFeedback, record_id)
        indicators = json.loads(record.supporting_indicators) if record.supporting_indicators else {}
        timetable_count = TimetableSession.query.filter_by(student_id=record.student_id).count()
        intervention_counts = {
            "pending": Intervention.query.filter(
                Intervention.student_id == record.student_id,
                Intervention.status != "completed",
                Intervention.completed_at.is_(None),
            ).count(),
            "completed": Intervention.query.filter(
                Intervention.student_id == record.student_id,
                or_(Intervention.status == "completed", Intervention.completed_at.isnot(None)),
            ).count(),
        }
        return render_template(
            "feedback/review.html",
            record=record,
            indicators=indicators,
            timetable_count=timetable_count,
            intervention_counts=intervention_counts,
        )

    @app.route("/feedback/<int:record_id>/edit", methods=["POST"])
    def edit_feedback(record_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        record = db.get_or_404(GeneratedFeedback, record_id)
        record.content = request.form.get("content", "").strip() or record.content
        record.status = "draft"
        record.updated_at = datetime.utcnow()
        db.session.commit()
        flash("Feedback draft updated.", "success")
        return redirect(url_for("review_feedback", record_id=record.id))

    @app.route("/feedback/<int:record_id>/approve", methods=["POST"])
    def approve_feedback(record_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        record = db.get_or_404(GeneratedFeedback, record_id)
        record.status = "approved"
        record.reviewed_by = session.get("user_id")
        record.updated_at = datetime.utcnow()
        db.session.commit()
        flash("Feedback approved.", "success")
        return redirect(url_for("review_feedback", record_id=record.id))

    @app.route("/feedback/<int:record_id>/publish", methods=["POST"])
    def publish_feedback(record_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        record = db.get_or_404(GeneratedFeedback, record_id)
        if record.status != "approved":
            flash("Feedback must be approved before publishing.", "warning")
        else:
            record.status = "published"
            record.published_at = datetime.utcnow()
            record.updated_at = datetime.utcnow()
            db.session.commit()
            flash("Feedback published.", "success")
        return redirect(url_for("review_feedback", record_id=record.id))

    @app.route("/feedback/<int:record_id>/reject", methods=["POST"])
    def reject_feedback(record_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        record = db.get_or_404(GeneratedFeedback, record_id)
        record.status = "rejected"
        record.updated_at = datetime.utcnow()
        db.session.commit()
        flash("Feedback rejected.", "success")
        return redirect(url_for("review_feedback", record_id=record.id))

    @app.route("/feedback/<int:record_id>/regenerate", methods=["POST"])
    def regenerate_feedback(record_id):
        if "user_id" not in session or session.get("role") not in ("teacher", "admin", "faculty"):
            flash("Teacher or administrator login is required.", "warning")
            return redirect(url_for("login"))
        record = db.get_or_404(GeneratedFeedback, record_id)
        student = record.student
        subject = record.subject
        indicators = collect_indicators(student, subject)
        llm_content, llm_note = optional_llm_feedback(
            student,
            indicators,
            record.feedback_type,
            subject,
            app.config,
        )
        record.content = llm_content or template_feedback(
            student,
            indicators,
            record.feedback_type,
            subject,
        )
        record.supporting_indicators = json.dumps(indicators)
        record.generation_source = "llm" if llm_content else "template"
        record.status = "draft"
        record.reviewed_by = None
        record.updated_at = datetime.utcnow()
        db.session.commit()
        flash(llm_note, "success" if llm_content else "warning")
        return redirect(url_for("review_feedback", record_id=record.id))

    with app.app_context():
        db.create_all()
        if "students" in inspect(db.engine).get_table_names():
            existing = {column["name"] for column in inspect(db.engine).get_columns("students")}
            additions = {
                "department": "VARCHAR(30)",
                "year": "INTEGER",
                "semester": "INTEGER",
                "career_goal": "VARCHAR(255)",
            }
            for column, definition in additions.items():
                if column not in existing:
                    db.session.execute(text(f"ALTER TABLE students ADD COLUMN {column} {definition}"))
            db.session.commit()
        if "assignment_definitions" in inspect(db.engine).get_table_names():
            existing = {
                column["name"]
                for column in inspect(db.engine).get_columns("assignment_definitions")
            }
            additions = {
                "academic_year": "VARCHAR(30)",
                "attachment_name": "VARCHAR(255)",
                "attachment_path": "VARCHAR(500)",
            }
            for column, definition in additions.items():
                if column not in existing:
                    db.session.execute(text(f"ALTER TABLE assignment_definitions ADD COLUMN {column} {definition}"))
            db.session.commit()
        if "assignment_submissions" in inspect(db.engine).get_table_names():
            existing = {
                column["name"]
                for column in inspect(db.engine).get_columns("assignment_submissions")
            }
            if "comments" not in existing:
                db.session.execute(text(
                    "ALTER TABLE assignment_submissions ADD COLUMN comments TEXT"
                ))
                db.session.commit()
        seed_demo_data()
        if "timetable_sessions" in inspect(db.engine).get_table_names():
            existing = {
                column["name"]
                for column in inspect(db.engine).get_columns("timetable_sessions")
            }
            additions = {
                "student_id": "INTEGER",
                "session_date": "DATE",
                "topic": "VARCHAR(255)",
                "priority": "VARCHAR(30) DEFAULT 'medium'",
                "learning_objective": "VARCHAR(500)",
                "generated": "BOOLEAN DEFAULT 0",
                "completion_status": "VARCHAR(30) DEFAULT 'scheduled'",
                "completed_at": "DATETIME",
            }
            for column, definition in additions.items():
                if column not in existing:
                    db.session.execute(text(
                        f"ALTER TABLE timetable_sessions ADD COLUMN {column} {definition}"
                    ))
        if "interventions" in inspect(db.engine).get_table_names():
            existing = {
                column["name"]
                for column in inspect(db.engine).get_columns("interventions")
            }
            additions = {
                "subject_id": "INTEGER",
                "timetable_session_id": "INTEGER",
                "topic": "VARCHAR(255)",
                "deadline": "DATE",
                "completed_at": "DATETIME",
                "teacher_feedback": "VARCHAR(500)",
                "before_assessment_id": "INTEGER",
                "after_assessment_id": "INTEGER",
                "created_by": "INTEGER",
            }
            for column, definition in additions.items():
                if column not in existing:
                    db.session.execute(text(
                        f"ALTER TABLE interventions ADD COLUMN {column} {definition}"
                    ))
            db.session.commit()

    @app.after_request
    def prevent_authenticated_page_caching(response):
        if session.get("user_id") or request.endpoint == "login" or request.endpoint == "logout":
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)

