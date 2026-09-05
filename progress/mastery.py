"""
Deterministic topic mastery algorithm.

Mastery is NEVER a single quiz result and is NEVER asked of an AI model.
It is a documented, weighted combination of real stored data:

    55% - Recent Assessment Average   (up to the last 5 attempts on
                                        assessments belonging to this topic)
    20% - Lesson Completion Rate      (completed lessons / total lessons)
    15% - Knowledge Check Engagement  (completed lessons that included a
                                        knowledge check / total completed
                                        lessons - proxy for active recall)
    10% - Evidence Confidence         (min(1, attempts / 3) - mastery is
                                        discounted when there is not yet
                                        enough assessment evidence)

The weights and the recent-attempt window are intentionally simple and
documented here (not hidden inside a black box) so the number is
explainable to a user.

Mastery LEVEL bands (0-100) are fixed and descriptive:
    0-39   Needs Significant Revision
    40-59  Developing
    60-79  Competent
    80-89  Strong
    90-100 Mastered

Separately, MASTERY_THRESHOLD_PERCENT (env var, default 80) is the
configurable cut-off used elsewhere in the app (e.g. the "Topics Mastered"
dashboard count) to decide whether a topic counts as mastered for
reporting purposes - it does not change the descriptive level bands above.
"""
from __future__ import annotations
from typing import Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc

import models
from config import settings

RECENT_ATTEMPTS_WINDOW = 5
EVIDENCE_ATTEMPTS_TARGET = 3

WEIGHT_RECENT_AVERAGE = 0.55
WEIGHT_LESSON_COMPLETION = 0.20
WEIGHT_KNOWLEDGE_CHECK = 0.15
WEIGHT_EVIDENCE_CONFIDENCE = 0.10


def level_for_score(score: float) -> str:
    if score >= 90:
        return "Mastered"
    if score >= 80:
        return "Strong"
    if score >= 60:
        return "Competent"
    if score >= 40:
        return "Developing"
    return "Needs Significant Revision"


def _topic_attempts(db: Session, topic_id: int):
    return (
        db.query(models.Attempt)
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Assessment.topic_id == topic_id, models.Attempt.status == "submitted")
        .order_by(desc(models.Attempt.submitted_at))
        .limit(RECENT_ATTEMPTS_WINDOW)
        .all()
    )


def calculate_topic_mastery(db: Session, topic: models.Topic) -> Dict[str, Any]:
    attempts = _topic_attempts(db, topic.id)
    if attempts:
        recent_avg = sum(a.percentage for a in attempts) / len(attempts)
    else:
        recent_avg = 0.0

    lessons = topic.lessons
    total_lessons = len(lessons)
    completed_lessons = [l for l in lessons if l.progress and l.progress.status == "Completed"]
    lesson_completion_rate = (len(completed_lessons) / total_lessons * 100.0) if total_lessons else 0.0

    if completed_lessons:
        with_kc = [l for l in completed_lessons if l.knowledge_check]
        kc_rate = (len(with_kc) / len(completed_lessons)) * 100.0
    else:
        kc_rate = 0.0

    evidence_confidence = min(1.0, len(attempts) / EVIDENCE_ATTEMPTS_TARGET) * 100.0

    score = (
        recent_avg * WEIGHT_RECENT_AVERAGE
        + lesson_completion_rate * WEIGHT_LESSON_COMPLETION
        + kc_rate * WEIGHT_KNOWLEDGE_CHECK
        + evidence_confidence * WEIGHT_EVIDENCE_CONFIDENCE
    )
    score = round(max(0.0, min(100.0, score)), 1)

    components = {
        "recent_assessment_average": round(recent_avg, 1),
        "recent_attempts_considered": len(attempts),
        "lesson_completion_rate": round(lesson_completion_rate, 1),
        "lessons_completed": len(completed_lessons),
        "lessons_total": total_lessons,
        "knowledge_check_engagement": round(kc_rate, 1),
        "evidence_confidence": round(evidence_confidence, 1),
        "weights": {
            "recent_assessment_average": WEIGHT_RECENT_AVERAGE,
            "lesson_completion_rate": WEIGHT_LESSON_COMPLETION,
            "knowledge_check_engagement": WEIGHT_KNOWLEDGE_CHECK,
            "evidence_confidence": WEIGHT_EVIDENCE_CONFIDENCE,
        },
    }
    return {"score": score, "level": level_for_score(score), "components": components}


def update_topic_mastery(db: Session, topic: models.Topic) -> models.MasteryRecord:
    previous_score = topic.mastery_score or 0.0
    calc = calculate_topic_mastery(db, topic)

    record = models.MasteryRecord(
        topic_id=topic.id,
        mastery_score=calc["score"],
        level=calc["level"],
        previous_score=previous_score,
        change=round(calc["score"] - previous_score, 1),
        components=calc["components"],
    )
    db.add(record)

    topic.mastery_score = calc["score"]
    topic.mastery_level = calc["level"]
    db.add(topic)
    db.commit()
    db.refresh(record)
    return record


def is_topic_mastered(topic: models.Topic) -> bool:
    return (topic.mastery_score or 0.0) >= settings.MASTERY_THRESHOLD_PERCENT
