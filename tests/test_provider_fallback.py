"""
Section 105 - Provider fallback test. Simulates: OpenAI key invalid,
Anthropic key valid -> Automatic mode should fail over to Anthropic and
report fallback_used=True, provider_used="anthropic".
"""
import asyncio
import pytest

import config
from ai.router import AIRouter
from ai.base import AIProviderError
import ai.openai_provider as op
import ai.anthropic_provider as ap
import ai.gemini_provider as gp


async def _failing_complete(self, system_prompt, user_prompt, max_tokens=2000):
    raise AIProviderError("invalid API key", "invalid_key", self.name)


async def _working_complete(self, system_prompt, user_prompt, max_tokens=2000):
    return '{"summary": "This is a fine summary."}'


def test_fallback_to_second_provider(monkeypatch):
    monkeypatch.setattr(config.settings, "OPENAI_API_KEY", "sk-broken")
    monkeypatch.setattr(config.settings, "ANTHROPIC_API_KEY", "sk-good")
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config.settings, "MAX_AI_RETRIES", 0)

    monkeypatch.setattr(op.OpenAIProvider, "complete", _failing_complete)
    monkeypatch.setattr(ap.AnthropicProvider, "complete", _working_complete)

    router = AIRouter()
    result = asyncio.run(router.run(None, "test_op", "auto", "generate_summary",
                                     {"text": "hello world", "max_words": 20}))

    assert result.success is True
    assert result.provider_used == "anthropic"
    assert result.fallback_used is True
    assert "anthropic" in result.attempted
    assert "openai" in result.attempted


def test_all_providers_fail_returns_controlled_error(monkeypatch):
    monkeypatch.setattr(config.settings, "OPENAI_API_KEY", "sk-broken")
    monkeypatch.setattr(config.settings, "ANTHROPIC_API_KEY", "sk-broken")
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "sk-broken")
    monkeypatch.setattr(config.settings, "MAX_AI_RETRIES", 0)

    monkeypatch.setattr(op.OpenAIProvider, "complete", _failing_complete)
    monkeypatch.setattr(ap.AnthropicProvider, "complete", _failing_complete)
    monkeypatch.setattr(gp.GeminiProvider, "complete", _failing_complete)

    router = AIRouter()
    result = asyncio.run(router.run(None, "test_op", "auto", "generate_summary",
                                     {"text": "hello world", "max_words": 20}))

    assert result.success is False
    assert result.error_category == "invalid_key"


def test_no_provider_configured_returns_controlled_error(monkeypatch):
    monkeypatch.setattr(config.settings, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config.settings, "ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "")

    router = AIRouter()
    result = asyncio.run(router.run(None, "test_op", "auto", "generate_summary",
                                     {"text": "hello world", "max_words": 20}))

    assert result.success is False
    assert result.error_category == "missing_key"


def test_manual_provider_selection_does_not_fall_back(monkeypatch):
    """Manually pinning a provider should not silently fall back to another."""
    monkeypatch.setattr(config.settings, "OPENAI_API_KEY", "sk-broken")
    monkeypatch.setattr(config.settings, "ANTHROPIC_API_KEY", "sk-good")
    monkeypatch.setattr(config.settings, "MAX_AI_RETRIES", 0)

    monkeypatch.setattr(op.OpenAIProvider, "complete", _failing_complete)
    monkeypatch.setattr(ap.AnthropicProvider, "complete", _working_complete)

    router = AIRouter()
    result = asyncio.run(router.run(None, "test_op", "openai", "generate_summary",
                                     {"text": "hello world", "max_words": 20}))
    assert result.success is False
    assert result.attempted == ["openai"]


def test_malformed_json_retried_before_failing(monkeypatch):
    calls = {"count": 0}

    async def flaky_complete(self, system_prompt, user_prompt, max_tokens=2000):
        calls["count"] += 1
        return "not valid json at all"

    monkeypatch.setattr(config.settings, "OPENAI_API_KEY", "sk-good")
    monkeypatch.setattr(config.settings, "ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(config.settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config.settings, "MAX_AI_RETRIES", 2)
    monkeypatch.setattr(op.OpenAIProvider, "complete", flaky_complete)

    router = AIRouter()
    result = asyncio.run(router.run(None, "test_op", "auto", "generate_summary",
                                     {"text": "hello world", "max_words": 20}))
    assert result.success is False
    assert result.error_category == "malformed_json"
    assert calls["count"] == 3  # initial attempt + 2 retries
