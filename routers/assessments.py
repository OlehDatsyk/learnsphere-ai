import random
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models, schemas
from database import get_db
from config import settings
from assessments.generator import generate_and_save_questions
from progress.analytics import log_activity

router = APIRouter(tags=["assessments"])


def _build_assessment_questions(db: Session, assessment: models.Assessment, question_ids: list[int],
                                 randomize_questions: bool, randomize_options: bool):
    questions = [db.get(models.Question, qid) for qid in question_ids]
    questions = [q for q in questions if q is not None]
    order_list = list(range(len(questions)))
    if randomize_questions:
        random.shuffle(order_list)

    for position, idx in enumerate(order_list):
        q = questions[idx]
        shuffled = None
        if q.type == "mcq" and q.options:
            opts = list(q.options)
            display_keys = [o["key"] for o in opts]
            if randomize_options:
                shuffled_texts = opts[:]
                random.shuffle(shuffled_texts)
            else:
                shuffled_texts = opts
            shuffled = [
                {"display_key": display_keys[i], "text": shuffled_texts[i]["text"],
                 "original_key": shuffled_texts[i]["key"]}
                for i in range(len(shuffled_texts))
            ]
        aq = models.AssessmentQuestion(assessment_id=assessment.id, question_id=q.id,
                                        order=position, shuffled_options=shuffled)
        db.add(aq)
    db.commit()


def _assessment_public(assessment: models.Assessment) -> dict:
    questions = []
    for aq in sorted(assessment.assessment_questions, key=lambda x: x.order):
        q = aq.question
        options = []
        if q.type == "mcq":
            if aq.shuffled_options:
                options = [{"key": o["display_key"], "text": o["text"]} for o in aq.shuffled_options]
            else:
                options = q.options or []
        questions.append({
            "id": q.id, "assessment_question_id": aq.id, "type": q.type, "text": q.text,
            "difficulty": q.difficulty, "marks_available": q.marks_available,
            "options": options, "learning_objective": q.learning_objective,
        })
    return {
        "id": assessment.id, "course_id": assessment.course_id, "topic_id": assessment.topic_id,
        "title": assessment.title, "description": assessment.description, "difficulty": assessment.difficulty,
        "question_count": len(questions), "time_limit_minutes": assessment.time_limit_minutes,
        "pass_threshold_percent": assessment.pass_threshold_percent,
        "is_adaptive_followup": assessment.is_adaptive_followup,
        "focus_objectives": assessment.focus_objectives or [], "source": assessment.source,
        "created_at": assessment.created_at, "questions": questions,
    }


@router.get("/api/courses/{course_id}/assessments")
def list_assessments(course_id: int, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    items = db.query(models.Assessment).filter(models.Assessment.course_id == course_id).order_by(models.Assessment.created_at.desc()).all()
    return [{"id": a.id, "title": a.title, "topic_id": a.topic_id, "difficulty": a.difficulty,
             "question_count": len(a.assessment_questions), "source": a.source,
             "is_adaptive_followup": a.is_adaptive_followup, "created_at": a.created_at} for a in items]


@router.post("/api/courses/{course_id}/assessments", status_code=201)
def create_assessment(course_id: int, payload: schemas.AssessmentCreate, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    if not payload.question_ids:
        raise HTTPException(400, "An assessment must include at least one question.")

    assessment = models.Assessment(
        course_id=course_id, topic_id=payload.topic_id, title=payload.title,
        description=payload.description, difficulty=payload.difficulty,
        question_count=len(payload.question_ids), time_limit_minutes=payload.time_limit_minutes,
        pass_threshold_percent=payload.pass_threshold_percent or settings.PASS_THRESHOLD_PERCENT,
        source="manual",
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    _build_assessment_questions(db, assessment, payload.question_ids, True, True)
    db.refresh(assessment)
    return _assessment_public(assessment)


@router.post("/api/topics/{topic_id}/assessments/generate")
async def generate_assessment(topic_id: int, payload: schemas.AssessmentGenerateRequest, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")

    num_needed = payload.num_questions or settings.DEFAULT_QUIZ_SIZE
    existing = [q for q in topic.questions if q.type in payload.question_types]
    ai_summary = {"success": False, "provider_used": None, "fallback_used": False, "error_message": None,
                  "rejected": [], "duplicates_skipped": []}

    if len(existing) < num_needed:
        source_material = ""
        if payload.lesson_id:
            lesson = db.get(models.Lesson, payload.lesson_id)
            if lesson:
                source_material = f"{lesson.introduction}\n{lesson.detailed_explanation}\n{lesson.summary}"
        summary = await generate_and_save_questions(
            db, topic, num_needed - len(existing), payload.question_types,
            payload.difficulty, source_material, payload.provider,
        )
        ai_summary.update(summary["ai_meta"])
        ai_summary["rejected"] = summary["rejected"]
        ai_summary["duplicates_skipped"] = summary["duplicates_skipped"]
        db.refresh(topic)
        existing = [q for q in topic.questions if q.type in payload.question_types]

    if not existing:
        raise HTTPException(422, detail={
            "message": "No questions are available for this topic yet and AI question generation failed.",
            "ai_error": ai_summary.get("error_message"),
            "hint": "Add questions manually in the Question Bank, or configure an AI provider.",
        })

    random.shuffle(existing)
    selected = existing[:num_needed]

    assessment = models.Assessment(
        course_id=topic.course_id, topic_id=topic.id,
        title=payload.title or f"{topic.name} Assessment",
        difficulty=payload.difficulty or topic.difficulty,
        question_count=len(selected), time_limit_minutes=payload.time_limit_minutes,
        pass_threshold_percent=settings.PASS_THRESHOLD_PERCENT, source="ai",
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    _build_assessment_questions(db, assessment, [q.id for q in selected], True, True)
    db.refresh(assessment)
    log_activity(db, "assessment_generated", course_id=topic.course_id, topic_id=topic.id)

    return {"assessment": _assessment_public(assessment), "ai_meta": ai_summary}


@router.get("/api/assessments/{assessment_id}")
def get_assessment(assessment_id: int, db: Session = Depends(get_db)):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(404, "Assessment not found")
    if not assessment.assessment_questions:
        raise HTTPException(422, "This assessment has no questions and cannot be taken.")
    return _assessment_public(assessment)
