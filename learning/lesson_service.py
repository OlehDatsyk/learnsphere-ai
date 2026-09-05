"""AI lesson generation service - builds a Lesson row from validated,
structured AI output (or lets the caller create one manually)."""
from __future__ import annotations
from typing import Optional
from sqlalchemy.orm import Session

import models
from ai.router import router, RunResult


async def generate_lesson(db: Session, topic: models.Topic, difficulty: Optional[str],
                           learning_goals: Optional[str], duration: int,
                           source_material: Optional[str], explanation_mode: str,
                           provider_pref: str = "auto") -> RunResult:
    return await router.run(
        db=db, operation="generate_lesson", provider_pref=provider_pref,
        method="generate_lesson",
        method_kwargs=dict(
            topic_name=topic.name, difficulty=difficulty or topic.difficulty,
            learning_goals=learning_goals or "", duration=duration,
            source_material=source_material or "", explanation_mode=explanation_mode,
        ),
    )


def save_lesson_from_ai(db: Session, topic: models.Topic, ai_lesson, provider_used: str,
                         difficulty: str, duration: int, source_material: str = "") -> models.Lesson:
    lesson = models.Lesson(
        topic_id=topic.id,
        title=ai_lesson.title,
        difficulty=difficulty,
        estimated_duration=duration,
        objectives=ai_lesson.objectives,
        introduction=ai_lesson.introduction,
        key_concepts=ai_lesson.key_concepts,
        detailed_explanation=ai_lesson.detailed_explanation,
        examples=ai_lesson.examples,
        important_terms=ai_lesson.important_terms,
        common_mistakes=ai_lesson.common_mistakes,
        knowledge_check=[kc.model_dump() for kc in ai_lesson.knowledge_check],
        summary=ai_lesson.summary,
        next_steps=ai_lesson.next_steps,
        source_material=source_material or "",
        generated_by_ai=True,
        ai_provider_used=provider_used,
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return lesson


def mark_lesson_complete(db: Session, lesson: models.Lesson) -> models.LessonProgress:
    import datetime
    progress = lesson.progress
    if not progress:
        progress = models.LessonProgress(lesson_id=lesson.id)
        db.add(progress)
    progress.status = "Completed"
    progress.completed_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(progress)
    return progress
