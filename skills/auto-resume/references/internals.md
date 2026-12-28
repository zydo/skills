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
- `include`: one line per opted-in PID, with the fields `tty`, `agent`,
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
refreshed on every `status`, `on`, `install`, `test` and bare call, so an edit to the
skill, such as new catalog lines, reaches the running job at the next of
those commands.

## Restarts

Opt-ins are keyed by the TUI's PID. Restarting the agent (`--resume`, a
crash) ends the opt-in: `status` then reports disabled, and `on` must be run
again. Resumed fork sessions run under a daemon pty that no multiplexer pane
hosts, so their screen cannot be read. Plain tmux, WezTerm or iTerm2 sessions
are the reliable setup.
