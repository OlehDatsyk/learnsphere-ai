"""Anthropic Claude provider - direct httpx call to the Messages REST API."""
import httpx

from ai.base import AIProvider, AIProviderError


class AnthropicProvider(AIProvider):
    name = "anthropic"
    ENDPOINT = "https://api.anthropic.com/v1/messages"
    API_VERSION = "2023-06-01"

    async def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000) -> str:
        if not self.api_key:
            raise AIProviderError("Anthropic API key not configured", "missing_key", self.name)

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": self.API_VERSION,
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": 0.3,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(self.ENDPOINT, headers=headers, json=payload)
        except httpx.TimeoutException as e:
            raise AIProviderError(f"Anthropic request timed out: {e}", "timeout", self.name)
        except httpx.RequestError as e:
            raise AIProviderError(f"Anthropic network error: {e}", "network", self.name)

        if resp.status_code == 401:
            raise AIProviderError("Anthropic API key invalid", "invalid_key", self.name)
        if resp.status_code == 429:
            raise AIProviderError("Anthropic rate limited / quota exhausted", "rate_limit", self.name)
        if resp.status_code == 404:
            raise AIProviderError(f"Anthropic model '{self.model}' not found/unsupported", "unsupported_model", self.name)
        if resp.status_code >= 500:
            raise AIProviderError(f"Anthropic service error ({resp.status_code})", "outage", self.name)
        if resp.status_code >= 400:
            raise AIProviderError(f"Anthropic request error ({resp.status_code}): {resp.text[:300]}", "unknown", self.name)

        try:
            data = resp.json()
            blocks = data.get("content", [])
            text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
            if not text:
                raise KeyError("no text blocks")
            return text
        except (KeyError, ValueError) as e:
            raise AIProviderError(f"unexpected Anthropic response shape: {e}", "malformed_json", self.name)
