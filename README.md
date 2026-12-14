# skills

A personal collection of [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

## Available Skills

Each skill's README covers installation, supported platforms and details.

---

### [auto-resume](skills/auto-resume/)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI. When a session stalls on a usage limit or an API outage, it waits until the service answers again, then has the session continue by itself.

---

### [session-nudge](skills/session-nudge/)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI. Types a periodic "continue working" nudge into the sessions you choose, so long-running work does not sit idle.

---

### [agent-readable](skills/agent-readable/)

For Python and TypeScript/JavaScript. Lets coding agents look up an API as it really is in your project instead of guessing, and shows how to document your own APIs for them.

---

### [repo-health](skills/repo-health/)

For any language or stack. Reviews a whole repository for documentation drift, stale names, dead code, unnecessary complexity and hardening gaps, and checks every finding against the code before reporting it.

---

### [font-scheme](skills/font-scheme/)

For any medium - poster, web page, app, slide deck, document. Picks and pairs open-source typefaces that large companies ship in their own products, so the licence is settled before the design starts, then builds the role and size system, the loading and the fallback stacks around them.

---

### [minimal-web-stack](skills/minimal-web-stack/)

Build and review small Next.js apps on Render. Start with a web process, add PostgreSQL or background jobs when needed, and use the same decision process to assess infrastructure changes on other web stacks.

---

## License

[MIT](LICENSE)
