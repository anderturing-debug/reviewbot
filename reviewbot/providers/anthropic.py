"""Anthropic (Claude) provider implementation."""

from __future__ import annotations

import httpx

from reviewbot.config import ProviderConfig
from reviewbot.providers import BaseProvider


class AnthropicProvider(BaseProvider):
    """Anthropic Claude API provider."""

    API_URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        if not config.api_key:
            raise ValueError(
                "Anthropic API key required. Set it with:\n"
                "  reviewbot config set provider anthropic --api-key YOUR_KEY\n"
                "  or set ANTHROPIC_API_KEY environment variable"
            )

    async def review(self, system_prompt: str, user_prompt: str) -> str:
        """Send a review request to Claude."""
        return await self._call(system_prompt, user_prompt)

    async def explain(self, system_prompt: str, user_prompt: str) -> str:
        """Send an explain request to Claude."""
        return await self._call(system_prompt, user_prompt)

    async def _call(self, system_prompt: str, user_prompt: str) -> str:
        """Make an API call to the Anthropic messages endpoint."""
        headers = {
            "x-api-key": self.config.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        payload = {
            "model": self.config.default_model,
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": [
                {"role": "user", "content": user_prompt},
            ],
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(self.API_URL, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

        # Extract text from response
        content = data.get("content", [])
        if content and isinstance(content, list):
            return content[0].get("text", "")
        return ""
