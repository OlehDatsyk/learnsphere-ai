"""
Deterministic adaptive-difficulty and weak-area detection logic.

AI is never asked "what difficulty should this learner get" or "what are
this learner's weak areas" - both are calculated in Python from real
stored attempt/answer data. AI may only be used afterwards to *generate
content* at the level/objectives that this module decided on.
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc

import models

DIFFICULTY_LADDER = ["Beginner", "Intermediate", "Advanced"]

HARDER_THRESHOLD = 85
MAINTAIN_MIN = 60


def _ladder_index(difficulty: str) -> int:
    try:
        return DIFFICULTY_LADDER.index(difficulty)
    except ValueError:
        return 0


def recommend_next_difficulty(recent_percentages: List[float], current_difficulty: str) -> Dict[str, Any]:
    """Rule (documented, deterministic):
       - last 2 scores >= 85%      -> increase difficulty
       - last 2 scores in 60-84%   -> maintain difficulty
       - most recent score < 60%   -> decrease difficulty + recommend revision
       Fewer than 2 attempts -> maintain and wait for more evidence.
    """
    idx = _ladder_index(current_difficulty)
    if len(recent_percentages) < 1:
        return {"difficulty": current_difficulty, "direction": "maintain",
                "reason": "No prior assessment attempts yet - maintain current difficulty."}

    last_two = recent_percentages[:2]
    most_recent = recent_percentages[0]

    if len(last_two) >= 2 and all(p >= HARDER_THRESHOLD for p in last_two):
        new_idx = min(idx + 1, len(DIFFICULTY_LADDER) - 1)
        changed = new_idx != idx
        return {
            "difficulty": DIFFICULTY_LADDER[new_idx],
            "direction": "increase" if changed else "maintain",
            "reason": f"Last {len(last_two)} scores averaged {sum(last_two)/len(last_two):.0f}% "
                      f"(both >= {HARDER_THRESHOLD}%) - ready for a harder level."
                      if changed else "Already at the highest difficulty level.",
        }

    if most_recent < MAINTAIN_MIN:
        new_idx = max(idx - 1, 0)
        changed = new_idx != idx
        return {
            "difficulty": DIFFICULTY_LADDER[new_idx],
            "direction": "decrease" if changed else "maintain",
            "reason": f"Most recent score was {most_recent:.0f}% (below {MAINTAIN_MIN}%) - "
                      f"recommend revision and a more focused, easier follow-up assessment.",
        }

    return {
        "difficulty": current_difficulty,
        "direction": "maintain",
        "reason": f"Most recent score was {most_recent:.0f}% (within the {MAINTAIN_MIN}-{HARDER_THRESHOLD}% "
                  f"maintain band) - current difficulty remains appropriate.",
    }


def recent_topic_percentages(db: Session, topic_id: int, limit: int = 5) -> List[float]:
    attempts = (
        db.query(models.Attempt)
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Assessment.topic_id == topic_id, models.Attempt.status == "submitted")
        .order_by(desc(models.Attempt.submitted_at))
        .limit(limit)
        .all()
    )
    return [a.percentage for a in attempts]


def detect_weak_objectives(db: Session, course_id: Optional[int] = None,
                            topic_id: Optional[int] = None, limit: int = 5) -> List[Dict[str, Any]]:
    """Ranks lowest-performing learning objectives/topics from real answer
    history. Deterministic aggregation - no AI involved."""
    q = (
        db.query(models.Answer, models.Question, models.Topic)
        .join(models.Question, models.Answer.question_id == models.Question.id)
        .join(models.Topic, models.Question.topic_id == models.Topic.id)
        .join(models.Attempt, models.Answer.attempt_id == models.Attempt.id)
        .join(models.Assessment, models.Attempt.assessment_id == models.Assessment.id)
        .filter(models.Attempt.status == "submitted")
    )
    if course_id:
        q = q.filter(models.Assessment.course_id == course_id)
    if topic_id:
        q = q.filter(models.Topic.id == topic_id)

    rows = q.all()
    buckets: Dict[str, Dict[str, Any]] = {}
    for answer, question, topic in rows:
        objective = question.learning_objective or question.text[:80]
        key = f"{topic.id}::{objective}"
        b = buckets.setdefault(key, {
            "objective": objective, "topic_id": topic.id, "topic_name": topic.name,
            "questions_attempted": 0, "marks_available": 0.0, "marks_earned": 0.0,
        })
        b["questions_attempted"] += 1
        b["marks_available"] += answer.marks_available or 0.0
        b["marks_earned"] += answer.marks_awarded or 0.0

    results = []
    for b in buckets.values():
        pct = (b["marks_earned"] / b["marks_available"] * 100.0) if b["marks_available"] else 0.0
        b["percentage"] = round(pct, 1)
        results.append(b)

    results.sort(key=lambda b: b["percentage"])
    return results[:limit]
