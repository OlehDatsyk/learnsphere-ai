"""
LearnSphere AI - Configuration
Loads settings from environment variables (.env). All AI keys are optional -
the application must start and remain functional without them.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def _bool(val: str, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _int(val: str, default: int) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


class Settings:
    APP_NAME = "LearnSphere AI"
    APP_VERSION = "1.0.0"
    APP_SUBTITLE = "Adaptive AI Learning, Assessment & Progress Intelligence Platform"

    # --- AI provider keys / models ---
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-20241022").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash").strip()

    PRIMARY_AI_PROVIDER = os.getenv("PRIMARY_AI_PROVIDER", "openai").strip().lower()
    FALLBACK_AI_PROVIDER = os.getenv("FALLBACK_AI_PROVIDER", "anthropic").strip().lower()
    SECONDARY_FALLBACK_AI_PROVIDER = os.getenv(
        "SECONDARY_FALLBACK_AI_PROVIDER", "gemini"
    ).strip().lower()

    # --- Database ---
    DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

    # --- App behaviour ---
    MAX_UPLOAD_SIZE_MB = _int(os.getenv("MAX_UPLOAD_SIZE_MB"), 10)
    MAX_AI_RETRIES = _int(os.getenv("MAX_AI_RETRIES"), 2)
    DEFAULT_QUIZ_SIZE = _int(os.getenv("DEFAULT_QUIZ_SIZE"), 10)
    PASS_THRESHOLD_PERCENT = _int(os.getenv("PASS_THRESHOLD_PERCENT"), 60)
    MASTERY_THRESHOLD_PERCENT = _int(os.getenv("MASTERY_THRESHOLD_PERCENT"), 80)

    PORT = _int(os.getenv("PORT"), 8000)

    def provider_chain(self):
        """Ordered, de-duplicated list of provider names to try in Automatic mode."""
        chain = [self.PRIMARY_AI_PROVIDER, self.FALLBACK_AI_PROVIDER, self.SECONDARY_FALLBACK_AI_PROVIDER]
        seen = []
        for p in chain:
            if p and p not in seen and p in ("openai", "anthropic", "gemini"):
                seen.append(p)
        return seen

    def configured_providers(self):
        cfg = {
            "openai": bool(self.OPENAI_API_KEY),
            "anthropic": bool(self.ANTHROPIC_API_KEY),
            "gemini": bool(self.GEMINI_API_KEY),
        }
        return cfg

    def any_ai_configured(self):
        return any(self.configured_providers().values())


settings = Settings()
