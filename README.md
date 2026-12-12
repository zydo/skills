# skills

A personal collection of [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

## Available Skills

### [auto-resume](skills/auto-resume/)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI sessions running in tmux, WezTerm or iTerm2 on macOS or Linux. When an opted-in session stalls on a usage wall, rate limit, relay quota or API outage, nothing is typed into it: a background OS job watches the screen, reads the reset time from the wall message when it names one, and probes the endpoint with a one-word request. The moment a probe gets a real answer, one "continue" goes into the session — usually seconds after the reset — unless it already resumed on its own or someone continued it by hand. Turn it on or off per session, teach it a wall message it missed, and let the first run install the scheduler job (launchd, systemd timer or cron) and verify delivery end to end.

```
npx skills add zydo/skills --skill auto-resume
```

or

```
gh skill install zydo/skills auto-resume
```

---

### [session-nudge](skills/session-nudge/)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI on macOS, Linux and Windows. A background OS job types a periodic "continue working" nudge into the terminals of opted-in agent sessions, so long-running sessions keep going instead of idling. Turn it on or off per session, set each session’s pace in plain language ("nudge every 20 minutes", optionally starting at a set time), schedule a single nudge at a local time, and let the first run install the scheduler job (launchd, systemd timer or cron, Task Scheduler) and verify delivery end to end.

```
npx skills add zydo/skills --skill session-nudge
```

or

```
gh skill install zydo/skills session-nudge
```

---

### [agent-readable](skills/agent-readable/)

For Python and TypeScript/JavaScript. Lets coding agents inspect an API in the project's own environment with the agent-readable and agent-readable-ts libraries — live signatures, the installed version's behavior and author notes — instead of guessing from memory. Also shows how to document your own APIs for agents: cross-method rules such as call order, preconditions and cleanup, and custom help where the generated summary falls short.

```
npx skills add zydo/skills --skill agent-readable
```

or

```
gh skill install zydo/skills agent-readable
```

---

## License

[MIT](LICENSE)
