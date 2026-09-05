"""Course-level dashboard aggregation - combines real stored data from the
progress engine. No numbers are invented here."""
from __future__ import annotations
from typing import Dict, Any
from sqlalchemy.orm import Session

import models
from progress import adaptive


def get_course_dashboard(db: Session, course: models.Course) -> Dict[str, Any]:
    topics = db.query(models.Topic).filter(models.Topic.course_id == course.id).order_by(models.Topic.order).all()
    total_topics = len(topics)
    completed_topics = [t for t in topics if t.status == "Completed"]

    attempts = (
        db.query(models.Attempt)
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Assessment.course_id == course.id, models.Attempt.status == "submitted")
        .order_by(models.Attempt.submitted_at.desc())
        .all()
    )
    average_score = round(sum(a.percentage for a in attempts) / len(attempts), 1) if attempts else 0.0
    overall_mastery = round(sum(t.mastery_score or 0 for t in topics) / total_topics, 1) if total_topics else 0.0

    current_topic = next((t for t in topics if t.status != "Completed"), topics[0] if topics else None)

    weak_areas = adaptive.detect_weak_objectives(db, course_id=course.id, limit=5)

    # deterministic "next recommended activity"
    next_activity = "Create your first topic to get started."
    if topics:
        not_started = [t for t in topics if t.status == "Not Started"]
        low_mastery = [t for t in topics if (t.mastery_score or 0) < 60 and t.status != "Not Started"]
        if not_started:
            next_activity = f"Start the topic '{not_started[0].name}'."
        elif low_mastery:
            next_activity = f"Revise '{low_mastery[0].name}' - current mastery {low_mastery[0].mastery_score:.0f}%."
        elif current_topic and (current_topic.mastery_score or 0) < 90:
            recent = adaptive.recent_topic_percentages(db, current_topic.id, limit=2)
            rec = adaptive.recommend_next_difficulty(recent, current_topic.difficulty)
            next_activity = f"Take a{'n' if rec['difficulty'][0] in 'AEIOU' else ''} {rec['difficulty']}-level assessment on '{current_topic.name}'."
        else:
            next_activity = "Great progress - review your revision plan or explore a new topic."

    recent_assessments = [{
        "attempt_id": a.id, "assessment_id": a.assessment_id, "percentage": a.percentage,
        "passed": a.passed, "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
    } for a in attempts[:5]]

    return {
        "course_id": course.id,
        "course_progress_percent": round(len(completed_topics) / total_topics * 100.0, 1) if total_topics else 0.0,
        "topics_total": total_topics,
        "topics_completed": len(completed_topics),
        "current_topic": {"id": current_topic.id, "name": current_topic.name} if current_topic else None,
        "average_score": average_score,
        "overall_mastery": overall_mastery,
        "next_recommended_activity": next_activity,
        "recent_assessments": recent_assessments,
        "weak_areas": weak_areas,
    }
