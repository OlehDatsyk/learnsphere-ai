"""OpenAI provider - implemented with a direct httpx call to the Chat
Completions REST API (no heavyweight SDK dependency, keeps the deployment
lightweight per project requirements)."""
import httpx

from ai.base import AIProvider, AIProviderError


class OpenAIProvider(AIProvider):
    name = "openai"
    ENDPOINT = "https://api.openai.com/v1/chat/completions"

    async def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000) -> str:
        if not self.api_key:
            raise AIProviderError("OpenAI API key not configured", "missing_key", self.name)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(self.ENDPOINT, headers=headers, json=payload)
        except httpx.TimeoutException as e:
            raise AIProviderError(f"OpenAI request timed out: {e}", "timeout", self.name)
        except httpx.RequestError as e:
            raise AIProviderError(f"OpenAI network error: {e}", "network", self.name)

        if resp.status_code == 401:
            raise AIProviderError("OpenAI API key invalid", "invalid_key", self.name)
        if resp.status_code == 429:
            body = resp.text.lower()
            category = "quota_exhausted" if "quota" in body else "rate_limit"
            raise AIProviderError("OpenAI rate limited / quota exhausted", category, self.name)
        if resp.status_code == 404:
            raise AIProviderError(f"OpenAI model '{self.model}' not found/unsupported", "unsupported_model", self.name)
        if resp.status_code >= 500:
            raise AIProviderError(f"OpenAI service error ({resp.status_code})", "outage", self.name)
        if resp.status_code >= 400:
            raise AIProviderError(f"OpenAI request error ({resp.status_code}): {resp.text[:300]}", "unknown", self.name)

        try:
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as e:
            raise AIProviderError(f"unexpected OpenAI response shape: {e}", "malformed_json", self.name)
