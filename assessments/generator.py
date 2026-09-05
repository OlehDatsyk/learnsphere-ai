"""
AI-assisted question generation, with mandatory validation and duplicate
detection before anything is written to the question bank (question_bank
requirement + quality review, section 58/59).
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

import models
from ai.router import router, RunResult
from assessments.validation import validate_question_dict, is_duplicate, normalize_text, QuestionValidationError


def _coerce_question(raw: Dict[str, Any], topic_difficulty: str) -> Dict[str, Any]:
    q = dict(raw)
    q.setdefault("difficulty", topic_difficulty)
    q.setdefault("marks_available", 1.0)
    if q.get("type") == "mcq":
        opts = q.get("options") or []
        norm_opts = []
        for i, o in enumerate(opts):
            key = str(o.get("key") or chr(65 + i)).strip().upper()[:1]
            norm_opts.append({"key": key, "text": str(o.get("text", "")).strip()})
        q["options"] = norm_opts
        q["correct_option"] = str(q.get("correct_option", "")).strip().upper()[:1]
    if q.get("type") == "true_false":
        ca = q.get("correct_answer")
        if isinstance(ca, str):
            ca = ca.strip().lower() in ("true", "yes", "1")
        q["correct_answer"] = bool(ca)
    return q


async def generate_and_save_questions(
    db: Session, topic: models.Topic, num_questions: int, question_types: List[str],
    difficulty: Optional[str], source_material: str, provider_pref: str = "auto",
) -> Dict[str, Any]:
    """Calls the AI router, validates + de-duplicates results, saves valid
    questions to the question bank. Returns a summary including any AI
    routing metadata and any rejected items (for transparency)."""

    existing_texts = [q.normalized_text or q.text for q in topic.questions]

    run: RunResult = await router.run(
        db=db, operation="generate_questions", provider_pref=provider_pref,
        method="generate_questions",
        method_kwargs=dict(
            topic_name=topic.name, difficulty=difficulty or topic.difficulty,
            num_questions=num_questions, question_types=question_types,
            source_material=source_material or "", avoid_texts=existing_texts,
        ),
    )

    result_summary = {
        "ai_meta": {
            "success": run.success,
            "provider_used": run.provider_used,
            "model_used": run.model_used,
            "fallback_used": run.fallback_used,
            "processing_time_ms": run.processing_time_ms,
            "error_message": run.error_message,
        },
        "saved_question_ids": [],
        "rejected": [],
        "duplicates_skipped": [],
    }

    if not run.success:
        return result_summary

    raw_questions: List[Dict[str, Any]] = run.result
    saved = []
    for raw in raw_questions:
        try:
            q = _coerce_question(raw, difficulty or topic.difficulty)
            validate_question_dict(q if q.get("type") != "true_false" else {**q, "correct_answer": q.get("correct_answer")})
        except QuestionValidationError as e:
            result_summary["rejected"].append({"text": raw.get("text", ""), "reason": str(e)})
            continue

        dup = is_duplicate(q.get("text", ""), existing_texts + [s.get("text", "") for s in saved])
        if dup:
            result_summary["duplicates_skipped"].append(q.get("text", ""))
            continue

        question = models.Question(
            topic_id=topic.id,
            type=q["type"],
            text=q["text"].strip(),
            difficulty=q.get("difficulty", topic.difficulty),
            marks_available=float(q.get("marks_available", 1.0)),
            options=q.get("options", []),
            correct_option=q.get("correct_option"),
            correct_answer_bool=q.get("correct_answer") if q["type"] == "true_false" else None,
            accepted_answers=q.get("accepted_answers", []),
            rubric=q.get("rubric", []),
            expected_concepts=q.get("expected_concepts", []),
            explanation=q.get("explanation", ""),
            learning_objective=q.get("learning_objective", ""),
            source="ai",
            normalized_text=normalize_text(q["text"]),
        )
        if q["type"] == "open_response" and q.get("rubric"):
            question.marks_available = sum(float(c.get("marks", 0)) for c in q["rubric"])
        db.add(question)
        saved.append(q)

    db.commit()
    for q in saved:
        pass
    db.flush()
    # re-query for ids
    result_summary["saved_question_ids"] = [
        qid for qid, in db.query(models.Question.id)
        .filter(models.Question.topic_id == topic.id, models.Question.source == "ai")
        .order_by(models.Question.id.desc()).limit(len(saved)).all()
    ]
    return result_summary
