# Postgres: the only state store

Home doc for rules **R2, R5, R9, R11, R19** and layers **§9.5, §9.6, §9.7,
§9.10**. Load this doc whenever the task touches the database, migrations,
connections, backups, database roles, or time/money column types.

## Decision

Render Postgres (major per versions.json) is the single state center: business
data, sessions, the
queue, full-text search, vectors and audit all live in one database.
Extensions enabled: `pgvector`, `pg_trgm`. The database sits in the same region
as the services. External access is disabled by default (R11). Drizzle is the ORM; drizzle-kit generates SQL migrations in
development only — production runs `dist/migrate.mjs` (R2).

## Rules

### R2 Migrations

**Rule**

Skip steps 3 and 4 when jobs are disabled.

1. Acquire a session-level `pg_advisory_lock` on a dedicated connection.
2. Run Drizzle `migrate()`. Drizzle itself has no concurrency protection, so
   the lock from step 1 is required.
3. Start pg-boss with `migrate: true, supervise: false, schedule: false` to
   complete its own schema migration, then `stop()`.
4. Run `ensureQueues()`: `createQueue` when the queue does not exist,
   `updateQueue` when it does.
5. Release the lock.

Further requirements:

- Application instances (web and worker) always start pg-boss with
  `migrate: false`.
- Schema changes follow expand/contract: add columns or tables first; drop the
  old structure in a later release. Old and new instances coexist briefly.
- `CREATE INDEX CONCURRENTLY` cannot run inside a transaction — keep it out of
  regular migration files and run it as a separate one-off task.
- Large-table backfills are executed by the worker in batches, never inside a
  migration.
- A pg-boss or Better Auth upgrade counts as a schema migration: read the
  release notes first and ship it as its own release.

**Acceptance**

- In CI, run `migrate.mjs` twice concurrently against the same empty database:
  both exit 0 and each migration is recorded exactly once.

### R5 Connection budget

**Rule**

```
2 × [ W × (app pool 10 + boss send pool 2 + LISTEN 1)
    + K × (app pool 5 + boss pool 5) ]
+ 4 (the two pre-deploy migrations connect at the same time)
≤ 0.8 × max_connections
```

- W is the number of web instances, K the number of worker instances.
- The factor of 2 accounts for old and new instances coexisting during a
  rolling release.
- With 1 web + 1 worker the conservative total is 50. Omit unused queue, worker and LISTEN connections.
- Drizzle and Better Auth share the same application pool.
- Connection ceilings are written in code; never rely on the platform's
  connection pooler for correctness.

**Acceptance**

- When choosing the database plan, verify the formula against
  `SHOW max_connections`.
- After launch, observe the connection peak during one deployment.

### R9 Backup, restore and capacity

**Rule**

- Before the first external launch, restore a Render backup into a local
  Docker Postgres, connect the application image to it, and run the critical
  paths. Repeat quarterly.
- Enable database storage auto-scaling in the Render console. Render suspends
  a database whose storage is full.
- Alert when storage usage exceeds 80%.

**Acceptance**

- Restore drill records live in `docs/ops/restore-log.md`, one entry per
  quarter.

### R11 Operations channel and database roles

**Rule**

- The database `ipAllowList` is empty by default. If needed, allow one fixed egress IP (ops VPN or
  bastion host, /32) — never `0.0.0.0/0`.
- Create a read-only role `app_readonly` for daily queries and
  troubleshooting. Production writes happen only through migrations or
  `/admin` features.
- The application role has only INSERT and SELECT on `audit_events` (R17,
  owned by code-structure.md).

**Acceptance**

- A connection from an IP outside the allow list is refused.
- An `UPDATE` as `app_readonly` fails.

### R19 Time and money

**Rule**

- All timestamps use `timestamptz`, stored as UTC.
- Money is stored as `bigint` in the smallest currency unit, with a separate
  currency column. Never floating point.
- Server side, use the Temporal API (enabled by default in Node 26); do not
  add a date library. Client side: decide per target browser support.

**Acceptance**

- A CI schema-check script confirms: the Drizzle schema contains no
  timezone-less `timestamp` columns and no `real` or `double precision` money
  columns.

## Templates

- `assets/templates/render.yaml` — `ipAllowList`, `postgresMajorVersion`
- `assets/templates/docker-compose.yml` — local `pgvector/pgvector:pg18`
- `assets/templates/drizzle.config.ts`
- `assets/templates/scripts/migrate.ts` — the five R2 steps
- `assets/templates/src/lib/db.ts` — the bounded application pool
- `assets/templates/test/migrations-concurrent.test.ts` — the R2 acceptance test

