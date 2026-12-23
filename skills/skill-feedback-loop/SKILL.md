---
name: skill-feedback-loop
description: Add, audit, update or remove consent-based upstream feedback instructions in an Agent Skill or a collection of skills. Use when authors want installed skills to suggest verified fixes or reproducible issues, including during skill creation and CI setup.
metadata:
  version: "0.1.0"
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

```sh
python3 "$TOOL" audit "$TARGET" --repo "$REPO" --dry-run
python3 "$TOOL" install "$TARGET" --repo "$REPO" --dry-run
python3 "$TOOL" install "$TARGET" --repo "$REPO"
python3 "$TOOL" audit "$TARGET" --repo "$REPO"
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

## Maintain the installation

For one skill, keep only the embedded block. For a collection, reuse its
existing generator where possible. Otherwise copy the helper into the target's
maintenance scripts and save the output of the following command as its shared
template. Check for path collisions before creating either file.

```sh
python3 "$TOOL" template --repo "$REPO"
```

Pass `--template FILE` to the copied helper for every operation. A rendered
template pins the destination even in forks. In an existing Python CI job add
a read-only check such as the following, adapting paths to the target.
Document the matching install command for future skills in the repo's
authoring guide. Keep changes to CI within the requested scope.

```yaml
- run: python3 .github/scripts/feedback.py audit skills --template .github/templates/feedback.md --repo OWNER/REPO
```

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
