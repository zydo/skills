---
name: minimal-web-stack
description: Build, extend or review small Next.js apps on Render with minimal infrastructure. Add PostgreSQL, Drizzle and pg-boss as needed. Evaluate infrastructure trade-offs for existing web apps on their current stack.
metadata:
  version: "0.1.1"
---

# Minimal Web Stack

Use the smallest deployment that meets the product's requirements. Preserve
existing conventions and explicit user choices. This skill covers web apps.
Skip it for native applications, ETL and unrelated infrastructure.

Resolve paths relative to this file. In shell examples, `SKILL` is the
absolute path of this directory. The toolchain is self-contained apart from
the prerequisites in [README.md](README.md). No sibling skills are required.

## Choose a mode

### A. Start a project

1. Infer the profile and optional features from the request. Clarify only
   decisions that materially affect the result. State any assumptions.
2. Read [the generator guide](assets/templates/MANIFEST.md) and
   [compatibility notes](references/compatibility.md). Use the exact pins
   in [versions.json](references/versions.json). Check upstream versions
   before a new project and review security alerts before deploying.
3. Generate into a new directory with `node "$SKILL/scripts/scaffold.mjs" DEST`.
   Pass the selected options below. Never overlay an existing checkout.
4. Implement requested features using the index. Replace the example module,
   schema and tests together. Regenerate migrations for a new, unreleased app.
   Preserve migration history in deployed projects.
5. Run the guide's verification sequence and audit the output. Report the
   tests run, pending manual checks and deployment prerequisites. Keep live
   provisioning, paid services and publishing separate from local generation.

| Profile | Initial services | Operational scope |
|---|---|---|
| `--profile lite` | Web only. Add `--db` for persistent data. | Prototype or internal tool. Revisit backups before storing important data. |
| `--profile standard` (default) | Web, Postgres, optional Sentry DSN | MVP. Test a restore before important data arrives. |
| `--profile production` | Standard plus an operations checklist | Verify recovery, alerts, capacity and rolling deployments before launch and periodically thereafter. |

- `--jobs` adds a separate worker and implies a database. Use it for durable
  background tasks and cron. `--email` adds queued Resend delivery and implies jobs.
- `--region REGION` sets a shared Render region. Otherwise use platform defaults.
- Add Better Auth for accounts, Turnstile for public sign-up, tenant isolation
  for shared organizations, Stripe for paid features, R2 for persistent files
  and the AI SDK for model calls only when required. These are integration
  tasks, separate from the generator flags. Use Tailwind and shadcn/ui as needed.
- Apply reference rules only to enabled features. The
  [architecture diagram](assets/system-architecture.svg) shows an expanded example.

### B. Extend an app

Inspect the existing code, schema, hosting and tests. Load the primary reference
and any direct dependencies. For subscriptions, for example, consult payments,
authentication, migrations and jobs where relevant. Implement the feature and
test success, authorization, failure and retries through actual entry points.

### C. Review an app

Run `node "$SKILL/scripts/audit.mjs" REPO`. For structural checks install the
optional parsers as documented in the README and add `--deep`. Use `--json`
for automation. Verify each finding in context. Report rule, severity,
file and line, impact, fix and reference. A static PASS covers only inspected
conditions. Keep missing evidence UNKNOWN.

For enabled features verify idempotency, worker shutdown, peak pool use,
rolling deploys, per-action authorization, alert drills, restore logs,
deliverability, webhook replay, cross-tenant access and deletion. Never run
a destructive drill against user data.

### D. Evaluate scaling

Use [scaling-gate.md](references/scaling-gate.md). Look for measurements,
try in-place improvements and compare operating costs. For undecided requests
recommend the simplest adequate approach and state when to reconsider it.

### E. Existing web app on another stack

For infrastructure questions use only [scaling-gate.md](references/scaling-gate.md)
and [not-adding.md](references/not-adding.md). Explain that stack-specific rules
are out of scope. Work within the existing language, libraries and hosting.
Avoid imposing migrations, rule IDs or this generator.

## Decisions and exceptions

For an explicit choice, briefly explain material trade-offs and proceed within
the requested scope. Never require repetition. For a significant architectural
exception in this stack, record the decision, missing evidence, rollback and
review trigger using [the ADR template](assets/templates/docs/adr/0000-template.md).
Respect the difference between a request for advice and authorization to implement.

