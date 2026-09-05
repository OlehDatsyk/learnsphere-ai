from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models, schemas
from database import get_db
from learning.lesson_service import generate_lesson, save_lesson_from_ai, mark_lesson_complete
from progress.analytics import log_activity, check_and_award_achievements

router = APIRouter(tags=["lessons"])


def _lesson_out(lesson: models.Lesson) -> dict:
    return {
        "id": lesson.id, "topic_id": lesson.topic_id, "title": lesson.title,
        "difficulty": lesson.difficulty, "estimated_duration": lesson.estimated_duration,
        "objectives": lesson.objectives or [], "introduction": lesson.introduction,
        "key_concepts": lesson.key_concepts or [], "detailed_explanation": lesson.detailed_explanation,
        "examples": lesson.examples or [], "important_terms": lesson.important_terms or [],
        "common_mistakes": lesson.common_mistakes or [], "knowledge_check": lesson.knowledge_check or [],
        "summary": lesson.summary, "next_steps": lesson.next_steps,
        "generated_by_ai": lesson.generated_by_ai, "ai_provider_used": lesson.ai_provider_used,
        "created_at": lesson.created_at,
        "progress_status": lesson.progress.status if lesson.progress else "Not Started",
    }


@router.get("/api/topics/{topic_id}/lessons")
def list_lessons(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    return [_lesson_out(l) for l in topic.lessons]


@router.post("/api/topics/{topic_id}/lessons", status_code=201)
def create_lesson(topic_id: int, payload: schemas.LessonCreate, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    lesson = models.Lesson(topic_id=topic_id, generated_by_ai=False, **payload.model_dump())
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return _lesson_out(lesson)


@router.post("/api/topics/{topic_id}/lessons/generate")
async def generate_lesson_endpoint(topic_id: int, payload: schemas.LessonGenerateRequest, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")

    run = await generate_lesson(
        db, topic, payload.difficulty, payload.learning_goals, payload.estimated_duration,
        payload.source_material, payload.explanation_mode, payload.provider,
    )
    if not run.success:
        raise HTTPException(502, detail={
            "message": "AI lesson generation failed on all attempted providers.",
            "attempted_providers": run.attempted, "error": run.error_message,
            "error_category": run.error_category,
            "hint": "You can still create a lesson manually, or configure an AI provider in Settings.",
        })

    lesson = save_lesson_from_ai(db, topic, run.result, run.provider_used, payload.difficulty or topic.difficulty,
                                  payload.estimated_duration, payload.source_material or "")
    log_activity(db, "lesson_generated", course_id=topic.course_id, topic_id=topic.id)
    return {
        "lesson": _lesson_out(lesson),
        "ai_meta": {"provider_used": run.provider_used, "model_used": run.model_used,
                     "fallback_used": run.fallback_used, "processing_time_ms": run.processing_time_ms,
                     "attempted_providers": run.attempted},
    }


@router.get("/api/lessons/{lesson_id}")
def get_lesson(lesson_id: int, db: Session = Depends(get_db)):
    lesson = db.get(models.Lesson, lesson_id)
    if not lesson:
        raise HTTPException(404, "Lesson not found")
    return _lesson_out(lesson)


@router.post("/api/lessons/{lesson_id}/complete")
def complete_lesson(lesson_id: int, db: Session = Depends(get_db)):
    lesson = db.get(models.Lesson, lesson_id)
    if not lesson:
        raise HTTPException(404, "Lesson not found")
    progress = mark_lesson_complete(db, lesson)
    log_activity(db, "lesson_completed", course_id=lesson.topic.course_id, topic_id=lesson.topic_id)
    check_and_award_achievements(db)
    return {"lesson_id": lesson_id, "status": progress.status, "completed_at": progress.completed_at}
