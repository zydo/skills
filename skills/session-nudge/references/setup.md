# Setup and troubleshooting

## Scheduler and first run

`on`, `once`, `install`, and `test` can install or refresh the background job.
`status` queries the current configuration. `uninstall` removes the job and
retains opt-ins and logs.

Before delivery has been verified, setup and failure output can include
`ASK-USER [Header]` blocks. Use them to identify missing prerequisites. Reuse
an already installed supported terminal where possible. Ask before optional
system changes such as package installation, Linux lingering or starting a
cron service, Windows scheduler elevation, or a macOS Automation permission
reset. If the user needs to approve an OS prompt, tell them which prompt to
expect. The initial `on` or `once` may already have saved the opt-in.

Run `test` after addressing the relevant prerequisites. Retry when a concrete
fix has been applied. If the same failure persists, report the failing
prerequisite and the saved opt-in state.

## Verify delivery

`test` uses a disposable tmux, WezTerm, iTerm2, or Windows console target.
A pass verifies delivery to that target. `test --pid N --live-input` sends
real input to an existing agent terminal and checks the scheduler's delivery log. Use it only
when the user has authorized a live test in that terminal. A permission
prompt may consume the input. Verify the terminal is ready first. The log
cannot confirm submission. Only a disposable test marks setup verified.

The backend is launchd on macOS, a systemd user timer or cron on Linux, and
Task Scheduler on Windows. It checks opt-ins every minute. Inspect
`nudge.log` in the state directory for delivery and skip records. Use
`SESSION_NUDGE_HOME` if set, otherwise
`${XDG_STATE_HOME:-$HOME/.local/state}/session-nudge` on Unix or
`%LOCALAPPDATA%\session-nudge` on Windows.

## Diagnose a missed nudge

- Check `status` for the intended process. CLI workers outside the TUI can
  resolve a unique candidate in the current project directory. Use the
  helper's candidate list or process details to disambiguate.
- Delivery supports tmux, GNU screen, WezTerm, iTerm2 on macOS and Windows
  consoles. A plain Unix terminal without a supported channel logs a skip.
- An iTerm AppleEvent timeout (`-1712`) means iTerm was busy, not that the
  terminal is unsupported. The write is retried once in that tick. If it still
  fails, the opt-in stays due and the next scheduler tick tries again. The
  pace advances only after a write lands, so a timeout does not skip the nudge
  until the next interval.
- A Claude Code session hosted by `claude bg-pty-host` has a daemon-owned
  pty. For a viewer inside GNU screen, delivery resolves the session by its
  cc-daemon pty socket. A shared working directory alone cannot identify
  the viewer. Inspect the TUI's parent process and the viewer if delivery
  skips after a resume or fork.
