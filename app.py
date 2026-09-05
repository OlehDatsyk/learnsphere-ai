"""
LearnSphere AI - Adaptive AI Learning, Assessment & Progress Intelligence Platform
Entry point. Run with:
    uvicorn app:app --host 127.0.0.1 --port 8000 --reload      (local)
    uvicorn app:app --host 0.0.0.0 --port $PORT                (Render)

Built by Oleh Datsyk
"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import init_db, SessionLocal
import seed

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("learnsphere")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed.seed_demo_course(db)
    except Exception as e:  # never prevent startup because of demo seeding
        logger.warning(f"Demo course seeding skipped: {e}")
        db.rollback()
    finally:
        db.close()

    if not settings.any_ai_configured():
        logger.warning(
            "No AI provider API keys are configured. LearnSphere AI will start normally - "
            "courses, topics, stored lessons, deterministic assessments and progress tracking "
            "all work without AI. AI-powered features (lesson generation, question generation, "
            "open-response marking, feedback, tutor, revision narrative) will show a controlled "
            "'No AI provider configured' message until keys are added to .env."
        )
    else:
        configured = [k for k, v in settings.configured_providers().items() if v]
        logger.info(f"AI providers configured: {', '.join(configured)}")

    yield  # application runs here


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_SUBTITLE,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error on {request.method} {request.url.path}: {exc}")
    return JSONResponse(status_code=500, content={
        "detail": "An unexpected server error occurred. This has been logged.",
        "path": str(request.url.path),
    })


@app.get("/api/health")
def health():
    """No AI dependency - reflects application/database liveness only."""
    return {"status": "healthy", "application": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/api/config")
def get_config():
    """Non-secret, informational configuration for the frontend Settings page."""
    return {
        "app_name": settings.APP_NAME,
        "app_subtitle": settings.APP_SUBTITLE,
        "version": settings.APP_VERSION,
        "pass_threshold_percent": settings.PASS_THRESHOLD_PERCENT,
        "mastery_threshold_percent": settings.MASTERY_THRESHOLD_PERCENT,
        "default_quiz_size": settings.DEFAULT_QUIZ_SIZE,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "ai_configured": settings.any_ai_configured(),
    }


@app.get("/")
def root(request: Request):
    return templates.TemplateResponse(request, "index.html", {
        "app_name": settings.APP_NAME, "app_subtitle": settings.APP_SUBTITLE,
    })


# ---- Routers -------------------------------------------------------------
from routers import courses, topics, lessons, questions, assessments, attempts
from routers import progress, revision, tutor, reports, ai, flashcards

app.include_router(courses.router)
app.include_router(topics.router)
app.include_router(lessons.router)
app.include_router(questions.router)
app.include_router(assessments.router)
app.include_router(attempts.router)
app.include_router(progress.router)
app.include_router(revision.router)
app.include_router(tutor.router)
app.include_router(reports.router)
app.include_router(ai.router)
app.include_router(flashcards.router)
