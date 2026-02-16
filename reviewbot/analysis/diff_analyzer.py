"""Git diff analysis.

Parses git diffs to identify exactly which functions and classes were modified,
enabling targeted, context-aware reviews.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from git import Repo
from git.exc import InvalidGitRepositoryError

from reviewbot.analysis.parser import FunctionDef, ParseResult, parse_file


@dataclass
class DiffHunk:
    """A single hunk from a git diff."""

    old_start: int
    old_count: int
    new_start: int
    new_count: int
    content: str


@dataclass
class FileDiff:
    """Diff information for a single file."""

    path: str
    old_path: str | None = None  # set if renamed
    hunks: list[DiffHunk] = field(default_factory=list)
    is_new: bool = False
    is_deleted: bool = False
    added_lines: list[int] = field(default_factory=list)
    removed_lines: list[int] = field(default_factory=list)

    @property
    def changed_line_ranges(self) -> list[tuple[int, int]]:
        """Return ranges of changed lines (new file line numbers)."""
        ranges: list[tuple[int, int]] = []
        for hunk in self.hunks:
            ranges.append((hunk.new_start, hunk.new_start + hunk.new_count))
        return ranges


@dataclass
class ChangedSymbol:
    """A function or class that was modified in a diff."""

    name: str
    kind: str  # "function" | "class"
    file_path: str
    start_line: int
    end_line: int


@dataclass
class DiffAnalysis:
    """Complete analysis of a git diff."""

    file_diffs: list[FileDiff] = field(default_factory=list)
    changed_symbols: list[ChangedSymbol] = field(default_factory=list)
    changed_files: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        """Human-readable summary of changes."""
        parts: list[str] = []
        parts.append(f"{len(self.file_diffs)} file(s) changed")
        if self.changed_symbols:
            funcs = [s for s in self.changed_symbols if s.kind == "function"]
            classes = [s for s in self.changed_symbols if s.kind == "class"]
            if funcs:
                parts.append(f"{len(funcs)} function(s) modified")
            if classes:
                parts.append(f"{len(classes)} class(es) modified")
        return ", ".join(parts)


_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_diff_text(diff_text: str) -> list[FileDiff]:
    """Parse unified diff text into structured FileDiff objects."""
    file_diffs: list[FileDiff] = []
    current: FileDiff | None = None
    current_hunk_lines: list[str] = []
    current_hunk: DiffHunk | None = None

    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            if current and current_hunk:
                current_hunk.content = "\n".join(current_hunk_lines)
                current.hunks.append(current_hunk)
            if current:
                file_diffs.append(current)
            current = FileDiff(path="")
            current_hunk = None
            current_hunk_lines = []

        elif line.startswith("+++ b/") and current:
            current.path = line[6:]

        elif line.startswith("--- /dev/null") and current:
            current.is_new = True

        elif line.startswith("+++ /dev/null") and current:
            current.is_deleted = True

        elif line.startswith("@@") and current:
            if current_hunk:
                current_hunk.content = "\n".join(current_hunk_lines)
                current.hunks.append(current_hunk)

            match = _HUNK_RE.match(line)
            if match:
                current_hunk = DiffHunk(
                    old_start=int(match.group(1)),
                    old_count=int(match.group(2) or 1),
                    new_start=int(match.group(3)),
                    new_count=int(match.group(4) or 1),
                    content="",
                )
                current_hunk_lines = []

        elif current_hunk is not None:
            current_hunk_lines.append(line)
            if line.startswith("+") and not line.startswith("+++"):
                current.added_lines.append(
                    current_hunk.new_start + len([
                        l for l in current_hunk_lines
                        if not l.startswith("-")
                    ]) - 1
                )
            elif line.startswith("-") and not line.startswith("---"):
                current.removed_lines.append(
                    current_hunk.old_start + len([
                        l for l in current_hunk_lines
                        if not l.startswith("+")
                    ]) - 1
                )

    # Flush last
    if current and current_hunk:
        current_hunk.content = "\n".join(current_hunk_lines)
        current.hunks.append(current_hunk)
    if current:
        file_diffs.append(current)

    return file_diffs


def identify_changed_symbols(
    file_diff: FileDiff, parse_result: ParseResult
) -> list[ChangedSymbol]:
    """Identify which functions/classes overlap with changed line ranges."""
    symbols: list[ChangedSymbol] = []
    changed_ranges = file_diff.changed_line_ranges

    for fn in parse_result.functions:
        if _overlaps(fn.start_line, fn.end_line, changed_ranges):
            symbols.append(ChangedSymbol(
                name=fn.name,
                kind="function",
                file_path=file_diff.path,
                start_line=fn.start_line,
                end_line=fn.end_line,
            ))

    for cls in parse_result.classes:
        if _overlaps(cls.start_line, cls.end_line, changed_ranges):
            symbols.append(ChangedSymbol(
                name=cls.name,
                kind="class",
                file_path=file_diff.path,
                start_line=cls.start_line,
                end_line=cls.end_line,
            ))

    return symbols


def _overlaps(start: int, end: int, ranges: list[tuple[int, int]]) -> bool:
    """Check if a line range overlaps with any of the given ranges."""
    return any(start <= rend and end >= rstart for rstart, rend in ranges)


def get_git_diff(
    repo_path: str = ".",
    staged: bool = False,
    commit: str | None = None,
) -> str:
    """Get the git diff text for the current repository.

    Args:
        repo_path: Path to the git repository.
        staged: If True, get staged changes. Otherwise, unstaged.
        commit: If set, diff against this commit (e.g., 'HEAD~1').

    Returns:
        Unified diff text.
    """
    try:
        repo = Repo(repo_path, search_parent_directories=True)
    except InvalidGitRepositoryError:
        raise RuntimeError(f"Not a git repository: {repo_path}")

    if commit:
        diff_text = repo.git.diff(commit, unified=3)
    elif staged:
        diff_text = repo.git.diff("--cached", unified=3)
    else:
        # Both staged and unstaged
        diff_text = repo.git.diff(unified=3)
        staged_diff = repo.git.diff("--cached", unified=3)
        if staged_diff:
            diff_text = diff_text + "\n" + staged_diff if diff_text else staged_diff

    return diff_text


def analyze_diff(
    diff_text: str, repo_path: str = "."
) -> DiffAnalysis:
    """Parse a diff and identify all changed symbols.

    Args:
        diff_text: Unified diff text.
        repo_path: Path to repo root for parsing current file versions.

    Returns:
        DiffAnalysis with file diffs and changed symbols.
    """
    file_diffs = parse_diff_text(diff_text)
    analysis = DiffAnalysis(file_diffs=file_diffs)

    for fd in file_diffs:
        analysis.changed_files.append(fd.path)
        if fd.is_deleted:
            continue

        file_path = Path(repo_path) / fd.path
        if file_path.exists():
            parse_result = parse_file(str(file_path))
            symbols = identify_changed_symbols(fd, parse_result)
            analysis.changed_symbols.extend(symbols)

    return analysis
