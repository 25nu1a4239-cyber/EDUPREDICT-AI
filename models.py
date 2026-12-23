"""Database models for EduPredict AI."""

from datetime import date, datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="student")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="user", uselist=False)
    feedback = db.relationship("Feedback", back_populates="user")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), unique=True)
    student_number = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    grade = db.Column(db.String(30), nullable=False)
    section = db.Column(db.String(30))
    date_of_birth = db.Column(db.Date)
    phone = db.Column(db.String(30))
    address = db.Column(db.String(255))
    active = db.Column(db.Boolean, nullable=False, default=True)
    department = db.Column(db.String(30))
    year = db.Column(db.Integer)
    semester = db.Column(db.Integer)
    career_goal = db.Column(db.String(255))

    user = db.relationship("User", back_populates="student")
    assessments = db.relationship("Assessment", back_populates="student", cascade="all, delete-orphan")
    attendance_records = db.relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    assignments = db.relationship("Assignment", back_populates="student", cascade="all, delete-orphan")
    predictions = db.relationship("Prediction", back_populates="student", cascade="all, delete-orphan")
    interventions = db.relationship("Intervention", back_populates="student", cascade="all, delete-orphan")
    feedback = db.relationship("Feedback", back_populates="student", cascade="all, delete-orphan")
    progress_records = db.relationship("ProgressRecord", back_populates="student", cascade="all, delete-orphan")
    timetable_sessions = db.relationship("TimetableSession", back_populates="student", cascade="all, delete-orphan")
    study_availability = db.relationship("StudyAvailability", back_populates="student", cascade="all, delete-orphan")
    exams = db.relationship("Exam", back_populates="student", cascade="all, delete-orphan")
    marks = db.relationship("Mark", back_populates="student", cascade="all, delete-orphan")


class Subject(db.Model):
    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(30), unique=True, nullable=False)
    description = db.Column(db.String(255))

    assessments = db.relationship("Assessment", back_populates="subject")
    attendance_records = db.relationship("Attendance", back_populates="subject")
    assignments = db.relationship("Assignment", back_populates="subject")
    predictions = db.relationship("Prediction", back_populates="subject")
    timetable_sessions = db.relationship("TimetableSession", back_populates="subject")
    feedback = db.relationship("Feedback", back_populates="subject")
    progress_records = db.relationship("ProgressRecord", back_populates="subject")


class Faculty(db.Model):
    __tablename__ = "faculty"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    employee_id = db.Column(db.String(30), unique=True, nullable=False)
    department = db.Column(db.String(30))


class Mark(db.Model):
    __tablename__ = "marks"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    marks = db.Column(db.Float, nullable=False)
    max_marks = db.Column(db.Float, nullable=False, default=100)
    assessment_label = db.Column(db.String(80))

    student = db.relationship("Student", back_populates="marks")
    subject = db.relationship("Subject")


class Assessment(db.Model):
    __tablename__ = "assessments"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    title = db.Column(db.String(120), nullable=False)
    assessment_type = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False)
    assessment_date = db.Column(db.Date, nullable=False, default=date.today)

    student = db.relationship("Student", back_populates="assessments")
    subject = db.relationship("Subject", back_populates="assessments")


class LearningTopic(db.Model):
    __tablename__ = "learning_topics"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    stage = db.Column(db.String(30), nullable=False)
    topic = db.Column(db.String(255), nullable=False)
    learning_objective = db.Column(db.String(500))
    resources = db.Column(db.String(500))
    practice_task = db.Column(db.String(500))
    source = db.Column(db.String(30), nullable=False, default="general")
    completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime)

    student = db.relationship("Student")
    subject = db.relationship("Subject")


class PracticeAttempt(db.Model):
    __tablename__ = "practice_attempts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    learning_topic_id = db.Column(db.Integer, db.ForeignKey("learning_topics.id", ondelete="SET NULL"))
    exercise_type = db.Column(db.String(30), nullable=False)
    prompt = db.Column(db.String(500), nullable=False)
    submitted_answer = db.Column(db.String(1000))
    score = db.Column(db.Float)
    max_score = db.Column(db.Float)
    feedback = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class PracticeReassessment(db.Model):
    __tablename__ = "practice_reassessments"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    previous_performance = db.Column(db.Float)
    practice_score = db.Column(db.Float, nullable=False)
    improvement = db.Column(db.Float)
    next_action = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class StudyPlanTask(db.Model):
    __tablename__ = "study_plan_tasks"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    day_number = db.Column(db.Integer, nullable=False)
    day_label = db.Column(db.String(30), nullable=False)
    topic = db.Column(db.String(255), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    priority = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student")
    subject = db.relationship("Subject")


class InterviewSession(db.Model):
    __tablename__ = "interview_sessions"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    target_role = db.Column(db.String(120), nullable=False)
    interview_type = db.Column(db.String(60), nullable=False)
    difficulty = db.Column(db.String(30), nullable=False)
    question_count = db.Column(db.Integer, nullable=False)
    mode = db.Column(db.String(30), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    programming_language = db.Column(db.String(30), nullable=False)
    adaptive = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(30), nullable=False, default="in_progress")
    current_index = db.Column(db.Integer, nullable=False, default=0)
    overall_score = db.Column(db.Float)
    category_scores = db.Column(db.Text)
    report = db.Column(db.Text)
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    responses = db.relationship("InterviewResponse", back_populates="session", cascade="all, delete-orphan")


class InterviewResponse(db.Model):
    __tablename__ = "interview_responses"

    id = db.Column(db.Integer, primary_key=True)
    interview_session_id = db.Column(db.Integer, db.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False)
    question_index = db.Column(db.Integer, nullable=False)
    question = db.Column(db.String(1000), nullable=False)
    answer = db.Column(db.Text)
    score = db.Column(db.Float)
    category = db.Column(db.String(60))
    feedback = db.Column(db.Text)
    category_scores = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    session = db.relationship("InterviewSession", back_populates="responses")


class CoachConversation(db.Model):
    __tablename__ = "coach_conversations"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(120), nullable=False, default="New conversation")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = db.relationship("CoachMessage", back_populates="conversation", cascade="all, delete-orphan")


