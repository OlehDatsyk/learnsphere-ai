from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse, HTMLResponse
from sqlalchemy.orm import Session

import models, schemas
from database import get_db
from reports import report_service as rs

router = APIRouter(tags=["reports"])


@router.post("/api/reports/generate")
async def generate_report(payload: schemas.ReportGenerateRequest, db: Session = Depends(get_db)):
    rtype = payload.report_type
    title = None
    content = None

    if rtype == "course_progress":
        course = db.get(models.Course, payload.course_id) if payload.course_id else None
        if not course:
            raise HTTPException(404, "Course not found")
        content = await rs.build_course_progress_report(db, course)
        title = f"Course Progress Report - {course.name}"

    elif rtype == "assessment":
        attempt = db.get(models.Attempt, payload.assessment_id) if payload.assessment_id else None
        if not attempt or attempt.status != "submitted":
            raise HTTPException(404, "Submitted attempt not found (pass assessment_id = attempt id)")
        content = rs.build_assessment_report(db, attempt)
        title = f"Assessment Report - {content['assessment_title']}"

    elif rtype == "topic_mastery":
        course = db.get(models.Course, payload.course_id) if payload.course_id else None
        if not course:
            raise HTTPException(404, "Course not found")
        content = rs.build_topic_mastery_report(db, course)
        title = f"Topic Mastery Report - {course.name}"

    elif rtype == "revision":
        course = db.get(models.Course, payload.course_id) if payload.course_id else None
        if not course:
            raise HTTPException(404, "Course not found")
        content = rs.build_revision_report(db, course)
        title = f"Revision Report - {course.name}"

    elif rtype == "learning_summary":
        course = db.get(models.Course, payload.course_id) if payload.course_id else None
        if not course:
            raise HTTPException(404, "Course not found")
        content = await rs.build_learning_summary_report(db, course)
        title = f"Learning Summary - {course.name}"

    else:
        raise HTTPException(422, f"Unknown report_type: {rtype}")

    report = rs.save_report(db, rtype, payload.course_id, title, content)

    if payload.format == "markdown":
        return PlainTextResponse(rs.render_markdown(rtype, title, content), media_type="text/markdown")
    if payload.format == "html":
        return HTMLResponse(rs.render_html(rtype, title, content))
    if payload.format == "txt":
        return PlainTextResponse(rs.render_txt(title, content))
    return {"id": report.id, "report_type": rtype, "title": title, "content_json": content,
            "generated_at": report.generated_at}


@router.get("/api/reports")
def list_reports(db: Session = Depends(get_db)):
    items = db.query(models.Report).order_by(models.Report.generated_at.desc()).all()
    return [{"id": r.id, "report_type": r.report_type, "course_id": r.course_id,
             "title": r.title, "generated_at": r.generated_at} for r in items]


@router.get("/api/reports/{report_id}")
def get_report(report_id: int, db: Session = Depends(get_db)):
    r = db.get(models.Report, report_id)
    if not r:
        raise HTTPException(404, "Report not found")
    return {"id": r.id, "report_type": r.report_type, "course_id": r.course_id, "title": r.title,
            "content_json": r.content_json, "generated_at": r.generated_at}


@router.get("/api/reports/{report_id}/export")
def export_report(report_id: int, format: str = "json", db: Session = Depends(get_db)):
    r = db.get(models.Report, report_id)
    if not r:
        raise HTTPException(404, "Report not found")
    if format == "markdown":
        return PlainTextResponse(rs.render_markdown(r.report_type, r.title, r.content_json), media_type="text/markdown")
    if format == "html":
        return HTMLResponse(rs.render_html(r.report_type, r.title, r.content_json))
    if format == "txt":
        return PlainTextResponse(rs.render_txt(r.title, r.content_json))
    return PlainTextResponse(rs.render_json(r.content_json), media_type="application/json")
