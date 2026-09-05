from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import models
from database import get_db
from config import settings
from ai.router import router as ai_router

router = APIRouter(prefix="/api/ai", tags=["ai"])

MODELS = {"openai": settings.OPENAI_MODEL, "anthropic": settings.ANTHROPIC_MODEL, "gemini": settings.GEMINI_MODEL}
DISPLAY_NAMES = {"openai": "OpenAI", "anthropic": "Anthropic Claude", "gemini": "Google Gemini"}


@router.get("/providers")
def list_providers():
    cfg = settings.configured_providers()
    return [
        {"name": name, "display_name": DISPLAY_NAMES[name], "configured": cfg[name], "model": MODELS[name]}
        for name in ("openai", "anthropic", "gemini")
    ]


@router.post("/test/{provider}")
async def test_provider(provider: str):
    if provider not in ("openai", "anthropic", "gemini"):
        raise HTTPException(404, "Unknown provider")
    result = await ai_router.test_provider(provider)
    return {
        "provider": provider, "display_name": DISPLAY_NAMES[provider], "configured": settings.configured_providers()[provider],
        "available": result.success, "latency_ms": result.processing_time_ms,
        "error": result.error_message, "model": MODELS[provider],
    }


@router.post("/test-all")
async def test_all():
    out = []
    for provider in ("openai", "anthropic", "gemini"):
        result = await ai_router.test_provider(provider)
        out.append({
            "provider": provider, "display_name": DISPLAY_NAMES[provider],
            "configured": settings.configured_providers()[provider],
            "available": result.success, "latency_ms": result.processing_time_ms,
            "error": result.error_message, "model": MODELS[provider],
        })
    return out


@router.get("/logs")
def ai_logs(limit: int = 50, db: Session = Depends(get_db)):
    items = db.query(models.AILog).order_by(models.AILog.timestamp.desc()).limit(limit).all()
    return [{"provider": l.provider, "model": l.model, "operation": l.operation,
             "timestamp": l.timestamp.isoformat(), "latency_ms": l.latency_ms, "success": l.success,
             "fallback_used": l.fallback_used, "error_category": l.error_category} for l in items]


@router.get("/routing")
def get_routing(db: Session = Depends(get_db)):
    rows = db.query(models.SettingRecord).filter(models.SettingRecord.key.like("provider_pref_%")).all()
    return {r.key.replace("provider_pref_", ""): r.value for r in rows}


@router.post("/routing")
def set_routing(payload: dict, db: Session = Depends(get_db)):
    for operation, provider in payload.items():
        if provider not in ("auto", "openai", "anthropic", "gemini"):
            continue
        key = f"provider_pref_{operation}"
        rec = db.query(models.SettingRecord).filter(models.SettingRecord.key == key).first()
        if rec:
            rec.value = provider
        else:
            db.add(models.SettingRecord(key=key, value=provider))
    db.commit()
    return get_routing(db)
