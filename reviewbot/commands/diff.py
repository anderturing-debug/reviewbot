"""Diff command — review staged/unstaged git changes."""

from __future__ import annotations

import asyncio

import click

from reviewbot.analysis.context import build_review_context
from reviewbot.analysis.diff_analyzer import analyze_diff, get_git_diff
from reviewbot.commands.review import _find_project_root, _parse_review_response
from reviewbot.config import load_config
from reviewbot.output import console, print_error, print_info, print_review
from reviewbot.prompts.review import build_review_prompt
from reviewbot.providers import get_provider

from pathlib import Path


@click.command("diff")
@click.option("--staged", is_flag=True, help="Review only staged changes")
@click.option("--commit", "-c", help="Diff against a specific commit (e.g., HEAD~1)")
@click.option("--model", "-m", help="Override the model to use")
def diff_command(staged: bool, commit: str | None, model: str | None) -> None:
    """Review current git diff (staged and/or unstaged changes)."""
    config = load_config()
    if model:
        config.provider.model = model

    try:
        diff_text = get_git_diff(staged=staged, commit=commit)
    except RuntimeError as e:
        print_error(str(e))
        raise SystemExit(1)

    if not diff_text.strip():
        print_info("No changes to review.")
        return

    analysis = analyze_diff(diff_text)
    print_info(analysis.summary)

    # Build context from changed files
    project_root = _find_project_root(Path.cwd())
    context = build_review_context(
        file_paths=analysis.changed_files,
        project_root=project_root,
        custom_rules=config.rules,
    )

    system_prompt, user_prompt = build_review_prompt(
        context=context.to_prompt_context(),
        diff=diff_text,
    )

    with console.status("[bold cyan]Waiting for AI review...[/bold cyan]"):
        try:
            provider = get_provider(config.provider)
            raw_response = asyncio.run(provider.review(system_prompt, user_prompt))
        except Exception as e:
            print_error(f"AI provider error: {e}")
            raise SystemExit(1)

    result = _parse_review_response(raw_response)
    result.model = config.provider.default_model
    print_review(result)
