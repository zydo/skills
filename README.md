# skills

[![License: MITNC](https://img.shields.io/badge/License-MITNC-6e7781?style=for-the-badge&labelColor=1f2328)](LICENSE)

A personal collection of [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

## Available Skills

Each skill's README covers installation, supported platforms and details.

---

### [auto-resume](skills/auto-resume/) [<img alt="auto-resume v0.1.1" align="absmiddle" src="https://img.shields.io/badge/v0.1.1-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/auto-resume-v0.1.1)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI. When a session stalls on a usage limit or an API outage, it waits until the service answers again, then has the session continue by itself.

---

### [session-nudge](skills/session-nudge/) [<img alt="session-nudge v0.1.1" align="absmiddle" src="https://img.shields.io/badge/v0.1.1-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/session-nudge-v0.1.1)

For Claude Code, Codex CLI, Grok Build and Antigravity CLI. Types a periodic "continue working" nudge into the sessions you choose, so long-running work does not sit idle.

---

### [agent-readable](skills/agent-readable/) [<img alt="agent-readable v0.1.1" align="absmiddle" src="https://img.shields.io/badge/v0.1.1-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/agent-readable-v0.1.1)

For Python and TypeScript/JavaScript. Lets coding agents look up an API as it really is in your project instead of guessing, and shows how to document your own APIs for them.

---

### [repo-health](skills/repo-health/) [<img alt="repo-health v0.1.1" align="absmiddle" src="https://img.shields.io/badge/v0.1.1-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/repo-health-v0.1.1)

For any language or stack. Reviews a whole repository for documentation drift, stale names, dead code, unnecessary complexity and hardening gaps, and checks every finding against the code before reporting it.

---

### [font-scheme](skills/font-scheme/) [<img alt="font-scheme v0.1.1" align="absmiddle" src="https://img.shields.io/badge/v0.1.1-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/font-scheme-v0.1.1)

For any medium - poster, web page, app, slide deck, document. Picks and pairs open-source typefaces that large companies ship in their own products, so the licence is settled before the design starts, then builds the role and size system, the loading and the fallback stacks around them.

---

### [minimal-web-stack](skills/minimal-web-stack/) [<img alt="minimal-web-stack v0.1.1" align="absmiddle" src="https://img.shields.io/badge/v0.1.1-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/minimal-web-stack-v0.1.1)

Build and review small Next.js apps on Render. Start with a web process, add PostgreSQL or background jobs when needed, and use the same decision process to assess infrastructure changes on other web stacks.

---

### [skill-feedback-loop](skills/skill-feedback-loop/) [<img alt="skill-feedback-loop v0.1.0" align="absmiddle" src="https://img.shields.io/badge/v0.1.0-1a7f37?style=for-the-badge">](https://github.com/zydo/skills/releases/tag/skill-feedback-loop-v0.1.0)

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

Every release includes all skills changed since their respective latest
tags, including when a new skill is added. Set any explicit versions first.
The preparation command fills in missing patch bumps and refreshes badges.
Review and commit the version changes with the README. See [AGENTS.md](AGENTS.md)
for explicitly scoped releases.

```sh
git fetch origin --tags
uv run --with-requirements .github/scripts/requirements.txt python .github/scripts/release.py --prepare --base origin/main
uv run --with-requirements .github/scripts/requirements.txt python .github/scripts/release.py --base origin/main
```

On a push to main, the [release workflow](.github/workflows/release.yml)
publishes each changed version under `<skill-name>-vX.Y.Z`. The changelog
uses commits touching that skill since its previous tag. Edits that leave
the version unchanged do not create a release.

## Continuous integration

Every push and pull request runs [catalog validation](.github/workflows/validate.yml)
and [unit tests](.github/workflows/tests.yml). New skills need a matching directory
and frontmatter name, both installation commands in their README, and an index
entry above. Keep relative links inside the skill so they survive installation.

Changes to the web app generator, templates or pins run [integration tests](.github/workflows/integration.yml)
for Standard and Production with email on pull requests and on main. The full
four-profile suite runs on Mondays at 06:17 UTC and on manual dispatch.

[Weekly maintenance](.github/workflows/maintenance.yml) runs on Mondays at
10:00 AM Pacific time (`America/Los_Angeles`) or on demand. It installs the public
skills in a temporary project, checks
dependencies and reports upstream versions and documentation issues in the run
summary. External link failures and review reminders are advisory. Reference
pages are flagged after 180 days without edits and compatibility checks after
90 days without verification.

## License

[MITNC](LICENSE)
