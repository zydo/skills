# PR delivery

Load only when the requested delivery includes a pull request, a PR plan,
or matching fixes to issues. An audit or a local cleanup does not need it.

## Before preparing a PR (Phase 0)

Check the current target's template and rules for issue-first policies,
acknowledgements, CLA/DCO or other agreements, required reviewers, labels,
base/fork conventions, and required checks. Use the template's sections and
checklist accurately; do not invent issue links, acknowledgements,
screenshots, or completed checks. Follow the user's explicit delivery
choices where they override a project default.

## Issue matching

When the user requests PR plans, stop before push, PR creation, issue
comments or issue association unless separately authorized. For requested
issue matching, resolve the target repository (a fork may have issues
disabled), search current issues and open PRs, and compare the reported
trigger and root cause with the actual fix. Keyword overlap does not prove
that a commit closes an issue. Plan an issue reference only for a verified
match; otherwise plan a no-issue PR and note any project rule requiring
prior discussion. Report an existing equivalent PR so the user can avoid a
duplicate.

## Creating the PR

When PR creation is authorized, verify the remote base is still the
intended target before pushing. Fill in the repository's current PR
template, check any acknowledgement or agreement requirement, and
accurately report local checks and any checks that will run only after
publication.

## PR planning summary (report)

Read the target's PR rules (contributor guide, PR template, issue
templates, and the CI workflows that gate or auto-close PRs) and summarize:
- whether PRs from non-collaborators are accepted, or auto-closed;
- whether a maintainer must explicitly approve the contributor before a PR,
  how that approval is given, and whether the user's account already has it
  (check approval lists or permissions; do not guess);
- whether an issue or discussion must come first, and which template;
- required checks, files contributors must not touch (e.g. changelogs),
  agreements (CLA/DCO), and timing or volume limits.

End with a recommended route (direct PR, issue first, or keep local), and
note where these rules change earlier advice in the report.
