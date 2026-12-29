# auto-resume — resume coding-agent sessions the moment a usage wall lifts

Make Claude Code / Codex CLI / Grok Build / Antigravity CLI (agy) sessions that
have stalled on a usage wall (5-hour plan limit, weekly cap, relay quota,
gateway circuit-break, upstream outage) resume when a probe succeeds
and a second screen read confirms the session is still stalled.

This document explains what the skill does and how it works. The operational
instructions for AI agents (command table, ASK-USER flow, when to trigger) live
in [SKILL.md](SKILL.md).

## Install

```
npx skills add zydo/skills --skill auto-resume
```

or

```
gh skill install zydo/skills auto-resume
```

## Supported

- **Agents:** Claude Code, Codex CLI, Grok Build and Antigravity CLI (agy).
- **Terminals:** tmux, WezTerm and iTerm2, which are the ones whose screen it
  can read.
- **Operating systems:**
  - macOS: launchd;
  - Linux: a systemd user timer, or cron.

  On Windows the Task Scheduler job installs, but a console screen cannot be
  read, so walls are never seen. The same goes for GNU screen.
- **Python:** 3.9 or later.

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

## The problem

When a coding agent hits a usage wall, the session just sits there waiting for a
human. The common workaround is a periodic keepalive message typed into the
terminal on a fixed schedule, which has three failure modes:

- **Typed too early.** While the wall is still up, a typed message is rejected or
  piles up unsent in the composer — noise, not progress.
- **Typed too late.** Wall messages name their reset time, but a fixed schedule
  cannot use it: after the quota resets, the session stays idle until the next
  scheduled tick.
- **Noise for healthy sessions.** Typing into a terminal while the agent is mid-
  turn is pure interference, and schedule-based typing cannot tell working from
  walled.

The watcher looks for a stall near the bottom of the terminal, then
probes the endpoint with a fresh request. Recognition is heuristic.
Only opt in to sessions where automatic continuation is appropriate.
Probes can use quota.

## How it works

A scheduler job (launchd / systemd user timer / cron / Windows Task Scheduler)
runs `auto_resume.py fire` every minute. Each opted-in session TUI gets a loop:

![Watch loop: classify each read, probe only when walled, type the nudge only if the session is still stuck](assets/watch-loop.svg)

Key properties:

- **Screen reads are local** (tmux `capture-pane`, WezTerm `get-text`, iTerm2
  AppleScript `contents`): no tokens, no typing. Watching every 2 minutes is
  therefore not "waste on healthy sessions" — the only things that cost quota
  or disturb the session, probes and typed nudges, are gated behind the wall
  state.
- **Wall detection looks at the bottom of the screen** (last 12 lines). Error
  boxes and limit notices sit just above the input field; chat history lives
  higher up. The position window keeps old error text from misclassifying a
  healthy session.
- **CC Switch quota protection** keeps the watcher probing at the configured
  interval. A low-balance warning alone leaves the session idle.

## Wall recognition (scripts/wall_patterns.txt)

Three kinds of case-insensitive regex fragments, matched against the bottom of
the visible pane and against probe output:

| Prefix | Meaning | Examples |
|---|---|---|
| `@` | **stall marker**: any hit means an endpoint error occurred | `API Error: 503` |
| `!` | **exclusion**: errors a fresh identical request cannot get past — never a wall | `context window`, `sensitive content`, `invalid schema` |
| none | **known wall phrasing**: a hit on its own means walled | `usage limit reached`, `熔断`, `无可用渠道` |

The load-bearing insight: **Claude Code renders every surfaced endpoint error
with an `API Error: ...` prefix**. The model behind the CLI does not have to be
Claude — it can be any third-party model reached through a router, aggregator,
or failover gateway — and the gateway's own error text may be in any language
(`所有供应商已熔断，无可用渠道`,
`[1308][Usage limit reached for 5 hour. Your limit will reset at
2026-10-20 05:55:31]`, OpenRouter provider errors, …). As long as the error
surfaces in the TUI, the language-independent `@api error` marker catches it.
The explicit catalog adds coverage for agents without that prefix (codex and
grok render errors in their own words) and enables **reset-time parsing** from
the error text.

