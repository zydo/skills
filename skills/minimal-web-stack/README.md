# minimal-web-stack

**Build small web apps that stay simple as they grow.**

An opinionated Agent Skill for building and reviewing web applications with
minimal infrastructure. Start with what you need, keep operational overhead
low, and add complexity only when justified.

The starter uses Next.js on Render with optional PostgreSQL, Drizzle and
pg-boss. It includes a Dockerfile, a Render Blueprint and a GitHub Actions
workflow. For existing apps, the skill evaluates infrastructure choices
within the current stack.

## Architecture philosophy

1. **Use PostgreSQL first.** When the app already needs a database, consider
   Postgres for sessions, job queues and search before adding a separate service.
2. **Keep one modular application.** Give each feature a clear boundary.
   A background worker can run as a separate process from the same codebase.
3. **Add infrastructure for a demonstrated need.** Identify the constraint,
   try the simplest fix and compare the operating cost of each option.
4. **Grow from prototype to production.** Start with a web process. Add
   storage, durable jobs, recovery drills and monitoring as the product and
   its reliability requirements evolve.

Agent instructions live in [SKILL.md](SKILL.md). The [references](references/)
explain the engineering decisions. The [generator guide](assets/templates/MANIFEST.md)
covers setup, testing and deployment.

## Install

```sh
npx skills add zydo/skills --skill minimal-web-stack
```

or

```sh
gh skill install zydo/skills minimal-web-stack
```

Alternatively, copy the entire `minimal-web-stack` directory into the agent's
skills directory. Keep the scripts, templates, dotfiles and references together.
The commands below run from the skill directory.

## Use it for

- "Start a small internal dashboard without a database."
- "Add weekly email reports to this Next.js project."
- "Review our migrations, queue retries and Render configuration."
- "Would a cache help this Django app?"

## Requirements

- Node.js and npm for the scripts. Use the Node major and exact pnpm release
  in [versions.json](references/versions.json) for the generated app.
- Docker with Compose v2 for local Postgres and image tests. The generated
  CI smoke test uses Bash and Linux host networking.
- Local checks need no cloud credentials. Deployment requires appropriately
  configured services. Review plans and costs before applying a Blueprint.

## Quick start

```sh
node scripts/scaffold.mjs "$HOME/example-app" --profile lite
cd "$HOME/example-app"
pnpm install
pnpm format
pnpm test
pnpm dev
```

Choose **Lite** for a web-only prototype, **Standard** for a database-backed
MVP (the default), or **Production** for the additional launch checklist.
Use `--db`, `--jobs` or `--email` to add capabilities. Email includes jobs,
and jobs include Postgres. See the [expanded architecture](assets/system-architecture.svg)
for an example with optional services.

## Scripts

| Command | Purpose |
|---|---|
| `node scripts/scaffold.mjs DEST` | Create a project in a new directory. |
| `node scripts/audit.mjs REPO` | Run dependency-free static checks. |
| `node scripts/audit.mjs REPO --deep --json` | Parse YAML and TypeScript and emit machine-readable results. |
| `node scripts/check-versions.mjs` | Compare pins with upstream releases without modifying files. |

For deep checks and regression tests, run `npm ci --ignore-scripts --prefix scripts`
and then `node --test scripts/test/*.test.mjs`. The audit exits with 1 on
rule violations. Review UNKNOWN items separately. Run the full integration
suite with `bash scripts/verify.sh` on a machine with the pinned toolchain
and Docker. It creates temporary projects and isolated databases.

To check specific configurations, pass one or more profiles to the verifier.
For example, `bash scripts/verify.sh standard production-email` covers the two
database-backed configurations used for template changes. With no arguments
it also tests `lite` and `lite-jobs`. Keep the Node and Postgres image tags
in the Dockerfile and Compose template aligned with `references/versions.json`.
