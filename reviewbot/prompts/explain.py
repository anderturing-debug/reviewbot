"""Explain prompt templates."""

from __future__ import annotations

EXPLAIN_SYSTEM_PROMPT = """\
You are a senior software engineer explaining code to a colleague. \
Be clear and concise. Explain:
1. What the code does (high level)
2. How it works (step by step)
3. Why it's written this way (design decisions, trade-offs)
4. Any gotchas or subtle behavior

Use plain language. If the code is complex, break it down piece by piece.
"""

EXPLAIN_USER_PROMPT = """\
Explain the following code:

File: {file_path}
Lines: {start_line}-{end_line}

```{language}
{code}
```

{context_section}
"""


def build_explain_prompt(
    file_path: str,
    code: str,
    start_line: int,
    end_line: int,
    language: str = "",
    context: str = "",
) -> tuple[str, str]:
    """Build prompts for code explanation."""
    context_section = ""
    if context:
        context_section = f"## File Context\n{context}"

    user_prompt = EXPLAIN_USER_PROMPT.format(
        file_path=file_path,
        start_line=start_line,
        end_line=end_line,
        language=language,
        code=code,
        context_section=context_section,
    )

    return EXPLAIN_SYSTEM_PROMPT, user_prompt
