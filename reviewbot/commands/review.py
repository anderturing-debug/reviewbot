"""Review command — review a file or directory."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import click

from reviewbot.analysis.context import build_review_context
from reviewbot.analysis.parser import detect_language
from reviewbot.config import load_config
from reviewbot.output import console, print_error, print_info, print_review
from reviewbot.prompts.review import build_review_prompt
from reviewbot.providers import ReviewComment, ReviewResult, Severity, get_provider


def _find_project_root(path: Path) -> str | None:
    """Walk up to find a project root (has .git, pyproject.toml, package.json, etc.)."""
    markers = {".git", "pyproject.toml", "package.json", "Cargo.toml", "go.mod"}
    current = path.resolve()
    if current.is_file():
        current = current.parent
    for parent in [current, *current.parents]:
        if any((parent / m).exists() for m in markers):
            return str(parent)
    return None


def _collect_files(path: Path) -> list[str]:
    """Collect reviewable files from a path."""
    if path.is_file():
        if detect_language(path) is not None:
            return [str(path)]
        return []

    files: list[str] = []
    for f in sorted(path.rglob("*")):
        if f.is_file() and detect_language(f) is not None:
            parts = f.relative_to(path).parts
            if not any(p.startswith(".") or p in ("node_modules", "__pycache__", "venv", ".venv") for p in parts):
                files.append(str(f))
    return files


def _try_parse_json(text: str) -> dict | None:
    """Try to parse JSON, with fallback repair for common LLM issues."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to extract JSON object from text
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        fragment = text[start:end]
        try:
            return json.loads(fragment)
        except json.JSONDecodeError:
            pass

        # Repair: fix unescaped newlines in strings, control chars
        import re
        # Remove control characters except \n and \t
        cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', fragment)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        # Last resort: try to extract individual comment objects via regex
        try:
            summary_match = re.search(r'"summary"\s*:\s*"((?:[^"\\]|\\.)*)"', cleaned)
            summary = summary_match.group(1) if summary_match else "Review completed"

            comments = []
            # Find comment blocks
            comment_pattern = re.compile(
                r'\{\s*"file"\s*:\s*"(?P<file>[^"]*)"'
                r'.*?"line"\s*:\s*(?P<line>\d+)'
                r'.*?"severity"\s*:\s*"(?P<severity>[^"]*)"'
                r'.*?"comment"\s*:\s*"(?P<comment>(?:[^"\\]|\\.)*)"',
                re.DOTALL
            )
            for m in comment_pattern.finditer(cleaned):
                comments.append({
                    "file": m.group("file"),
                    "line": int(m.group("line")),
                    "severity": m.group("severity"),
                    "comment": m.group("comment"),
                })
            if comments or summary:
                return {"summary": summary, "comments": comments}
        except Exception:
            pass

    return None


def _parse_review_response(raw: str) -> ReviewResult:
    """Parse the AI's JSON response into a ReviewResult."""
    # Strip markdown code fences if present
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]  # remove opening fence
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines)

    data = _try_parse_json(text)
    if data is None:
        return ReviewResult(
            comments=[],
            summary=f"Failed to parse AI response. Raw output:\n{raw[:500]}",
        )

    comments: list[ReviewComment] = []
    for c in data.get("comments", []):
        try:
            severity = Severity(c.get("severity", "suggestion"))
        except ValueError:
            severity = Severity.SUGGESTION

        comments.append(ReviewComment(
            file=c.get("file", ""),
            line=c.get("line", 0),
            end_line=c.get("end_line"),
            severity=severity,
            comment=c.get("comment", ""),
            suggestion=c.get("suggestion", ""),
        ))

    return ReviewResult(
        comments=comments,
        summary=data.get("summary", ""),
    )


@click.command("review")
@click.argument("path", type=click.Path(exists=True))
@click.option("--model", "-m", help="Override the model to use")
@click.option("--no-context", is_flag=True, help="Skip dependency analysis")
def review_command(path: str, model: str | None, no_context: bool) -> None:
    """Review a file or directory for issues."""
    target = Path(path)
    config = load_config()

    if model:
        config.provider.model = model

    files = _collect_files(target)
    if not files:
        print_error(f"No reviewable files found in {path}")
        raise SystemExit(1)

    print_info(f"Reviewing {len(files)} file(s)...")

    project_root = None if no_context else _find_project_root(target)
    context = build_review_context(
        file_paths=files,
        project_root=project_root,
        custom_rules=config.rules,
    )

    with console.status("[bold cyan]Analyzing code...[/bold cyan]"):
        system_prompt, user_prompt = build_review_prompt(
            context=context.to_prompt_context(),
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
