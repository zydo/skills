---
name: auto-resume
description: Resume Claude Code, Codex CLI, Grok Build or Antigravity CLI (agy) sessions by themselves once a usage wall, rate limit, relay quota or API outage lifts, typing a single "continue" only after a probe proves the endpoint answers again. Use when the user wants a session to carry on after its quota resets ("keep going when the limit resets", "resume me after the 5-hour wall", "watch this session overnight"), to turn auto-resume on, off or check its status, to install, test or retune the background job, or to teach it a wall message it missed. For fixed-interval keepalive nudges, use session-nudge instead.
---

# Auto-resume

One helper does everything. Run it with the Python 3.9+ on PATH:

```sh
python3 <this skill's directory>/scripts/auto_resume.py <action> [options]
```

It is the interface: do not edit the scheduler job, the state files or the
templates by hand, because the helper keeps them consistent with each other
and with this skill's location.

## Map the request to an action

| User says | Run |
|---|---|
| `on`, `enable`, "resume this session when the limit resets" | `on` |
| `off`, `disable` | `off` |
| nothing, `status`, "is it watching?" | `status` |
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
   cadence. A rejected probe costs no quota.
4. **Resumes once.** When a probe gets a real answer, the screen is read
   again. If the session is already running (Claude Code continues by
   itself after plan walls), or the wall is gone because someone continued
   by hand, nothing is typed. Otherwise one resume message is typed, usually
   seconds after the reset.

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

## Reference

Read [references/internals.md](references/internals.md) when you need the
details:
- the state directory and its files;
- `config.json` keys (probe cadence, timeout, a custom probe command, the
  resume message);
- the exact probe commands and shell;
- the macOS runtime snapshot;
- how opt-ins end on restart.
