"""
Report generation. All figures come from calculated data (progress engine,
scoring, mastery). AI is optional and used ONLY to write a short narrative
summary grounded in the already-calculated numbers - it never produces the
numbers themselves, and reports work perfectly with AI unavailable.
"""
from __future__ import annotations
import datetime
import json
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session

import models
from ai.router import router
from learning.course_service import get_course_dashboard
from progress import analytics


async def _ai_narrative(db: Session, context: Dict[str, Any], provider_pref: str = "auto") -> Optional[Dict[str, Any]]:
    run = await router.run(db=db, operation="generate_report", provider_pref=provider_pref,
                            method="generate_report", method_kwargs=dict(context=context))
    if run.success:
        return {"narrative": run.result.model_dump(), "provider_used": run.provider_used,
                "fallback_used": run.fallback_used}
    return {"narrative": None, "error": run.error_message}


async def build_course_progress_report(db: Session, course: models.Course, provider_pref: str = "auto") -> Dict[str, Any]:
    dashboard = get_course_dashboard(db, course)
    mastery = analytics.mastery_by_topic(db, course.id)
    scores = [s["percentage"] for s in analytics.score_over_time(db, course_id=course.id)]
    recent, previous = scores[-3:], scores[-6:-3] if len(scores) >= 6 else []
    trend = analytics.calculate_trend(recent, previous)

    content = {
        "course_name": course.name,
        "generated_at": datetime.datetime.utcnow().isoformat(),
        "progress": dashboard,
        "mastery_by_topic": mastery,
        "trend": trend,
    }
    ai = await _ai_narrative(db, content, provider_pref)
    content["ai_narrative"] = ai
    return content


def build_assessment_report(db: Session, attempt: models.Attempt) -> Dict[str, Any]:
    answers = []
    topic_marks: Dict[str, Dict[str, float]] = {}
    for ans in attempt.answers:
        q = ans.question
        topic_name = q.topic.name if q.topic else "Unknown"
        bucket = topic_marks.setdefault(topic_name, {"earned": 0.0, "available": 0.0})
        bucket["earned"] += ans.marks_awarded
        bucket["available"] += ans.marks_available
        answers.append({
            "question": q.text, "type": q.type, "learner_answer": ans.learner_answer,
            "marks_awarded": ans.marks_awarded, "marks_available": ans.marks_available,
            "is_correct": ans.is_correct, "marking_method": ans.marking_method,
            "ai_feedback": ans.ai_feedback, "topic": topic_name,
        })
    topic_breakdown = [{"topic": k, "percentage": round(v["earned"] / v["available"] * 100, 1) if v["available"] else 0}
                        for k, v in topic_marks.items()]
    return {
        "assessment_title": attempt.assessment.title,
        "date": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
        "score": attempt.marks_earned, "marks_available": attempt.marks_available,
        "percentage": attempt.percentage, "passed": attempt.passed,
        "questions": len(answers),
        "correct_answers": sum(1 for a in answers if a["is_correct"] is True),
        "incorrect_answers": sum(1 for a in answers if a["is_correct"] is False),
        "topic_breakdown": topic_breakdown,
        "answers": answers,
        "ai_feedback": attempt.feedback_json,
    }


def build_topic_mastery_report(db: Session, course: models.Course) -> Dict[str, Any]:
    topics = db.query(models.Topic).filter(models.Topic.course_id == course.id).order_by(models.Topic.order).all()
    rows = []
    for t in topics:
        history = (db.query(models.MasteryRecord)
                   .filter(models.MasteryRecord.topic_id == t.id)
                   .order_by(models.MasteryRecord.calculated_at.desc()).limit(5).all())
        rows.append({
            "topic": t.name, "mastery_score": t.mastery_score, "mastery_level": t.mastery_level,
            "history": [{"score": h.mastery_score, "date": h.calculated_at.isoformat()} for h in history],
        })
    return {"course_name": course.name, "topics": rows}


def build_revision_report(db: Session, course: models.Course) -> Dict[str, Any]:
    tasks = db.query(models.RevisionTask).filter(models.RevisionTask.course_id == course.id).order_by(models.RevisionTask.priority).all()
    completion = analytics.revision_completion(db, course.id)
    return {
        "course_name": course.name,
        "tasks": [{"topic": t.topic_name, "priority": t.priority, "reason": t.reason,
                    "activity": t.activity, "status": t.status,
                    "duration_minutes": t.suggested_duration_minutes} for t in tasks],
        "completion_summary": completion,
    }


async def build_learning_summary_report(db: Session, course: models.Course, provider_pref: str = "auto") -> Dict[str, Any]:
    progress_report = await build_course_progress_report(db, course, provider_pref)
    mastery_report = build_topic_mastery_report(db, course)
    revision_report = build_revision_report(db, course)
    return {
        "course_name": course.name,
        "generated_at": datetime.datetime.utcnow().isoformat(),
        "progress": progress_report,
        "mastery": mastery_report,
        "revision": revision_report,
    }


def save_report(db: Session, report_type: str, course_id: Optional[int], title: str,
                 content: Dict[str, Any]) -> models.Report:
    md = render_markdown(report_type, title, content)
    report = models.Report(report_type=report_type, course_id=course_id, title=title,
                            content_json=content, content_markdown=md)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


# ------------------------------------------------------------- Rendering --
def render_markdown(report_type: str, title: str, content: Dict[str, Any]) -> str:
    lines = [f"# {title}", "", f"_Generated: {datetime.datetime.utcnow().isoformat()}Z_", ""]
    lines.append("```json")
    lines.append(json.dumps(content, indent=2, default=str))
    lines.append("```")
    return "\n".join(lines)


def render_html(report_type: str, title: str, content: Dict[str, Any]) -> str:
    body = json.dumps(content, indent=2, default=str)
    return (
        f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:40px auto;padding:0 20px;"
        "background:#f7f8fb;color:#1a2233}h1{color:#2f3a8f}pre{background:#111827;color:#e5e7eb;"
        "padding:16px;border-radius:8px;overflow-x:auto;white-space:pre-wrap}</style></head><body>"
        f"<h1>{title}</h1><p><em>LearnSphere AI - Generated report</em></p><pre>{body}</pre></body></html>"
    )


def render_txt(title: str, content: Dict[str, Any]) -> str:
    return f"{title}\n{'=' * len(title)}\n\n{json.dumps(content, indent=2, default=str)}"


def render_json(content: Dict[str, Any]) -> str:
    return json.dumps(content, indent=2, default=str)
