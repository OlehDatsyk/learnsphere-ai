"""
Revision planner.

Priority ranking of weak topics is deterministic (based on real mastery
scores and weak-objective detection). AI is optionally used only to word
the "activity" suggestion and a short study-plan narrative - if AI is
unavailable, a deterministic fallback plan is generated instead so this
feature never hard-depends on AI.
"""
from __future__ import annotations
from typing import List, Dict, Any
from sqlalchemy.orm import Session

import models
from ai.router import router, RunResult
from progress.adaptive import detect_weak_objectives

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _priority_topics(db: Session, course: models.Course) -> List[Dict[str, Any]]:
    topics = db.query(models.Topic).filter(models.Topic.course_id == course.id).order_by(models.Topic.order).all()
    ranked = sorted(topics, key=lambda t: (t.mastery_score or 0))
    out = []
    for i, t in enumerate(ranked):
        if (t.mastery_score or 0) >= 90:
            continue  # already mastered - no revision needed
        weak = detect_weak_objectives(db, topic_id=t.id, limit=2)
        out.append({
            "priority": i + 1,
            "topic_id": t.id,
            "topic_name": t.name,
            "mastery_score": t.mastery_score,
            "mastery_level": t.mastery_level,
            "weak_objectives": [w["objective"] for w in weak],
        })
    return out


def _deterministic_activity(topic_name: str, mastery_score: float) -> str:
    if mastery_score < 40:
        return f"Re-study the '{topic_name}' lesson from the beginning, then attempt the in-lesson knowledge checks."
    if mastery_score < 60:
        return f"Review key concepts for '{topic_name}' and retake a focused practice assessment."
    return f"Skim the '{topic_name}' summary and attempt a short adaptive follow-up assessment."


async def generate_revision_plan(db: Session, course: models.Course, provider_pref: str = "auto",
                                  available_minutes_per_week: int = 180) -> Dict[str, Any]:
    priorities = _priority_topics(db, course)

    ai_meta = {"success": False, "provider_used": None, "fallback_used": False, "error_message": None}
    ai_items_by_topic: Dict[int, Dict[str, Any]] = {}

    if priorities:
        context = {
            "course_name": course.name,
            "target_completion_date": course.target_completion_date,
            "available_minutes_per_week": available_minutes_per_week,
            "weak_topics": priorities,
        }
        run: RunResult = await router.run(
            db=db, operation="generate_revision_plan", provider_pref=provider_pref,
            method="generate_revision_plan", method_kwargs=dict(context=context),
        )
        ai_meta.update({
            "success": run.success, "provider_used": run.provider_used,
            "fallback_used": run.fallback_used, "error_message": run.error_message,
        })
        if run.success:
            for item in run.result.items:
                match = next((p for p in priorities if p["topic_name"].lower() == item.topic.lower()), None)
                if match:
                    ai_items_by_topic[match["topic_id"]] = item.model_dump()

    tasks = []
    for p in priorities:
        ai_item = ai_items_by_topic.get(p["topic_id"])
        if ai_item:
            reason = ai_item.get("reason") or f"Mastery is {p['mastery_score']:.0f}% ({p['mastery_level']})."
            duration = ai_item.get("suggested_duration_minutes") or 20
            activity = ai_item.get("activity") or _deterministic_activity(p["topic_name"], p["mastery_score"])
            generated_by_ai = True
        else:
            reason = f"Mastery is {p['mastery_score']:.0f}% ({p['mastery_level']})."
            if p["weak_objectives"]:
                reason += f" Weak areas: {', '.join(p['weak_objectives'])}."
            duration = 20
            activity = _deterministic_activity(p["topic_name"], p["mastery_score"])
            generated_by_ai = False

        tasks.append(models.RevisionTask(
            course_id=course.id, topic_id=p["topic_id"], priority=p["priority"],
            topic_name=p["topic_name"], reason=reason, suggested_duration_minutes=duration,
            activity=activity, status="Not Started", generated_by_ai=generated_by_ai,
        ))

    for t in tasks:
        db.add(t)
    db.commit()

    return {"tasks": tasks, "ai_meta": ai_meta}


def build_weekly_study_plan(tasks: List[models.RevisionTask], minutes_per_week: int = 180) -> List[Dict[str, Any]]:
    """Deterministic distribution of revision tasks across a 5-day study week."""
    plan = []
    days = WEEKDAYS[:5]
    if not tasks:
        return [{"day": d, "activity": "No revision tasks yet - complete an assessment to generate one.", "duration_minutes": 0} for d in days]
    per_day_budget = max(15, minutes_per_week // len(days))
    idx = 0
    for day in days:
        if idx >= len(tasks):
            plan.append({"day": day, "activity": "Free study / review previous material", "duration_minutes": 0})
            continue
        t = tasks[idx]
        plan.append({
            "day": day,
            "activity": f"{t.topic_name}: {t.activity}",
            "duration_minutes": min(t.suggested_duration_minutes, per_day_budget),
        })
        idx += 1
    return plan