class CoachMessage(db.Model):
    __tablename__ = "coach_messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey("coach_conversations.id", ondelete="CASCADE"), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(30), nullable=False, default="template")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    conversation = db.relationship("CoachConversation", back_populates="messages")


class Attendance(db.Model):
    __tablename__ = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    attendance_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(30), nullable=False)
    notes = db.Column(db.String(255))

    student = db.relationship("Student", back_populates="attendance_records")
    subject = db.relationship("Subject", back_populates="attendance_records")


class Assignment(db.Model):
    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255))
    due_date = db.Column(db.Date)
    status = db.Column(db.String(30), nullable=False, default="pending")
    score = db.Column(db.Float)

    student = db.relationship("Student", back_populates="assignments")
    subject = db.relationship("Subject", back_populates="assignments")


class AssignmentDefinition(db.Model):
    __tablename__ = "assignment_definitions"

    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    questions = db.Column(db.Text)
    instructions = db.Column(db.Text)
    reference_answer = db.Column(db.Text)
    rubric = db.Column(db.Text)
    branch = db.Column(db.String(80))
    semester = db.Column(db.String(30))
    section = db.Column(db.String(30))
    assignment_type = db.Column(db.String(50), nullable=False)
    difficulty = db.Column(db.String(30), nullable=False)
    programming_language = db.Column(db.String(30))
    max_marks = db.Column(db.Float, nullable=False, default=100)
    deadline = db.Column(db.Date)
    academic_year = db.Column(db.String(30))
    attachment_name = db.Column(db.String(255))
    attachment_path = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    subject = db.relationship("Subject")
    submissions = db.relationship("AssignmentSubmission", back_populates="assignment", cascade="all, delete-orphan")


class AssignmentSubmission(db.Model):
    __tablename__ = "assignment_submissions"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignment_definitions.id", ondelete="CASCADE"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    submission_text = db.Column(db.Text)
    comments = db.Column(db.Text)
    file_name = db.Column(db.String(255))
    file_path = db.Column(db.String(500))
    status = db.Column(db.String(30), nullable=False, default="submitted")
    submitted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    assignment = db.relationship("AssignmentDefinition", back_populates="submissions")
    student = db.relationship("Student")
    evaluation = db.relationship("AssignmentEvaluation", back_populates="submission", uselist=False, cascade="all, delete-orphan")


class AssignmentEvaluation(db.Model):
    __tablename__ = "assignment_evaluations"

    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("assignment_submissions.id", ondelete="CASCADE"), nullable=False)
    suggested_marks = db.Column(db.Float)
    criterion_marks = db.Column(db.Text)
    correctness = db.Column(db.Text)
    concept_understanding = db.Column(db.Text)
    missing_concepts = db.Column(db.Text)
    strengths = db.Column(db.Text)
    improvement_suggestions = db.Column(db.Text)
    personalized_remarks = db.Column(db.Text)
    faculty_marks = db.Column(db.Float)
    faculty_remarks = db.Column(db.Text)
    status = db.Column(db.String(30), nullable=False, default="suggested")
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    submission = db.relationship("AssignmentSubmission", back_populates="evaluation")


