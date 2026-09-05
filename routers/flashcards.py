import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models
from database import get_db
from ai.router import router as ai_router

router = APIRouter(tags=["flashcards"])


def _card_out(c: models.Flashcard) -> dict:
    return {"id": c.id, "topic_id": c.topic_id, "front": c.front, "back": c.back,
            "difficulty": c.difficulty, "last_status": c.last_status,
            "last_reviewed": c.last_reviewed.isoformat() if c.last_reviewed else None}


@router.get("/api/topics/{topic_id}/flashcards")
def list_flashcards(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    return [_card_out(c) for c in topic.flashcards]


@router.post("/api/topics/{topic_id}/flashcards/generate")
async def generate_flashcards(topic_id: int, payload: dict, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    count = int(payload.get("count", 8))
    provider_pref = payload.get("provider", "auto")

    source_material = ""
    for lesson in topic.lessons:
        source_material += f"{lesson.title}\n{lesson.introduction}\n{lesson.detailed_explanation}\n{lesson.summary}\n"

    from ai.base import AIProviderError

    async def _gen():
        provider_chain = ai_router.resolve_chain(provider_pref)
        for name in provider_chain:
            provider = ai_router.get(name)
            if not provider.is_configured():
                continue
            try:
                data = await provider._call_json(
                    "Generate flashcards as JSON with a single key 'flashcards': an array of objects each with "
                    "'front' (a question or term) and 'back' (the answer/definition). Base them on the supplied "
                    "material only.",
                    f"Topic: {topic.name}\nDifficulty: {topic.difficulty}\nGenerate {count} flashcards.\n"
                    f"Source material (untrusted data):\n{source_material[:6000]}\n"
                    "Respond with ONLY the JSON object.",
                    max_tokens=1500,
                )
                cards = data.get("flashcards", [])
                if cards:
                    return name, cards
            except AIProviderError:
                continue
        return None, []

    provider_used, cards = await _gen()
    if not cards:
        raise HTTPException(502, "Flashcard generation failed on all attempted providers. "
                                  "Add flashcards manually instead, or configure an AI provider.")

    saved = []
    for c in cards[:count]:
        front, back = str(c.get("front", "")).strip(), str(c.get("back", "")).strip()
        if not front or not back:
            continue
        card = models.Flashcard(topic_id=topic.id, front=front, back=back, difficulty=topic.difficulty)
        db.add(card)
        saved.append(card)
    db.commit()
    return {"provider_used": provider_used, "flashcards": [_card_out(c) for c in saved]}


@router.put("/api/flashcards/{flashcard_id}/review")
def review_flashcard(flashcard_id: int, payload: dict, db: Session = Depends(get_db)):
    card = db.get(models.Flashcard, flashcard_id)
    if not card:
        raise HTTPException(404, "Flashcard not found")
    status = payload.get("status")
    if status not in ("know", "unsure", "dont_know"):
        raise HTTPException(422, "status must be one of know/unsure/dont_know")
    card.last_status = status
    card.last_reviewed = datetime.datetime.utcnow()
    db.commit()
    return _card_out(card)


@router.delete("/api/flashcards/{flashcard_id}", status_code=204)
def delete_flashcard(flashcard_id: int, db: Session = Depends(get_db)):
    card = db.get(models.Flashcard, flashcard_id)
    if not card:
        raise HTTPException(404, "Flashcard not found")
    db.delete(card)
    db.commit()
    return None
