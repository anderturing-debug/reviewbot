"""Tests for context building."""

from reviewbot.analysis.context import ReviewContext, _lang_label, FileContext
from reviewbot.analysis.parser import ParseResult, Lang


class TestLangLabel:
    def test_python(self):
        assert _lang_label("foo.py") == "python"

    def test_typescript(self):
        assert _lang_label("app.tsx") == "typescript"

    def test_unknown(self):
        assert _lang_label("file.xyz") == ""


class TestReviewContext:
    def test_token_estimate(self):
        ctx = ReviewContext(files=[
            FileContext(
                path="test.py",
                content="x" * 400,
                parse_result=ParseResult(path="test.py", language=Lang.PYTHON),
            )
        ])
        assert ctx.total_tokens_estimate == 100

    def test_prompt_context_includes_file(self):
        ctx = ReviewContext(files=[
            FileContext(
                path="test.py",
                content="def foo(): pass",
                parse_result=ParseResult(path="test.py", language=Lang.PYTHON),
                is_changed=True,
            )
        ])
        prompt = ctx.to_prompt_context()
        assert "test.py" in prompt
        assert "def foo(): pass" in prompt

    def test_prompt_context_includes_rules(self):
        ctx = ReviewContext(
            files=[],
            custom_rules=["always check for SQL injection"],
        )
        prompt = ctx.to_prompt_context()
        assert "SQL injection" in prompt
