"""Google Gemini provider - direct httpx call to the generateContent REST API."""
import httpx

from ai.base import AIProvider, AIProviderError


class GeminiProvider(AIProvider):
    name = "gemini"
    BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    async def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000) -> str:
        if not self.api_key:
            raise AIProviderError("Gemini API key not configured", "missing_key", self.name)

        url = f"{self.BASE}/{self.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": max_tokens,
                "response_mime_type": "application/json",
            },
        }
        headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as e:
            raise AIProviderError(f"Gemini request timed out: {e}", "timeout", self.name)
        except httpx.RequestError as e:
            raise AIProviderError(f"Gemini network error: {e}", "network", self.name)

        if resp.status_code in (401, 403):
            raise AIProviderError("Gemini API key invalid or unauthorized", "invalid_key", self.name)
        if resp.status_code == 429:
            raise AIProviderError("Gemini rate limited / quota exhausted", "rate_limit", self.name)
        if resp.status_code == 404:
            raise AIProviderError(f"Gemini model '{self.model}' not found/unsupported", "unsupported_model", self.name)
        if resp.status_code >= 500:
            raise AIProviderError(f"Gemini service error ({resp.status_code})", "outage", self.name)
        if resp.status_code >= 400:
            raise AIProviderError(f"Gemini request error ({resp.status_code}): {resp.text[:300]}", "unknown", self.name)

        try:
            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                block_reason = data.get("promptFeedback", {}).get("blockReason")
                raise AIProviderError(f"Gemini returned no candidates (blockReason={block_reason})", "malformed_json", self.name)
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
            if not text:
                raise KeyError("no text parts")
            return text
        except AIProviderError:
            raise
        except (KeyError, ValueError) as e:
            raise AIProviderError(f"unexpected Gemini response shape: {e}", "malformed_json", self.name)
