#!/usr/bin/env bash
# Rebase-merge an open Dependabot pull request after its pull_request CI is green.
set -euo pipefail

: "${GH_TOKEN:?}"
: "${REPO:?}"
: "${SHA:?}"

if [ -z "${PR:-}" ] || [ "$PR" = "null" ]; then
  PR=$(gh api "repos/${REPO}/commits/${SHA}/pulls" --jq 'first(.[] | select(.state == "open") | .number) // empty')
fi

if [ -z "${PR:-}" ]; then
  echo "no open pull request for ${SHA}"
  exit 0
fi

meta=$(gh pr view "$PR" --repo "$REPO" --json state,author)
state=$(jq -r .state <<<"$meta")
login=$(jq -r .author.login <<<"$meta")

if [ "$state" != "OPEN" ]; then
  echo "PR #${PR} is ${state}"
  exit 0
fi

if [ "$login" != "dependabot[bot]" ] && [ "$login" != "app/dependabot" ]; then
  echo "PR #${PR} author is ${login}"
  exit 0
fi

runs=$(gh api "repos/${REPO}/actions/runs?head_sha=${SHA}&event=pull_request&per_page=100")

latest() {
  jq -c --arg name "$1" 'first(.workflow_runs[] | select(.name == $name)) // empty' <<<"$runs"
}

require_success() {
  local name=$1 row status conclusion
  row=$(latest "$name")
  if [ -z "$row" ]; then
    echo "waiting: ${name} has no pull_request run yet"
    exit 0
  fi
  status=$(jq -r .status <<<"$row")
  conclusion=$(jq -r .conclusion <<<"$row")
  if [ "$status" != "completed" ]; then
    echo "waiting: ${name} is ${status}"
    exit 0
  fi
  if [ "$conclusion" != "success" ]; then
    echo "not merging: ${name} concluded ${conclusion}"
    exit 0
  fi
}

require_success Validate
require_success Tests

integration=$(latest Integration)
if [ -n "$integration" ]; then
  status=$(jq -r .status <<<"$integration")
  conclusion=$(jq -r .conclusion <<<"$integration")
  if [ "$status" != "completed" ]; then
    echo "waiting: Integration is ${status}"
    exit 0
  fi
  if [ "$conclusion" != "success" ]; then
    echo "not merging: Integration concluded ${conclusion}"
    exit 0
  fi
else
  echo "Integration did not run for this pull request"
fi

mergeable=""
for _ in 1 2 3 4 5 6; do
  mergeable=$(gh pr view "$PR" --repo "$REPO" --json mergeable --jq .mergeable)
  if [ "$mergeable" = "MERGEABLE" ]; then
    if gh pr merge "$PR" --repo "$REPO" --rebase; then
      echo "rebased and merged #${PR}"
      exit 0
    fi
    state=$(gh pr view "$PR" --repo "$REPO" --json state --jq .state)
    if [ "$state" = "MERGED" ]; then
      echo "PR #${PR} is already merged"
      exit 0
    fi
    echo "merge failed for #${PR}"
    exit 1
  fi
  if [ "$mergeable" = "CONFLICTING" ]; then
    echo "not merging: PR #${PR} has conflicts"
    exit 0
  fi
  sleep 2
done

echo "not merging: mergeable state is still ${mergeable}"
exit 0
