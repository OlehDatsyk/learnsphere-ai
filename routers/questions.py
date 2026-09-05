from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models
from database import get_db
from assessments.validation import validate_question_dict, QuestionValidationError, normalize_text

router = APIRouter(tags=["questions"])


def _question_out(q: models.Question) -> dict:
    return {
        "id": q.id, "topic_id": q.topic_id, "type": q.type, "text": q.text,
        "difficulty": q.difficulty, "marks_available": q.marks_available,
        "options": q.options or [], "correct_option": q.correct_option,
        "correct_answer_bool": q.correct_answer_bool, "accepted_answers": q.accepted_answers or [],
        "rubric": q.rubric or [], "expected_concepts": q.expected_concepts or [],
        "explanation": q.explanation, "learning_objective": q.learning_objective,
        "source": q.source, "created_at": q.created_at,
    }


@router.get("/api/topics/{topic_id}/questions")
def list_questions(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    return [_question_out(q) for q in topic.questions]


@router.post("/api/topics/{topic_id}/questions", status_code=201)
def create_question(topic_id: int, payload: dict, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    try:
        validate_question_dict(payload)
    except QuestionValidationError as e:
        raise HTTPException(422, f"Invalid question: {e}")

    q = models.Question(
        topic_id=topic_id, type=payload["type"], text=payload["text"].strip(),
        difficulty=payload.get("difficulty", topic.difficulty),
        marks_available=float(payload.get("marks_available", 1.0)),
        options=payload.get("options", []), correct_option=payload.get("correct_option"),
        correct_answer_bool=payload.get("correct_answer"),
        accepted_answers=payload.get("accepted_answers", []),
        rubric=payload.get("rubric", []), expected_concepts=payload.get("expected_concepts", []),
        explanation=payload.get("explanation", ""), learning_objective=payload.get("learning_objective", ""),
        source="manual", normalized_text=normalize_text(payload["text"]),
    )
    if q.type == "open_response" and q.rubric:
        q.marks_available = sum(float(c.get("marks", 0)) for c in q.rubric)
    db.add(q)
    db.commit()
    db.refresh(q)
    return _question_out(q)


@router.put("/api/questions/{question_id}")
def update_question(question_id: int, payload: dict, db: Session = Depends(get_db)):
    q = db.get(models.Question, question_id)
    if not q:
        raise HTTPException(404, "Question not found")
    merged = {**_question_out(q), **payload}
    try:
        validate_question_dict(merged if merged.get("type") != "true_false"
                                else {**merged, "correct_answer": merged.get("correct_answer_bool")})
    except QuestionValidationError as e:
        raise HTTPException(422, f"Invalid question: {e}")
    for field in ("text", "difficulty", "marks_available", "options", "correct_option",
                  "correct_answer_bool", "accepted_answers", "rubric", "expected_concepts",
                  "explanation", "learning_objective"):
        if field in payload:
            setattr(q, field, payload[field])
    if "text" in payload:
        q.normalized_text = normalize_text(payload["text"])
    db.commit()
    db.refresh(q)
    return _question_out(q)


@router.delete("/api/questions/{question_id}", status_code=204)
def delete_question(question_id: int, db: Session = Depends(get_db)):
    q = db.get(models.Question, question_id)
    if not q:
        raise HTTPException(404, "Question not found")
    db.delete(q)
    db.commit()
    return None
