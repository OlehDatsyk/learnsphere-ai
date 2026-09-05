"""
LearnSphere AI - SQLAlchemy ORM models.

Relationships:
    Course -> Topics -> Lessons
    Course -> Assessments -> Questions (via AssessmentQuestion) -> Attempts -> Answers
    Topic  -> MasteryRecords
    Course -> RevisionTasks
    Topic  -> Flashcards

This is a single-learner (no multi-tenant auth) system by design - see README
for rationale and future improvements.
"""
import datetime
import json
from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey
)
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator, TEXT

from database import Base


def now():
    return datetime.datetime.utcnow()


class JSONEncoded(TypeDecorator):
    """Portable JSON column that works identically on SQLite and Postgres."""
    impl = TEXT
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return value


# ---------------------------------------------------------------- Courses --
class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    subject = Column(String(120), default="")
    description = Column(Text, default="")
    difficulty = Column(String(20), default="Beginner")  # Beginner/Intermediate/Advanced
    learning_goal = Column(Text, default="")
    target_completion_date = Column(String(20), nullable=True)  # ISO date string
    status = Column(String(20), default="Not Started")  # Not Started/In Progress/Completed/Archived
    is_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)

    topics = relationship("Topic", back_populates="course", cascade="all, delete-orphan",
                           order_by="Topic.order")
    assessments = relationship("Assessment", back_populates="course", cascade="all, delete-orphan")
    revision_tasks = relationship("RevisionTask", back_populates="course", cascade="all, delete-orphan")


# ----------------------------------------------------------------- Topics --
class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    difficulty = Column(String(20), default="Beginner")
    order = Column(Integer, default=0)
    estimated_study_time = Column(Integer, default=30)  # minutes
    status = Column(String(20), default="Not Started")
    mastery_score = Column(Float, default=0.0)  # cached, updated by mastery engine
    mastery_level = Column(String(40), default="Needs Significant Revision")
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)

    course = relationship("Course", back_populates="topics")
    lessons = relationship("Lesson", back_populates="topic", cascade="all, delete-orphan")
    questions = relationship("Question", back_populates="topic", cascade="all, delete-orphan")
    mastery_records = relationship("MasteryRecord", back_populates="topic", cascade="all, delete-orphan")
    flashcards = relationship("Flashcard", back_populates="topic", cascade="all, delete-orphan")


# ---------------------------------------------------------------- Lessons --
class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    title = Column(String(250), nullable=False)
    difficulty = Column(String(20), default="Beginner")
    estimated_duration = Column(Integer, default=20)  # minutes
    objectives = Column(JSONEncoded, default=list)
    introduction = Column(Text, default="")
    key_concepts = Column(JSONEncoded, default=list)
    detailed_explanation = Column(Text, default="")
    examples = Column(JSONEncoded, default=list)
    important_terms = Column(JSONEncoded, default=list)  # [{term, definition}]
    common_mistakes = Column(JSONEncoded, default=list)
    knowledge_check = Column(JSONEncoded, default=list)  # small in-lesson checks
    summary = Column(Text, default="")
    next_steps = Column(Text, default="")
    source_material = Column(Text, default="")  # optional source text supplied/uploaded
    generated_by_ai = Column(Boolean, default=False)
    ai_provider_used = Column(String(40), nullable=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)

    topic = relationship("Topic", back_populates="lessons")
    progress = relationship("LessonProgress", back_populates="lesson", uselist=False,
                             cascade="all, delete-orphan")


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    id = Column(Integer, primary_key=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=False, index=True, unique=True)
    status = Column(String(20), default="Not Started")  # Not Started/In Progress/Completed
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now)

    lesson = relationship("Lesson", back_populates="progress")


