"""Rich terminal output formatting.

Pretty-prints review results, explanations, and suggestions using Rich.
"""

from __future__ import annotations

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from reviewbot.providers import ReviewComment, ReviewResult, Severity


console = Console()


SEVERITY_STYLES = {
    Severity.CRITICAL: "bold red",
    Severity.WARNING: "bold yellow",
    Severity.SUGGESTION: "bold blue",
    Severity.NITPICK: "dim",
}


def print_review(result: ReviewResult) -> None:
    """Print a complete review result with Rich formatting."""
    if result.summary:
        console.print(Panel(
            result.summary,
            title="[bold]Review Summary[/bold]",
            border_style="cyan",
        ))
        console.print()

    if not result.comments:
        console.print("[green]✓ No issues found![/green]")
        return

    # Group by severity
    by_severity: dict[Severity, list[ReviewComment]] = {}
    for comment in result.comments:
        by_severity.setdefault(comment.severity, []).append(comment)

    # Stats
    severity_emojis = {
        Severity.CRITICAL: "🔴",
        Severity.WARNING: "🟡",
        Severity.SUGGESTION: "🔵",
        Severity.NITPICK: "⚪",
    }
    stats = " | ".join(
        f"{severity_emojis[sev]} {len(comments)} {sev.value}"
        for sev, comments in sorted(by_severity.items(), key=lambda x: list(Severity).index(x[0]))
    )
    console.print(f"Found [bold]{len(result.comments)}[/bold] issues: {stats}\n")

    # Table
    table = Table(show_header=True, header_style="bold", expand=True, padding=(0, 1))
    table.add_column("", width=2)
    table.add_column("File", style="cyan", no_wrap=True, max_width=40)
    table.add_column("Line", justify="right", width=6)
    table.add_column("Issue", ratio=3)
    table.add_column("Suggestion", ratio=2)

    for comment in result.comments:
        style = SEVERITY_STYLES[comment.severity]
        line_str = str(comment.line)
        if comment.end_line and comment.end_line != comment.line:
            line_str = f"{comment.line}-{comment.end_line}"

        table.add_row(
            Text(severity_emojis.get(comment.severity, "⚪")),
            comment.file,
            line_str,
            Text(comment.comment, style=style),
            Text(comment.suggestion or "—", style="dim green" if comment.suggestion else "dim"),
        )

    console.print(table)

    if result.model:
        console.print(f"\n[dim]Model: {result.model}[/dim]")


def print_explanation(text: str) -> None:
    """Print an AI explanation with markdown rendering."""
    console.print(Panel(
        Markdown(text),
        title="[bold]Explanation[/bold]",
        border_style="green",
        padding=(1, 2),
    ))


def print_suggestions(text: str) -> None:
    """Print AI suggestions."""
    console.print(Panel(
        Markdown(text),
        title="[bold]Suggestions[/bold]",
        border_style="blue",
        padding=(1, 2),
    ))


def print_error(message: str) -> None:
    """Print an error message."""
    console.print(f"[bold red]Error:[/bold red] {message}")


def print_success(message: str) -> None:
    """Print a success message."""
    console.print(f"[bold green]✓[/bold green] {message}")


def print_info(message: str) -> None:
    """Print an info message."""
    console.print(f"[bold blue]ℹ[/bold blue] {message}")
