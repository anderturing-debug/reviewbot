"""Suggest command — suggest improvements for a file."""

from __future__ import annotations

import asyncio
from pathlib import Path

import click

from reviewbot.analysis.parser import detect_language
from reviewbot.config import load_config
from reviewbot.output import console, print_error, print_suggestions
from reviewbot.prompts.suggest import build_suggest_prompt
from reviewbot.providers import get_provider


@click.command("suggest")
@click.argument("file_path", type=click.Path(exists=True))
@click.option("--model", "-m", help="Override the model to use")
def suggest_command(file_path: str, model: str | None) -> None:
    """Suggest improvements for a file."""
    config = load_config()
    if model:
        config.provider.model = model

    lang = detect_language(file_path)
    if lang is None:
        print_error(f"Unsupported file type: {Path(file_path).suffix}")
        raise SystemExit(1)

    content = Path(file_path).read_text(encoding="utf-8")

    system_prompt, user_prompt = build_suggest_prompt(
        file_path=file_path,
        code=content,
        language=lang.value,
    )

    with console.status("[bold cyan]Analyzing...[/bold cyan]"):
        try:
            provider = get_provider(config.provider)
            response = asyncio.run(provider.explain(system_prompt, user_prompt))
        except Exception as e:
            print_error(f"AI provider error: {e}")
            raise SystemExit(1)

    print_suggestions(response)
