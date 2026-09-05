import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models, schemas
from database import get_db
from assessments import marking, scoring
from ai.router import router as ai_router
from progress.mastery import update_topic_mastery
from progress.adaptive import recommend_next_difficulty, recent_topic_percentages
from progress.analytics import log_activity, check_and_award_achievements

router = APIRouter(tags=["attempts"])

AI_CONFIDENCE_REVIEW_THRESHOLD = 0.5


@router.post("/api/assessments/{assessment_id}/start", response_model=schemas.AttemptOut, status_code=201)
def start_attempt(assessment_id: int, db: Session = Depends(get_db)):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(404, "Assessment not found")
    if not assessment.assessment_questions:
        raise HTTPException(422, "This assessment has no questions.")
    marks_available = sum(aq.question.marks_available for aq in assessment.assessment_questions)
    attempt = models.Attempt(assessment_id=assessment_id, status="in_progress", marks_available=marks_available)
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


@router.get("/api/attempts/{attempt_id}", response_model=schemas.AttemptResultOut)
def get_attempt(attempt_id: int, db: Session = Depends(get_db)):
    attempt = db.get(models.Attempt, attempt_id)
    if not attempt:
        raise HTTPException(404, "Attempt not found")
    return _attempt_result(db, attempt)


def _attempt_result(db: Session, attempt: models.Attempt) -> dict:
    answers_out = []
    for ans in attempt.answers:
        q = ans.question
        correct_display = None
        if q.type == "mcq":
            correct_display = q.correct_option
        elif q.type == "true_false":
            correct_display = str(bool(q.correct_answer_bool))
        elif q.type in ("short_answer", "fill_blank"):
            correct_display = ", ".join(q.accepted_answers or [])
        answers_out.append({
            "answer_id": ans.id, "question_id": q.id, "question_text": q.text, "question_type": q.type,
            "learner_answer": ans.learner_answer, "correct_answer": correct_display,
            "marks_awarded": ans.marks_awarded, "marks_available": ans.marks_available,
            "is_correct": ans.is_correct, "marking_method": ans.marking_method,
            "ai_feedback": ans.ai_feedback, "ai_confidence": ans.ai_confidence,
            "ai_criteria": ans.ai_criteria, "ai_strengths": ans.ai_strengths,
            "ai_missing_points": ans.ai_missing_points, "ai_provider_used": ans.ai_provider_used,
            "review_status": ans.review_status, "explanation": q.explanation, "topic_id": q.topic_id,
        })
    return {
        "id": attempt.id, "assessment_id": attempt.assessment_id, "marks_earned": attempt.marks_earned,
        "marks_available": attempt.marks_available, "percentage": attempt.percentage, "passed": attempt.passed,
        "provider_used": attempt.provider_used, "fallback_used": attempt.fallback_used,
        "processing_time_ms": attempt.processing_time_ms, "started_at": attempt.started_at,
        "submitted_at": attempt.submitted_at, "answers": answers_out,
        "mastery_changes": (attempt.feedback_json or {}).get("mastery_changes", []) if attempt.feedback_json else [],
        "feedback": (attempt.feedback_json or {}).get("feedback") if attempt.feedback_json else None,
    }


