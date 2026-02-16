"""PR command — review a GitHub pull request."""

from __future__ import annotations

import asyncio
import os

import click

from reviewbot.analysis.context import build_review_context
from reviewbot.analysis.diff_analyzer import analyze_diff
from reviewbot.commands.review import _parse_review_response
from reviewbot.config import load_config
from reviewbot.github_integration import fetch_pr, post_review_comments
from reviewbot.output import console, print_error, print_info, print_review
from reviewbot.prompts.review import build_review_prompt
from reviewbot.providers import get_provider


def _detect_repo_name() -> str | None:
    """Try to detect the GitHub repo name from git remotes."""
    try:
        from git import Repo
        repo = Repo(".", search_parent_directories=True)
        for remote in repo.remotes:
            for url in remote.urls:
                # Parse github.com/owner/repo from URL
                if "github.com" in url:
                    parts = url.rstrip(".git").split("github.com")[-1]
                    parts = parts.lstrip(":/")
                    if "/" in parts:
                        return parts
    except Exception:
        pass
    return None


@click.command("pr")
@click.argument("pr_number", type=int)
@click.option("--repo", "-r", help="GitHub repo (owner/name). Auto-detected if not set.")
@click.option("--post", is_flag=True, help="Post review comments directly to the PR")
@click.option("--github-token", envvar="GITHUB_TOKEN", help="GitHub token")
@click.option("--model", "-m", help="Override the model to use")
def pr_command(
    pr_number: int,
    repo: str | None,
    post: bool,
    github_token: str | None,
    model: str | None,
) -> None:
    """Review a GitHub pull request."""
    config = load_config()
    if model:
        config.provider.model = model

    # Detect repo
    repo_name = repo or _detect_repo_name()
    if not repo_name:
        print_error(
            "Could not detect GitHub repo. Use --repo owner/name or run from a git directory."
        )
        raise SystemExit(1)

    print_info(f"Fetching PR #{pr_number} from {repo_name}...")

    with console.status("[bold cyan]Fetching PR...[/bold cyan]"):
        try:
            pr_info = fetch_pr(repo_name, pr_number, token=github_token)
        except Exception as e:
            print_error(str(e))
            raise SystemExit(1)

    print_info(f"PR: {pr_info.title}")
    print_info(f"Changed files: {len(pr_info.changed_files)}")

    # Analyze the diff
    if pr_info.diff_text:
        analysis = analyze_diff(pr_info.diff_text)
        print_info(analysis.summary)
    else:
        print_info("No diff available, reviewing file list only.")

    # Build context
    context = build_review_context(
        file_paths=pr_info.changed_files,
        custom_rules=config.rules,
    )

    # Add PR description as context
    pr_context = context.to_prompt_context()
    if pr_info.body:
        pr_context = f"## PR Description\n{pr_info.body}\n\n{pr_context}"

    system_prompt, user_prompt = build_review_prompt(
        context=pr_context,
        diff=pr_info.diff_text,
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

    # Optionally post to GitHub
    if post and result.comments:
        with console.status("[bold cyan]Posting review to GitHub...[/bold cyan]"):
            try:
                post_review_comments(
                    repo_name=repo_name,
                    pr_number=pr_number,
                    comments=result.comments,
                    summary=result.summary,
                    token=github_token,
                )
                print_info(f"Review posted to PR #{pr_number}")
            except Exception as e:
                print_error(f"Failed to post review: {e}")
