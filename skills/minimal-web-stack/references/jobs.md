# Background jobs: pg-boss

Home doc for rules **R3, R4** and layer **§9.8**. Load this doc when adding or
changing background jobs, queues, cron schedules, worker concurrency or
shutdown behavior.

## Decision

pg-boss, exact version pinned (see versions.json), running in its own Render
Background Worker service built from the same Docker image as web. Jobs live
in the same
Postgres as business data; enqueues commit in the same transaction as the
business write (R3). Cron uses pg-boss `schedule()`. Delivery is at-least-once;
handlers are idempotent. The web process runs a send-only pg-boss instance.

## Rules

### R3 Enqueue and processing

**Rule**

- Business writes and enqueues share one transaction:
  `boss.send(name, data, { db: fromDrizzle(tx, sql) })`, wrapped by
  `lib/queue.ts` as `enqueue(tx, name, data)`.
- `schedule()` is never given a `db` option.
- Every queue declares these options explicitly in `ensureQueues()`:
  - `retryLimit`
  - `retryBackoff`
  - `heartbeatSeconds` (default 30, minimum 10)
  - `expireInSeconds` (set to the job's real upper bound)
  - `deadLetter`
- Handlers must be idempotent, relying on a business unique key or an
  idempotency key.
- Payloads only ever gain new optional fields. A breaking change means a new
  queue name (e.g. `billing.order_paid.v2`); delete the old queue once drained.
- The web process's PgBoss only sends: `supervise: false, schedule: false,
  migrate: false`, with connection pool `max: 2`.

**Acceptance**

- After `send` inside a transaction followed by rollback, the job is not in
  the job table.
- Processing the same job twice leaves the same final business state as
  processing it once.

### R4 Shutdown semantics

**Rule**

- On SIGTERM the worker stops fetching new jobs and waits for in-flight jobs
  to finish within `maxShutdownDelaySeconds` (120 seconds).
- Any job that can exceed that duration must be designed to resume in stages,
  writing checkpoints to the database. After the process dies, the heartbeat
  ensures the job is reclaimed and retried promptly.

**Acceptance**

- Send SIGTERM to the worker mid-job: the job either completes, or re-enters
  retry within about "`heartbeatSeconds` + one monitoring interval" instead of
  hanging for 15 minutes.

## Templates

- `assets/templates/src/worker-main.ts` — job registration, SIGTERM handling, heartbeat
- `assets/templates/src/lib/queue.ts` — `enqueue(tx, …)`, `ensureQueues()`, send-only web instance
- `assets/templates/render.yaml` — worker service, `maxShutdownDelaySeconds: 120`
- `assets/templates/test/jobs-enqueue-rollback.test.ts` — R3 acceptance 1
- `assets/templates/test/jobs-idempotent.test.ts` — R3 acceptance 2

## Known traps

- Keep scheduled jobs separate from transactional sends. See compatibility.md for historical context.
- pg-boss `expireInSeconds` defaults to 15 minutes: without heartbeats a killed
  worker leaves jobs invisible until expiry (R4, §3.4).
- `updateQueue` cannot change `heartbeatSeconds` or `deadLetter`, so
  `ensureQueues()` leaves both unchanged on an existing queue.
- Next.js SIGTERM behavior kills in-process jobs — which is why the worker is
  a separate service (§3.4, jobs.md is the home of this trap).
- A web-side pg-boss instance that supervises, schedules or migrates violates
  R3; the web instance is send-only with pool max 2.

## Limits and scale path

### §9.8 Queue: pg-boss

- **Limits**: every job costs several writes (enqueue, claim, complete), so
  throughput is bounded by single-database write capacity. High-frequency
  churn causes table bloat that depends on vacuum. Delivery is at-least-once
  only. No built-in workflow orchestration: fan-out/fan-in and long waits for
  external events need a hand-built state machine. Node client only.
- **Bottleneck signals**: sustained thousands of jobs per second. pg-boss
  vacuum monitoring alerting continuously. Job-table queries entering the top
  of the slow-query log. A hand-built state machine (multi-step execution,
  human-approval waits, timeout compensation) becoming hard to maintain.
- **Do this first**: batch enqueues with `insert`, raise `batchSize`. Shorten
  the retention of completed jobs. Split worker services by queue.
- **Evolution candidates**: for one high-throughput class of jobs, migrate
  only that class to SQS, or Render Key Value + BullMQ. For complex durable
  workflows (especially multi-step agent runs, human-approval pauses): DBOS
  (also Postgres-based, no new storage), Temporal, or Render Workflows.

## Not added here

Kafka, RabbitMQ, NATS (§7) — pg-boss in the same database and transaction
already covers the need. Event sourcing / CQRS as the default persistence
model (§13). See not-adding.md for the triggers.

## Sources

- pg-boss Jobs API: https://timgit.github.io/pg-boss/api/jobs
- pg-boss ORM transaction adapters: https://pgboss.io/api/adapters
- pg-boss issue #945 (`schedule()` and `db`): https://github.com/timgit/pg-boss/issues/945
