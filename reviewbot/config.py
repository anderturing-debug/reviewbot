"""Configuration management for reviewbot.

Handles provider settings, API keys, custom review rules, and project-level config.
Config is stored in ~/.config/reviewbot/config.yaml and .reviewbot.yaml (project-level).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


CONFIG_DIR = Path.home() / ".config" / "reviewbot"
GLOBAL_CONFIG_PATH = CONFIG_DIR / "config.yaml"
PROJECT_CONFIG_NAME = ".reviewbot.yaml"


@dataclass
class ProviderConfig:
    """Configuration for an AI provider."""

    name: str
    api_key: str = ""
    model: str = ""
    base_url: str = ""

    @property
    def default_model(self) -> str:
        """Return the default model for this provider."""
        defaults: dict[str, str] = {
            "anthropic": "claude-sonnet-4-20250514",
            "openai": "gpt-4o",
            "ollama": "llama3.1",
        }
        return self.model or defaults.get(self.name, "")


@dataclass
class ReviewConfig:
    """Full reviewbot configuration."""

    provider: ProviderConfig = field(default_factory=lambda: ProviderConfig(name="anthropic"))
    rules: list[str] = field(default_factory=list)
    ignore_patterns: list[str] = field(default_factory=lambda: [
        "*.lock", "*.min.js", "*.min.css", "package-lock.json",
        "yarn.lock", "Cargo.lock", "poetry.lock",
    ])
    max_file_size: int = 100_000  # bytes
    severity_threshold: str = "suggestion"  # minimum severity to show

    def to_dict(self) -> dict[str, Any]:
        """Serialize config to a dictionary."""
        return {
            "provider": {
                "name": self.provider.name,
                "api_key": self.provider.api_key,
                "model": self.provider.model,
                "base_url": self.provider.base_url,
            },
            "rules": self.rules,
            "ignore_patterns": self.ignore_patterns,
            "max_file_size": self.max_file_size,
            "severity_threshold": self.severity_threshold,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReviewConfig:
        """Deserialize config from a dictionary."""
        provider_data = data.get("provider", {})
        provider = ProviderConfig(
            name=provider_data.get("name", "anthropic"),
            api_key=provider_data.get("api_key", ""),
            model=provider_data.get("model", ""),
            base_url=provider_data.get("base_url", ""),
        )
        return cls(
            provider=provider,
            rules=data.get("rules", []),
            ignore_patterns=data.get("ignore_patterns", [
                "*.lock", "*.min.js", "*.min.css", "package-lock.json",
                "yarn.lock", "Cargo.lock", "poetry.lock",
            ]),
            max_file_size=data.get("max_file_size", 100_000),
            severity_threshold=data.get("severity_threshold", "suggestion"),
        )


def _resolve_api_key(config: ReviewConfig) -> str:
    """Resolve API key from config, falling back to environment variables."""
    if config.provider.api_key:
        return config.provider.api_key
    env_map: dict[str, str] = {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
    }
    env_var = env_map.get(config.provider.name, "")
    return os.environ.get(env_var, "") if env_var else ""


def load_config() -> ReviewConfig:
    """Load configuration, merging global and project-level configs.

    Priority: project config > global config > defaults.
    API keys can also come from environment variables.
    """
    config = ReviewConfig()

    # Load global config
    if GLOBAL_CONFIG_PATH.exists():
        with open(GLOBAL_CONFIG_PATH) as f:
            data = yaml.safe_load(f) or {}
        config = ReviewConfig.from_dict(data)

    # Load project config (overrides global)
    project_config = Path.cwd() / PROJECT_CONFIG_NAME
    if project_config.exists():
        with open(project_config) as f:
            project_data = yaml.safe_load(f) or {}
        # Merge: project rules append to global rules
        if "rules" in project_data:
            config.rules.extend(project_data["rules"])
        if "ignore_patterns" in project_data:
            config.ignore_patterns = project_data["ignore_patterns"]
        if "provider" in project_data:
            for key, val in project_data["provider"].items():
                if val:
                    setattr(config.provider, key, val)

    # Resolve API key from env if not set
    if not config.provider.api_key:
        config.provider.api_key = _resolve_api_key(config)

    return config


def save_config(config: ReviewConfig) -> None:
    """Save configuration to the global config file."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(GLOBAL_CONFIG_PATH, "w") as f:
        yaml.dump(config.to_dict(), f, default_flow_style=False, sort_keys=False)
