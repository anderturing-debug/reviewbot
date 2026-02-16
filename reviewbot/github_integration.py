"""GitHub integration for PR reviews.

Fetches PR details, diffs, and posts review comments via the GitHub API.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from github import Github, GithubException
from github.PullRequest import PullRequest

from reviewbot.providers import ReviewComment, Severity


@dataclass
class PRInfo:
    """Parsed PR information."""

    number: int
    title: str
    body: str
    base_branch: str
    head_branch: str
    diff_url: str
    changed_files: list[str] = field(default_factory=list)
    diff_text: str = ""


def get_github_client(token: str | None = None) -> Github:
    """Create a GitHub client.

    Args:
        token: GitHub token. Falls back to GITHUB_TOKEN env var.

    Returns:
        Authenticated Github client.
    """
    token = token or os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise ValueError(
            "GitHub token required. Set GITHUB_TOKEN environment variable or pass --github-token"
        )
    return Github(token)


def fetch_pr(
    repo_name: str,
    pr_number: int,
    token: str | None = None,
) -> PRInfo:
    """Fetch PR details and diff from GitHub.

    Args:
        repo_name: Full repo name (e.g., 'owner/repo').
        pr_number: PR number.
        token: GitHub token.

    Returns:
        PRInfo with PR details and diff.
    """
    gh = get_github_client(token)

    try:
        repo = gh.get_repo(repo_name)
        pr: PullRequest = repo.get_pull(pr_number)
    except GithubException as e:
        raise RuntimeError(f"Failed to fetch PR #{pr_number}: {e.data.get('message', str(e))}")

    # Get changed files
    changed_files = [f.filename for f in pr.get_files()]

    # Get diff via API
    import httpx

    diff_headers = {
        "Authorization": f"token {token or os.environ.get('GITHUB_TOKEN', '')}",
        "Accept": "application/vnd.github.v3.diff",
    }
    diff_url = f"https://api.github.com/repos/{repo_name}/pulls/{pr_number}"
    diff_resp = httpx.get(diff_url, headers=diff_headers, follow_redirects=True)
    diff_text = diff_resp.text if diff_resp.status_code == 200 else ""

    return PRInfo(
        number=pr.number,
        title=pr.title,
        body=pr.body or "",
        base_branch=pr.base.ref,
        head_branch=pr.head.ref,
        diff_url=pr.diff_url,
        changed_files=changed_files,
        diff_text=diff_text,
    )


def post_review_comments(
    repo_name: str,
    pr_number: int,
    comments: list[ReviewComment],
    summary: str = "",
    token: str | None = None,
) -> None:
    """Post review comments to a GitHub PR.

    Args:
        repo_name: Full repo name.
        pr_number: PR number.
        comments: Review comments to post.
        summary: Overall review summary.
        token: GitHub token.
    """
    gh = get_github_client(token)
    repo = gh.get_repo(repo_name)
    pr = repo.get_pull(pr_number)

    # Build review body
    body_parts: list[str] = []
    if summary:
        body_parts.append(f"## 🤖 reviewbot Review\n\n{summary}\n")

    # Count by severity
    counts: dict[Severity, int] = {}
    for c in comments:
        counts[c.severity] = counts.get(c.severity, 0) + 1

    if counts:
        stats = " | ".join(
            f"{sev.value}: {count}" for sev, count in sorted(counts.items())
        )
        body_parts.append(f"**Issues found:** {stats}")

    body = "\n".join(body_parts)

    # Build inline comments
    review_comments: list[dict] = []
    commit = pr.get_commits().reversed[0]  # latest commit

    for comment in comments:
        comment_body = f"{comment.severity_emoji} **{comment.severity.value}**: {comment.comment}"
        if comment.suggestion:
            comment_body += f"\n\n💡 **Suggestion:**\n```suggestion\n{comment.suggestion}\n```"

        review_comment: dict = {
            "path": comment.file,
            "body": comment_body,
        }

        if comment.end_line and comment.end_line != comment.line:
            review_comment["start_line"] = comment.line
            review_comment["line"] = comment.end_line
        else:
            review_comment["line"] = comment.line

        review_comments.append(review_comment)

    # Determine review event type
    has_critical = any(c.severity == Severity.CRITICAL for c in comments)
    event = "REQUEST_CHANGES" if has_critical else "COMMENT"

    try:
        pr.create_review(
            commit=commit,
            body=body,
            event=event,
            comments=review_comments,
        )
    except GithubException as e:
        # Fall back to posting a simple comment if review fails
        pr.create_issue_comment(body + "\n\n" + "\n".join(
            f"- **{c.file}:{c.line}** {c.severity_emoji} {c.comment}"
            for c in comments
        ))
