"""OpenAI (GPT) provider implementation."""

from __future__ import annotations

import httpx

from reviewbot.config import ProviderConfig
from reviewbot.providers import BaseProvider


class OpenAIProvider(BaseProvider):
    """OpenAI ChatCompletion API provider."""

    DEFAULT_URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        if not config.api_key:
            raise ValueError(
                "OpenAI API key required. Set it with:\n"
                "  reviewbot config set provider openai --api-key YOUR_KEY\n"
                "  or set OPENAI_API_KEY environment variable"
            )
        self.base_url = config.base_url or self.DEFAULT_URL

    async def review(self, system_prompt: str, user_prompt: str) -> str:
        return await self._call(system_prompt, user_prompt)

    async def explain(self, system_prompt: str, user_prompt: str) -> str:
        return await self._call(system_prompt, user_prompt)

    async def _call(self, system_prompt: str, user_prompt: str) -> str:
        """Make an API call to the OpenAI chat completions endpoint."""
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.config.default_model,
            "max_tokens": 4096,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(self.base_url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

        choices = data.get("choices", [])
        if choices:
            return choices[0].get("message", {}).get("content", "")
        return ""
