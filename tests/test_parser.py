"""Tests for the tree-sitter code parser."""

from pathlib import Path

import pytest

from reviewbot.analysis.parser import (
    Lang,
    detect_language,
    parse_file,
)


FIXTURES = Path(__file__).parent / "fixtures"


class TestDetectLanguage:
    def test_python(self):
        assert detect_language("foo.py") == Lang.PYTHON

    def test_javascript(self):
        assert detect_language("app.js") == Lang.JAVASCRIPT
        assert detect_language("app.jsx") == Lang.JAVASCRIPT

    def test_typescript(self):
        assert detect_language("app.ts") == Lang.TYPESCRIPT
        assert detect_language("app.tsx") == Lang.TYPESCRIPT

    def test_rust(self):
        assert detect_language("main.rs") == Lang.RUST

    def test_go(self):
        assert detect_language("main.go") == Lang.GO

    def test_unsupported(self):
        assert detect_language("data.csv") is None
        assert detect_language("README.md") is None


class TestParsePython:
    @pytest.fixture
    def result(self):
        return parse_file(FIXTURES / "sample_python.py")

    def test_detects_functions(self, result):
        fn_names = {fn.name for fn in result.functions}
        assert "process_data" in fn_names
        assert "helper" in fn_names

    def test_detects_classes(self, result):
        cls_names = {cls.name for cls in result.classes}
        assert "UserService" in cls_names

    def test_detects_methods(self, result):
        user_service = next(c for c in result.classes if c.name == "UserService")
        method_names = {m.name for m in user_service.methods}
        assert "__init__" in method_names
        assert "get_user" in method_names
        assert "validate_email" in method_names

    def test_detects_imports(self, result):
        modules = {imp.module for imp in result.imports}
        assert "os" in modules
        assert "pathlib" in modules or any("Path" in str(imp.names) for imp in result.imports)

    def test_function_line_numbers(self, result):
        process_data = next(fn for fn in result.functions if fn.name == "process_data")
        assert process_data.start_line > 0
        assert process_data.end_line >= process_data.start_line

    def test_all_defined_names(self, result):
        names = result.all_defined_names
        assert "UserService" in names
        assert "process_data" in names
        assert "helper" in names

    def test_no_errors(self, result):
        assert result.errors == []


class TestParseTypeScript:
    @pytest.fixture
    def result(self):
        return parse_file(FIXTURES / "sample_typescript.ts")

    def test_detects_functions(self, result):
        fn_names = {fn.name for fn in result.functions}
        assert "formatUserName" in fn_names

    def test_detects_classes(self, result):
        cls_names = {cls.name for cls in result.classes}
        assert "UserAPI" in cls_names

    def test_detects_imports(self, result):
        modules = result.all_imported_modules
        assert "react" in modules or any("react" in m for m in modules)

    def test_detects_exports(self, result):
        assert "formatUserName" in result.exports or "UserAPI" in result.exports


class TestParseErrors:
    def test_unsupported_extension(self):
        result = parse_file("data.csv", content="a,b,c")
        assert len(result.errors) > 0

    def test_missing_file(self):
        result = parse_file("/nonexistent/file.py")
        assert len(result.errors) > 0