# ------------------------------------------------------------ Assessments --
class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=True, index=True)
    lesson_id = Column(Integer, ForeignKey("lessons.id"), nullable=True)
    title = Column(String(250), nullable=False)
    description = Column(Text, default="")
    difficulty = Column(String(20), default="Beginner")
    question_count = Column(Integer, default=10)
    time_limit_minutes = Column(Integer, nullable=True)
    pass_threshold_percent = Column(Integer, default=60)
    randomize_questions = Column(Boolean, default=True)
    randomize_options = Column(Boolean, default=True)
    is_adaptive_followup = Column(Boolean, default=False)
    focus_objectives = Column(JSONEncoded, default=list)  # weak objectives targeted, if adaptive
    source = Column(String(20), default="manual")  # manual / ai
    created_at = Column(DateTime, default=now)

    course = relationship("Course", back_populates="assessments")
    topic = relationship("Topic")
    assessment_questions = relationship("AssessmentQuestion", back_populates="assessment",
                                         cascade="all, delete-orphan", order_by="AssessmentQuestion.order")
    attempts = relationship("Attempt", back_populates="assessment", cascade="all, delete-orphan")


class Question(Base):
    """Reusable question bank entry."""
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    type = Column(String(20), nullable=False)  # mcq / true_false / short_answer / open_response / fill_blank
    text = Column(Text, nullable=False)
    difficulty = Column(String(20), default="Beginner")
    marks_available = Column(Float, default=1.0)
    options = Column(JSONEncoded, default=list)          # MCQ: [{"key":"A","text":...}, ...]
    correct_option = Column(String(5), nullable=True)     # MCQ: "A"/"B"/"C"/"D"
    correct_answer_bool = Column(Boolean, nullable=True)  # True/False questions
    accepted_answers = Column(JSONEncoded, default=list)  # Short answer accepted strings
    rubric = Column(JSONEncoded, default=list)            # Open response: [{"criterion","marks"}]
    expected_concepts = Column(JSONEncoded, default=list)
    explanation = Column(Text, default="")
    learning_objective = Column(Text, default="")
    source = Column(String(20), default="manual")  # manual / ai
    normalized_text = Column(Text, default="")  # for duplicate detection
    created_at = Column(DateTime, default=now)

    topic = relationship("Topic", back_populates="questions")


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"

    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False, index=True)
    order = Column(Integer, default=0)
    shuffled_options = Column(JSONEncoded, nullable=True)  # per-assessment option order, preserves mapping

    assessment = relationship("Assessment", back_populates="assessment_questions")
    question = relationship("Question")


# ----------------------------------------------------------------Attempts --
class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=False, index=True)
    started_at = Column(DateTime, default=now)
    submitted_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="in_progress")  # in_progress / submitted
    marks_earned = Column(Float, default=0.0)
    marks_available = Column(Float, default=0.0)
    percentage = Column(Float, default=0.0)
    passed = Column(Boolean, default=False)
    provider_used = Column(String(40), nullable=True)
    model_used = Column(String(80), nullable=True)
    fallback_used = Column(Boolean, default=False)
    processing_time_ms = Column(Integer, nullable=True)
    feedback_json = Column(JSONEncoded, nullable=True)
    created_at = Column(DateTime, default=now)

    assessment = relationship("Assessment", back_populates="attempts")
    answers = relationship("Answer", back_populates="attempt", cascade="all, delete-orphan")


