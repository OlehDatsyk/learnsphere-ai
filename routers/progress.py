from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models
from database import get_db
from progress import analytics
from progress.mastery import calculate_topic_mastery

router = APIRouter(tags=["progress"])


@router.get("/api/courses/{course_id}/progress")
def course_progress(course_id: int, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    scores = [s["percentage"] for s in analytics.score_over_time(db, course_id=course_id)]
    recent, previous = scores[-3:], (scores[-6:-3] if len(scores) >= 6 else [])
    return {
        "course_id": course_id,
        "score_over_time": analytics.score_over_time(db, course_id=course_id),
        "mastery_by_topic": analytics.mastery_by_topic(db, course_id),
        "correct_vs_incorrect": analytics.correct_vs_incorrect(db, course_id),
        "attempts_over_time": analytics.attempts_over_time(db, course_id),
        "revision_completion": analytics.revision_completion(db, course_id),
        "trend": analytics.calculate_trend(recent, previous),
    }


@router.get("/api/topics/{topic_id}/mastery")
def topic_mastery(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    calc = calculate_topic_mastery(db, topic)
    history = (db.query(models.MasteryRecord)
               .filter(models.MasteryRecord.topic_id == topic_id)
               .order_by(models.MasteryRecord.calculated_at.desc()).limit(10).all())
    return {
        "topic_id": topic_id, "topic_name": topic.name,
        "current_score": topic.mastery_score, "current_level": topic.mastery_level,
        "live_calculation": calc,
        "history": [{"score": h.mastery_score, "level": h.level, "change": h.change,
                     "calculated_at": h.calculated_at.isoformat()} for h in history],
    }


@router.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return analytics.dashboard_summary(db)


@router.get("/api/achievements")
def achievements(db: Session = Depends(get_db)):
    items = db.query(models.Achievement).order_by(models.Achievement.achieved_at.desc()).all()
    return [{"code": a.code, "title": a.title, "description": a.description,
             "achieved_at": a.achieved_at.isoformat()} for a in items]
