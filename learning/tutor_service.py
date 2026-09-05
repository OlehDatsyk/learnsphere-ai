"""
Contextual AI tutor service.

Grounding is deliberately narrow (section 44/79 - privacy): only the
current course/topic/lesson and the learner's real weak areas for that
topic are sent, never the learner's full history or unrelated courses.
"""
from __future__ import annotations
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

import models
from ai.router import router, RunResult
from progress.adaptive import detect_weak_objectives


def build_grounding_context(db: Session, course_id: Optional[int], topic_id: Optional[int],
                             lesson_id: Optional[int]) -> Dict[str, Any]:
    context: Dict[str, Any] = {"course": None, "topic": None, "lesson": None, "weak_areas": []}

    if lesson_id:
        lesson = db.query(models.Lesson).get(lesson_id)
        if lesson:
            context["lesson"] = {
                "title": lesson.title,
                "summary": lesson.summary,
                "key_concepts": lesson.key_concepts,
                "important_terms": lesson.important_terms,
            }
            topic_id = topic_id or lesson.topic_id

    if topic_id:
        topic = db.query(models.Topic).get(topic_id)
        if topic:
            context["topic"] = {"name": topic.name, "description": topic.description,
                                 "difficulty": topic.difficulty, "mastery_score": topic.mastery_score,
                                 "mastery_level": topic.mastery_level}
            course_id = course_id or topic.course_id
            context["weak_areas"] = detect_weak_objectives(db, topic_id=topic.id, limit=3)

    if course_id:
        course = db.query(models.Course).get(course_id)
        if course:
            context["course"] = {"name": course.name, "subject": course.subject,
                                  "difficulty": course.difficulty, "learning_goal": course.learning_goal}

    return context


async def tutor_chat(db: Session, message: str, course_id: Optional[int], topic_id: Optional[int],
                      lesson_id: Optional[int], provider_pref: str = "auto") -> tuple[RunResult, Dict[str, Any]]:
    context = build_grounding_context(db, course_id, topic_id, lesson_id)
    run = await router.run(
        db=db, operation="tutor_chat", provider_pref=provider_pref,
        method="explain_concept",
        method_kwargs=dict(message=message, context=context),
    )
    return run, context