class Answer(Base):
    __tablename__ = "answers"

    id = Column(Integer, primary_key=True)
    attempt_id = Column(Integer, ForeignKey("attempts.id"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False, index=True)
    learner_answer = Column(Text, default="")
    marks_awarded = Column(Float, default=0.0)
    marks_available = Column(Float, default=0.0)
    is_correct = Column(Boolean, nullable=True)  # null when not applicable (open-ended)
    marking_method = Column(String(20), default="deterministic")  # deterministic / ai / manual
    ai_feedback = Column(Text, default="")
    ai_confidence = Column(Float, nullable=True)
    ai_criteria = Column(JSONEncoded, nullable=True)
    ai_strengths = Column(JSONEncoded, nullable=True)
    ai_missing_points = Column(JSONEncoded, nullable=True)
    ai_provider_used = Column(String(40), nullable=True)
    review_status = Column(String(20), default="ai_marked")  # ai_marked/needs_review/reviewed (open-ended only)
    remark_history = Column(JSONEncoded, nullable=True)  # list of previous marking attempts
    created_at = Column(DateTime, default=now)

    attempt = relationship("Attempt", back_populates="answers")
    question = relationship("Question")


# ------------------------------------------------------------------ Mastery
class MasteryRecord(Base):
    __tablename__ = "mastery_records"

    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    mastery_score = Column(Float, default=0.0)
    level = Column(String(40), default="Needs Significant Revision")
    previous_score = Column(Float, default=0.0)
    change = Column(Float, default=0.0)
    components = Column(JSONEncoded, default=dict)  # breakdown for transparency
    calculated_at = Column(DateTime, default=now)

    topic = relationship("Topic", back_populates="mastery_records")


# ----------------------------------------------------------------- Revision
class RevisionTask(Base):
    __tablename__ = "revision_tasks"

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=True, index=True)
    priority = Column(Integer, default=1)
    topic_name = Column(String(200), default="")
    reason = Column(Text, default="")
    suggested_duration_minutes = Column(Integer, default=20)
    activity = Column(Text, default="")
    status = Column(String(20), default="Not Started")  # Not Started/In Progress/Completed
    follow_up_assessment_id = Column(Integer, ForeignKey("assessments.id"), nullable=True)
    generated_by_ai = Column(Boolean, default=False)
    created_at = Column(DateTime, default=now)
    completed_at = Column(DateTime, nullable=True)

    course = relationship("Course", back_populates="revision_tasks")
    topic = relationship("Topic")


# --------------------------------------------------------------- Flashcards
class Flashcard(Base):
    __tablename__ = "flashcards"

    id = Column(Integer, primary_key=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=False, index=True)
    front = Column(Text, nullable=False)
    back = Column(Text, nullable=False)
    difficulty = Column(String(20), default="Beginner")
    last_status = Column(String(20), nullable=True)  # know / unsure / dont_know
    last_reviewed = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now)

    topic = relationship("Topic", back_populates="flashcards")


# ----------------------------------------------------------- Study activity
class StudyActivity(Base):
    """Real activity log used for streaks and achievements - never fabricated."""
    __tablename__ = "study_activity"

    id = Column(Integer, primary_key=True)
    activity_type = Column(String(40), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id"), nullable=True)
    meta = Column(JSONEncoded, nullable=True)
    occurred_at = Column(DateTime, default=now, index=True)


class Achievement(Base):
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True)
    code = Column(String(60), unique=True, nullable=False)
    title = Column(String(120), nullable=False)
    description = Column(Text, default="")
    achieved_at = Column(DateTime, default=now)


# ------------------------------------------------------------------ Reports
class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True)
    report_type = Column(String(40), nullable=False)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=True)
    title = Column(String(250), default="")
    content_json = Column(JSONEncoded, default=dict)
    content_markdown = Column(Text, default="")
    generated_at = Column(DateTime, default=now)


# ------------------------------------------------------------------ AI Logs
class AILog(Base):
    __tablename__ = "ai_logs"

    id = Column(Integer, primary_key=True)
    provider = Column(String(40), nullable=True)
    model = Column(String(80), nullable=True)
    operation = Column(String(60), nullable=False)
    timestamp = Column(DateTime, default=now, index=True)
    latency_ms = Column(Integer, nullable=True)
    success = Column(Boolean, default=False)
    fallback_used = Column(Boolean, default=False)
    error_category = Column(String(60), nullable=True)


# -------------------------------------------------------------- App Settings
class SettingRecord(Base):
    """Simple key/value store, e.g. per-feature AI provider routing selection."""
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True)
    key = Column(String(80), unique=True, nullable=False)
    value = Column(String(80), nullable=False)
