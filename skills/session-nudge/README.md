# session-nudge

Keep long-running coding-agent sessions from idling. A background job from the
OS scheduler types a "continue working" nudge into the terminals of the
sessions you opt in, at the pace you set for each one.

The operational instructions for AI agents live in [SKILL.md](SKILL.md).

## Install

```
npx skills add zydo/skills --skill session-nudge
```

or

```
gh skill install zydo/skills session-nudge
```

## Supported

- **Agents:** Claude Code, Codex CLI, Grok Build and Antigravity CLI (agy).
- **Operating systems and schedulers:**
  - macOS: launchd;
  - Linux: a systemd user timer, or cron;
  - Windows: Task Scheduler.
- **Terminals:**
  - tmux, GNU screen and WezTerm;
  - iTerm2 on macOS;
  - the Windows console.

  In a plain terminal outside these, the nudge is skipped and the skip is
  logged.
- **Python:** 3.11 or later.

## What you can ask for

Talk to the agent in plain language. For example:
- "turn on session nudge"
- "nudge this session every 20 minutes"
- "nudge every 30 minutes starting at 14:00"
- "nudge this Codex terminal once at 16:30"
- "turn it off"
- "is it on?"
- "test that it works"

A one-time nudge replaces any recurring schedule for the same session.
Opt-ins follow the PID, start time and terminal. Re-enable old records
that lack a start time after an upgrade. After the agent restarts, turn it on again
for the new session.

## How it works

A scheduler job runs `scripts/nudge.py fire` every minute. It types the nudge
into each opted-in session that is due, either at its own interval or at a
one-time moment. An explicit start time takes effect on the first tick at
or after that time. Changing the interval before the first nudge preserves
the requested start.

A bare invocation or status check is read-only. The first opt-in installs the job. It also asks about any missing prerequisite,
such as a macOS Automation permission, Linux lingering or Windows elevation.
A `test` then checks delivery end to end in a throwaway terminal.

State and the delivery log live in `~/.local/state/session-nudge/`. On
Windows they live in `%LOCALAPPDATA%\session-nudge\`, and
`SESSION_NUDGE_HOME` overrides both. See
[references/setup.md](references/setup.md) for setup and troubleshooting.

For resuming a session only once a usage wall lifts, rather than on a fixed
clock, see [auto-resume](https://github.com/zydo/skills/tree/main/skills/auto-resume).
