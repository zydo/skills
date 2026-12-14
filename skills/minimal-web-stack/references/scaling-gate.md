# Scaling gate: when new infrastructure is justified

Covers §8 (the gate for adding components), the fixed escalation
order, §10 (triggered capabilities) and the signal index that maps symptoms to
their §9.x home docs. Load this doc for mode D ("should we add X?" / "it's
slow") before touching any component doc.

## §8 The three-part gate

For a new recommendation, check all three conditions. For explicit user decisions, document any gaps and proceed within scope.

1. **The problem has been measured**: monitoring data, slow-query logs, Sentry
   traces or real user feedback exist as evidence.
2. **In-component optimizations are exhausted**: the "do this first inside the
   current components" measures of the relevant §9 layer have all been tried.
3. **The total cost can be stated**: deploy, backups, monitoring, upgrades,
   local startup, test simulation and troubleshooting, summed, cost less than
   continuing to endure the problem.

### Fixed escalation order

**Optimize queries → tune concurrency parameters → scale vertically → add
instances or split queues → read replicas → introduce a new kind of system.**

Every introduction writes the data that triggered it into `docs/adr/`.

## §10 Triggered capabilities

| Trigger | Default choice |
|---|---|
| First need to handle users manually (refunds, bans, data fixes) | A `/admin` route in the same app + the Better Auth admin plugin. For queue debugging, run the pg-boss dashboard locally over the ops channel (R11); never deploy it publicly |
| A second language is needed | next-intl |
| The first external API consumer appears | Generate OpenAPI docs from the Zod schemas; store API keys hashed only |
| A customer requires outbound webhooks | A `webhook_deliveries` table + pg-boss retries + HMAC signatures |
| Non-engineers must edit marketing pages or docs | Until then, MDX in the repo; evaluate a headless CMS only when triggered |

## Signal index — symptom to home doc

Each symptom below maps to the §9.x layer that owns it. Open the home doc and
work its "do this first" list before proposing any new component.

| Symptom | Home doc (layer) |
|---|---|
| Engineers > ~15–20 blocking each other; deploys queue up; CI over 15 min | code-structure.md (§9.1) |
| Event-loop delay p99 > 100ms; one core maxed while others idle | nextjs.md (§9.2) |
| SSR p95 spent rendering, not querying; web memory > 80%; upgrades eat a quarter | nextjs.md (§9.3) |
| Cross-continent latency hurts conversion; queue backlog with low CPU; build+deploy > 15 min | deploy-render.md (§9.4) |
| CPU > 70% even after a plan upgrade; lock waits and IO saturation in p95; bloat / vacuum lag; single table in hundreds of GB | postgres.md (§9.5) |
| Headroom in the R5 formula under 20%; `too many connections`; connection wait in p95 | postgres.md (§9.6) |
| Migrations lock tables during deploys; hand-written SQL share keeps rising | postgres.md (§9.7) |
| Sustained thousands of jobs/s; pg-boss vacuum alarms; job-table queries top the slow log; hand-built state machines hard to maintain | jobs.md (§9.8) |
| Hundreds to thousands of NOTIFY writes/s with rising commit latency; two-way or collaborative editing needed | realtime.md (§9.9) |
| After index and query tuning, the same hot reads still dominate DB load; cross-instance short-term state needed | postgres.md (§9.10) |
| Users complain about search quality; Chinese/Japanese search needed; tens of millions of docs with complex ranking | search-vector.md (§9.11) |
| Vector p95/p99 up while CPU idle; filtered queries return fewer than LIMIT; millions of vectors (16 GB ≈ 2–3M halfvec @1536d) | search-vector.md (§9.12) |
| Enterprise customers demand SAML SSO, SCIM or self-service SSO; compliance audit reports | auth.md (§9.13) |
| Image processing dominates the worker; slow large-file downloads worldwide; video; user-uploaded files shared between users | object-storage.md (§9.14) |
| Sustained 429s from Resend; email delays hurt signup/login; marketing email arrives | email-dns.md (§9.15) |
| Usage-based or hybrid pricing; enterprises need invoices, bank transfer, annual contracts; local payment methods missing | payments.md (§9.16) |
| Provider 429s or outages hit core features; cross-provider failover needed; `llm_calls` among the largest tables; agent debugging needs fine traces | llm.md (§9.17) |
| Long-range log search needed; alerts on custom metrics; Sentry quota exhausted | observability.md (§9.18) |
| Funnels, retention or session replay needed; events table is the fastest-growing | observability.md (§9.19) |
| UI review by multiple people; high-risk migrations; builds over 10 min | deploy-render.md (§9.20) |
| Sustained credential stuffing or malicious crawlers; slow cross-continent static assets | email-dns.md (§9.21) |
| Abuse on non-auth endpoints; rate-limit writes become a DB hotspot | auth.md (§9.22) |

## ADR template

Copy `assets/templates/docs/adr/0000-template.md` into the target repo's
`docs/adr/` with the next sequential number. It must contain these sections:

```markdown
# ADR-NNNN: <short decision title>

Date: YYYY-MM-DD
Owner: <person or team accountable for revisiting this>

## Context
What problem, at what scale, and which rule or §9 layer it touches.

## Measured evidence
The data that satisfied gate condition 1: dashboards, slow-query logs, Sentry
traces, user feedback. Numbers, links, dates.

## In-place fixes tried
Everything already attempted inside the current components, per the relevant
§9 layer's "do this first" list, and what each achieved.

## Candidates
The options considered, including the fixed escalation order's next steps.

## Decision
What was chosen and why, including which gate conditions hold.

## Rollback
How to undo the introduction without data loss.

## Owner
Who maintains it and when to re-evaluate.
```
