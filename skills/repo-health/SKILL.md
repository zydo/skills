---
name: repo-health
description: 'Review a whole repository for documentation drift, stale names, dead code, unnecessary complexity and hardening gaps. Use for repository-wide audits, sweeps or health checks, cleanup after a refactor or migration, and "is the README still true?" checks across a codebase. Excludes routine feature work and isolated fixes.'
metadata:
  version: "0.1.3"
---

# repo-health

Match the deliverable to the request. For an audit, verify and report findings.
For a cleanup, fix verified findings within scope and verify the changes.
Commit, publish, or monitor CI only when covered by the requested delivery.

The skill directory holds:

| File | Load at |
|---|---|
| `references/checklist.md` | Phase 1 and Phase 2 (only applicable sections of the finding catalog) |
| `references/false-positives.md` | Phase 1, before acting on any static-analysis hit |
| `references/verification.md` | Phase 0 (baseline pitfalls), Phase 3 (regression proof) and Phase 4 |
| `references/pr-delivery.md` | Only when the delivery includes a PR, a PR plan or issue matching |
| `scripts/tool_hints.sh` | Phase 1 (which dead-code, dependency, vulnerability, duplication, secret and workflow tools fit) |
| `scripts/doc_paths.py` | Phase 2 (doc paths, links and anchors that do not resolve) |
| `scripts/ci_paths.py` | Phase 2 (CI path filters that match no file) |
| `scripts/ci_hardening.py` | Phase 1 (workflow pinning, token permissions, injection) |
| `scripts/env_vars.py` | Phase 2 (env vars read but undocumented, or documented but unread) |
| `scripts/doc_translations.py` | Phase 2 (translated docs out of step) |

Scripts are read-only, print `file:line: message`, and exit 0 whether or not
they find anything. The Python scripts take `[REPO_ROOT] [--since REV]`; with
`--since` they include nonignored untracked files alongside tracked files
and keep only candidates tied to changes since REV (see Scope below).
Verify each candidate before reporting a finding.

## Scope

Determine scope before tool installation, baseline checks or scans.
For a focused question such as README accuracy, trace the claims through the
relevant code, examples and CI. Use the matching checklist sections and
helpers. Run only the commands needed to resolve those claims. Explain any
unverified claims and report the result. Expand into service-backed tests,
history scans or a wider audit only if requested or necessary to verify a
specific issue.

For a repository sweep or refactor cleanup, choose the range first.
Cleanup after a named refactor, migration or branch is a change
range; on a large repository, use one when the user's goal allows it.
Record the base revision (`git merge-base`, the tag before the
migration, or what the user names). Review the changed files, everything
that refers to them (callers of renamed symbols, docs, CI filters,
configs) and a grep for the old names; run the scripts with
`--since <base>`. Name the range in the report.
Honor the user's requested delivery mode. If fixes must be independent,
record the current base SHA and create each concern's branch from that
exact SHA, not from the preceding fix; verify each branch in isolation.
Do not move the base by pulling again midway through the run. If part of
the requested review or delivery is unavailable, continue with
independent work and report the specific gap. Ask before materially
changing the requested scope.

## First-run setup

Verify the tools the agreed scope needs
(the project's language toolchain, linters, test runner, and any services the
suite starts) before trusting a result. Keep setup local to the task.
Do not assume PATH entries, cached
dependencies, data mounts or running services exist. A missing tool or service
is a "setup needed" gap for the report, not a passing check. The skill path is
the directory of the SKILL.md you loaded.

## Rules (always apply)

- Verify every finding before fixing it; verify every fix before committing it.
- Never skip, disable or weaken a test, a lint rule or a CI check to get green.
- Never rewrite published history or force-push unless the project's rules say so.
- Ask the user only for decisions that are really theirs: scope changes,
  user-visible behaviour or API changes, deleting data. Everything else has a
  sensible default; take it and mention it in the report.
- Prefer fewer, correct changes over many speculative ones. "Found, not
  fixed, because..." is a valid outcome.
- Never discard uncommitted work that was there before the sweep.
- Never copy a secret's value into notes, commits, issues or the report:
  cite `file:line` and the kind of secret.
- Post a one-line progress note to the user at each phase change.

## Script location

Set REPO_HEALTH_SKILL to the actual directory containing this SKILL.md and run
bundled scripts by absolute path, e.g.
`python3 "$REPO_HEALTH_SKILL/scripts/doc_paths.py" <repo>`; the target repository
does not own these helpers. They need only Python 3.11+ (stdlib). The project's
own linters and tests need its pinned toolchain and services: a missing
runner is "setup needed", not a passing check.

