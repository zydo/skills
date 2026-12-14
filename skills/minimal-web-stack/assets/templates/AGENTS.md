# AGENTS.md — rules for AI coding agents (and humans)

Apply these conventions to enabled features. Keep instructions outside tool-managed blocks.


## House rules

1. **Jobs (R3).** Enqueue with `enqueue(tx, name, data)` INSIDE the same
   transaction as the business write. Never `schedule()` with a `db` option.
   Handlers are idempotent — key side effects on a business unique key.
   New payloads only ever gain optional fields; a breaking change means a new
   queue name. New queues get explicit options in `ensureQueues()` (the
   migrate script), including `heartbeatSeconds: 30` and a real
   `expireInSeconds`.
2. **Security (R7).** Every Server Action / Route Handler: Zod-parse input,
   check the session, authorize in the service layer. Service files carry
   `import "server-only"`. Never put secrets in `NEXT_PUBLIC_*`.
3. **Boundaries (R10).** Modules talk only through `service.ts`. Never import
   another module's `internal/`. `app/` stays thin and never imports
   `lib/db`. `worker-main.ts` imports only module `jobs.ts`.
4. **Schema (R19).** `timestamp(.., { withTimezone: true })` only; money is
   `bigint` minor units + a currency column. No `real`/`double precision` for
   money.
5. **Migrations (R2).** Expand/contract: add now, drop in a later release.
   `CREATE INDEX CONCURRENTLY` is a separate one-off task, never a migration
   file. Large backfills are batched worker jobs.
6. **LLM (R20).** Calls go through `lib/llm.ts` only. Treat model output as
   untrusted input.
7. **Patching (R7).** Critical Next.js/React security patches ship within
   24 h; run `pnpm update` behind `minimumReleaseAgeExclude` only for the
   exact hotfix version, and remove the exclude afterwards (R12).
