"""
LearnSphere AI - Provider router / fallback orchestration.

Automatic mode tries providers in the configured order (default:
OpenAI -> Claude -> Gemini), retrying a provider a bounded number of times
on transient errors (timeout/network/malformed JSON) before moving to the
next provider. Manual mode pins a single provider and does not fall back
(so "Test Claude" actually tests Claude).

If every provider fails (or none are configured), callers receive a clear
failure result - core deterministic functionality never depends on this
succeeding.
"""
from __future__ import annotations
import time
import dataclasses
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from config import settings
from ai.base import AIProvider, AIProviderError
from ai.openai_provider import OpenAIProvider
from ai.anthropic_provider import AnthropicProvider
from ai.gemini_provider import GeminiProvider
import models


@dataclasses.dataclass
class RunResult:
    success: bool
    result: Any = None
    provider_used: Optional[str] = None
    model_used: Optional[str] = None
    fallback_used: bool = False
    processing_time_ms: int = 0
    attempted: List[str] = dataclasses.field(default_factory=list)
    error_message: Optional[str] = None
    error_category: Optional[str] = None


class AIRouter:
    def __init__(self):
        self._instances: Dict[str, AIProvider] = {}

    def _build(self, name: str) -> AIProvider:
        if name == "openai":
            return OpenAIProvider(settings.OPENAI_API_KEY, settings.OPENAI_MODEL, settings.MAX_AI_RETRIES)
        if name == "anthropic":
            return AnthropicProvider(settings.ANTHROPIC_API_KEY, settings.ANTHROPIC_MODEL, settings.MAX_AI_RETRIES)
        if name == "gemini":
            return GeminiProvider(settings.GEMINI_API_KEY, settings.GEMINI_MODEL, settings.MAX_AI_RETRIES)
        raise ValueError(f"unknown provider {name}")

    def get(self, name: str) -> AIProvider:
        if name not in self._instances:
            self._instances[name] = self._build(name)
        return self._instances[name]

    def all_providers(self) -> List[AIProvider]:
        return [self.get(n) for n in ("openai", "anthropic", "gemini")]

    def resolve_chain(self, provider_pref: str) -> List[str]:
        provider_pref = (provider_pref or "auto").lower()
        if provider_pref in ("openai", "anthropic", "gemini"):
            return [provider_pref]
        return settings.provider_chain()

    def _log(self, db: Optional[Session], provider: str, model: str, operation: str,
              latency_ms: int, success: bool, fallback_used: bool, error_category: Optional[str]):
        if db is None:
            return
        try:
            entry = models.AILog(
                provider=provider, model=model, operation=operation,
                latency_ms=int(latency_ms), success=success,
                fallback_used=fallback_used, error_category=error_category,
            )
            db.add(entry)
            db.commit()
        except Exception:
            db.rollback()

    async def run(self, db: Optional[Session], operation: str, provider_pref: str,
                   method: str, method_kwargs: Dict[str, Any]) -> RunResult:
        chain = self.resolve_chain(provider_pref)
        overall_start = time.perf_counter()
        attempted: List[str] = []
        last_error: Optional[AIProviderError] = None

        if not chain:
            return RunResult(success=False, error_message="No AI provider selected.",
                              error_category="missing_key")

        any_configured = False
        for idx, name in enumerate(chain):
            provider = self.get(name)
            if not provider.is_configured():
                continue
            any_configured = True
            max_attempts = settings.MAX_AI_RETRIES + 1
            for attempt_num in range(max_attempts):
                call_start = time.perf_counter()
                try:
                    method_fn = getattr(provider, method)
                    result = await method_fn(**method_kwargs)
                    latency = (time.perf_counter() - call_start) * 1000
                    attempted.append(name)
                    self._log(db, name, provider.model, operation, latency, True, idx > 0, None)
                    return RunResult(
                        success=True, result=result, provider_used=name, model_used=provider.model,
                        fallback_used=idx > 0, processing_time_ms=int((time.perf_counter() - overall_start) * 1000),
                        attempted=attempted,
                    )
                except AIProviderError as e:
                    latency = (time.perf_counter() - call_start) * 1000
                    last_error = e
                    self._log(db, name, provider.model, operation, latency, False, idx > 0, e.category)
                    retriable = e.category in ("timeout", "network", "malformed_json", "rate_limit")
                    if retriable and attempt_num < max_attempts - 1:
                        continue
                    attempted.append(name)
                    break  # move to next provider in chain

        if not any_configured:
            return RunResult(success=False, error_message="No AI provider is configured.",
                              error_category="missing_key", attempted=attempted)

        return RunResult(
            success=False,
            error_message=str(last_error) if last_error else "All configured AI providers failed.",
            error_category=last_error.category if last_error else "unknown",
            attempted=attempted,
            processing_time_ms=int((time.perf_counter() - overall_start) * 1000),
        )

    async def test_provider(self, name: str) -> RunResult:
        provider = self.get(name)
        if not provider.is_configured():
            return RunResult(success=False, provider_used=name, error_message="Not configured",
                              error_category="missing_key")
        start = time.perf_counter()
        try:
            latency = await provider.ping()
            return RunResult(success=True, provider_used=name, model_used=provider.model,
                              processing_time_ms=int(latency))
        except AIProviderError as e:
            return RunResult(success=False, provider_used=name, model_used=provider.model,
                              error_message=str(e), error_category=e.category,
                              processing_time_ms=int((time.perf_counter() - start) * 1000))


router = AIRouter()