## Start a sweep

Create a task list at the start (task tool, or inline progress notes when the
session has none) with "baseline and inventory" as the first
task. Once the inventory (Phase 0, step 4) names the components, add one task
per deployable component, plus:
- "docs/config/CI consistency"
- "verify results and complete any requested delivery steps"
- "report"

## Phase 0: Ground rules and baseline

1. **Identify the baseline.** Use the requested branch or checkout. Preserve
   existing edits. Fetch when the task needs a current remote baseline, and
   update the working branch only when the requested scope calls for it.
2. **Read the project's rules before changing anything**: contributor guides,
   agent instruction files (e.g. `CLAUDE.md`, `AGENTS.md`, `.cursorrules`,
   `CONTRIBUTING*`), and the user's stored preferences or memory. Commit
   identity, signing, trailers, branch policy, PR or direct push, whether
   committing/pushing is allowed at all, and which languages the docs are kept
   in all come from there, never from defaults. Rules the user stated in this
   conversation win over everything. If the delivery includes a PR, load
   `references/pr-delivery.md` now.
3. **Baseline.** Read the project's installation instructions, then run the
   checks relevant to the agreed scope. For a full sweep, include linters,
   formatter (check mode), type checker, tests and config validators.
   Record every pre-existing failure. Nothing is fixed until the baseline is
   known, so the sweep is never blamed for old failures and never hides
   them. Read the baseline pitfalls in `references/verification.md` §1
   first: pinned toolchains, harness ports, hooks that rewrite files,
   tests not runnable here, and keeping credentials out of container or VM
   test inputs.
4. **Inventory**: deployable components; entry points (CLIs, servers,
   workers, schedulers); **every externally reachable surface** (routes,
   proxies, webhooks, CLI arguments, file inputs); config sources (env files,
   config files, settings classes, deployment manifests); docs (READMEs in
   every language, design docs, diagrams, inline usage text); CI workflows.
   Then complete the task list above.

## Phase 1: Review per component

Load applicable sections of `references/checklist.md` and `references/false-positives.md`.
Work one component at a time. For each, apply the checklist sections:
exposure and hardening, failure semantics, dead code and structure, naming,
docs-vs-code drift inside the component, dependencies.
Use `scripts/tool_hints.sh` to identify relevant tools. Choose checks for the
requested scope. Keep full-history scans for reviews that include history.
Run `scripts/ci_hardening.py` when reviewing workflows.

**Verify every candidate before fixing it:**
- Trace a realistic path from a real caller or input to the failure. No
  path, no finding.
- For "unused" claims, grep for every reference: code, tests, configs, docs,
  string-based dispatch, framework decorators, reflection, entry-point
  declarations in package manifests.
- Check `false-positives.md` before acting on a static-analysis hit.

Keep a running findings list: severity, checklist ID (`E3`, `C13`, or `new`
when no entry covers it), `file:line`, evidence, planned fix or reason to
leave alone. Severity:
- **high**: exploitable exposure, a live secret in the tree or history,
  data loss, or a documented path that is broken for users (install,
  deploy, main CLI);
- **medium**: silent gaps (CI filters that never fire, tests that cannot
  fail, unguarded sibling routes) and docs that mislead an operator;
- **low**: dead code, stale names, cosmetic doc drift.

On a large repository (many components, or more than one session's worth
of reading), give each component's review to a read-only subagent with the
checklist sections and the verification rule above, and ask for findings
in the same format. Re-verify each returned finding yourself before acting
on it.

## Phase 2: Cross-cutting consistency

Good candidate for a **read-only parallel subagent** while the main agent
runs tests. Give it these checks explicitly and ask for concrete `file:line`
mismatches only, no fixes:
- Every file or module path named in any doc exists, every relative link
  and `#anchor` resolves, and every module that exists appears in listings
  that claim to be complete (`scripts/doc_paths.py` gives a first pass).
- Every documented CLI command and flag matches the real argument parser.
  When flags are generated from settings or dataclass fields, build the real
  flag set from those field names; a grep for `--flag` literals misses them.
- Every documented endpoint matches a real route (method and path), and no
  public route is missing from the endpoint tables.
- Documented config keys match the settings schema, sample configs, env
  templates and deployment manifests; comments describing defaults or
  fallbacks match the actual expressions. Environment variables the code
  reads match the templates and docs (`scripts/env_vars.py` gives a first
  pass).
