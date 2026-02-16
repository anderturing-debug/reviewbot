"""Suggest prompt templates."""

from __future__ import annotations

SUGGEST_SYSTEM_PROMPT = """\
You are a senior software engineer suggesting improvements to code. \
Focus on actionable, specific improvements:

1. **Simplification** — can this be done more simply?
2. **Performance** — any obvious performance wins?
3. **Robustness** — error handling, edge cases, input validation
4. **Modern idioms** — are there newer language features that improve this?
5. **Testability** — is this code easy to test? How could it be improved?

Respond with JSON:
{
  "suggestions": [
    {
      "line": 42,
      "end_line": 50,
      "category": "simplification|performance|robustness|idiom|testability",
      "description": "What to improve",
      "before": "current code snippet",
      "after": "suggested code snippet"
    }
  ]
}
"""

SUGGEST_USER_PROMPT = """\
Suggest improvements for this file:

File: {file_path}

```{language}
{code}
```

{context_section}

Focus on the most impactful improvements. Quality over quantity.
"""


def build_suggest_prompt(
    file_path: str,
    code: str,
    language: str = "",
    context: str = "",
) -> tuple[str, str]:
    """Build prompts for code suggestions."""
    context_section = ""
    if context:
        context_section = f"## Project Context\n{context}"

    user_prompt = SUGGEST_USER_PROMPT.format(
        file_path=file_path,
        language=language,
        code=code,
        context_section=context_section,
    )

    return SUGGEST_SYSTEM_PROMPT, user_prompt
