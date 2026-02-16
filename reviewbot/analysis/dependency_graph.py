"""Dependency graph construction.

Maps import relationships between files in a project to understand
how changes propagate through a codebase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from reviewbot.analysis.parser import ParseResult, parse_directory


@dataclass
class DependencyGraph:
    """A directed graph of file dependencies.

    Edges go from importer → imported (A depends on B).
    """

    # file_path → set of file_paths it imports
    edges: dict[str, set[str]] = field(default_factory=dict)
    # file_path → ParseResult
    file_data: dict[str, ParseResult] = field(default_factory=dict)
    # symbol_name → file_path that defines it
    symbol_index: dict[str, str] = field(default_factory=dict)

    def dependents_of(self, file_path: str) -> set[str]:
        """Find all files that depend on (import from) the given file."""
        dependents: set[str] = set()
        for importer, imported_set in self.edges.items():
            if file_path in imported_set:
                dependents.add(importer)
        return dependents

    def dependencies_of(self, file_path: str) -> set[str]:
        """Find all files that the given file depends on."""
        return self.edges.get(file_path, set())

    def transitive_dependents(self, file_path: str, max_depth: int = 3) -> set[str]:
        """Find transitive dependents up to max_depth levels."""
        visited: set[str] = set()
        frontier = {file_path}

        for _ in range(max_depth):
            next_frontier: set[str] = set()
            for fp in frontier:
                deps = self.dependents_of(fp)
                for d in deps:
                    if d not in visited:
                        visited.add(d)
                        next_frontier.add(d)
            frontier = next_frontier
            if not frontier:
                break

        return visited

    def get_context_files(self, changed_files: list[str], max_context: int = 10) -> list[str]:
        """Get the most relevant context files for a set of changed files.

        Returns files that import from or are imported by the changed files,
        sorted by relevance (direct dependents first).
        """
        context: set[str] = set()
        for fp in changed_files:
            context.update(self.dependents_of(fp))
            context.update(self.dependencies_of(fp))

        # Remove the changed files themselves
        context -= set(changed_files)

        # Sort by number of connections to changed files (most connected first)
        def relevance(f: str) -> int:
            score = 0
            for cf in changed_files:
                if f in self.dependents_of(cf):
                    score += 2  # dependents are more important
                if f in self.dependencies_of(cf):
                    score += 1
            return -score  # negative for descending sort

        return sorted(context, key=relevance)[:max_context]


def _resolve_python_import(module: str, is_relative: bool, project_root: Path) -> str | None:
    """Try to resolve a Python import to a file path within the project."""
    if is_relative:
        # Relative imports: convert dots to path
        parts = module.lstrip(".").split(".")
    else:
        parts = module.split(".")

    # Try as a module file
    candidate = project_root / Path(*parts).with_suffix(".py")
    if candidate.exists():
        return str(candidate)

    # Try as a package __init__.py
    candidate = project_root / Path(*parts) / "__init__.py"
    if candidate.exists():
        return str(candidate)

    return None


def _resolve_js_import(module: str, importer_path: str, project_root: Path) -> str | None:
    """Try to resolve a JS/TS import to a file path."""
    if not module.startswith("."):
        return None  # external package

    importer_dir = Path(importer_path).parent
    base = importer_dir / module

    for ext in (".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.js"):
        candidate = base.with_suffix(ext) if not ext.startswith("/") else Path(str(base) + ext)
        if candidate.exists():
            return str(candidate)

    return None


def build_dependency_graph(directory: str | Path) -> DependencyGraph:
    """Build a dependency graph for all supported files in a directory.

    Args:
        directory: Root directory of the project.

    Returns:
        DependencyGraph mapping file relationships.
    """
    directory = Path(directory).resolve()
    results = parse_directory(directory)
    graph = DependencyGraph()

    # Index all files and their symbols
    for result in results:
        abs_path = str(Path(result.path).resolve())
        graph.file_data[abs_path] = result
        for name in result.all_defined_names:
            graph.symbol_index[name] = abs_path

    # Build edges
    for result in results:
        abs_path = str(Path(result.path).resolve())
        graph.edges[abs_path] = set()

        for imp in result.imports:
            resolved: str | None = None

            if result.language.value == "python":
                resolved = _resolve_python_import(imp.module, imp.is_relative, directory)
            elif result.language.value in ("javascript", "typescript"):
                resolved = _resolve_js_import(imp.module, result.path, directory)

            if resolved:
                resolved = str(Path(resolved).resolve())
                graph.edges[abs_path].add(resolved)

    return graph
