# skills

[![CI](https://raw.githubusercontent.com/zydo/skills/main/.github/badges/ci.svg)](https://github.com/zydo/skills/actions?query=branch%3Amain+event%3Apush) [![License: MITNC-1.0](.github/badges/license.svg)](LICENSE)

A personal collection of [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

## Available Skills

Each skill's README covers installation, supported platforms and details.

---

### [auto-resume](skills/auto-resume/) [<img alt="auto-resume v0.1.5" align="absmiddle" src=".github/badges/auto-resume.svg">](https://github.com/zydo/skills/releases/tag/auto-resume-v0.1.5)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI. When a session stalls on a usage limit or an API outage, it waits until the service answers again, then has the session continue by itself.

---

### [session-nudge](skills/session-nudge/) [<img alt="session-nudge v0.1.3" align="absmiddle" src=".github/badges/session-nudge.svg">](https://github.com/zydo/skills/releases/tag/session-nudge-v0.1.3)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI. Types a periodic "continue working" nudge into the sessions you choose, so long-running work does not sit idle.

---

### [agent-readable](skills/agent-readable/) [<img alt="agent-readable v0.1.3" align="absmiddle" src=".github/badges/agent-readable.svg">](https://github.com/zydo/skills/releases/tag/agent-readable-v0.1.3)

For Python and TypeScript/JavaScript. Lets coding agents look up an API as it really is in your project instead of guessing, and shows how to document your own APIs for them.

---

### [repo-health](skills/repo-health/) [<img alt="repo-health v0.1.3" align="absmiddle" src=".github/badges/repo-health.svg">](https://github.com/zydo/skills/releases/tag/repo-health-v0.1.3)

For any language or stack. Reviews a whole repository for documentation drift, stale names, dead code, unnecessary complexity and hardening gaps, and checks every finding against the code before reporting it.

---

### [font-scheme](skills/font-scheme/) [<img alt="font-scheme v0.1.2" align="absmiddle" src=".github/badges/font-scheme.svg">](https://github.com/zydo/skills/releases/tag/font-scheme-v0.1.2)

Choose and pair open-source typefaces for a poster, website, app, slide deck or document. Check the licence of each selected build, set sizes and fallbacks by role, and verify the rendered type.

---

### [minimal-web-stack](skills/minimal-web-stack/) [<img alt="minimal-web-stack v0.1.3" align="absmiddle" src=".github/badges/minimal-web-stack.svg">](https://github.com/zydo/skills/releases/tag/minimal-web-stack-v0.1.3)

Build and review small Next.js apps on Render. Start with a web process, add PostgreSQL or background jobs when needed, and use the same decision process to assess infrastructure changes on other web stacks.

---

### [skill-feedback-loop](skills/skill-feedback-loop/) [<img alt="skill-feedback-loop v0.1.2" align="absmiddle" src=".github/badges/skill-feedback-loop.svg">](https://github.com/zydo/skills/releases/tag/skill-feedback-loop-v0.1.2)

Add consent-based feedback to one Agent Skill or a whole collection. Users can offer tested fixes or report reproducible problems to the author. Check shared instructions offline in CI.

---

## Skill releases

Each skill has its own version. Click its badge for release notes and a ZIP
containing that skill and its license. GitHub’s source archives include the
entire collection.

Install from the default branch or pin a specific release.

```sh
# Latest on main
npx skills add zydo/skills --skill auto-resume

# Pinned to auto-resume v0.1.0
npx skills add https://github.com/zydo/skills/tree/auto-resume-v0.1.0/skills/auto-resume
```

Changing a skill's version on `main` triggers the
[release workflow](.github/workflows/release.yml), which tags it as
`<skill-name>-vX.Y.Z` and publishes the ZIP. See [AGENTS.md](AGENTS.md) for the
release steps.

## Continuous integration

- [Catalog validation](.github/workflows/validate.yml) and
  [unit tests](.github/workflows/tests.yml) run on every push and pull request.
  The Python helpers are tested on 3.11, the oldest supported version, and 3.15.
- [Integration tests](.github/workflows/integration.yml) build the generated web
  app when its generator, templates or pins change, and all four profiles weekly.
- [Weekly maintenance](.github/workflows/maintenance.yml) tests the public
  install, audits dependencies and reports outdated versions and documentation.

## License

[MITNC](LICENSE)
