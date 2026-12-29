# auto-resume internals

## Probes

One fresh-context, minimal request through the same CLI and sign-in the
session uses, so "probe OK" means "this session can talk again":

| Agent | Command |
|---|---|
| Claude Code | `claude -p "hello" --strict-mcp-config` |
| Codex CLI | `codex exec --skip-git-repo-check "hello"` |
| Grok Build | `grok -p "hello"` |
| Antigravity CLI | `agy -p "hello"` |

The probe runs in a scratch directory (`$STATE/probe-cwd`), so no project
context loads. It is wrapped in the user's own login shell (`$SHELL -lc`, or
`/bin/sh` when that shell is not POSIX, such as fish), so it carries the
proxy and provider exports the user's shells have and the scheduler job
lacks. There are three outcomes:
- `ok` requires exit 0 and nonempty stdout. A visible stall on the second
  screen read allows one resume even before the estimated reset.
- `limited` includes CC Switch quota protection. The watcher clears the
  consecutive error count and probes again on cadence. Reset timestamps
  are informational and include any explicit UTC offset.
- `error`: anything else. Probing continues, and after ten in a row it drops
  back to watching.

## config.json

| Key | Default | Meaning |
|---|---|---|
| `probe_minutes` | 2 | screen-read and probe cadence |
| `probe_timeout_seconds` | 90 | a probe running longer counts as an error |
| `probe_command` | "" | non-empty: used verbatim for every agent |
| `message` | resume text | the message typed on recovery; `{now}` is filled in |

`install --probe-minutes N --probe-timeout S` sets the first two.
`AUTO_RESUME_PROBE_CMD` overrides the probe command for one run, which is
how tests stub the endpoint.

## State

The state lives in `~/.local/state/auto-resume/`. On Windows it is
`%LOCALAPPDATA%\auto-resume\`, and `AUTO_RESUME_HOME` overrides both. It
holds:
- `include`: one line per opted-in PID, with the fields `tty`, `started`, `agent`,
  `state`, `probe`, `reset`, `recheck`, `perr`, `nudged` (last resume) and
  `strikes` (walls that came back within 10 minutes of a resume);
- `config.json`;
- `auto-resume.log`: every transition, probe and delivery. When it passes
  1 MB it is cut to its newer half;
- `patterns`: optional machine-local catalog lines, in the same format as
  `scripts/wall_patterns.txt`, merged on top of it;
- `verified`: marks a passing end-to-end `test`;
- `lock`: serializes scheduler ticks and opt-in edits.

To watch the wall path by hand, put a wall message on screen in an opted-in
session and follow `auto-resume.log`.

## macOS runtime snapshot

launchd agents have no Removable-Volumes grant, so they cannot read a
checkout on an external drive. The job therefore runs a copy of the runtime
files kept in `~/Library/Application Support/auto-resume/`. The copy is
refreshed as needed by `on`, `install` or `test`. Bare calls and `status` only inspect it.

## Shared state

Named terminal entries store a pool label and key. The optional `quota.db`
stores a digest of CLI, name and probe argv, status, next check, lease owner,
expiry, recovery time and backoff count. It stores no diagnostic text.
Keep this directory local to one user and machine.

A short SQLite transaction claims a probe. The request runs outside the
transaction. An expired owner can be replaced after the configured probe
timeout plus ten seconds. A result from a superseded owner cannot update the
row. Reports during an outage do not postpone the check. After a recovery,
another wall within ten minutes backs off by factors of four up to an hour
at the default cadence. A waiter can probe even when the scheduler is absent.
Terminal delivery still requires a fresh identity check and a visible stall.

## Restarts

Opt-ins are bound to the TUI's PID, start time and terminal. Restarting the agent (`--resume`, a
crash) ends the opt-in: `status` then reports disabled, and `on` must be run
again. Resumed fork sessions run under a daemon pty that no multiplexer pane
hosts, so their screen cannot be read. Plain tmux, WezTerm or iTerm2 sessions
are the reliable setup.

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
local `patterns` file in the state directory, which survives
skill updates.

On macOS the job runs a snapshot of these files. It is refreshed on the next
authorized `on`, `install` or `test`. A status check leaves the snapshot unchanged.

## When it resumed too early or too late

Read `auto-resume.log` in the state directory. Each wall logs the line it
matched and the reset time read from it, and each answered probe logs the
reply and whether the CLI settings changed after the session started. Compare
with the session's transcript and with the probe's own transcript, which names
the model that answered.
