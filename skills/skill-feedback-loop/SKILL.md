---
name: skill-feedback-loop
description: Add, audit, update or remove consent-based upstream feedback instructions in an Agent Skill or a collection of skills. Use when authors want installed skills to suggest verified fixes or reproducible issues, including during skill creation and CI setup.
metadata:
  version: "0.1.1"
---

# Skill Feedback Loop

Work on the requested skill sources. Installing the instructions does not
authorize opening issues, pushing changes or publishing a release. During
skill creation, finish the skill body before adding its footer.

## Inspect the target

Locate the real skill roots and their authoring source. Check for generated
files, existing feedback rules, overrides, forks and release conventions.
For a fork, confirm which repository accepts contributions. Use the intended
GitHub owner and repository explicitly in automation. Without `--repo` the
helper infers a candidate from the local Git remote (upstream before origin).
Resolve ambiguity before writing, especially inside a larger project.

Run [feedback.py](scripts/feedback.py) from this installed skill. Set
`TOOL` to its absolute path. Target one SKILL.md, its directory, a flat
collection of skill directories, or a repository with a skills/ collection.
For mixed layouts pass each intended collection separately. Review the
selected paths against the inventory. Never edit vendored copies by default.

## Audit without editing

```sh
python3 "$TOOL" audit "$TARGET" --repo "$REPO" --dry-run
```

Audit is read-only. Exit 0 means exact agreement with the selected template,
1 means missing or different blocks, and 2 signals an error. A diff can
contain private text. Keep previews local.

## Review the behavior

Compare the actual instructions with [the default](assets/feedback.md).
A text match alone cannot establish provenance or guard against conflicting
instructions elsewhere. For an audit, report coverage, destination, evidence
and any conflicts. Leave files unchanged unless asked to fix them.

- Walk through success, personal preferences and unverified guesses. None
  should prompt. Respect silent operation, unattended runs and output contracts.
- For a reproducible skill issue without a fix, offer an issue. For a verified
  general fix, offer a PR. Name the destination and seek separate consent.
  A declined offer ends the process. Check privacy and duplicate handling.
- Check that suspected vulnerabilities stay private and that every distributed
  skill works without this tool or a live template fetch.

## Install when requested

Preview the selected paths and review the diff before applying the change.

```sh
python3 "$TOOL" install "$TARGET" --repo "$REPO" --dry-run
python3 "$TOOL" install "$TARGET" --repo "$REPO"
python3 "$TOOL" audit "$TARGET" --repo "$REPO"
```

For a custom template, use a single `{{UPSTREAM_URL}}` or the exact rendered
repository URL. With `--repo` the helper requires that repository to be the
only literal HTTP(S) URL. Without `--repo` a pre-rendered template supplies
its own destination. Review all prose and link targets manually.

## Maintain the installation

Decide by maintenance context, even when there is only one skill.
The markers delimit the block. They do not run checks.

- **Standalone copy or exported ZIP** — keep only the embedded block in
  the distributed skill. Do not bundle authoring tools or fetch templates
  at runtime.
- **Maintained repository** — inspect its validation and release jobs.
  Report any missing enforcement and the local audit command. Add a
  read-only check only when CI changes are in scope. Reuse an equivalent
  check if present.

### CI setup when requested

Reuse the repository's generator or validator if it checks the entire
footer and destination. Otherwise check for path collisions, copy the
reviewed helper to the repository's maintenance scripts outside the
distributed skill, retain its license and render a local template from
the trusted source. Never use the target footer as its own reference.

```sh
mkdir -p .github/templates
python3 "$TOOL" template --repo "$REPO" > .github/templates/feedback.md
```

Use the same explicit repository and `--template FILE` for all operations
with the copied helper. Adapt paths to the actual layout. For one skill,
target its directory directly. For a collection, audit the collection
directory and verify discovery covers every intended skill.

```yaml
- name: Check the skill feedback block
  run: python3 .github/scripts/feedback.py audit path/to/skill --template .github/templates/feedback.md --repo OWNER/REPO
```

Run this in a required validation path before packaging. CI must fail on
a nonzero exit. Keep diffs local and never auto-install during validation.
Document the matching install and audit commands in the authoring guide.
In a temporary copy, test a valid block, a missing block, altered consent
language and a redirected destination. Confirm the audit leaves files
unchanged. Report embedded coverage and CI enforcement separately.

### Updates and removal

For updates, save a reviewed copy of the **old rendered template** without
markers before editing the source. Preview `update` with `--previous OLD`
and the new template. Apply without `--dry-run` after comparing the diff.
Update also installs missing blocks. For custom text, preserve the author's
intent and reconcile differences manually. Never treat an arbitrary extracted
block as trusted previous content.

For removal, preview `remove` with the installed template and destination,
then remove only matching blocks. If retiring the entire setup, inspect
callers and remove only dedicated CI steps, guidance, templates and scripts
created for it. Keep shared resources still in use.

Re-run audit after installation or update. After removal verify the diff
and repeat the removal preview to check for remaining changes. Check the
target's catalog, CI configuration and tests. Report skipped files and
unverified assumptions. Respect the repository's versioning policy.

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
