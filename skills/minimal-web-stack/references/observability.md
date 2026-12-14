# Observability and product analytics

Home doc for rule **R8** and layers **§9.18, §9.19**. Load this doc when
setting up error tracking, logging, health checks, uptime monitoring,
heartbeats, or product analytics.

## Decision

Sentry (web: `@sentry/nextjs`, worker: `@sentry/node`) plus pino structured
JSON logs to stdout, both behind thin wrappers (`lib/errors.ts`). External
availability probing via Sentry Uptime Monitoring. The Background Worker has
no HTTP health check, so its liveness signal is a per-minute pg-boss
`schedule` heartbeat that checks into a Sentry Cron Monitor. Product analytics
is a `product_events` table queried with SQL.

For Lite, use logs and the health probe. Enable external monitors as needed.
Without a database the probe reports web liveness only.

## Rules

### R8 Observability

**Rule**

- Wrap every job handler in one wrapper. Reported Sentry exceptions carry
  `queue`, `jobId`, `retryCount`.
- The worker runs a heartbeat job every minute via pg-boss `schedule`,
  checking into a Sentry Cron Monitor; missing for 5 consecutive minutes
  alerts. This is the Background Worker's only liveness signal.
- A job entering the dead letter triggers an alert.
- `/api/health` runs `SELECT 1` with a 1-second timeout and serves as the
  deployment gate.
- Sentry Uptime Monitoring probes `/api/health` from outside; its alerts share
  a channel with error alerts.
- Logs are pino structured JSON to stdout, collected by Render.

**Acceptance**

- Stopping the worker produces an alert within 5 minutes.
- Temporarily pointing the external probe at a path returning 500 produces an
  alert within minutes.

## Templates

- `assets/templates/src/app/api/health/route.ts` — `SELECT 1`, 1-second timeout
- `assets/templates/src/worker-main.ts` — the cron heartbeat (R8)
- `assets/templates/src/lib/errors.ts` — Sentry + pino wrapper

## Known traps

- Background Workers have no HTTP health check — without the cron heartbeat
  a dead worker looks healthy (R8).
- The dead letter queue is silent by default — alert on entries (R8).

## Limits and scale path

### §9.18 Observability: Sentry + pino + Render logs

- **Limits**: Render log retention is limited and search is weak. Sentry
  bills per event volume; sampling is needed at scale. No dashboards for
  business or custom metrics.
- **Bottleneck signals**: log search across long time ranges needed. Alerts on
  custom metrics needed (queue backlog, business KPIs). Sentry quota running
  out frequently.
- **Do this first**: tune Sentry sampling rates. Check key metrics like queue
  backlog with a scheduled job that alerts through Sentry when thresholds are
  crossed.
- **Evolution candidates**: logs — forward via Render log streams to Better
  Stack, Axiom or Grafana Cloud. Metrics — OpenTelemetry into Grafana Cloud.
  Sentry stays responsible for errors.

### §9.19 Product analytics: the `product_events` table

- **Limits**: no funnels, retention or session-replay UIs. At high event
  volume the table competes for primary-database resources.
- **Bottleneck signals**: funnels, retention or session replay needed to steer
  iteration. The events table becoming the primary's fastest-growing table.
- **Do this first**: partition the events table by month; archive old
  partitions on a schedule.
- **Evolution candidates**: PostHog, with the server keeping the same
  `track()` interface and forwarding. Or import events into ClickHouse.

## Not added here

Self-built observability stacks (Prometheus, Grafana, Loki, Jaeger), an
OpenTelemetry pipeline on day one, status-page services, product-analytics
SaaS on day one — see not-adding.md.
