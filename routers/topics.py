from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models, schemas
from database import get_db

router = APIRouter(tags=["topics"])


@router.get("/api/courses/{course_id}/topics", response_model=list[schemas.TopicOut])
def list_topics(course_id: int, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    return db.query(models.Topic).filter(models.Topic.course_id == course_id).order_by(models.Topic.order).all()


@router.post("/api/courses/{course_id}/topics", response_model=schemas.TopicOut, status_code=201)
def create_topic(course_id: int, payload: schemas.TopicCreate, db: Session = Depends(get_db)):
    course = db.get(models.Course, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    if payload.order == 0:
        max_order = db.query(models.Topic).filter(models.Topic.course_id == course_id).count()
        order = max_order
    else:
        order = payload.order
    topic = models.Topic(course_id=course_id, **{**payload.model_dump(), "order": order})
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic


@router.get("/api/topics/{topic_id}", response_model=schemas.TopicOut)
def get_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    return topic


@router.put("/api/topics/{topic_id}", response_model=schemas.TopicOut)
def update_topic(topic_id: int, payload: schemas.TopicUpdate, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(topic, k, v)
    db.commit()
    db.refresh(topic)
    return topic


@router.delete("/api/topics/{topic_id}", status_code=204)
def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = db.get(models.Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    db.delete(topic)
    db.commit()
    return None


@router.post("/api/courses/{course_id}/topics/reorder")
def reorder_topics(course_id: int, order: list[dict], db: Session = Depends(get_db)):
    """Body: [{"id": 3, "order": 0}, {"id": 1, "order": 1}, ...]"""
    id_to_order = {item["id"]: item["order"] for item in order}
    topics = db.query(models.Topic).filter(models.Topic.course_id == course_id).all()
    for t in topics:
        if t.id in id_to_order:
            t.order = id_to_order[t.id]
    db.commit()
    return {"status": "reordered"}
