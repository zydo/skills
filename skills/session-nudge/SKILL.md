---
name: session-nudge
description: Enable, disable, schedule, or check terminal keepalive nudges for Claude Code, Codex CLI, Grok Build, or Antigravity CLI (agy). Use for one-time or periodic input to an agent terminal and its scheduler. Exclude personal reminders.
metadata:
  version: "0.1.2"
---

# Session nudge

A nudge types and submits a continuation message to a coding agent.
If the intended recipient is unclear, clarify before scheduling. For a request
to add a one-time nudge alongside an existing recurrence, explain that this
would replace it and confirm the replacement before changing the schedule.

Run `python3 <skill-directory>/scripts/nudge.py <action> [options]` with Python
3.11 or later. The helper manages scheduler jobs and state.

| Request | Action |
|---|---|
| Bare invocation or check this session | `status` |
| Enable at the existing pace or configured default (initially 61 minutes) | `on` |
| Enable or change this session's cadence | `on --every N` |
| Schedule the first nudge, then repeat every N minutes | `on --every N --anchor-at HH:MM` |
| Schedule a single nudge | `once --at HH:MM` |
| Disable this session or cancel its one-time nudge | `off` |
| Verify scheduler delivery | `test` |
| Install or update the scheduler, optionally setting the default for new opt-ins | `install [--interval N]` |
| Remove the scheduler job | `uninstall` |

Convert intervals to whole minutes, with a minimum of one. Use local 24-hour
`HH:MM` for both time options. A time that has already passed rolls over to
tomorrow. An anchor is the first recurring delivery. `once` replaces an
existing recurrence, and `on` clears a pending one-time delivery.

For a specified terminal, use `--pid N` on schedule or status commands.
Keep `test` disposable unless a live test was explicitly requested. See [setup](references/setup.md) first. If the helper lists multiple candidate
PIDs, have the user identify the intended terminal before running a mutation.
Opt-ins follow the TUI process. After a restart, run `on` again if the user
wants nudges in the new process. Switching conversations within the same TUI
keeps its opt-in. Re-enable pre-upgrade records without a process start time.

Report the helper's resulting state. For installation, first-run questions,
tests, or skipped deliveries, read [setup and troubleshooting](references/setup.md).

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