@router.post("/api/attempts/{attempt_id}/submit", response_model=schemas.AttemptResultOut)
async def submit_attempt(attempt_id: int, payload: schemas.AttemptSubmitRequest, db: Session = Depends(get_db)):
    attempt = db.get(models.Attempt, attempt_id)
    if not attempt:
        raise HTTPException(404, "Attempt not found")
    if attempt.status == "submitted":
        raise HTTPException(400, "This attempt has already been submitted.")

    assessment = attempt.assessment
    answers_by_qid = {a.question_id: a for a in payload.answers}

    marks_pairs = []
    ai_providers_used = set()
    any_fallback = False
    evidence_for_feedback = []
    touched_topic_ids = set()

    for aq in sorted(assessment.assessment_questions, key=lambda x: x.order):
        q = aq.question
        touched_topic_ids.add(q.topic_id)
        submitted = answers_by_qid.get(q.id)
        learner_answer = submitted.answer if submitted else ""

        if q.type == "open_response":
            run = await ai_router.run(
                db=db, operation="mark_open_response", provider_pref=payload.provider,
                method="mark_open_response",
                method_kwargs=dict(question_text=q.text, rubric=q.rubric or [],
                                    expected_concepts=q.expected_concepts or [],
                                    max_marks=q.marks_available, student_response=learner_answer),
            )
            if run.success:
                ai_result = run.result
                awarded = marking.clamp_ai_marks(ai_result.awarded_marks, q.marks_available)
                review_status = "needs_review" if ai_result.confidence < AI_CONFIDENCE_REVIEW_THRESHOLD else "ai_marked"
                answer = models.Answer(
                    attempt_id=attempt.id, question_id=q.id, learner_answer=learner_answer,
                    marks_awarded=awarded, marks_available=q.marks_available, is_correct=None,
                    marking_method="ai", ai_feedback=ai_result.feedback, ai_confidence=ai_result.confidence,
                    ai_criteria=ai_result.criteria, ai_strengths=ai_result.strengths,
                    ai_missing_points=ai_result.missing_points, ai_provider_used=run.provider_used,
                    review_status=review_status,
                )
                ai_providers_used.add(run.provider_used)
                any_fallback = any_fallback or run.fallback_used
            else:
                answer = models.Answer(
                    attempt_id=attempt.id, question_id=q.id, learner_answer=learner_answer,
                    marks_awarded=0.0, marks_available=q.marks_available, is_correct=None,
                    marking_method="manual",
                    ai_feedback=f"AI marking unavailable ({run.error_message}). Marked 0 pending manual review - "
                                f"no score was invented.",
                    review_status="needs_review",
                )
        else:
            shuffled = aq.shuffled_options
            result = marking.mark_deterministic(q, learner_answer, shuffled)
            answer = models.Answer(
                attempt_id=attempt.id, question_id=q.id, learner_answer=learner_answer,
                marks_awarded=result.marks_awarded, marks_available=result.marks_available,
                is_correct=result.is_correct, marking_method="deterministic",
                ai_feedback=result.note, review_status="reviewed",
            )

        db.add(answer)
        marks_pairs.append((answer.marks_awarded, answer.marks_available))
        evidence_for_feedback.append({
            "topic": q.topic.name, "question": q.text, "question_type": q.type,
            "learner_answer": learner_answer, "marks_awarded": answer.marks_awarded,
            "marks_available": answer.marks_available, "is_correct": answer.is_correct,
        })

    marks_earned, marks_available = scoring.totals_from_answers(marks_pairs)
    percentage = scoring.calculate_percentage(marks_earned, marks_available)
    passed = scoring.has_passed(percentage, assessment.pass_threshold_percent)

    attempt.status = "submitted"
    attempt.submitted_at = datetime.datetime.utcnow()
    attempt.marks_earned = marks_earned
    attempt.marks_available = marks_available
    attempt.percentage = percentage
    attempt.passed = passed
    attempt.provider_used = ", ".join(sorted(ai_providers_used)) if ai_providers_used else None
    attempt.fallback_used = any_fallback
    db.commit()
    db.refresh(attempt)

    # --- Update mastery for every topic touched (deterministic) ---
    mastery_changes = []
    for topic_id in touched_topic_ids:
        topic = db.get(models.Topic, topic_id)
        if topic:
            record = update_topic_mastery(db, topic)
            mastery_changes.append({
                "topic_id": topic.id, "topic_name": topic.name,
                "previous_score": record.previous_score, "new_score": record.mastery_score,
                "change": record.change, "level": record.level,
            })

    # --- Adaptive recommendation (deterministic) ---
    adaptive_recs = []
    for topic_id in touched_topic_ids:
        topic = db.get(models.Topic, topic_id)
        recent = recent_topic_percentages(db, topic_id, limit=2)
        rec = recommend_next_difficulty(recent, topic.difficulty if topic else assessment.difficulty)
        adaptive_recs.append({"topic_id": topic_id, "topic_name": topic.name if topic else "", **rec})

    # --- AI personalised feedback (grounded ONLY in this attempt's evidence) ---
    feedback_payload = None
    feedback_meta = {"success": False}
    try:
        run = await ai_router.run(
            db=db, operation="generate_feedback", provider_pref=payload.provider,
            method="generate_feedback",
            method_kwargs=dict(evidence={"assessment": assessment.title, "score_percentage": percentage,
                                          "passed": passed, "answers": evidence_for_feedback}),
        )
        feedback_meta = {"success": run.success, "provider_used": run.provider_used,
                          "fallback_used": run.fallback_used, "error_message": run.error_message}
        if run.success:
            feedback_payload = run.result.model_dump()
    except Exception as e:  # never let feedback generation break the submitted result
        feedback_meta = {"success": False, "error_message": str(e)}

    attempt.feedback_json = {
        "feedback": feedback_payload, "feedback_meta": feedback_meta,
        "mastery_changes": mastery_changes, "adaptive_recommendations": adaptive_recs,
    }
    db.commit()

    log_activity(db, "assessment_submitted", course_id=assessment.course_id,
                 topic_id=assessment.topic_id, meta={"percentage": percentage})
    check_and_award_achievements(db)

    return _attempt_result(db, attempt)


