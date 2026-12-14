# Not adding: absorbed capabilities, the no-list, outdated paradigms

Covers §6 (capabilities Postgres and the app already absorb), §7
(components explicitly not added, with reasons and reconsider triggers) and §13
(architecture paradigms that must not be the default starting point).

Explain the trade-off and reconsideration trigger. Honor explicit choices immediately and document significant departures in an ADR.

## §6 Capabilities absorbed by Postgres and the application

| Formerly a separate component | What this stack does instead |
|---|---|
| Separate API service + separate frontend service | One Next.js app. Server Components read data, Server Actions handle mutations, Route Handlers expose APIs |
| Redis / RabbitMQ / SQS job queue | pg-boss: retries, backoff, delays, dead letters, heartbeats |
| Cron server | pg-boss `schedule()` |
| Redis session store | Better Auth session tables |
| Redis / Memcached cache | No caching by default. When needed, in order: HTTP cache headers, in-process LRU, materialized views |
| Elasticsearch / Algolia | `tsvector` + GIN, plus `pg_trgm` |
| Vector database | `pgvector` + HNSW |
| MongoDB | `jsonb` + GIN |
| WebSocket service / Pusher | SSE + `LISTEN/NOTIFY` — limits in §9.9 (realtime.md) |
| Standalone identity service | Better Auth, embedded in the app |
| Nginx / load balancer / certificates | Render |
| File server | R2 presigned-URL direct uploads; the app stores only metadata |
| Log platform | Structured logs to stdout + Render log search; errors to Sentry |
| Config center / feature flags | Environment variables (Zod-validated) + a `feature_flags` table |
| Distributed lock | Postgres advisory lock |
| Outbox / event bus | Enqueue in the same transaction |
| Migration job system | Pre-Deploy Command + `migrate.mjs` |
| Product analytics | Server-side writes to a `product_events` table; core metrics via SQL |
| Back-office / admin | A `/admin` route in the same app + the Better Auth admin plugin |

## §7 Components explicitly not added

| Component | Why it is not added | When to reconsider |
|---|---|---|
| Microservices, service mesh, API gateway, BFF layer | Solves large-organization collaboration; for a small team it only adds distributed transactions, network failures and deploy orchestration | See the signals in §9.1 (code-structure.md) |
| Kubernetes, Helm, multi-environment Terraform clusters | For scheduling large fleets of services; early operational cost far exceeds benefit | More than ~10 long-running services AND dedicated platform staff; or migrating off Render to IaaS |
| Kafka, RabbitMQ, NATS | pg-boss in the same database and transaction already covers it; the addition is a stateful system | See §9.8 (jobs.md) |
| Event sourcing, CQRS | Turns simple CRUD into multi-step, eventually consistent flows | Auditing and time travel are themselves core domain requirements (e.g. a ledger) |
| Redis (cache, queue, sessions, rate limiting) | A second stateful store; brings cache invalidation and consistency problems | See §9.10 (postgres.md) and §9.22 (auth.md) |
| Elasticsearch, OpenSearch | Operationally heavy; early on Postgres full-text search is enough | See §9.11 (search-vector.md) |
| Standalone vector database | pgvector is enough; splitting storage creates cross-database consistency problems | See §9.12 (search-vector.md) |
| Graph database | Recursive CTEs cover early relationship queries | Multi-hop relationship queries become a core feature and performance falls short |
| Multiple databases side by side | Multiple backup sets, migration paths and consistency problems | Only when a §9 layer explicitly triggers it, and Postgres remains the source of truth |
| GraphQL and schema federation | Zero benefit with a single frontend consumer | Multiple third-party clients need flexible queries |
| tRPC | Server Actions + Route Handlers + Zod already give type-safe calls | A standalone non-Next client (e.g. React Native) needs shared types |
| Default client data layer (TanStack Query, Redux, Zustand) | Server Components fetch, Server Actions mutate | Heavy client polling, optimistic updates or offline needs arrive — then add TanStack Query |
| Next.js ISR, `use cache`, fetch cache | Multi-instance needs a shared cache with complex invalidation; must not be a correctness mechanism | See §9.3 (nextjs.md) |
| Edge runtime | Restricted runtime APIs; conflicts with the long-lived process design | Not considered |
| Vercel and other serverless hosting | The function model has no long-lived process; background jobs and connection pools need another vendor | See §11 (decisions.md) |
| Multi-region, read/write splitting, sharding | Early traffic is far below a single-region single-primary ceiling | See §9.4 (deploy-render.md), §9.5 (postgres.md) |
| Self-built observability stack (Prometheus, Grafana, Loki, Jaeger) | Heavy to operate; no matching scale early | See §9.18 (observability.md) |
| OpenTelemetry collection pipeline on day one | The Sentry SDK plus thin wrappers is enough | Custom metrics or multiple observability backends are needed |
| Monorepo orchestration (Nx, Turborepo) | There is one app | A second independently deployed app appears |
| Repository abstraction layer, multi-cloud abstraction | Boilerplate paid for a hypothetical migration | Not considered |
| Object storage on day one | No file needs yet | The first persistent user file appears |
| Render persistent disks | Pins the service to a single instance and complicates deploys | Not considered |
| Foreign keys banned | Sacrifices referential integrity for a hypothetical split | When a service is actually split, drop only that module's cross-module foreign keys |
| LLM gateway (LiteLLM, OpenRouter) and LLM observability platforms | `lib/llm.ts` + `llm_calls` already cover logging, budgets and cost | See §9.17 (llm.md) |
| Secrets manager (Doppler, Vault) | Render env groups are enough | The team grows, secret access needs auditing, or secrets must be shared across platforms |
| Status-page service | Few users early; Sentry Uptime already alerts | Paying enterprise customers or SLA commitments arrive |
| Storybook | Few components, one app | A design system is shared across multiple apps |
| Headless CMS | MDX in the repo is enough | Non-engineers must edit marketing pages or docs |
| SMS verification codes and SMS MFA | Four reasons: cost fraud from SMS pumping; compliance burden such as US A2P 10DLC; security risk from SIM swapping and number recycling; email OTP, passkeys and TOTP already cover the need | The target market uses phone numbers as the primary identity; the business must verify a real phone number; or a customer contract explicitly requires it |
| Preview Environments | One service set plus database per PR; cost grows with PR count | See §9.20 (deploy-render.md) |

## §13 Outdated paradigms — not the default starting point

§7 lists the components; these are the architecture paradigms:

- Microservices and "one database per service": they solve an organizational
  problem at hundreds-of-people scale, not a technical one.
- Treating event-driven architecture, event sourcing or CQRS as the default
  persistence model.
- Full hexagonal / clean-architecture layering: keep only "business logic
  separated from the framework".
- Fully separating frontend and backend — with a versioned standalone API —
  while there is exactly one frontend consumer.
- Treating a cache as a correctness mechanism.
- Designing on the assumption of exactly-once delivery (design for idempotency
  instead).
- Chasing 100% coverage with mock-heavy unit tests (write integration tests
  against a real Postgres, plus E2E on critical paths).
- GitFlow and long-lived branches (trunk-based development with small, frequent
  deploys instead).
