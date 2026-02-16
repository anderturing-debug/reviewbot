<div align="center">

# 🤖 reviewbot

**AI code reviews that actually understand your codebase.**

[![CI](https://github.com/anderturing-debug/reviewbot/actions/workflows/ci.yml/badge.svg)](https://github.com/anderturing-debug/reviewbot/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/reviewbot-ai)](https://pypi.org/project/reviewbot-ai/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

*CLI tool + GitHub Action. Uses tree-sitter for real code analysis, not just line-by-line diffs.*

</div>

---

## The Problem

Current AI code review tools are either:
- 💰 **Expensive SaaS** ($30-100/mo per seat)
- 🤷 **Shallow** (just run linters and call it "AI review")
- 🔇 **No context** (review each file in isolation)

## The Solution

reviewbot **actually reads your codebase**, builds a dependency graph with tree-sitter, and gives reviews that understand *why* code exists — not just *what* it does.

### Before vs After

<table>
<tr>
<th>❌ Generic AI Review</th>
<th>✅ reviewbot Review</th>
</tr>
<tr>
<td>

```
"Consider adding error handling"
"This function is too long"
"Add type hints"
```
</td>
<td>

```
🔴 critical | auth.py:47
Removing the token validation here breaks
UserService.get_user() (used in 3 routes).
The /api/admin endpoint will accept any token.

💡 Suggestion:
Keep the validation, add caching instead:
  @lru_cache(maxsize=1000)
  def validate_token(token: str) -> bool:
```
</td>
</tr>
</table>

## Installation

```bash
pip install reviewbot-ai
```

## Quick Start

```bash
# Configure your AI provider
reviewbot config set provider anthropic --api-key sk-ant-...

# Review a file or directory
reviewbot review src/

# Review your current git changes
reviewbot diff

# Review staged changes only
reviewbot diff --staged

# Review a GitHub PR
reviewbot pr 42

# Explain a piece of code
reviewbot explain src/auth.py:47

# Get improvement suggestions
reviewbot suggest src/utils.py

# Add custom rules
reviewbot rules add "always check for SQL injection"
reviewbot rules add "ensure all API endpoints have auth"
```

## GitHub Action

Add to `.github/workflows/review.yml`:

```yaml
name: AI Code Review
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: anderturing-debug/reviewbot@main
        with:
          provider: anthropic
          api-key: ${{ secrets.ANTHROPIC_API_KEY }}
```

That's it. Every PR gets a contextual review with inline comments.

## How It Works

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Git Diff /  │────▶│  Tree-sitter │────▶│  Dependency  │
│  File Input  │     │  Parser      │     │  Graph       │
└─────────────┘     └──────────────┘     └──────┬──────┘
                                                 │
                    ┌──────────────┐     ┌───────▼──────┐
                    │  Structured  │◀────│   Context    │
                    │  Review JSON │     │   Builder    │
                    └──────┬───────┘     └──────────────┘
                           │
               ┌───────────▼───────────┐
               │  Rich Terminal Output │
               │  OR GitHub PR Comment │
               └───────────────────────┘
```

1. **Parse** changed files with tree-sitter → extract functions, classes, imports
2. **Graph** dependencies → find what imports/uses the changed code
3. **Build context** → changed code + related code + custom rules
4. **Review** with AI → structured JSON output with file, line, severity, suggestion
5. **Output** → Rich terminal table or GitHub PR inline comments

## Supported Languages

| Language | Parsing | Dependency Graph |
|----------|---------|-----------------|
| Python   | ✅      | ✅              |
| JavaScript | ✅    | ✅              |
| TypeScript | ✅    | ✅              |
| Rust     | ✅      | 🔜              |
| Go       | ✅      | 🔜              |

## AI Providers

| Provider | Cost | Speed | Quality |
|----------|------|-------|---------|
| **Anthropic** (Claude) | ~$0.003/review | Fast | ⭐⭐⭐⭐⭐ |
| **OpenAI** (GPT-4o) | ~$0.005/review | Fast | ⭐⭐⭐⭐ |
| **Ollama** (local) | **Free** | Varies | ⭐⭐⭐ |

### Using Ollama (free, local)

```bash
# Install Ollama: https://ollama.ai
ollama pull llama3.1

reviewbot config set provider ollama
reviewbot review src/
```

Zero cost. Your code never leaves your machine.

## Custom Rules

Tell reviewbot what to care about:

```bash
reviewbot rules add "check for SQL injection in all database queries"
reviewbot rules add "ensure all API endpoints validate authentication"
reviewbot rules add "flag any use of eval() or exec()"
reviewbot rules add "warn about N+1 query patterns in ORM usage"
```

Or add a `.reviewbot.yaml` to your project:

```yaml
rules:
  - "All public functions must have docstrings"
  - "Check for proper error handling in async functions"
  - "Flag hardcoded credentials or API keys"

ignore_patterns:
  - "*.test.py"
  - "migrations/*"

provider:
  name: anthropic
  model: claude-sonnet-4-20250514
```

## Severity Levels

| Level | Emoji | Meaning |
|-------|-------|---------|
| critical | 🔴 | Bugs, security issues, data loss — must fix |
| warning | 🟡 | Performance, potential bugs — should fix |
| suggestion | 🔵 | Better approaches, cleaner code — nice to have |
| nitpick | ⚪ | Style, naming — optional |

## Development

```bash
git clone https://github.com/anderturing-debug/reviewbot.git
cd reviewbot
pip install -e ".[dev]"
pytest -v
ruff check .
```

## Architecture

```
reviewbot/
├── cli.py                  # Click CLI entry point
├── config.py               # YAML config management
├── commands/               # CLI command implementations
│   ├── review.py           # File/directory review
│   ├── diff.py             # Git diff review
│   ├── pr.py               # GitHub PR review
│   ├── explain.py          # Code explanation
│   ├── suggest.py          # Improvement suggestions
│   └── rules.py            # Custom rules management
├── analysis/               # Code analysis engine
│   ├── parser.py           # Tree-sitter parsing
│   ├── context.py          # Context assembly
│   ├── diff_analyzer.py    # Git diff parsing
│   └── dependency_graph.py # Import/dependency mapping
├── providers/              # AI provider abstraction
│   ├── anthropic.py        # Claude API
│   ├── openai.py           # GPT API
│   └── ollama.py           # Local Ollama
├── prompts/                # Prompt engineering
│   ├── review.py
│   ├── explain.py
│   └── suggest.py
├── github_integration.py   # PR fetching & comment posting
└── output.py               # Rich terminal formatting
```

## Why Open Source?

Code review shouldn't be a $100/month subscription. The AI API calls cost fractions of a penny. With Ollama, it's completely free.

reviewbot is MIT licensed. Use it, fork it, improve it.

## License

[MIT](LICENSE) — do whatever you want.
