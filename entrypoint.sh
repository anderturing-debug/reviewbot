#!/bin/bash
set -e

# GitHub Action entrypoint for reviewbot
# Automatically reviews PRs when triggered

# Get PR number from GitHub event
PR_NUMBER=$(jq -r '.pull_request.number // empty' "$GITHUB_EVENT_PATH" 2>/dev/null || echo "")

if [ -z "$PR_NUMBER" ]; then
    echo "::error::This action must be triggered by a pull_request event"
    exit 1
fi

# Get repo name
REPO="${GITHUB_REPOSITORY}"

# Configure reviewbot
reviewbot config set provider "${REVIEWBOT_PROVIDER:-anthropic}" \
    --api-key "${REVIEWBOT_API_KEY}" \
    ${REVIEWBOT_MODEL:+--model "$REVIEWBOT_MODEL"}

# Run PR review and post comments
echo "::group::Reviewing PR #${PR_NUMBER}"
reviewbot pr "$PR_NUMBER" --repo "$REPO" --post --github-token "$GITHUB_TOKEN"
echo "::endgroup::"
