"""
LearnSphere AI - Pydantic schemas.

Two families:
  1. API request/response schemas (courses, topics, lessons, assessments...)
  2. AI structured-output schemas - every AI response is validated against one
     of these before it is trusted anywhere in the system. Invalid AI output
     is rejected (never silently accepted) - see ai/router.py.
"""
from __future__ import annotations
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator


# ============================================================== Courses ===
class CourseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    subject: str = ""
    description: str = ""
    difficulty: str = "Beginner"
    learning_goal: str = ""
    target_completion_date: Optional[str] = None
    status: str = "Not Started"

    @field_validator("difficulty")
    @classmethod
    def valid_difficulty(cls, v):
        allowed = {"Beginner", "Intermediate", "Advanced"}
        if v not in allowed:
            raise ValueError(f"difficulty must be one of {allowed}")
        return v

    @field_validator("status")
    @classmethod
    def valid_status(cls, v):
        allowed = {"Not Started", "In Progress", "Completed", "Archived"}
        if v not in allowed:
            raise ValueError(f"status must be one of {allowed}")
        return v


class CourseUpdate(BaseModel):
    name: Optional[str] = None
    subject: Optional[str] = None
    description: Optional[str] = None
    difficulty: Optional[str] = None
    learning_goal: Optional[str] = None
    target_completion_date: Optional[str] = None
    status: Optional[str] = None


class CourseOut(BaseModel):
    id: int
    name: str
    subject: str
    description: str
    difficulty: str
    learning_goal: str
    target_completion_date: Optional[str]
    status: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# =============================================================== Topics ===
class TopicCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    difficulty: str = "Beginner"
    order: int = 0
    estimated_study_time: int = 30
    status: str = "Not Started"


class TopicUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    difficulty: Optional[str] = None
    order: Optional[int] = None
    estimated_study_time: Optional[int] = None
    status: Optional[str] = None


class TopicOut(BaseModel):
    id: int
    course_id: int
    name: str
    description: str
    difficulty: str
    order: int
    estimated_study_time: int
    status: str
    mastery_score: float
    mastery_level: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ============================================================== Lessons ===
class LessonCreate(BaseModel):
    title: str
    difficulty: str = "Beginner"
    estimated_duration: int = 20
    objectives: List[str] = []
    introduction: str = ""
    key_concepts: List[str] = []
    detailed_explanation: str = ""
    examples: List[str] = []
    important_terms: List[Dict[str, str]] = []
    common_mistakes: List[str] = []
    knowledge_check: List[Dict[str, Any]] = []
    summary: str = ""
    next_steps: str = ""
    source_material: str = ""


class LessonGenerateRequest(BaseModel):
    difficulty: Optional[str] = None
    learning_goals: Optional[str] = None
    estimated_duration: int = 20
    explanation_mode: str = "standard"  # standard/simple/detailed/example_based
    source_material: Optional[str] = None
    provider: str = "auto"  # auto/openai/anthropic/gemini


class LessonOut(BaseModel):
    id: int
    topic_id: int
    title: str
    difficulty: str
    estimated_duration: int
    objectives: List[str]
    introduction: str
    key_concepts: List[str]
    detailed_explanation: str
    examples: List[str]
    important_terms: List[Dict[str, str]]
    common_mistakes: List[str]
    knowledge_check: List[Dict[str, Any]]
    summary: str
    next_steps: str
    generated_by_ai: bool
    ai_provider_used: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ========================================================== Assessments ===
class AssessmentGenerateRequest(BaseModel):
    title: Optional[str] = None
    num_questions: int = 10
    question_types: List[str] = ["mcq", "true_false", "short_answer"]
    difficulty: Optional[str] = None
    time_limit_minutes: Optional[int] = None
    lesson_id: Optional[int] = None
    provider: str = "auto"


class AssessmentCreate(BaseModel):
    title: str
    description: str = ""
    topic_id: Optional[int] = None
    difficulty: str = "Beginner"
    time_limit_minutes: Optional[int] = None
    pass_threshold_percent: int = 60
    question_ids: List[int] = []


class QuestionOut(BaseModel):
    id: int
    topic_id: int
    type: str
    text: str
    difficulty: str
    marks_available: float
    options: List[Dict[str, str]]
    correct_option: Optional[str]
    correct_answer_bool: Optional[bool]
    accepted_answers: List[str]
    rubric: List[Dict[str, Any]]
    expected_concepts: List[str]
    explanation: str
    learning_objective: str
    source: str

    model_config = {"from_attributes": True}


