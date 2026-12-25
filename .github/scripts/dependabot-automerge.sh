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

meta=$(gh api "repos/$REPO/pulls/$PR")
if ! jq -e --arg repo "$REPO" --arg sha "$SHA" '
  .state == "open" and .draft == false and .user.login == "dependabot[bot]" and
  .head.repo.full_name == $repo and .base.ref == "main" and
  .head.sha == $sha and (.head.ref | startswith("dependabot/"))
' <<<"$meta" >/dev/null; then
  echo "PR #$PR is ineligible or its head changed"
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
    if gh pr merge "$PR" --repo "$REPO" --rebase --match-head-commit "$SHA"; then
      echo "rebased and merged #${PR}"
    elif [ "$(gh pr view "$PR" --repo "$REPO" --json state --jq .state)" != "MERGED" ]; then
      echo "merge failed for #${PR}"
      exit 1
    fi
    break
  fi
  if [ "$mergeable" = "CONFLICTING" ]; then
    echo "not merging: PR #${PR} has conflicts"
    exit 0
  fi
  sleep 2
done

if [ "$mergeable" != "MERGEABLE" ]; then
  echo "not merging: mergeable state is still ${mergeable}"
  exit 0
fi

# A branch name can be reused. Delete only the merged head, even if
# another update arrives between the ref lookup and the push.
merged=$(gh api "repos/$REPO/pulls/$PR")
if ! jq -e --arg sha "$SHA" --arg repo "$REPO" '
  .merged == true and .user.login == "dependabot[bot]" and
  .base.ref == "main" and .head.repo.full_name == $repo and
  .head.sha == $sha and (.head.ref | startswith("dependabot/"))
' <<<"$merged" >/dev/null; then
  echo "No matching merged Dependabot head to remove."
  exit 0
fi
ref="refs/heads/$(jq -r '.head.ref' <<<"$merged")"
remote="$GITHUB_SERVER_URL/$REPO.git"
git init --bare --quiet "$RUNNER_TEMP/cleanup.git"
cd "$RUNNER_TEMP/cleanup.git"
git config credential.helper '!gh auth git-credential'
current=$(git ls-remote --heads "$remote" "$ref")
if [[ "$current" == "$SHA"$'\t'"$ref" ]]; then
  git push --force-with-lease="$ref:$SHA" "$remote" ":$ref"
fi