The catalog is mined from real corpora, not invented:

```sh
# all API-error wording this machine has ever surfaced
find ~/.claude/projects -name '*.jsonl' -mtime -45 -size -30M -print0 \
  | LC_ALL=C xargs -0 grep -h -oE 'API Error[^"\\]{0,160}' | sort -u
```

Real samples from this machine, all cataloged: `API Error: 503 所有供应商已熔断，
无可用渠道` (relay failover exhausted), `Request rejected (429) · [1308][Usage
limit reached for 5 hour. Your limit will reset at <ISO time>]` (relay quota
wall), Claude's native `Usage limit reached · continuing automatically · esc to
cancel`, and outage errors like `Can't reach the API server (ENOTFOUND)`. New
wording goes into the catalog following the recipe above; wording specific to
one machine's provider goes into `~/.local/state/auto-resume/patterns` (same
format, merged on top, survives skill updates).

**Busy beats wall.** If the bottom of the screen shows `esc to interrupt`
(the spinner of a running turn) or `esc to cancel` (a permission dialog), the
session is busy — even a freshly printed error line is being retried, and no
typing may happen.

## Endpoint probe

One minimal, **fresh-context** request per agent, through the same CLI and
authentication the session itself uses — so "probe OK" normally means "this
session can talk now". It does not when a provider switcher has rewritten the
CLI's settings since the session started: the fresh probe then reaches the new
provider while the session is still on the old, walled one. The watcher rechecks
the screen after a successful probe. If a wall returns within ten minutes of
a resume, it backs off for 8, 32, then 60 minutes.

| agent | probe command |
|---|---|
| claude | `claude -p "hello" --strict-mcp-config` |
| codex | `codex exec --skip-git-repo-check "hello"` |
| grok | `grok -p "hello"` |
| agy | `agy -p "hello"` |

- Runs in a scratch directory (`$STATE/probe-cwd`), so no project context loads.
- Wrapped in the user's own login shell (`bash -lc`, `zsh -lc`, ...; `/bin/sh`
  for a non-POSIX shell such as fish) to pick up proxy and provider
  environment the scheduler job's environment lacks.
- Outcome is three-valued: `ok` (a real answer came back), `limited` (the reply
  itself is wall text — try to parse a reset time from it), `error` (network,
  auth, or a broken CLI — retry on cadence; after 10 consecutive failures fall
  back to pure watching until the next wall sighting).
- **Reset-time parsing** (`parse_reset_time`): extracts the moment the wall
  names, in the shapes seen in real traffic — ISO `2026-10-20 05:55:31` (relay
  family), `resets at 7pm (Asia/Shanghai)` (named timezone), `resets Nov 17
  6:00pm` (month/day), `2:50 PM on 2 Jan` (day/month), ISO timestamps with
  UTC offsets and `in 2h 13m` (relative). These estimates appear in status.
  Probes continue on cadence so early recovery is detected. On a
  screen, only the bottom 12 lines are parsed and the newest message wins,
  because a reader may return the whole scrollback. A clock time that has
  already passed there marks an old notice, not tomorrow.
- `AUTO_RESUME_PROBE_CMD` (env) or `probe_command` (config.json) overrides the
  probe command verbatim — tests stub the endpoint this way.

## Resume delivery