class QuestionPublic(BaseModel):
    """Question as shown to a learner taking an assessment - no answer key leaked."""
    id: int
    type: str
    text: str
    difficulty: str
    marks_available: float
    options: List[Dict[str, str]] = []
    learning_objective: str = ""


class AssessmentOut(BaseModel):
    id: int
    course_id: int
    topic_id: Optional[int]
    title: str
    description: str
    difficulty: str
    question_count: int
    time_limit_minutes: Optional[int]
    pass_threshold_percent: int
    is_adaptive_followup: bool
    focus_objectives: List[str]
    source: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AssessmentDetail(AssessmentOut):
    questions: List[QuestionPublic]


# ============================================================== Attempts ==
class AnswerSubmit(BaseModel):
    question_id: int
    answer: str = ""


class AttemptSubmitRequest(BaseModel):
    answers: List[AnswerSubmit]
    provider: str = "auto"


class AnswerResultOut(BaseModel):
    answer_id: int
    question_id: int
    question_text: str
    question_type: str
    learner_answer: str
    correct_answer: Optional[str] = None
    marks_awarded: float
    marks_available: float
    is_correct: Optional[bool]
    marking_method: str
    ai_feedback: str = ""
    ai_confidence: Optional[float] = None
    ai_criteria: Optional[List[Dict[str, Any]]] = None
    ai_strengths: Optional[List[str]] = None
    ai_missing_points: Optional[List[str]] = None
    ai_provider_used: Optional[str] = None
    review_status: str = "ai_marked"
    explanation: str = ""
    topic_id: int


class AttemptResultOut(BaseModel):
    id: int
    assessment_id: int
    marks_earned: float
    marks_available: float
    percentage: float
    passed: bool
    provider_used: Optional[str]
    fallback_used: bool
    processing_time_ms: Optional[int]
    started_at: datetime
    submitted_at: Optional[datetime]
    answers: List[AnswerResultOut]
    mastery_changes: List[Dict[str, Any]] = []
    feedback: Optional[Dict[str, Any]] = None


class AttemptOut(BaseModel):
    id: int
    assessment_id: int
    status: str
    marks_earned: float
    marks_available: float
    percentage: float
    passed: bool
    started_at: datetime
    submitted_at: Optional[datetime]

    model_config = {"from_attributes": True}


class RemarkRequest(BaseModel):
    provider: str = "auto"


# =============================================================== Mastery ==
class MasteryOut(BaseModel):
    topic_id: int
    topic_name: str
    mastery_score: float
    mastery_level: str
    previous_score: float
    change: float
    components: Dict[str, Any]
    calculated_at: datetime


# ============================================================== Revision ==
class RevisionTaskOut(BaseModel):
    id: int
    course_id: int
    topic_id: Optional[int]
    priority: int
    topic_name: str
    reason: str
    suggested_duration_minutes: int
    activity: str
    status: str
    generated_by_ai: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class RevisionTaskUpdate(BaseModel):
    status: str


class RevisionGenerateRequest(BaseModel):
    provider: str = "auto"
    available_study_minutes_per_week: int = 180


# ================================================================ Tutor ===
class TutorChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    course_id: Optional[int] = None
    topic_id: Optional[int] = None
    lesson_id: Optional[int] = None
    provider: str = "auto"


class TutorChatResponse(BaseModel):
    model_config = {"protected_namespaces": ()}

    reply: str
    provider_used: Optional[str]
    model_used: Optional[str]
    fallback_used: bool
    grounded_on: Dict[str, Any]


# =============================================================== Reports ==
class ReportGenerateRequest(BaseModel):
    report_type: str  # course_progress / assessment / topic_mastery / revision / learning_summary
    course_id: Optional[int] = None
    assessment_id: Optional[int] = None
    format: str = "json"  # json/markdown/html/txt


class ReportOut(BaseModel):
    id: int
    report_type: str
    course_id: Optional[int]
    title: str
    content_json: Dict[str, Any]
    generated_at: datetime

    model_config = {"from_attributes": True}


# ================================================================ AI meta ==
class ProviderStatus(BaseModel):
    name: str
    configured: bool
    available: Optional[bool] = None
    latency_ms: Optional[int] = None
    error: Optional[str] = None
    model: str


class AIOperationMeta(BaseModel):
    model_config = {"protected_namespaces": ()}

    provider_used: Optional[str] = None
    model_used: Optional[str] = None
    fallback_used: bool = False
    processing_time_ms: int = 0
    attempted_providers: List[str] = []


# ===================================================================== ===
# AI STRUCTURED OUTPUT SCHEMAS
# Every AI JSON response is parsed into one of these before use anywhere.
# ===================================================================== ===

