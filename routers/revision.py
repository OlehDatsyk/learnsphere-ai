from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models, schemas
from database import get_db
from revision.planner import generate_revision_plan, build_weekly_study_plan
from progress.analytics import log_activity, check_and_award_achievements

router = APIRouter(tags=["revision"])


def _task_out(t: models.RevisionTask) -> dict:
    return {
        "id": t.id, "course_id": t.course_id, "topic_id": t.topic_id, "priority": t.priority,
        "topic_name": t.topic_name, "reason": t.reason,
        "suggested_duration_minutes": t.suggested_duration_minutes, "activity": t.activity,
        "status": t.status, "generated_by_ai": t.generated_by_ai, "created_at": t.created_at,
    }


@router.get("/api/courses/{course_id}/revision")
def get_revision(course_id: int, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    tasks = (db.query(models.RevisionTask).filter(models.RevisionTask.course_id == course_id)
             .order_by(models.RevisionTask.priority).all())
    return [_task_out(t) for t in tasks]


@router.post("/api/courses/{course_id}/revision/generate")
async def generate_revision(course_id: int, payload: schemas.RevisionGenerateRequest, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    result = await generate_revision_plan(db, course, payload.provider, payload.available_study_minutes_per_week)
    log_activity(db, "revision_plan_generated", course_id=course_id)
    return {"tasks": [_task_out(t) for t in result["tasks"]], "ai_meta": result["ai_meta"]}


@router.put("/api/revision/{task_id}")
def update_revision_task(task_id: int, payload: schemas.RevisionTaskUpdate, db: Session = Depends(get_db)):
    task = db.get(models.RevisionTask, task_id)
    if not task:
        raise HTTPException(404, "Revision task not found")
    if payload.status not in ("Not Started", "In Progress", "Completed"):
        raise HTTPException(422, "Invalid status")
    task.status = payload.status
    if payload.status == "Completed":
        import datetime
        task.completed_at = datetime.datetime.utcnow()
        log_activity(db, "revision_completed", course_id=task.course_id, topic_id=task.topic_id)
    db.commit()
    check_and_award_achievements(db)
    return _task_out(task)


@router.get("/api/courses/{course_id}/study-plan")
def study_plan(course_id: int, minutes_per_week: int = 180, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    tasks = (db.query(models.RevisionTask)
             .filter(models.RevisionTask.course_id == course_id, models.RevisionTask.status != "Completed")
             .order_by(models.RevisionTask.priority).all())
    return build_weekly_study_plan(tasks, minutes_per_week)
