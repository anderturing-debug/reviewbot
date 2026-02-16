"""Explain command — explain what a piece of code does."""

from __future__ import annotations

import asyncio
from pathlib import Path

import click

from reviewbot.analysis.parser import detect_language, parse_file
from reviewbot.config import load_config
from reviewbot.output import console, print_error, print_explanation
from reviewbot.prompts.explain import build_explain_prompt
from reviewbot.providers import get_provider


@click.command("explain")
@click.argument("target")
@click.option("--model", "-m", help="Override the model to use")
def explain_command(target: str, model: str | None) -> None:
    """Explain a piece of code. TARGET is file:line or file:start-end."""
    config = load_config()
    if model:
        config.provider.model = model

    # Parse target: file.py:42 or file.py:42-50
    if ":" not in target:
        print_error("Target must be file:line or file:start-end (e.g., main.py:42)")
        raise SystemExit(1)

    file_path, line_spec = target.rsplit(":", 1)

    if not Path(file_path).exists():
        print_error(f"File not found: {file_path}")
        raise SystemExit(1)

    try:
        if "-" in line_spec:
            start_str, end_str = line_spec.split("-", 1)
            start_line = int(start_str)
            end_line = int(end_str)
        else:
            start_line = int(line_spec)
            end_line = start_line
    except ValueError:
        print_error(f"Invalid line specification: {line_spec}")
        raise SystemExit(1)

    # Read the file and extract the relevant lines
    content = Path(file_path).read_text(encoding="utf-8")
    lines = content.splitlines()

    if start_line < 1 or end_line > len(lines):
        print_error(f"Line range {start_line}-{end_line} out of bounds (file has {len(lines)} lines)")
        raise SystemExit(1)

    # If only one line specified, try to expand to the containing function/class
    if start_line == end_line:
        parse_result = parse_file(file_path, content)
        for fn in parse_result.functions:
            if fn.start_line <= start_line <= fn.end_line:
                start_line = fn.start_line
                end_line = fn.end_line
                break
        for cls in parse_result.classes:
            if cls.start_line <= start_line <= cls.end_line:
                start_line = cls.start_line
                end_line = cls.end_line
                break

    code = "\n".join(lines[start_line - 1:end_line])
    lang = detect_language(file_path)
    language = lang.value if lang else ""

    system_prompt, user_prompt = build_explain_prompt(
        file_path=file_path,
        code=code,
        start_line=start_line,
        end_line=end_line,
        language=language,
    )

    with console.status("[bold cyan]Thinking...[/bold cyan]"):
        try:
            provider = get_provider(config.provider)
            response = asyncio.run(provider.explain(system_prompt, user_prompt))
        except Exception as e:
            print_error(f"AI provider error: {e}")
            raise SystemExit(1)

    print_explanation(response)
