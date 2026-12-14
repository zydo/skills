---
name: repo-health
description: 'Review a whole repository for documentation drift, stale names, dead code, unnecessary complexity and hardening gaps. Use for repository-wide audits, sweeps or health checks, cleanup after a refactor or migration, and "is the README still true?" checks across a codebase. Excludes routine feature work and isolated fixes.'
---

# repo-health

Match the deliverable to the request. For an audit, verify and report findings.
For a cleanup, fix verified findings within scope and verify the changes.
Commit, publish, or monitor CI only when covered by the requested delivery.

The skill directory holds:

| File | Load at |
|---|---|
| `references/checklist.md` | Phase 1 and Phase 2 (the finding catalog) |
| `references/false-positives.md` | Phase 1, before acting on any static-analysis hit |
| `references/verification.md` | Phase 0 (baseline pitfalls), Phase 3 (regression proof) and Phase 4 |
| `references/pr-delivery.md` | Only when the delivery includes a PR, a PR plan or issue matching |
| `scripts/doc_paths.py` | Phase 2 (doc paths that do not exist) |
| `scripts/ci_paths.py` | Phase 2 (CI path filters that match no file) |
| `scripts/doc_translations.py` | Phase 2 (translated docs out of step) |
| `scripts/dead_code_hint.sh` | Phase 1 (which dead-code tools to run) |

Scripts are read-only, print `file:line: message`, and exit 0 when clean.
Their output is a list of candidates, not findings: verify each one.

## First-run setup

On a new machine or container, install and verify each tool the sweep needs
(the project's language toolchain, linters, test runner, and any services the
suite starts) before trusting a result. Do not assume PATH entries, cached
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
- Post a one-line progress note to the user at each phase change.

## Script location

Set REPO_HEALTH_SKILL to the actual directory containing this SKILL.md and run
bundled scripts by absolute path, e.g.
`python3 "$REPO_HEALTH_SKILL/scripts/doc_paths.py" <repo>`; the target repository
does not own these helpers. They need only Python 3 (stdlib). The project's
own linters and tests need its pinned toolchain and services: a missing
runner is "setup needed", not a passing check.

## Start: task list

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
   existing linters, formatter (check mode), type checker, full test suite
   (start local services if the suite needs them) and config validators.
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
5. **Scope check.** Honor the user's requested delivery mode. If fixes must
   be independent, record the current base SHA and create each concern's
   branch from that exact SHA, not from the preceding fix; verify each branch
   in isolation. Do not move the base by pulling again midway through the run.
   If part of the requested review or delivery is unavailable, continue with
   independent work and report the specific gap. Ask before materially
   changing the requested scope.

## Phase 1: Review per component

Load `references/checklist.md` and `references/false-positives.md`.
Work one component at a time. For each, apply the checklist sections:
exposure and hardening, failure semantics, dead code and structure, naming,
docs-vs-code drift inside the component. Run `scripts/dead_code_hint.sh` once
to see which dead-code tools fit the stack.

**Verify every candidate before fixing it:**
- Trace a realistic path from a real caller or input to the failure. No
  path, no finding.
- For "unused" claims, grep for every reference: code, tests, configs, docs,
  string-based dispatch, framework decorators, reflection, entry-point
  declarations in package manifests.
- Check `false-positives.md` before acting on a static-analysis hit.

Keep a running findings list: severity, `file:line`, evidence, planned fix
or reason to leave alone. Severity:
- **high**: exploitable exposure, data loss, or a documented path that is
  broken for users (install, deploy, main CLI);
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
- Every file or module path named in any doc exists, and every module that
  exists appears in listings that claim to be complete
  (`scripts/doc_paths.py` gives a first pass).
- Every documented CLI command and flag matches the real argument parser.
  When flags are generated from settings or dataclass fields, build the real
  flag set from those field names; a grep for `--flag` literals misses them.
- Every documented endpoint matches a real route (method and path), and no
  public route is missing from the endpoint tables.
- Documented config keys match the settings schema, sample configs, env
  templates and deployment manifests; comments describing defaults or
  fallbacks match the actual expressions.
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
  Re-push and re-check the affected checks until green.

## Phase 6: Report

Report to the user:
- findings by severity
- what was fixed, with commit references
- what was deliberately left alone, and why
- anything that needs a human decision
- project-specific facts worth saving to that project's own instruction
  files or memory (suggest; the skill never stores them)
- project-agnostic patterns that are not in `references/checklist.md` yet,
  or false positives that are not in `references/false-positives.md` yet,
  each as a candidate entry in that file's format (suggest; do not edit the
  skill during the sweep)
- when PR planning was requested, the PR planning summary from
  `references/pr-delivery.md`
