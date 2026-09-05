from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import schemas
from database import get_db
from learning.tutor_service import tutor_chat

router = APIRouter(tags=["tutor"])


@router.post("/api/tutor/chat", response_model=schemas.TutorChatResponse)
async def chat(payload: schemas.TutorChatRequest, db: Session = Depends(get_db)):
    run, context = await tutor_chat(db, payload.message, payload.course_id, payload.topic_id,
                                     payload.lesson_id, payload.provider)
    if not run.success:
        raise HTTPException(502, detail={
            "message": "The AI Tutor is currently unavailable on all attempted providers.",
            "error": run.error_message, "attempted_providers": run.attempted,
            "hint": "Configure an AI provider in Settings, or try again shortly.",
        })
    reply_text = run.result.reply
    if run.result.uncertain:
        reply_text += "\n\n(Note: the tutor is not fully certain about part of this answer given the available context.)"
    return {
        "reply": reply_text, "provider_used": run.provider_used, "model_used": run.model_used,
        "fallback_used": run.fallback_used, "grounded_on": context,
    }
