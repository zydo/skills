---
name: session-nudge
description: Enable, disable, schedule, or check terminal keepalive nudges for Claude Code, Codex CLI, Grok Build, or Antigravity CLI (agy). Use for periodic nudges, one-time local reminders, or installing and testing their background scheduler.
metadata:
  version: "0.1.0"
---

# Session nudge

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

For a specified terminal, use `--pid N`. If the helper lists multiple candidate
PIDs, have the user identify the intended terminal before running a mutation.
Opt-ins follow the TUI process. After a restart, run `on` again if the user
wants nudges in the new process. Switching conversations within the same TUI
keeps its opt-in.

Report the helper's resulting state. For installation, first-run questions,
tests, or skipped deliveries, read [setup and troubleshooting](references/setup.md).

<!-- BEGIN SHARED: continuous-improvement -->
## Continuous improvement

Finish the user's task first. If you reproduced a problem in this skill or
verified a fix that would help other users, briefly explain what happened,
how you verified it, and what you would change. Ask whether the user wants
you to open a pull request at https://github.com/zydo/skills.

Only after explicit approval, check the latest upstream version. If the
issue remains, implement and test a focused fix, then open the PR. Use
minimal, sanitized examples. Keep private data, credentials, conversation
history, and project-specific details out of all upstream contributions.

Skip speculation, personal preferences, and trivial edits. If nothing
qualifies, say nothing about feedback.
<!-- END SHARED: continuous-improvement -->
