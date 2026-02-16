"""Ollama (local) provider implementation.

Run AI reviews completely locally — no API keys, no costs.
Requires Ollama running at http://localhost:11434.
"""

from __future__ import annotations

import httpx

from reviewbot.config import ProviderConfig
from reviewbot.providers import BaseProvider


class OllamaProvider(BaseProvider):
    """Ollama local LLM provider."""

    DEFAULT_URL = "http://localhost:11434/api/chat"

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self.base_url = config.base_url or self.DEFAULT_URL

    async def review(self, system_prompt: str, user_prompt: str) -> str:
        return await self._call(system_prompt, user_prompt)

    async def explain(self, system_prompt: str, user_prompt: str) -> str:
        return await self._call(system_prompt, user_prompt)

    async def _call(self, system_prompt: str, user_prompt: str) -> str:
        """Make an API call to the local Ollama instance."""
        payload = {
            "model": self.config.default_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(self.base_url, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.ConnectError:
            raise ConnectionError(
                "Cannot connect to Ollama. Make sure it's running:\n"
                "  ollama serve\n"
                "  ollama pull llama3.1"
            )

        message = data.get("message", {})
        return message.get("content", "")