@router.post("/api/attempts/{attempt_id}/answers/{answer_id}/remark")
async def remark_answer(attempt_id: int, answer_id: int, payload: schemas.RemarkRequest, db: Session = Depends(get_db)):
    answer = db.get(models.Answer, answer_id)
    if not answer or answer.attempt_id != attempt_id:
        raise HTTPException(404, "Answer not found")
    q = answer.question
    if q.type != "open_response":
        raise HTTPException(400, "Re-marking with AI only applies to open-response questions.")

    run = await ai_router.run(
        db=db, operation="mark_open_response", provider_pref=payload.provider,
        method="mark_open_response",
        method_kwargs=dict(question_text=q.text, rubric=q.rubric or [], expected_concepts=q.expected_concepts or [],
                            max_marks=q.marks_available, student_response=answer.learner_answer),
    )
    if not run.success:
        raise HTTPException(502, detail={"message": "Re-marking failed on all attempted providers.",
                                          "error": run.error_message, "attempted": run.attempted})

    history = list(answer.remark_history or [])
    history.append({
        "marks_awarded": answer.marks_awarded, "feedback": answer.ai_feedback,
        "confidence": answer.ai_confidence, "provider_used": answer.ai_provider_used,
        "recorded_at": datetime.datetime.utcnow().isoformat(),
    })
    answer.remark_history = history

    ai_result = run.result
    awarded = marking.clamp_ai_marks(ai_result.awarded_marks, q.marks_available)
    answer.marks_awarded = awarded
    answer.ai_feedback = ai_result.feedback
    answer.ai_confidence = ai_result.confidence
    answer.ai_criteria = ai_result.criteria
    answer.ai_strengths = ai_result.strengths
    answer.ai_missing_points = ai_result.missing_points
    answer.ai_provider_used = run.provider_used
    answer.review_status = "needs_review" if ai_result.confidence < AI_CONFIDENCE_REVIEW_THRESHOLD else "ai_marked"
    db.commit()

    # Recompute attempt totals from all answers
    attempt = answer.attempt
    marks_pairs = [(a.marks_awarded, a.marks_available) for a in attempt.answers]
    marks_earned, marks_available = scoring.totals_from_answers(marks_pairs)
    attempt.marks_earned = marks_earned
    attempt.percentage = scoring.calculate_percentage(marks_earned, marks_available)
    attempt.passed = scoring.has_passed(attempt.percentage, attempt.assessment.pass_threshold_percent)
    db.commit()

    topic = q.topic
    if topic:
        update_topic_mastery(db, topic)

    return {
        "answer_id": answer.id, "new_marks_awarded": answer.marks_awarded, "max_marks": q.marks_available,
        "previous_marking_history": history, "ai_feedback": answer.ai_feedback,
        "confidence": answer.ai_confidence, "provider_used": run.provider_used, "fallback_used": run.fallback_used,
        "attempt_marks_earned": attempt.marks_earned, "attempt_percentage": attempt.percentage,
    }


@router.put("/api/answers/{answer_id}/review-status")
def set_review_status(answer_id: int, payload: dict, db: Session = Depends(get_db)):
    answer = db.get(models.Answer, answer_id)
    if not answer:
        raise HTTPException(404, "Answer not found")
    status = payload.get("status")
    if status not in ("ai_marked", "needs_review", "reviewed"):
        raise HTTPException(422, "Invalid review status")
    answer.review_status = status
    db.commit()
    return {"answer_id": answer.id, "review_status": answer.review_status}
