# Decisions: why this stack, platform alternatives, anti-lock-in

Covers §3 (key trade-offs), §11 (platform alternatives) and §12
(anti-lock-in). Read this when a user questions a choice, proposes a different
platform, or asks what the stack commits to. Treat these as defaults. Respect a deliberate alternative and record its trade-offs.

## §3 Key trade-offs (why X and not Y)

1. **One language across the whole stack.** UI, server logic, jobs, schema
   (Drizzle) and validation (Zod) share types. Change one field and the compiler
   reports every affected frontend, API and job together.
2. **Long-lived processes, not serverless functions.** A process can hold a
   bounded connection pool and keep SSE connections open. That removes the need
   to buy a queue, a connection-pool proxy or a realtime push service to work
   around cold starts, execution time limits and connection explosions.
3. **Postgres is the only state center.** One backup set, one migration path,
   one transaction boundary. Business writes and job enqueues commit in the same
   transaction.
4. **The worker is deployed separately, not inside the Next.js process.**
   - The Next.js standalone server, on SIGTERM, waits for HTTP requests to
     drain and then calls `process.exit` — in-flight jobs inside that process
     get killed.
   - pg-boss's `expireInSeconds` defaults to 15 minutes and `heartbeatSeconds`
     is off by default, so every deploy could leave jobs suspended for up to 15
     minutes before retry.
   - Setting `NEXT_MANUAL_SIG_HANDLE` does not help: you cannot get the HTTP
     server object, so you cannot drain requests yourself.
   - The separate worker costs three things: doubled builds, a separate worker
     bundle, and non-atomic deploys of the two services. All are one-time
     configuration, pinned by the acceptance criteria of R1 and R2.
5. **Render, not Vercel, Fly.io, Railway or a self-managed VPS.**
   - Vercel's function model has no long-lived process.
   - Fly.io has a larger operations surface.
   - Render's managed Postgres provides PITR, read replicas and HA, plus
     Blueprints, Pre-Deploy Command and `checksPass` auto-deploy.
   - A VPS hands OS patching and backups back to you.
6. **Next.js, not Rails 8.** Rails 8 has similarly few components, but once
   frontend interactions get heavy a second ecosystem appears. The TypeScript
   ecosystem's SDK coverage (including AI/LLM SDKs) is larger.
7. **Node.js Active LTS.** Prefer an actively supported release for new projects.
   Check the runtime pin in versions.json.
8. **Postgres parity.** Match the production major across local development
   and CI. Verify extension availability before upgrading.
9. **Better Auth, not Clerk, Auth0 or Supabase Auth.**
   - Identity data lives in your own database: no monthly-active-user billing
     and no exit cost.
   - Auth.js is now maintained by the Better Auth team, so there is no
     ecosystem-split risk.
   - For enterprise SSO there are official SSO (OIDC, SAML 2.0) and SCIM plugins.
10. **pg-boss, not BullMQ, Inngest or SQS.** No new component, same database
    and same transaction as business writes, with a built-in Drizzle
    transaction adapter. The cost is at-least-once delivery, carried by
    idempotent handlers.
11. **Drizzle, not Prisma.** SQL is transparent, the schema is TypeScript, and
    migrations are readable SQL. Note: Prisma 7 removed the Rust engine, so
    "no extra binary" is no longer a valid argument.
12. **R2, not S3 or persistent disks.** Persistent disks pin the service to a
    single instance. R2 has no egress fees and speaks the S3 protocol; switching
    means changing the endpoint and credentials.

## §11 Platform alternatives

| Route | Switch when | Long-term trade-off |
|---|---|---|
| Vercel + Neon + Inngest | Content/marketing pages dominate; almost no background jobs | Best getting-started experience; but background jobs, long connections and connection pooling each need another vendor, and the bill fluctuates with usage |
| Supabase | Mobile-first or frontend-only, needs realtime subscriptions, almost no backend | Saves backend code; but business rules scatter across RLS and edge functions — hard to test and migrate |
| Rails 8 (Solid family + Kamal) | The team is already a Ruby team and Hotwire covers the interactions | Fewer components, stronger conventions; but heavy frontend interaction breeds a second ecosystem |
| AWS / GCP native | Compliance, network isolation or enterprise procurement demands | Highest ceiling; but IAM, VPC and IaC costs are disproportionate early on |
| Single VPS + Kamal / Coolify | Extreme budget pressure and someone willing to own operations | Cheapest; but patching, backups and failure recovery are all yours |

## §12 Anti-lock-in

1. The deploy unit is a standard Docker image that runs unchanged on Fly.io,
   Railway, Cloud Run, ECS or a VPS.
2. The database is native Postgres with community extensions only; exit via
   `pg_dump` or logical replication.
3. Auth, queue and ORM are open-source libraries; the data stays in your
   database.
4. Object storage speaks the S3 protocol and is concentrated in one `storage`
   module; until file needs appear, that module does not exist.
5. Next.js-specific capabilities are confined to the `app/` layer; business
   logic is plain TypeScript functions.
6. Configuration arrives only through environment variables; the only
   platform-specific file is `render.yaml`.
7. Sentry, Resend and LLM providers are called through thin wrappers;
   replacing one costs a single file.
8. Payments use Stripe Checkout only; entitlement state lives in your database.
9. The connection budget is controlled by the application itself (R5).
10. Backups are judged by restores (R9).
