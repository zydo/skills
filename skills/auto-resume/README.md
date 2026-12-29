# auto-resume

Resume Claude Code, Codex CLI, Grok Build and Antigravity CLI sessions that
stalled on a usage limit or an API outage. A background job watches the
terminals you opt in, tests the endpoint while one is stalled, and types a
"continue" message once it answers.

Agent instructions live in [SKILL.md](SKILL.md).

## Install

```
npx skills add zydo/skills --skill auto-resume
```

or

```
gh skill install zydo/skills auto-resume
```

## Supported

- **Agents:** Claude Code, Codex CLI, Grok Build and Antigravity CLI.
- **Terminals:** tmux, WezTerm and iTerm2, whose screens it can read.
- **Operating systems:**
  - macOS: launchd;
  - Linux: a systemd user timer, or cron.

  Terminal recovery does not work in a Windows console or GNU screen, because
  their screens cannot be read.
- **Python:** 3.11 or later.

## What you can ask for

- "Resume this session automatically when the limit clears"
- "Is auto-resume on?"
- "Test that it works"
- "Stop watching this session"

Opt-ins follow the process. After restarting the agent, turn it on again.
Only opt in sessions where unattended continuation is appropriate.

## How it works

A scheduler job runs every minute and handles each opted-in terminal:

![Watch loop: classify each read, probe only when walled, type the nudge only if the session is still stuck](assets/watch-loop.svg)

- **Watch.** Every two minutes by default it reads the last 12 non-empty lines
  of the screen. This is local and uses no tokens. A session that is working or
  waiting on a permission dialog is left alone.
- **Probe.** Only when a stall is visible, it sends a minimal fresh request
  through the same CLI. Probes can use quota. They keep their cadence even
  when the message names a reset time, so an early recovery is noticed.
- **Resume.** After a successful probe it reads the screen again and types only
  if the stall is still there. If a wall returns within ten minutes, it waits
  8, 32, then 60 minutes at the default cadence.

Unlike a fixed-schedule nudge, it does not type into healthy sessions or while
the limit still applies. For a fixed schedule, see
[session-nudge](https://github.com/zydo/skills/tree/main/skills/session-nudge).

Stall detection is heuristic. It matches the screen against
[wall_patterns.txt](scripts/wall_patterns.txt), which covers Claude Code's
`API Error:` prefix and known limit messages in English and Chinese. A probe
can also mislead if a provider switcher changed the CLI's settings after the
session started: the probe then reaches the new provider while the session
still uses the old one.

## Shared probes and background commands

Choose a separate non-secret pool name for each account, provider, endpoint,
model quota and profile. Use the same name only when the same probe can
actually test all participants. In particular, change the name when a proxy
switches upstream accounts. A localhost URL cannot establish quota identity.
The helper separates CLI types and probe command arguments automatically.
Credentials and routing hidden in environment variables or login shells are
not discovered. An unnamed terminal keeps its independent probe schedule.

Run these examples from the skill directory. The first command opts the
current terminal into the named pool. The other commands work without a
terminal or scheduler.

```sh
python3 scripts/auto_resume.py on --pool team-a
python3 scripts/auto_resume.py report --agent codex --pool team-a --error-file failure.log
python3 scripts/auto_resume.py wait --agent codex --pool team-a --timeout 1800
python3 scripts/auto_resume.py run --agent codex --pool team-a --retry-on-limit --max-retries 1 -- codex exec "Summarize README.md"
```

- Use `claude`, `codex`, `grok` or `agy` for `--agent`. Use `on` without
  `--pool` to opt a terminal back into independent probing.
- `report` reads the final 8 KiB of a failed command's diagnostics. Use a
  dedicated file for that attempt. It returns 0 for a recognized temporary
  failure, 1 for an unrecognized failure and 4 for a recognized auth error.
- `wait` returns immediately for a pool without a known wall. While limited,
  active callers elect a prober through SQLite. A report alone starts no
  daemon. Waiters return 0 on success, 3 on timeout, 4 on probe authentication
  failure and 130 on keyboard interruption. Invalid options return 2.
- `run` waits before executing the command. It passes stdout through and
  copies stderr to the caller. A failed command with a recognized wall reports
  it to the pool. By default the original exit code is returned. Opt in to
  bounded retries only for idempotent commands with repeatable inputs. Each
  retry launches a fresh process. Stdin is not rewound, output from failed
  attempts remains visible, and partial writes are not rolled back.
  `--timeout` limits each wait, not the wrapped command. Use a queue's own
  checkpoint and `report` / `wait` when it owns retries.

A pool cannot inspect or restart an agent's private in-process subtasks.
See [the offline comparison](benchmarks/README.md) for test boundaries.

## Configuration and troubleshooting

State, settings and the log live in `~/.local/state/auto-resume/`, or
`%LOCALAPPDATA%\auto-resume\` on Windows. `AUTO_RESUME_HOME` overrides both.
See [internals](references/internals.md) for probe commands, settings, adding
missed messages and the copy of the scripts that runs on macOS.

## Tests

From the skill directory, run `python3 -m unittest discover -s tests`.
`python3 scripts/auto_resume.py test` checks real scheduler delivery to a
throwaway terminal.
