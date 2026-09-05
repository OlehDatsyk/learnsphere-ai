"""
Progress analytics - every number here is computed from real rows in the
database. Nothing is randomly generated. If there is no data yet, the
correct answer is 0 / empty, not a fabricated placeholder.
"""
from __future__ import annotations
import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

import models
from progress.mastery import is_topic_mastered


def calculate_trend(recent_scores: List[float], previous_scores: List[float]) -> Dict[str, Any]:
    recent_avg = round(sum(recent_scores) / len(recent_scores), 1) if recent_scores else None
    previous_avg = round(sum(previous_scores) / len(previous_scores), 1) if previous_scores else None
    if recent_avg is not None and previous_avg is not None:
        change = round(recent_avg - previous_avg, 1)
    else:
        change = None
    return {"recent_average": recent_avg, "previous_average": previous_avg, "change": change}


def score_over_time(db: Session, course_id: Optional[int] = None, topic_id: Optional[int] = None) -> List[Dict[str, Any]]:
    q = (
        db.query(models.Attempt, models.Assessment)
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Attempt.status == "submitted")
    )
    if course_id:
        q = q.filter(models.Assessment.course_id == course_id)
    if topic_id:
        q = q.filter(models.Assessment.topic_id == topic_id)
    q = q.order_by(models.Attempt.submitted_at)
    out = []
    for attempt, assessment in q.all():
        out.append({
            "attempt_id": attempt.id,
            "date": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
            "assessment_title": assessment.title,
            "percentage": attempt.percentage,
            "passed": attempt.passed,
        })
    return out


def mastery_by_topic(db: Session, course_id: int) -> List[Dict[str, Any]]:
    topics = db.query(models.Topic).filter(models.Topic.course_id == course_id).order_by(models.Topic.order).all()
    return [{"topic_id": t.id, "topic_name": t.name, "mastery_score": t.mastery_score,
             "mastery_level": t.mastery_level} for t in topics]


def correct_vs_incorrect(db: Session, course_id: Optional[int] = None) -> Dict[str, int]:
    q = (
        db.query(models.Answer)
        .join(models.Attempt, models.Answer.attempt_id == models.Attempt.id)
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Attempt.status == "submitted")
    )
    if course_id:
        q = q.filter(models.Assessment.course_id == course_id)
    correct = incorrect = partial = 0
    for a in q.all():
        if a.is_correct is True:
            correct += 1
        elif a.is_correct is False:
            incorrect += 1
        else:
            # open-ended: use marks ratio
            if a.marks_available and a.marks_awarded >= a.marks_available:
                correct += 1
            elif a.marks_awarded and a.marks_awarded > 0:
                partial += 1
            else:
                incorrect += 1
    return {"correct": correct, "incorrect": incorrect, "partial": partial}


def attempts_over_time(db: Session, course_id: Optional[int] = None) -> List[Dict[str, Any]]:
    q = (
        db.query(func.date(models.Attempt.submitted_at).label("day"), func.count(models.Attempt.id))
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Attempt.status == "submitted")
    )
    if course_id:
        q = q.filter(models.Assessment.course_id == course_id)
    q = q.group_by("day").order_by("day")
    return [{"date": str(day), "attempts": count} for day, count in q.all() if day]


def revision_completion(db: Session, course_id: Optional[int] = None) -> Dict[str, int]:
    q = db.query(models.RevisionTask)
    if course_id:
        q = q.filter(models.RevisionTask.course_id == course_id)
    out = {"Not Started": 0, "In Progress": 0, "Completed": 0}
    for t in q.all():
        out[t.status] = out.get(t.status, 0) + 1
    return out


def study_streak_days(db: Session) -> int:
    """Consecutive days (ending today or yesterday) with at least one real
    study_activity row. Never fabricated - computed from actual timestamps."""
    dates = (
        db.query(func.date(models.StudyActivity.occurred_at))
        .distinct()
        .order_by(func.date(models.StudyActivity.occurred_at).desc())
        .all()
    )
    day_set = set()
    for (d,) in dates:
        if isinstance(d, str):
            day_set.add(datetime.date.fromisoformat(d))
        elif d:
            day_set.add(d)
    if not day_set:
        return 0
    today = datetime.date.today()
    cursor = today if today in day_set else (today - datetime.timedelta(days=1))
    if cursor not in day_set:
        return 0
    streak = 0
    while cursor in day_set:
        streak += 1
        cursor -= datetime.timedelta(days=1)
    return streak


def log_activity(db: Session, activity_type: str, course_id: Optional[int] = None,
                  topic_id: Optional[int] = None, meta: Optional[dict] = None):
    entry = models.StudyActivity(activity_type=activity_type, course_id=course_id,
                                  topic_id=topic_id, meta=meta or {})
    db.add(entry)
    db.commit()


def dashboard_summary(db: Session) -> Dict[str, Any]:
    active_courses = db.query(models.Course).filter(models.Course.status.in_(["Not Started", "In Progress"])).count()
    lessons_completed = db.query(models.LessonProgress).filter(models.LessonProgress.status == "Completed").count()
    submitted_attempts = db.query(models.Attempt).filter(models.Attempt.status == "submitted").all()
    assessments_taken = len(submitted_attempts)
    average_score = round(sum(a.percentage for a in submitted_attempts) / assessments_taken, 1) if assessments_taken else 0.0
    topics = db.query(models.Topic).all()
    topics_mastered = sum(1 for t in topics if is_topic_mastered(t))
    topics_needing_revision = sum(1 for t in topics if (t.mastery_score or 0) < 60)
    ai_feedback_generated = db.query(models.AILog).filter(
        models.AILog.operation == "generate_feedback", models.AILog.success == True  # noqa: E712
    ).count()

    return {
        "active_courses": active_courses,
        "lessons_completed": lessons_completed,
        "assessments_taken": assessments_taken,
        "average_score": average_score,
        "topics_mastered": topics_mastered,
        "topics_needing_revision": topics_needing_revision,
        "current_study_streak": study_streak_days(db),
        "ai_feedback_generated": ai_feedback_generated,
    }


ACHIEVEMENT_DEFS = {
    "first_assessment": ("First Assessment", "Completed your first assessment attempt."),
    "first_80_score": ("First 80% Score", "Scored 80% or higher on an assessment."),
    "topic_mastered": ("Topic Mastered", "Reached mastery level on a topic."),
    "five_lessons_completed": ("5 Lessons Completed", "Completed 5 lessons."),
}


def check_and_award_achievements(db: Session) -> List[models.Achievement]:
    """Deterministic triggers only - checked against real stored data."""
    existing_codes = {a.code for a in db.query(models.Achievement).all()}
    newly_awarded = []

    def award(code: str):
        if code in existing_codes:
            return
        title, desc = ACHIEVEMENT_DEFS[code]
        ach = models.Achievement(code=code, title=title, description=desc)
        db.add(ach)
        newly_awarded.append(ach)
        existing_codes.add(code)

    submitted = db.query(models.Attempt).filter(models.Attempt.status == "submitted").count()
    if submitted >= 1:
        award("first_assessment")

    high_score = db.query(models.Attempt).filter(models.Attempt.percentage >= 80,
                                                   models.Attempt.status == "submitted").first()
    if high_score:
        award("first_80_score")

    mastered = any(is_topic_mastered(t) for t in db.query(models.Topic).all())
    if mastered:
        award("topic_mastered")

    completed_lessons = db.query(models.LessonProgress).filter(models.LessonProgress.status == "Completed").count()
    if completed_lessons >= 5:
        award("five_lessons_completed")

    if newly_awarded:
        db.commit()
    return newly_awarded
