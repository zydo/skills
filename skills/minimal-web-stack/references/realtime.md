# Realtime: SSE + LISTEN/NOTIFY

Home doc for layer **§9.9** (no numbered rule owns realtime; the design
statements live in §2, §3.2 and §6). Load this doc when adding live updates,
push notifications to the browser, or anything long-lived over HTTP.

## Decision

Server-Sent Events for server-to-client push, fed by Postgres `LISTEN/NOTIFY`.
Long-lived processes (§3.2) are what make this possible without a push
service. No WebSocket service, no Pusher (see not-adding.md).

## Rules

No numbered rule covers realtime. The binding statements are:

- §2/§6: realtime = SSE + `LISTEN/NOTIFY`, within the limits of §9.9.
- §3.2: the long-lived process holds the SSE connections open.
- R6-relevant: SSE connections are one reason the web tier runs long-lived
  processes instead of functions.

## Templates

No template ships for realtime; add SSE inside a Route Handler in `src/app/`
and keep the NOTIFY-sending write path inside the owning module's service.

## Known traps

- Transactions containing NOTIFY take a global lock at commit — such commits
  serialize platform-wide (§9.9).
- NOTIFY payloads are capped at 8,000 bytes; send ids, not documents.
- NOTIFY is not persistent — messages sent while a client is disconnected are
  lost; reconnect logic must backfill from the database by "last event id".
- PgBouncer in transaction mode breaks `LISTEN` — LISTEN connections stay
  direct (postgres.md §9.6).

## Limits and scale path

### §9.9 Realtime push: SSE + LISTEN/NOTIFY

- **Limits**: a transaction containing NOTIFY must acquire a global lock at
  commit; those commits serialize. Payload cap 8,000 bytes. Messages are not
  persistent — anything sent during a disconnect is lost. SSE is one-way,
  server to client only.
- **Bottleneck signals**: NOTIFY-carrying writes reaching hundreds to
  thousands per second with visibly rising commit latency — one measurement
  put the unoptimized ceiling around 2.9K commits/s. Two-way communication or
  collaborative editing requirements appearing.
- **Do this first**: NOTIFY carries only the id. Do not NOTIFY inside
  high-frequency business transactions — buffer and send in batches; the same
  measurement reached roughly 60K commits/s after batching. On reconnect, the
  client backfills from the database using its last event id; never rely on
  NOTIFY delivery guarantees.
- **Evolution candidates**: Render Key Value (Redis pub/sub or Streams).
  Managed realtime services (Ably, Pusher). Collaborative editing: a CRDT
  approach (Yjs + sync service).

## Not added here

WebSocket services and Pusher (§6/§7) — SSE + LISTEN/NOTIFY covers the need
within the limits above; see not-adding.md.

## Sources

- LISTEN/NOTIFY global lock (DBOS): https://www.dbos.dev/blog/postgres-listen-notify-scalability
- LISTEN/NOTIFY global lock (Recall.ai): https://www.recall.ai/blog/postgres-listen-notify-does-not-scale