After a successful probe the screen is **re-read once**: recent Claude Code
auto-continues after plan walls ("Usage limit reached · continuing
automatically"), and retry loops self-heal — if the session is running again on
its own, nothing is typed. Nor is it when the wall is no longer on screen
(someone continued by hand and the turn finished). Otherwise the resume nudge
goes into the terminal:

> `[HH:MM:SS TZ] Auto-resume: the endpoint answers again - the usage wall or
> outage has lifted. Continue working where you left off; ignore stale
> limit/error notices above.`

Delivery channels: tmux `send-keys`, WezTerm `send-text`, iTerm2 AppleScript.
Text first, then CR after 0.5s and a second CR after 1s — a CR in the same
burst as the text reads as part of a paste in Claude Code, so only the delayed
CRs submit.

## Scheduling and state

- Scheduler: launchd agent `local.auto-resume` (macOS) / systemd user timer /
  crontab / Windows Task Scheduler, running `fire` every minute. The state
  directory is file-locked, so overlapping ticks cannot double-act.
- Opt-ins in `~/.local/state/auto-resume/include` bind the PID to its start time and terminal.
  After upgrading, re-enable sessions whose old records lack the start time.
  Per-session fields include `tty`, `started`, `agent`, `state` (busy/idle/walled/unknown),
  `probe` (next probe time), `reset` (parsed reset time), `recheck` (next screen
  read), `perr` (consecutive probe failures).
- Behavior parameters live in `config.json`: `probe_minutes`,
  `probe_timeout_seconds`, `probe_command`, `message` (the resume nudge
  template). Every transition, probe, and delivery is logged to
  `auto-resume.log`.
- Unopted sessions cost nothing; with no opt-ins at all, each minute's `fire`
  is an empty query.

## The boot-volume snapshot (macOS-specific)

macOS TCC denies launchd background agents the Removable-Volumes permission:
when the skill lives on an external drive, a launchd-spawned python reading
`/Volumes/...` gets `Operation not permitted` (python even blocks forever
inside `open()`). So `install()` snapshots the runtime files (`auto_resume.py`,
`wall_patterns.txt`, `templates/`) onto the boot volume at
`~/Library/Application Support/auto-resume/`, and **the scheduler job runs the
snapshot**. `on`, `install` and `test` refresh the runtime as needed.
Bare invocation and `status` are read-only. Use `on` for an immediate opt-in.
Delayed activation is unsupported.

## Testing

- **Unit tests** (`tests/test_auto_resume.py`): classification of real wall
  wordings, position-window boundaries, busy/exclusion precedence, reset-time
  parsing per format, probe command construction and outcome classification,
  and every state-machine transition (first read schedules a probe; probe OK
  re-reads then delivers or stays silent; limited schedules the next round; ten
  failures fall back to watching; busy → wall → self-heal).
- **Live drill**: open an iTerm2 window showing a fake wall, stub the probe
  (`echo quota-ok`), run `fire`, and verify the full chain — screen read →
  classify → probe scheduled → probe → re-read → resume nudge actually typed
  into the pane.
- **Official e2e**: `auto_resume.py test` makes the real scheduler job fire at
  a throwaway terminal and checks the nudge arrived; a PASS writes `verified`
  and closes the first-run ASK-USER flow on that machine.

- **Live target**. Only `test --pid N --live-input` sends a real message to an existing terminal. The delivery log cannot confirm submission.

## Layout

```
auto-resume/
├── SKILL.md                 # agent-facing operational instructions
├── README.md                # this document
├── assets/watch-loop.svg    # diagram of the watch loop, embedded above
├── references/internals.md  # probes, config keys, state files, restarts
├── scripts/
│   ├── auto_resume.py       # everything: terminal discovery, screen reads,
│   │                        # classification, probing, delivery, scheduler
│   └── wall_patterns.txt    # wall catalog (@ markers / ! exclusions / phrasings)
├── templates/               # launchd plist / systemd units / crontab / schtasks XML
└── tests/test_auto_resume.py
```

State directory: `~/.local/state/auto-resume/` (macOS runtime snapshot:
`~/Library/Application Support/auto-resume/`; `AUTO_RESUME_HOME` overrides).