class AssignmentEvaluationAudit(db.Model):
    __tablename__ = "assignment_evaluation_audits"

    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey("assignment_evaluations.id", ondelete="CASCADE"), nullable=False)
    faculty_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    action = db.Column(db.String(30), nullable=False)
    old_marks = db.Column(db.Float)
    new_marks = db.Column(db.Float)
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class QuestionPaper(db.Model):
    __tablename__ = "question_papers"

    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    subject_name = db.Column(db.String(120), nullable=False)
    course_code = db.Column(db.String(30))
    units = db.Column(db.Text)
    topics = db.Column(db.Text)
    exam_type = db.Column(db.String(50), nullable=False)
    duration = db.Column(db.String(30), nullable=False)
    total_marks = db.Column(db.Float, nullable=False)
    custom_marks = db.Column(db.Float)
    question_count = db.Column(db.Integer, nullable=False)
    difficulty = db.Column(db.String(30), nullable=False)
    bloom_level = db.Column(db.String(30), nullable=False)
    question_types = db.Column(db.Text)
    marks_distribution = db.Column(db.Text)
    instructions = db.Column(db.Text)
    questions = db.Column(db.Text)
    answer_key = db.Column(db.Text)
    generation_source = db.Column(db.String(30), nullable=False, default="template")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class QuestionBankItem(db.Model):
    __tablename__ = "question_bank_items"

    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    unit = db.Column(db.String(30))
    difficulty = db.Column(db.String(30), nullable=False)
    question_type = db.Column(db.String(50), nullable=False)
    bloom_level = db.Column(db.String(30))
    question_text = db.Column(db.Text, nullable=False)
    answer_text = db.Column(db.Text)
    marks = db.Column(db.Float)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    prediction_type = db.Column(db.String(80), nullable=False)
    predicted_value = db.Column(db.String(120), nullable=False)
    confidence = db.Column(db.Float)
    model_version = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="predictions")
    subject = db.relationship("Subject", back_populates="predictions")


class RiskAlert(db.Model):
    __tablename__ = "risk_alerts"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    alert_type = db.Column(db.String(50), nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    severity = db.Column(db.String(20), nullable=False, default="medium")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    reviewed = db.Column(db.Boolean, nullable=False, default=False)
    reviewed_at = db.Column(db.DateTime)
    intervention_id = db.Column(db.Integer, db.ForeignKey("interventions.id", ondelete="SET NULL"))

    student = db.relationship("Student")


class TimetableSession(db.Model):
    __tablename__ = "timetable_sessions"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    session_date = db.Column(db.Date)
    day_of_week = db.Column(db.String(20), nullable=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room = db.Column(db.String(50))
    instructor = db.Column(db.String(120))
    topic = db.Column(db.String(255))
    priority = db.Column(db.String(30), nullable=False, default="medium")
    learning_objective = db.Column(db.String(500))
    generated = db.Column(db.Boolean, nullable=False, default=False)
    completion_status = db.Column(db.String(30), nullable=False, default="scheduled")
    completed_at = db.Column(db.DateTime)

    subject = db.relationship("Subject", back_populates="timetable_sessions")
    student = db.relationship("Student", back_populates="timetable_sessions")


class StudyAvailability(db.Model):
    __tablename__ = "study_availability"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    day_of_week = db.Column(db.String(20), nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    preferred = db.Column(db.Boolean, nullable=False, default=True)

    student = db.relationship("Student", back_populates="study_availability")


class Exam(db.Model):
    __tablename__ = "exams"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    exam_date = db.Column(db.Date, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    priority = db.Column(db.String(30), nullable=False, default="medium")

    student = db.relationship("Student", back_populates="exams")
    subject = db.relationship("Subject")


class Intervention(db.Model):
    __tablename__ = "interventions"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    timetable_session_id = db.Column(db.Integer, db.ForeignKey("timetable_sessions.id", ondelete="SET NULL"))
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255))
    topic = db.Column(db.String(255))
    status = db.Column(db.String(30), nullable=False, default="open")
    priority = db.Column(db.String(30), nullable=False, default="medium")
    assigned_to = db.Column(db.String(120))
    deadline = db.Column(db.Date)
    completed_at = db.Column(db.DateTime)
    teacher_feedback = db.Column(db.String(500))
    before_assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="SET NULL"))
    after_assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="SET NULL"))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="interventions")
    subject = db.relationship("Subject")
    timetable_session = db.relationship("TimetableSession")


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    rating = db.Column(db.Integer)
    comments = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    student = db.relationship("Student", back_populates="feedback")
    subject = db.relationship("Subject", back_populates="feedback")
    user = db.relationship("User", back_populates="feedback")


class GeneratedFeedback(db.Model):
    __tablename__ = "generated_feedback"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    feedback_type = db.Column(db.String(30), nullable=False)
    content = db.Column(db.Text, nullable=False)
    supporting_indicators = db.Column(db.Text)
    generation_source = db.Column(db.String(30), nullable=False, default="template")
    status = db.Column(db.String(30), nullable=False, default="draft")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    published_at = db.Column(db.DateTime)

    student = db.relationship("Student")
    subject = db.relationship("Subject")


class ProgressRecord(db.Model):
    __tablename__ = "progress_records"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="SET NULL"))
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=False)
    score = db.Column(db.Float)
    attendance_percentage = db.Column(db.Float)
    notes = db.Column(db.String(255))

    student = db.relationship("Student", back_populates="progress_records")
    subject = db.relationship("Subject", back_populates="progress_records")