## Architecture philosophy

Apply these defaults when choosing the architecture, adding a feature or
reviewing a scaling proposal. Explicit project requirements take priority.

1. **Use PostgreSQL first.** If persistence is required, evaluate Postgres for
   sessions, queues, full-text search and vectors before adding a datastore.
   Keep stateless applications database-free.
2. **Keep one modular application.** Keep routes thin, authorize in services
   and call other modules through their services. Run durable jobs in a
   separate worker from the same codebase. Split services only when independent
   deployment or isolation solves a concrete problem.
3. **Add infrastructure for a demonstrated need.** Identify a measured
   bottleneck or a specific product requirement. Try an in-stack solution,
   compare operational costs and state the trigger for revisiting the choice.
4. **Grow from prototype to production.** Select the smallest suitable profile.
   Add capabilities incrementally without regenerating existing projects.
   Verify recovery before storing important data and test failure modes as
   availability requirements increase.

## Engineering defaults

- Share a bounded Postgres pool. Serialize migrations under an advisory lock
  and use expand/contract changes. Never rely on a cache for correctness.
- Enqueue inside the business transaction. Make side effects idempotent and
  handlers resumable. Use the same Dockerfile for web and worker roles.
- Keep secrets server-side. Prioritize critical framework security fixes within
  24 hours and other patches within seven days. Verify recovery by restoring.

## Reference index

Paths are relative to `references/`. Read only the relevant documents.

| Task keywords | Reference doc | Rules owned | §9.x owned |
|---|---|---|---|
| Versions, dates, pins, re-verification | versions.json and compatibility.md | — | — |
| Why this stack, platform alternatives, lock-in | decisions.md | — | — |
| Dockerfile, render.yaml, release, pnpm, Dependabot, scaling on Render, CI/CD | deploy-render.md | R1, R12 | §4, §9.4, §9.20 |
| Next.js config, Server Actions, security, Node runtime, caching | nextjs.md | R6, R7 | §9.2, §9.3 |
| Database, migrations, connections, backups, roles, time/money columns | postgres.md | R2, R5, R9, R11, R19 | §9.5, §9.6, §9.7, §9.10 |
| Jobs, queues, cron, worker shutdown | jobs.md | R3, R4 | §9.8 |
| SSE, LISTEN/NOTIFY, live updates | realtime.md | — | §9.9 |
| Full-text search, pgvector, embeddings | search-vector.md | — | §9.11, §9.12 |
| Modules, service boundaries, tenancy, audit log, deletion/export, AGENTS.md | code-structure.md | R10, R16, R17, R18, R21 | §9.1 |
| Login, 2FA, captcha, rate limiting, SSO | auth.md | R14 | §9.13, §9.22 |
| Email sending, DNS, deliverability, edge | email-dns.md | R13 | §9.15, §9.21 |
| Payments, Stripe, tax | payments.md | R15 | §9.16 |
| File uploads, R2, images | object-storage.md | — | §9.14 |
| LLM calls, budgets, prompts, agents | llm.md | R20 | §9.17 |
| Sentry, pino, health checks, analytics events | observability.md | R8 | §9.18, §9.19 |
| Not-adding list, absorbed capabilities, outdated paradigms | not-adding.md | — | §6, §7, §13 |
| Adding-infrastructure gate, escalation order, ADRs | scaling-gate.md | — | §8, §10 |

<!-- BEGIN SHARED: continuous-improvement -->
## Continuous improvement

Finish the task first. Skip feedback in unattended runs or when the user
requires an exact output format. Collect no telemetry.

Only raise a reproducible problem in this skill or a verified improvement
that would help others. Skip trivial edits and project-specific preferences.
For suspected vulnerabilities, suggest private reporting and stop.

Briefly explain the evidence and proposed change. Ask once for explicit
permission to open a pull request for a tested fix or an issue for an
unresolved problem at https://github.com/zydo/skills.
Respect a refusal. Permission for the task does not cover a contribution.

Only after approval, verify the destination and check the latest code,
existing reports and contribution rules. Stop if already addressed.
Test fixes in an isolated checkout. Share only minimal, sanitized examples.
Exclude secrets, private code, local paths and conversation history.
If the destination, scope or submission type changes, obtain fresh approval.
<!-- END SHARED: continuous-improvement -->
