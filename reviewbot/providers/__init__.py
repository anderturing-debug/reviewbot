"""AI provider abstraction layer.

Supports Anthropic, OpenAI, and Ollama (local) as review backends.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from reviewbot.config import ProviderConfig


class Severity(str, Enum):
    """Review comment severity levels."""

    CRITICAL = "critical"
    WARNING = "warning"
    SUGGESTION = "suggestion"
    NITPICK = "nitpick"


@dataclass
class ReviewComment:
    """A single review comment from the AI."""

    file: str
    line: int
    severity: Severity
    comment: str
    suggestion: str = ""
    end_line: int | None = None

    @property
    def severity_emoji(self) -> str:
        return {
            Severity.CRITICAL: "🔴",
            Severity.WARNING: "🟡",
            Severity.SUGGESTION: "🔵",
            Severity.NITPICK: "⚪",
        }[self.severity]


@dataclass
class ReviewResult:
    """Complete review result from an AI provider."""

    comments: list[ReviewComment]
    summary: str = ""
    model: str = ""
    tokens_used: int = 0


class BaseProvider(ABC):
    """Abstract base class for AI providers."""

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config

    @abstractmethod
    async def review(self, system_prompt: str, user_prompt: str) -> str:
        """Send a review request and return the raw response."""
        ...

    @abstractmethod
    async def explain(self, system_prompt: str, user_prompt: str) -> str:
        """Send an explain request and return the raw response."""
        ...

    @property
    def model_name(self) -> str:
        return self.config.default_model


def get_provider(config: ProviderConfig) -> BaseProvider:
    """Factory function to get the appropriate provider."""
    from reviewbot.providers.anthropic import AnthropicProvider
    from reviewbot.providers.ollama import OllamaProvider
    from reviewbot.providers.openai import OpenAIProvider

    providers: dict[str, type[BaseProvider]] = {
        "anthropic": AnthropicProvider,
        "openai": OpenAIProvider,
        "ollama": OllamaProvider,
    }

    provider_cls = providers.get(config.name)
    if provider_cls is None:
        raise ValueError(
            f"Unknown provider: {config.name}. "
            f"Supported: {', '.join(providers.keys())}"
        )

    return provider_cls(config)
