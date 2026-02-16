"""Tree-sitter based code parsing.

Extracts functions, classes, imports, and exports from source files.
Supports Python, JavaScript, TypeScript, Rust, and Go.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

import tree_sitter_go as ts_go
import tree_sitter_javascript as ts_javascript
import tree_sitter_python as ts_python
import tree_sitter_rust as ts_rust
import tree_sitter_typescript as ts_typescript
from tree_sitter import Language, Node, Parser


class Lang(str, Enum):
    """Supported programming languages."""

    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    RUST = "rust"
    GO = "go"


# Map file extensions to languages
EXTENSION_MAP: dict[str, Lang] = {
    ".py": Lang.PYTHON,
    ".js": Lang.JAVASCRIPT,
    ".jsx": Lang.JAVASCRIPT,
    ".ts": Lang.TYPESCRIPT,
    ".tsx": Lang.TYPESCRIPT,
    ".rs": Lang.RUST,
    ".go": Lang.GO,
}


def _build_languages() -> dict[Lang, Language]:
    """Build tree-sitter Language objects for each supported language."""
    return {
        Lang.PYTHON: Language(ts_python.language()),
        Lang.JAVASCRIPT: Language(ts_javascript.language()),
        Lang.TYPESCRIPT: Language(ts_typescript.language_typescript()),
        Lang.RUST: Language(ts_rust.language()),
        Lang.GO: Language(ts_go.language()),
    }


_LANGUAGES: dict[Lang, Language] | None = None


def _get_languages() -> dict[Lang, Language]:
    global _LANGUAGES
    if _LANGUAGES is None:
        _LANGUAGES = _build_languages()
    return _LANGUAGES


@dataclass
class FunctionDef:
    """A parsed function or method definition."""

    name: str
    start_line: int
    end_line: int
    params: list[str] = field(default_factory=list)
    return_type: str | None = None
    decorators: list[str] = field(default_factory=list)
    is_method: bool = False
    body: str = ""


@dataclass
class ClassDef:
    """A parsed class definition."""

    name: str
    start_line: int
    end_line: int
    bases: list[str] = field(default_factory=list)
    methods: list[FunctionDef] = field(default_factory=list)


@dataclass
class ImportDef:
    """A parsed import statement."""

    module: str
    names: list[str] = field(default_factory=list)
    alias: str | None = None
    is_relative: bool = False


@dataclass
class ParseResult:
    """Complete parse result for a single file."""

    path: str
    language: Lang
    functions: list[FunctionDef] = field(default_factory=list)
    classes: list[ClassDef] = field(default_factory=list)
    imports: list[ImportDef] = field(default_factory=list)
    exports: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def all_defined_names(self) -> set[str]:
        """Return all top-level names defined in this file."""
        names: set[str] = set()
        for fn in self.functions:
            names.add(fn.name)
        for cls in self.classes:
            names.add(cls.name)
        return names

    @property
    def all_imported_modules(self) -> set[str]:
        """Return all modules imported by this file."""
        return {imp.module for imp in self.imports}


def detect_language(path: str | Path) -> Lang | None:
    """Detect the programming language from a file extension."""
    ext = Path(path).suffix.lower()
    return EXTENSION_MAP.get(ext)


def _get_text(node: Node, source: bytes) -> str:
    """Extract text content from a tree-sitter node."""
    return source[node.start_byte:node.end_byte].decode("utf-8", errors="replace")


def _extract_python(root: Node, source: bytes) -> dict[str, Any]:
    """Extract symbols from a Python AST."""
    functions: list[FunctionDef] = []
    classes: list[ClassDef] = []
    imports: list[ImportDef] = []

    for child in root.children:
        if child.type == "function_definition":
            fn = _parse_python_function(child, source)
            functions.append(fn)

        elif child.type == "decorated_definition":
            # The actual def/class is inside the decorated_definition
            decorators: list[str] = []
            for dec in child.children:
                if dec.type == "decorator":
                    decorators.append(_get_text(dec, source).lstrip("@").strip())
            definition = child.child_by_field_name("definition")
            if definition and definition.type == "function_definition":
                fn = _parse_python_function(definition, source)
                fn.decorators = decorators
                functions.append(fn)
            elif definition and definition.type == "class_definition":
                cls = _parse_python_class(definition, source)
                classes.append(cls)

        elif child.type == "class_definition":
            cls = _parse_python_class(child, source)
            classes.append(cls)

        elif child.type in ("import_statement", "import_from_statement"):
            imp = _parse_python_import(child, source)
            if imp:
                imports.append(imp)

    return {"functions": functions, "classes": classes, "imports": imports, "exports": []}


def _parse_python_function(node: Node, source: bytes) -> FunctionDef:
    """Parse a Python function definition node."""
    name_node = node.child_by_field_name("name")
    name = _get_text(name_node, source) if name_node else "<anonymous>"

    params: list[str] = []
    params_node = node.child_by_field_name("parameters")
    if params_node:
        for param in params_node.children:
            if param.type in ("identifier", "typed_parameter", "default_parameter"):
                params.append(_get_text(param, source))

    return_type = None
    ret_node = node.child_by_field_name("return_type")
    if ret_node:
        return_type = _get_text(ret_node, source).lstrip("-> ").strip()

    return FunctionDef(
        name=name,
        start_line=node.start_point[0] + 1,
        end_line=node.end_point[0] + 1,
        params=params,
        return_type=return_type,
        body=_get_text(node, source),
    )


def _parse_python_class(node: Node, source: bytes) -> ClassDef:
    """Parse a Python class definition node."""
    name_node = node.child_by_field_name("name")
    name = _get_text(name_node, source) if name_node else "<anonymous>"

    bases: list[str] = []
    superclasses = node.child_by_field_name("superclasses")
    if superclasses:
        for base in superclasses.children:
            if base.type == "identifier":
                bases.append(_get_text(base, source))

    methods: list[FunctionDef] = []
    body = node.child_by_field_name("body")
    if body:
        for child in body.children:
            if child.type == "function_definition":
                fn = _parse_python_function(child, source)
                fn.is_method = True
                methods.append(fn)
            elif child.type == "decorated_definition":
                definition = child.child_by_field_name("definition")
                if definition and definition.type == "function_definition":
                    fn = _parse_python_function(definition, source)
                    fn.is_method = True
                    decorators_list: list[str] = []
                    for dec in child.children:
                        if dec.type == "decorator":
                            decorators_list.append(
                                _get_text(dec, source).lstrip("@").strip()
                            )
                    fn.decorators = decorators_list
                    methods.append(fn)

    return ClassDef(
        name=name,
        start_line=node.start_point[0] + 1,
        end_line=node.end_point[0] + 1,
        bases=bases,
        methods=methods,
    )


def _parse_python_import(node: Node, source: bytes) -> ImportDef | None:
    """Parse a Python import statement."""
    text = _get_text(node, source)

    if node.type == "import_statement":
        # import foo, import foo.bar
        module_node = node.child_by_field_name("name")
        if module_node:
            return ImportDef(module=_get_text(module_node, source))
        return None

    if node.type == "import_from_statement":
        # from foo import bar, baz
        module_node = node.child_by_field_name("module_name")
        module = _get_text(module_node, source) if module_node else ""
        is_relative = text.strip().startswith("from .")

        names: list[str] = []
        for child in node.children:
            if child.type == "dotted_name" and child != module_node:
                names.append(_get_text(child, source))
            elif child.type == "aliased_import":
                name_child = child.child_by_field_name("name")
                if name_child:
                    names.append(_get_text(name_child, source))

        return ImportDef(module=module, names=names, is_relative=is_relative)

    return None


def _extract_javascript(root: Node, source: bytes) -> dict[str, Any]:
    """Extract symbols from a JavaScript/TypeScript AST."""
    functions: list[FunctionDef] = []
    classes: list[ClassDef] = []
    imports: list[ImportDef] = []
    exports: list[str] = []

    for child in root.children:
        if child.type == "function_declaration":
            fn = _parse_js_function(child, source)
            functions.append(fn)

        elif child.type == "class_declaration":
            cls = _parse_js_class(child, source)
            classes.append(cls)

        elif child.type == "import_statement":
            imp = _parse_js_import(child, source)
            if imp:
                imports.append(imp)

        elif child.type == "export_statement":
            declaration = child.child_by_field_name("declaration")
            if declaration:
                if declaration.type == "function_declaration":
                    fn = _parse_js_function(declaration, source)
                    functions.append(fn)
                    exports.append(fn.name)
                elif declaration.type == "class_declaration":
                    cls = _parse_js_class(declaration, source)
                    classes.append(cls)
                    exports.append(cls.name)
                elif declaration.type == "lexical_declaration":
                    for decl in declaration.children:
                        if decl.type == "variable_declarator":
                            name_node = decl.child_by_field_name("name")
                            if name_node:
                                exports.append(_get_text(name_node, source))

        elif child.type == "lexical_declaration":
            for decl in child.children:
                if decl.type == "variable_declarator":
                    value = decl.child_by_field_name("value")
                    if value and value.type in ("arrow_function", "function"):
                        name_node = decl.child_by_field_name("name")
                        if name_node:
                            fn = FunctionDef(
                                name=_get_text(name_node, source),
                                start_line=child.start_point[0] + 1,
                                end_line=child.end_point[0] + 1,
                                body=_get_text(child, source),
                            )
                            functions.append(fn)

    return {
        "functions": functions,
        "classes": classes,
        "imports": imports,
        "exports": exports,
    }


def _parse_js_function(node: Node, source: bytes) -> FunctionDef:
    """Parse a JavaScript function declaration."""
    name_node = node.child_by_field_name("name")
    name = _get_text(name_node, source) if name_node else "<anonymous>"

    params: list[str] = []
    params_node = node.child_by_field_name("parameters")
    if params_node:
        for param in params_node.children:
            if param.type in ("identifier", "assignment_pattern", "rest_pattern"):
                params.append(_get_text(param, source))

    return FunctionDef(
        name=name,
        start_line=node.start_point[0] + 1,
        end_line=node.end_point[0] + 1,
        params=params,
        body=_get_text(node, source),
    )


def _parse_js_class(node: Node, source: bytes) -> ClassDef:
    """Parse a JavaScript class declaration."""
    name_node = node.child_by_field_name("name")
    name = _get_text(name_node, source) if name_node else "<anonymous>"

    bases: list[str] = []
    heritage = node.child_by_field_name("heritage")
    if heritage:
        bases.append(_get_text(heritage, source))

    methods: list[FunctionDef] = []
    body = node.child_by_field_name("body")
    if body:
        for child in body.children:
            if child.type == "method_definition":
                fn = _parse_js_function(child, source)
                fn.is_method = True
                methods.append(fn)

    return ClassDef(
        name=name,
        start_line=node.start_point[0] + 1,
        end_line=node.end_point[0] + 1,
        bases=bases,
        methods=methods,
    )


def _parse_js_import(node: Node, source: bytes) -> ImportDef | None:
    """Parse a JavaScript import statement."""
    source_node = node.child_by_field_name("source")
    if not source_node:
        return None

    module = _get_text(source_node, source).strip("'\"")
    names: list[str] = []

    for child in node.children:
        if child.type == "import_clause":
            for sub in child.children:
                if sub.type == "identifier":
                    names.append(_get_text(sub, source))
                elif sub.type == "named_imports":
                    for spec in sub.children:
                        if spec.type == "import_specifier":
                            name_child = spec.child_by_field_name("name")
                            if name_child:
                                names.append(_get_text(name_child, source))

    return ImportDef(module=module, names=names)


def _extract_generic(root: Node, source: bytes, lang: Lang) -> dict[str, Any]:
    """Generic extractor for Rust/Go — captures top-level function and struct defs."""
    functions: list[FunctionDef] = []
    classes: list[ClassDef] = []
    imports: list[ImportDef] = []

    fn_types = {
        Lang.RUST: "function_item",
        Lang.GO: "function_declaration",
    }
    struct_types = {
        Lang.RUST: "struct_item",
        Lang.GO: "type_declaration",
    }
    import_types = {
        Lang.RUST: "use_declaration",
        Lang.GO: "import_declaration",
    }

    fn_type = fn_types.get(lang, "function_definition")
    struct_type = struct_types.get(lang, "struct_definition")
    import_type = import_types.get(lang, "import_statement")

    for child in root.children:
        if child.type == fn_type:
            name_node = child.child_by_field_name("name")
            name = _get_text(name_node, source) if name_node else "<anonymous>"
            functions.append(FunctionDef(
                name=name,
                start_line=child.start_point[0] + 1,
                end_line=child.end_point[0] + 1,
                body=_get_text(child, source),
            ))
        elif child.type == struct_type:
            name_node = child.child_by_field_name("name")
            if not name_node:
                # Go type_declaration wraps type_spec
                for sub in child.children:
                    if sub.type == "type_spec":
                        name_node = sub.child_by_field_name("name")
                        break
            name = _get_text(name_node, source) if name_node else "<anonymous>"
            classes.append(ClassDef(
                name=name,
                start_line=child.start_point[0] + 1,
                end_line=child.end_point[0] + 1,
            ))
        elif child.type == import_type:
            text = _get_text(child, source)
            imports.append(ImportDef(module=text))

    return {"functions": functions, "classes": classes, "imports": imports, "exports": []}


# Extraction dispatch
_EXTRACTORS = {
    Lang.PYTHON: _extract_python,
    Lang.JAVASCRIPT: _extract_javascript,
    Lang.TYPESCRIPT: _extract_javascript,  # close enough for symbol extraction
}


def parse_file(path: str | Path, content: str | None = None) -> ParseResult:
    """Parse a source file and extract its symbols.

    Args:
        path: Path to the source file.
        content: Optional file content (reads from disk if not provided).

    Returns:
        ParseResult with functions, classes, imports, and exports.
    """
    path = Path(path)
    lang = detect_language(path)
    if lang is None:
        return ParseResult(path=str(path), language=Lang.PYTHON, errors=[
            f"Unsupported file type: {path.suffix}"
        ])

    if content is None:
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return ParseResult(path=str(path), language=lang, errors=[str(e)])

    source = content.encode("utf-8")
    languages = _get_languages()
    ts_lang = languages.get(lang)
    if ts_lang is None:
        return ParseResult(path=str(path), language=lang, errors=[
            f"No tree-sitter grammar for {lang.value}"
        ])

    parser = Parser(ts_lang)
    tree = parser.parse(source)
    root = tree.root_node

    extractor = _EXTRACTORS.get(lang)
    if extractor:
        result_data = extractor(root, source)
    else:
        result_data = _extract_generic(root, source, lang)

    return ParseResult(
        path=str(path),
        language=lang,
        functions=result_data["functions"],
        classes=result_data["classes"],
        imports=result_data["imports"],
        exports=result_data.get("exports", []),
    )


def parse_directory(directory: str | Path, recursive: bool = True) -> list[ParseResult]:
    """Parse all supported files in a directory.

    Args:
        directory: Path to the directory.
        recursive: Whether to recurse into subdirectories.

    Returns:
        List of ParseResult for each parseable file.
    """
    directory = Path(directory)
    results: list[ParseResult] = []
    pattern = "**/*" if recursive else "*"

    for file_path in sorted(directory.glob(pattern)):
        if file_path.is_file() and detect_language(file_path) is not None:
            # Skip hidden dirs, node_modules, etc.
            parts = file_path.relative_to(directory).parts
            if any(p.startswith(".") or p == "node_modules" or p == "__pycache__" for p in parts):
                continue
            results.append(parse_file(file_path))

    return results
