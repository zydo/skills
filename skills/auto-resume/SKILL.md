---
name: auto-resume
description: 'Background watcher for Claude Code, Codex CLI, Grok Build and Antigravity CLI (agy) terminals: once a session stalls on a usage limit, rate limit, relay quota or API outage, it waits until the endpoint answers again, then types one "continue" into that terminal by itself. Use only when the user asks for that unattended continuation ("when the 5-hour limit resets, continue this Codex session automatically", "resume this session once the API is back") or to manage it: turn it on or off, check whether it is on (including "that auto-resume from earlier"), install, test or retune it, or teach it a missed wall message. Not for continuing work now: "resume", "continue until done", "keep going" or "the quota is back, carry on" ask you to do the task yourself, even after a crash, limit or outage. Not for discussing or improving this skill, fixed-time or periodic nudges (session-nudge), restarting crashed processes, or resuming a render, download or file from a checkpoint.'
metadata:
  version: "0.1.0"
---

# Auto-resume

## Before running anything

Decide what the user wants you to do, and act on that:

- **Take over unfinished work now** (resume, continue until done, keep
  going, the limit is back): do the work yourself. Look at the project,
  the conversation, logs or checkpoints and carry on. A mention of a
  crash, limit, outage or lost connection does not call for this helper,
  and "until done" or "don't stop" do not authorize installing or turning
  on a background job.
- **Continue a stalled CLI session by itself later**, once a limit resets or
  an outage ends, or manage that automation (on, off, is it on, test,
  retune; "turn off that auto-resume from earlier" counts): use the helper
  below. The user does not have to name the skill.
- **Discuss, review or improve this skill** (did it misfire, write up
  changes, explain how it works): read files as needed, but run no action,
  not even `status`. On a machine without the background job, `status`,
  `on`, `install`, `test` and a call without an action all create it.
- **Both now and later** ("continue now; if the limit hits again, resume by
  itself"): do the current work, and handle the automation as its own
  request. Ask one short question only when you must decide whether to turn
  the automation on and the request leaves it open.

Fixed-time or periodic nudges belong to session-nudge. Restarting a crashed
process, or resuming a render, download or file from a checkpoint, is the
task itself, not this skill.

## The helper

One helper does everything. Run it with the Python 3.9+ on PATH:

```sh
python3 <this skill's directory>/scripts/auto_resume.py [action] [options]
```

It is the interface: do not edit the scheduler job, the state files or the
templates by hand, because the helper keeps them consistent with each other
and with this skill's location.

## Map the request to an action

| User says | Run |
|---|---|
| `on`, `enable`, "resume this session when the limit resets" | `on` |
| `off`, `disable` | `off` |
| nothing (just the skill's name) | no action: turns it on if it is off, otherwise only reports status |
| `status`, "is it watching?" | `status` |
| about another terminal | add `--pid N` |
| "probe every 5 min", "give probes longer" | `install --probe-minutes 5` / `--probe-timeout S` |
| "test it", or the first use on a machine | `test` |
| remove the background job | `uninstall` |

Report the helper's one-line result in the user's language. A time in the
request ("on at 10:45") does not apply here: auto-resume acts when the wall
lifts, not on a clock, so turn it on now and say so.

## What it does, and why it waits

A scheduler job runs `fire` every minute. For each opted-in terminal it:

1. **Watches.** Every couple of minutes it reads the visible screen (tmux,
   WezTerm or iTerm2; a local read, no tokens). A running turn
   (`esc to interrupt` / `esc to cancel`, permission dialogs) is left alone.
2. **Recognizes a wall** at the bottom of the screen: an endpoint error
   marker such as Claude Code's `API Error:` prefix, or a known wall phrasing
   from `scripts/wall_patterns.txt`. Errors a fresh request cannot get past
   (context window, content policy, invalid schema, model not supported) are
   excluded, since resuming would only fail again.
3. **Probes instead of typing.** A message typed into a walled session is
   rejected or piles up, so nothing is typed. A fresh one-word request
   (`claude -p`, `codex exec`, `grok -p`, `agy -p`) tests the endpoint. If
   the wall names its reset time (`resets 7pm (Asia/Shanghai)`,
   `reset at 2026-10-20 05:55:31`, `in 2h 13m`, `Refreshes in 2h 13m`), a
   single probe is scheduled just after it; otherwise probes run on the
   cadence. A rejected probe costs no quota. An answered probe never
   overrides a reset time still ahead on the session's own screen: after a
   provider switch, a probe can reach an endpoint the session does not use.
4. **Resumes once.** When a probe gets a real answer, the screen is read
   again. If the session is already running (Claude Code continues by
   itself after plan walls), or the wall is gone because someone continued
   by hand, nothing is typed. Otherwise one resume message is typed, usually
   seconds after the reset. If the wall is back within 10 minutes, the next
   tries wait longer (8, 32, then 60 minutes).

Ten failed probes in a row (network, auth, a broken CLI) drop back to
watching; the next wall sighting probes again. An opted-in session that
exits is forgotten, so a reused PID is never probed or typed into.

## First run on a machine

`status`, `on`, `install` and `test` create the background job (launchd,
systemd timer or cron, Task Scheduler) when it is missing. Until an
end-to-end `test` has passed, their output carries `ASK-USER [Header]`
setup questions. Ask each one with the question tool, do what the chosen
option says, then run `test` until it passes. These are typically:
- the macOS Automation permission for iTerm2;
- Linux lingering for the systemd timer;
- moving the session into tmux, WezTerm or iTerm2. GNU screen and Windows
  consoles cannot be read, so walls are never seen there.

`test` proves the scheduler-to-terminal path: a throwaway terminal receives
and submits the message. The wall path itself is covered by the unit tests.

## When a wall was missed

Extend `scripts/wall_patterns.txt` from real wording, not guesses. A pattern
that is too broad would type into healthy sessions, and one that is never
seen only adds noise. Sources:
- Claude Code transcripts:
  ```sh
  find ~/.claude/projects -name '*.jsonl' -mtime -45 -size -30M -print0 \
    | LC_ALL=C xargs -0 grep -h -oE 'API Error[^"\\]{0,160}' | sort -u
  ```
- the screen as it sits right now;
- another CLI's own logs or the strings its binary shows.

There are three kinds of line, all case-insensitive regex:
- `@` stall markers;
- `!` exclusions;
- bare lines, which are known wall phrasings.

Only the bottom 12 screen lines and the probe output are matched. Add
narrowly, note the source in a comment, and prefer one general fragment over
near-duplicates. Wording specific to one machine's relay belongs in the
local `patterns` file instead (see the reference below), which survives
skill updates.

On macOS the job runs a snapshot of these files. It is refreshed on the next
`status`, `on`, `install` or `test`, so run one after editing the catalog.

## When it resumed too early or too late

Read `auto-resume.log` in the state directory. Each wall logs the line it
matched and the reset time read from it, and each answered probe logs the
reply and whether the CLI settings changed after the session started. Compare
with the session's transcript and with the probe's own transcript, which names
the model that answered.

## Reference

Read [references/internals.md](references/internals.md) when you need the
details:
- the state directory and its files;
- `config.json` keys (probe cadence, timeout, a custom probe command, the
  resume message);
- the exact probe commands and shell;
- the macOS runtime snapshot;
- how opt-ins end on restart.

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