class AILessonSection(BaseModel):
    heading: str = ""
    content: str = ""


class AIKnowledgeCheckItem(BaseModel):
    question: str = ""
    type: str = "multiple_choice"
    options: List[str] = []
    correct_answer: str = ""


class AILessonOutput(BaseModel):
    title: str
    objectives: List[str] = []
    introduction: str = ""
    key_concepts: List[str] = []
    detailed_explanation: str = ""
    examples: List[str] = []
    important_terms: List[Dict[str, str]] = []
    common_mistakes: List[str] = []
    knowledge_check: List[AIKnowledgeCheckItem] = []
    summary: str = ""
    next_steps: str = ""

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("lesson title must not be empty")
        return v.strip()


class AIGeneratedMCQ(BaseModel):
    type: str = "mcq"
    text: str
    options: List[Dict[str, str]]  # [{"key": "A", "text": "..."}]
    correct_option: str
    explanation: str = ""
    learning_objective: str = ""
    marks_available: float = 1.0

    @model_validator(mode="after")
    def validate_mcq(self):
        if not self.text or not self.text.strip():
            raise ValueError("question text empty")
        if len(self.options) < 2:
            raise ValueError("MCQ requires at least 2 options")
        texts = [o.get("text", "").strip().lower() for o in self.options]
        if len(texts) != len(set(texts)):
            raise ValueError("duplicate MCQ options detected")
        keys = [o.get("key", "").strip().upper() for o in self.options]
        if self.correct_option.strip().upper() not in keys:
            raise ValueError("correct_option must match one of the option keys")
        return self


class AIGeneratedTrueFalse(BaseModel):
    type: str = "true_false"
    text: str
    correct_answer: bool
    explanation: str = ""
    learning_objective: str = ""
    marks_available: float = 1.0


class AIGeneratedShortAnswer(BaseModel):
    type: str = "short_answer"
    text: str
    accepted_answers: List[str]
    explanation: str = ""
    learning_objective: str = ""
    marks_available: float = 1.0

    @model_validator(mode="after")
    def validate_sa(self):
        if not self.accepted_answers or not any(a.strip() for a in self.accepted_answers):
            raise ValueError("short answer question requires at least one accepted answer")
        return self


class AIRubricCriterion(BaseModel):
    criterion: str
    marks: float = Field(ge=0)


class AIGeneratedOpenResponse(BaseModel):
    type: str = "open_response"
    text: str
    rubric: List[AIRubricCriterion]
    expected_concepts: List[str] = []
    explanation: str = ""
    learning_objective: str = ""
    marks_available: float = 1.0

    @model_validator(mode="after")
    def validate_open(self):
        if not self.rubric:
            raise ValueError("open response question requires a rubric")
        total = sum(c.marks for c in self.rubric)
        if total <= 0:
            raise ValueError("rubric total marks must be > 0")
        self.marks_available = total
        return self


class AIQuestionSetOutput(BaseModel):
    questions: List[Dict[str, Any]]


class AIMarkingResult(BaseModel):
    """Structured AI rubric-marking output. Server clamps/validates independently."""
    awarded_marks: float
    max_marks: float
    criteria: List[Dict[str, Any]] = []
    strengths: List[str] = []
    missing_points: List[str] = []
    feedback: str = ""
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)

    @field_validator("awarded_marks")
    @classmethod
    def marks_not_negative(cls, v):
        if v < 0:
            raise ValueError("awarded_marks cannot be negative")
        return v

    @model_validator(mode="after")
    def marks_within_bounds(self):
        if self.max_marks <= 0:
            raise ValueError("max_marks must be positive")
        if self.awarded_marks > self.max_marks + 1e-6:
            raise ValueError("awarded_marks cannot exceed max_marks")
        return self


class AIFeedbackOutput(BaseModel):
    strengths: List[str] = []
    weaknesses: List[str] = []
    important_mistakes: List[str] = []
    priority_topics: List[str] = []
    recommended_actions: List[str] = []
    next_learning_step: str = ""
    summary: str = ""


class AIRevisionItem(BaseModel):
    topic: str
    reason: str = ""
    suggested_duration_minutes: int = 20
    activity: str = ""


class AIRevisionPlanOutput(BaseModel):
    items: List[AIRevisionItem] = []
    summary: str = ""


class AITutorReply(BaseModel):
    reply: str
    uncertain: bool = False


class AIReportNarrative(BaseModel):
    summary: str = ""
    strong_areas: List[str] = []
    weak_areas: List[str] = []
    recommended_next_actions: List[str] = []
