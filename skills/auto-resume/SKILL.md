---
name: auto-resume
description: Manage automatic continuation of stalled Claude Code, Codex CLI, Grok Build or Antigravity CLI sessions after a usage limit or API outage clears. Use for unattended recovery, setup, status, testing and missed stall messages. Exclude requests to continue work now or nudge on a schedule.
metadata:
  version: "0.1.5"
---

# Auto-resume

Use the watcher only for unattended recovery or management of an existing setup.
“Resume”, “keep going” and “the quota is back, carry on” ask you to do the
work now. For a review or explanation inspect the files without running the helper.
If the user requests both immediate work and future recovery, handle each separately.

## Choose the action

Run `python3 <skill-directory>/scripts/auto_resume.py ACTION` with Python
3.11 or later. The helper owns scheduler configuration, runtime files and opt-ins.

| Request | Action |
|---|---|
| Bare invocation or check the current session | `status` (read-only) |
| Continue automatically after a limit or outage | `on` |
| Stop watching this session | `off` |
| Install or configure probes | `install [--probe-minutes N] [--probe-timeout S]` |
| Verify scheduler delivery to a disposable target | `test` |
| Remove the background job | `uninstall` |

For `status`, `on` and `off`, add `--pid N` to target a particular terminal.
Resolve ambiguous targets before making changes. Report the resulting state.
A restart or an upgrade from an opt-in without a process start time requires
a fresh opt-in.

Honor timing constraints. The watcher cannot delay activation until a given
time. If asked for delayed activation, leave it unchanged and explain the
limitation. A fixed-time or periodic terminal nudge is a separate request.

## Shared quota pools

When explicitly asked to share probes, use `on --pool NAME` on each terminal
that shares the same CLI, account, model quota and route. Use independent
monitoring when that identity is uncertain. For headless callers use
`report`, `wait` or `run` as documented in the [README](README.md).
Use automatic retries only for authorized, repeatable commands. Avoid retrying
a command that consumes stdin or may have committed side effects.

## Setup and testing

`on`, `install` and `test` can install or refresh the scheduler. Auto-resume
can read tmux, WezTerm and iTerm2. A Windows console or GNU screen cannot
supply the screen reads required for recovery.

Use `ASK-USER` output to identify missing prerequisites. Confirm optional
system changes such as installing tools, changing permissions or enabling
Linux lingering. Retry `test` after a concrete fix. Stop if the same failure
persists and report the remaining prerequisite and opt-in state.

Keep tests disposable unless the user explicitly authorizes sending real
input to a specific live terminal. Only then use `test --pid N --live-input`.
Check that no prompt or unfinished input could consume the message. A log
entry confirms a write attempt, not submission. Only a disposable test can
mark setup verified.

## Recovery and troubleshooting

Every two minutes by default the watcher checks the opted-in screen. It probes
with a fresh CLI request only after detecting a stall. When the probe succeeds,
it checks the screen again and resumes only if the stall remains visible.
Probes may consume quota. Reset times are estimates.

Read [internals](references/internals.md) for state, probe configuration,
missed wall messages, early or late recovery and the macOS runtime snapshot.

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
