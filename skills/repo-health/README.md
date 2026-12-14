# repo-health

Review a whole repository for drift and hygiene problems: docs that no longer
match the code, stale names, dead code, unnecessary complexity and hardening
gaps. It works in phases (baseline, per-component review, cross-cutting
consistency, fixes, verification, report), and every candidate must be
verified against the code before it is reported or fixed.

The operational instructions for AI agents live in [SKILL.md](SKILL.md).
Checklists and false-positive notes are in [references/](references/), and
the read-only helper scripts are in [scripts/](scripts/).

## Install

```
npx skills add zydo/skills --skill repo-health
```

or

```
gh skill install zydo/skills repo-health
```

## Use it for

- a repository-wide audit, sweep or health check;
- cleanup after a refactor or migration;
- "is the README still true?" across a codebase.

It is not for routine feature work or a single isolated fix.

## Requirements

- Git, for the tracked-file inventory the scripts use.
- Python 3 (standard library only) for the scripts. The project's own linters,
  type checker and tests need its pinned toolchain and any services it starts;
  when those are missing the sweep reports "setup needed" rather than a pass.

## Scripts

All scripts are read-only and print `file:line: message`. Their output is a
list of candidates to verify, not findings.

| Script | Finds |
|---|---|
| `scripts/doc_paths.py` | code-formatted paths in Markdown that do not exist |
| `scripts/ci_paths.py` | CI path filters and `hashFiles(...)` inputs that match no file |
| `scripts/doc_translations.py` | translated docs whose structure has drifted from the primary |
| `scripts/dead_code_hint.sh` | which dead-code tools fit the languages present |

The scripts' own tests run with `python3 -m unittest discover -s tests`.
