# Generating and verifying a project

Run the generator from the skill directory. Files in this directory contain
conditional sections. Copying the directory directly bypasses feature selection.

```sh
node scripts/check-versions.mjs
node scripts/scaffold.mjs "$HOME/example-app" --profile standard
cd "$HOME/example-app"
pnpm install
pnpm format
docker compose up -d --wait
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/app_test
pnpm migrate
pnpm typecheck
pnpm lint
pnpm test
pnpm build
docker build -t app:local .
```

Use a new destination with an existing parent. For Lite without a database,
skip Compose, DATABASE_URL and migration. Set DB_PORT before Compose and update
the URL if port 5432 is busy. The local Compose database is disposable.
Use a separate development database for important data. Tests require a local
database ending in `_test`. Never remove an existing volume to run tests.

Run `pnpm dev` and, with jobs enabled, `pnpm dev:worker` in another terminal.
Email workers also need EMAIL_FROM and RESEND_API_KEY. Use mock delivery for
tests. When a commit is requested, include the formatted files and generated
pnpm-lock.yaml together.
The initial Drizzle migration is included. After schema changes run
`pnpm exec drizzle-kit generate`, review SQL and test on a fresh database.

## What gets generated

- All profiles include Next.js standalone output, React, Zod, a health endpoint,
  tests, linting, container and release configuration.
- Database projects include Drizzle, the example module, Compose and a bundled
  migration runner. Jobs add pg-boss, worker registration and shutdown tests.
  Email adds the sender, a shared throttle migration and mocked delivery tests.
- Standard and Production include Sentry integration. Production adds
  `docs/ops/launch.md`. A checklist needs evidence before sign-off.
- The LLM example and pending Server Action and Stripe tests are reference
  material only. Implement the real integrations and replace pending tests
  when adding those features. Never count a placeholder as coverage.

## Before deployment

Choose unique resource names, a common region and suitable plans. Keep database
external access disabled or approve a single operations /32. Configure a stable
base64-encoded 32-byte key as a Render secret file named `actions.key` for
the web service and any worker. Use a secret mount locally to simulate a release build.
See [deployment](../../references/deploy-render.md) for rotation and setup.
Validate with `render blueprints validate render.yaml` before applying.
Set service secrets, test health probes and alerts, and verify a restore.
For email, configure SPF, DKIM and DMARC and test delivery. For jobs, test
shutdown, duplicate delivery and the worker heartbeat. Provision only when requested.
