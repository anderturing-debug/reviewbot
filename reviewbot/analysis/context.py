"""Context building for AI reviews.

Assembles the relevant code context (changed files + dependencies) that
gets sent to the AI provider for review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from reviewbot.analysis.dependency_graph import DependencyGraph, build_dependency_graph
from reviewbot.analysis.parser import ParseResult, parse_file


@dataclass
class FileContext:
    """Context for a single file being reviewed."""

    path: str
    content: str
    parse_result: ParseResult
    is_changed: bool = True
    # Relevant snippets from dependent files
    related_snippets: list[str] = field(default_factory=list)


@dataclass
class ReviewContext:
    """Full context for an AI review session."""

    files: list[FileContext] = field(default_factory=list)
    dependency_graph: DependencyGraph | None = None
    custom_rules: list[str] = field(default_factory=list)

    @property
    def total_tokens_estimate(self) -> int:
        """Rough estimate of token count (1 token ≈ 4 chars)."""
        total_chars = sum(len(f.content) for f in self.files)
        total_chars += sum(
            sum(len(s) for s in f.related_snippets) for f in self.files
        )
        return total_chars // 4

    def to_prompt_context(self) -> str:
        """Serialize the review context into a string for the AI prompt."""
        parts: list[str] = []

        # Changed files
        parts.append("## Files to Review\n")
        for fc in self.files:
            if fc.is_changed:
                parts.append(f"### {fc.path}")
                parts.append(f"```{_lang_label(fc.path)}")
                parts.append(fc.content)
                parts.append("```\n")

                if fc.related_snippets:
                    parts.append(f"#### Related code (dependencies of {fc.path}):")
                    for snippet in fc.related_snippets:
                        parts.append(snippet)
                    parts.append("")

        # Context-only files (not changed, but relevant)
        context_files = [f for f in self.files if not f.is_changed]
        if context_files:
            parts.append("## Context Files (not changed, but referenced)\n")
            for fc in context_files:
                parts.append(f"### {fc.path}")
                parts.append(f"```{_lang_label(fc.path)}")
                parts.append(fc.content)
                parts.append("```\n")

        # Custom rules
        if self.custom_rules:
            parts.append("## Custom Review Rules\n")
            for i, rule in enumerate(self.custom_rules, 1):
                parts.append(f"{i}. {rule}")
            parts.append("")

        return "\n".join(parts)


def _lang_label(path: str) -> str:
    """Get a language label for markdown code blocks."""
    ext_map = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".rs": "rust",
        ".go": "go",
    }
    ext = Path(path).suffix.lower()
    return ext_map.get(ext, "")


def build_review_context(
    file_paths: list[str],
    project_root: str | None = None,
    custom_rules: list[str] | None = None,
    max_context_files: int = 8,
) -> ReviewContext:
    """Build a complete review context for the given files.

    Args:
        file_paths: Paths to the files being reviewed.
        project_root: Root directory for dependency analysis.
        custom_rules: Custom review rules to include.
        max_context_files: Maximum number of context (non-changed) files to include.

    Returns:
        ReviewContext ready to be sent to an AI provider.
    """
    context = ReviewContext(custom_rules=custom_rules or [])

    # Parse changed files
    for fp in file_paths:
        try:
            content = Path(fp).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        parse_result = parse_file(fp, content)
        fc = FileContext(
            path=fp,
            content=content,
            parse_result=parse_result,
            is_changed=True,
        )
        context.files.append(fc)

    # Build dependency graph if project root is available
    if project_root and Path(project_root).is_dir():
        try:
            graph = build_dependency_graph(project_root)
            context.dependency_graph = graph

            # Find related files
            abs_changed = [str(Path(fp).resolve()) for fp in file_paths]
            related_paths = graph.get_context_files(abs_changed, max_context=max_context_files)

            for rp in related_paths:
                try:
                    content = Path(rp).read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue

                parse_result = parse_file(rp, content)
                # Only include a summary, not the full file
                summary = _summarize_file(parse_result, content)
                fc = FileContext(
                    path=str(Path(rp).relative_to(Path(project_root).resolve())),
                    content=summary,
                    parse_result=parse_result,
                    is_changed=False,
                )
                context.files.append(fc)

            # Add related snippets to changed files
            for fc in context.files:
                if fc.is_changed:
                    abs_path = str(Path(fc.path).resolve())
                    dependents = graph.dependents_of(abs_path)
                    for dep_path in list(dependents)[:5]:
                        dep_data = graph.file_data.get(dep_path)
                        if dep_data:
                            rel = str(Path(dep_path).relative_to(Path(project_root).resolve()))
                            fc.related_snippets.append(
                                f"  - `{rel}` imports from this file"
                            )

        except Exception:
            # Dependency analysis is best-effort
            pass

    return context


def _summarize_file(parse_result: ParseResult, content: str) -> str:
    """Create a concise summary of a file (signatures only, no bodies)."""
    lines: list[str] = []

    for imp in parse_result.imports:
        if imp.names:
            lines.append(f"from {imp.module} import {', '.join(imp.names)}")
        else:
            lines.append(f"import {imp.module}")

    for cls in parse_result.classes:
        bases = f"({', '.join(cls.bases)})" if cls.bases else ""
        lines.append(f"\nclass {cls.name}{bases}:")
        for method in cls.methods:
            params = ", ".join(method.params)
            ret = f" -> {method.return_type}" if method.return_type else ""
            lines.append(f"    def {method.name}({params}){ret}: ...")

    for fn in parse_result.functions:
        params = ", ".join(fn.params)
        ret = f" -> {fn.return_type}" if fn.return_type else ""
        lines.append(f"\ndef {fn.name}({params}){ret}: ...")

    return "\n".join(lines) if lines else content[:500]