## Known traps

- Drizzle `migrate()` has no concurrency protection — the advisory lock in R2
  step 1 is what makes concurrent pre-deploys safe (drizzle-orm#874).
- `CREATE INDEX CONCURRENTLY` cannot run inside a transaction — never in a
  regular migration file.
- PgBouncer in transaction-pooling mode breaks `LISTEN` and session-level
  advisory locks — the migration script (R2) and LISTEN connections must stay
  on direct connections (§9.6).
- Render suspends a database whose storage is full — enable storage
  auto-scaling and the 80% alert (R9).

## Limits and scale path

### §9.5 Database: Render Postgres

- **Limits**: single-primary writes; write throughput bounded by one machine.
  Read replicas are asynchronous (replication lag exists), max 5, and must
  match the primary's spec. [2026-10-08
  re-verification: Render docs now state HA needs any compute plan with at
  least 1 CPU on Postgres 13+; "Pro or Accelerated" refers to legacy instance
  types.] Storage max 16 TB; a full database is suspended. Single region.
- **Bottleneck signals**: CPU still sustained above 70% after a plan upgrade.
  Lock waits and IO saturation appearing in p95. Autovacuum falling behind:
  table bloat, or pg-boss vacuum monitoring alerting continuously. A single
  table reaching hundreds of millions of rows or hundreds of GB, making index
  rebuilds and migrations unacceptably slow.
- **Do this first**: enable `pg_stat_statements`, find slow queries, add
  indexes, rewrite queries. Scale vertically. Send read-heavy queries to a
  read replica; read-after-write queries stay on the primary. Partition large
  tables by time. Turn on HA once there are paying users.
- **Evolution candidates**: analytics → ClickHouse (CDC or scheduled export).
  Write scaling → distributed Postgres (e.g. Citus) or shard by tenant. Bigger
  specs or cross-region → AWS RDS / Aurora, Cloud SQL.

### §9.6 Connection management

- **Limits**: every Postgres connection is a process; `max_connections` is
  memory-bound. Connections grow linearly with instances × pool size, and
  double during rolling releases (R5).
- **Bottleneck signals**: less than 20% headroom left in the R5 formula.
  `too many connections` errors. Connection wait time appearing in p95.
- **Do this first**: shrink per-instance pool sizes. Upgrade the database plan.
- **Evolution candidates**: deploy PgBouncer as a Render private service in
  transaction-pooling mode. Warning: in transaction mode, `LISTEN` and
  session-level advisory locks are unavailable — the migration script (R2) and
  LISTEN connections must stay direct; only application queries go through
  PgBouncer.

### §9.7 ORM: Drizzle

- **Limits**: complex reporting and analytics still need hand-written SQL.
  drizzle-kit's migrations are not zero-downtime by construction —
  non-concurrent index creation, straight `NOT NULL` adds.
- **Bottleneck signals**: errors from migration table locks during deploys.
  The share of hand-written SQL keeps rising.
- **Do this first**: migration review checklist — concurrent index creation
  runs separately (R2); `NOT NULL` added in steps (nullable column, backfill,
  then constraint). Complex queries use `sql` templates or database views.
- **Evolution candidates**: replacement is generally not needed. Analytics
  queries move with §9.5's evolution to the analytics store.

### §9.10 Caching (currently none)

- **Limits**: an in-process LRU is inconsistent across instances and its
  invalidation cannot be broadcast.
- **Bottleneck signals**: after index and query optimization, the same set of
  hot reads still dominates database load. Cross-instance short-term state is
  needed.
- **Do this first**: materialized views with scheduled refresh. HTTP cache
  headers on public pages.
- **Evolution candidates**: Render Key Value (Redis-compatible). Invalidation
  logic lives in the service layer, delete-after-write.

## Not added here

Multiple databases side by side, Redis as a second stateful store, and
separate caches/search/vector stores — see not-adding.md for each row's reason
and reconsider trigger (§9.10 and §9.22 triggers included).

## Sources

- Render Postgres (storage, suspension, PITR): https://render.com/docs/postgresql-creating-connecting
- Render Postgres read replicas: https://render.com/docs/postgresql-read-replicas
- Render Postgres versions: https://render.com/docs/postgresql-upgrading
- Drizzle `migrate()` concurrency (issue #874): https://github.com/drizzle-team/drizzle-orm/issues/874
- LISTEN/NOTIFY global lock (DBOS): https://www.dbos.dev/blog/postgres-listen-notify-scalability
- LISTEN/NOTIFY global lock (Recall.ai): https://www.recall.ai/blog/postgres-listen-notify-does-not-scale