- Committed generated files (schemas, clients, CLI reference pages,
  snapshots) match a fresh regeneration with the pinned generator, and
  dependency manifests match their lockfiles.
- Translated docs say the same thing: same sections, rows, commands and
  caveats (`scripts/doc_translations.py` gives a first pass).
  Inventory language directories too: filename grouping alone cannot compare
  `docs/en/guide.md` with `docs/zh/guide.md`.
- CI workflows and task runners (`Makefile`, `package.json` scripts,
  `justfile`) reference paths, files and commands that exist; check git
  history for what a missing script was renamed to. Change-detection
  filters (`paths:`, per-step source dependencies) included
  (`scripts/ci_paths.py` gives a first pass).
- Inline docstrings and usage text never recommend a command that is harmful
  in the documented context.

A subagent report is a list of claims. Re-check each one against the code
before editing; drop the ones that do not hold.

## Phase 3: Fix, with proportionality

For an audit that only requests findings, proceed to the report after review.

- Make the minimal change that removes the problem. When the defect is a
  pattern (an expression, a quoting mistake), grep for every copy of it
  before fixing; an upstream issue for it may already list them. Real but
  disproportionate findings get reported, not built.
- Behavioural fixes get a regression test, and the test must be **proven to
  fail without the fix** (see `references/verification.md`, stash-revert
  proof) before it is trusted.
- When code moves or is renamed, update every reference in the same change:
  code, tests, docs in every language, design docs, comments, examples.
- Refactor only to remove dead or duplicated code or a real hazard (fold a
  single-consumer module into its consumer, extract one helper for
  duplicated error handling).

## Phase 4: Verify

Follow `references/verification.md`:
- Linter, formatter in check mode, type checker, full test suite including
  service-backed tests. Compare against the Phase 0 baseline: no new
  failures, and fixed ones stay fixed.
- Smoke-run every touched CLI or entry point against real or representative
  data, not only its unit tests.
- Validate deployment configs with each supported tool version, especially
  the documented minimum.
- Re-read the full diff adversarially: what would CI, a reviewer or an
  attacker reject? Check for stray debug code, scratch files and secrets.

## Phase 5: Commit, push, confirm

For PR plans, issue matching or PR creation, follow
`references/pr-delivery.md`.

Commit or publish only when the requested delivery authorizes it and the
project rules allow it (Phase 0, step 2). Otherwise, report the verified
working-tree result or review findings.
- Logical commits, per component or per concern. Messages explain *why*.
- Follow the project's commit rules exactly (identity, signing, trailers,
  language). Never commit secrets, local config, scratch files or caches.
- After publishing, inspect CI on the pushed commit and, for PRs, actionable
  review follow-ups. Compare failures with the base and equivalent environment before
  editing: fix failures caused by the PR, and report unrelated baseline or
  infrastructure failures unless their repair was separately authorized.
  Re-check after a verified correction. Report a persistent blocker.

## Phase 6: Report

Report to the user:
- the scope covered: whole repository, or the change range and its base
- findings by severity, one line each:
  `severity | ID | file:line | what is wrong | fixed (commit) / left (why)`;
  secrets redacted
- anything that needs a human decision
- project-specific facts worth saving to that project's own instruction
  files or memory (suggest; the skill never stores them)
- project-agnostic patterns that are not in `references/checklist.md` yet
  (the findings marked `new`), or false positives that are not in
  `references/false-positives.md` yet, each as a candidate entry in that
  file's format (suggest; do not edit the skill during the sweep)
- when PR planning was requested, the PR planning summary from
  `references/pr-delivery.md`

<!-- BEGIN SHARED: continuous-improvement -->
## Continuous improvement

Finish the task first. Skip feedback in unattended runs or when the user
requires an exact output format. Collect no telemetry.

Only raise a reproducible problem in this skill or a verified improvement
that would help others. Skip trivial edits and project-specific preferences.
For suspected vulnerabilities, suggest private reporting and stop.

Briefly explain the evidence and proposed change. Ask once for explicit
permission to open a pull request for a tested fix or an issue for an
unresolved problem at https://github.com/zydo/skills.
Respect a refusal. Permission for the task does not cover a contribution.

Only after approval, verify the destination and check the latest code,
existing reports and contribution rules. Stop if already addressed.
Test fixes in an isolated checkout. Share only minimal, sanitized examples.
Exclude secrets, private code, local paths and conversation history.
If the destination, scope or submission type changes, obtain fresh approval.
<!-- END SHARED: continuous-improvement -->
