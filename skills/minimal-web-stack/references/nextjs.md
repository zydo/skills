# Next.js and the Node runtime

Home doc for rules **R6, R7** and layers **§9.2, §9.3**. Load this doc for
framework configuration, multi-instance behavior, Server Actions, caching
directives, security posture, or Node runtime performance questions.

## Decision

Next.js (current minor line per versions.json) with `output: "standalone"`,
running as a long-lived Node LTS process with dynamic rendering by default.
No ISR, no `use cache`, no Edge
runtime. Multi-instance correctness comes from a build-time
`NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` and `deploymentId` skew detection (R6).
Every Server Action and Route Handler is treated as a public POST endpoint
(R7). UI: React + Tailwind CSS + shadcn/ui, component code copied into the
repo.

## Rules

### R6 Next.js multi-instance and version skew

**Rule**

- `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` is injected at build time: a base64
  encoded 32-byte random value, fixed long-term, shared by all instances and
  adjacent versions.
- Set `deploymentId: process.env.RENDER_GIT_COMMIT` in `next.config` to enable
  version-skew detection.
- Avoid ISR and `use cache` unless the appropriate shared cache is
  configured for multiple instances. See §9.3 for the two distinct settings.
- Known issue: Server Action responses can bypass `deploymentId` skew
  detection (vercel/next.js#99165). Apply that issue's workaround — set the
  `x-nextjs-deployment-id` response header in `next.config` — and add a
  client-side catch-all that prompts a refresh when a Server Action fails.

**Acceptance**

- Keep an old version of a page open, complete a rolling deploy, then trigger
  a Server Action and a client navigation on that page: the page either hard
  refreshes to the new version or prompts a refresh — no error, no blank
  screen.

### R7 Security

**Rule**

- Treat every Server Action and Route Handler as a public POST endpoint:
  parse input with Zod first, then validate the session; authorization runs in
  the service layer.
- Service files under `src/modules/**` carry `import "server-only"`.
- `proxy.ts` (formerly middleware) only does redirects and header handling —
  never authorization.
- Patch SLA: critical Next.js / React patches ship within 24 hours, all other
  patches within 7 days.
- Secret environment variables never use the `NEXT_PUBLIC_` prefix. All env
  vars are validated with Zod at startup; a failed validation exits.

**Acceptance**

- A lint rule forbids `src/app/**` from importing `lib/db` directly.
- Every Server Action has at least one test asserting an unauthenticated call
  is rejected.

## Templates

- `assets/templates/next.config.ts` — standalone, `deploymentId`, #99165 workaround header
- `assets/templates/src/lib/env.ts` — Zod validation that exits on failure
- `assets/templates/eslint.config.mjs` — the `app/` must not import `lib/db` rule
- `assets/templates/.github/workflows/ci.yml`
- `assets/templates/test/server-action-unauthenticated.test.ts` — pending R7 test to implement for each action

## Known traps

- `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` must be present at **build** time, not
  just runtime, or Server Actions break across instances (R6).
- Server Action responses can bypass the `deploymentId` skew check (#99165) —
  apply the workaround header plus the client-side refresh fallback.
- The standalone server exits the process after draining HTTP on SIGTERM,
  killing in-process jobs — background work belongs in the worker, not here.

## Limits and scale path

### §9.2 Runtime: Node.js

- **Limits**: a single-threaded event loop — CPU-heavy computation blocks
  every request in the process. One process uses one core.
- **Bottleneck signals**: event-loop delay p99 above 100 ms (measure with
  `perf_hooks.monitorEventLoopDelay`). One core maxed while the instance's
  other cores idle.
- **Do this first**: CPU-heavy tasks run only in the worker, inside a
  `worker_threads` thread pool. Pick single-core web instance sizes and scale
  horizontally instead of one multi-core process.
- **Evolution candidates**: rewrite hot computation as a native module
  (napi-rs) or WASM; or split it into a service on another runtime. Evaluate
  the Node upgrade every late October: from 27 on, Node ships a major every
  April and enters LTS every October.

### §9.3 Framework: Next.js

- **Limits**: high framework complexity and frequent upgrades with dense
  security advisories (the R7 patch SLA exists for this). Self-hosted
  multi-instance needs extra configuration (R6) and version-skew handling
  still has known issues. Built-in image optimization and `next/og` consume
  CPU and memory in the web process. React Server Components rendering is
  memory-hungry.
- **Bottleneck signals**: SSR p95 dominated by rendering rather than data
  queries. Web instance memory sustained above 80%. Framework upgrades becoming
  a quarter's main workload.
- **Do this first**: long cache headers for static assets. Statically generate
  pages that do not depend on user data at build time. Preprocess images in
  the worker at upload; `next/image` only handles repo-static images.
- **Evolution candidates**: page-level caching via `use cache` plus a shared
  cache handler backed by Render Key Value. Use `cacheHandlers` for named use-cache handlers and `cacheHandler` for the incremental cache. Split the marketing site into a
  standalone static site. Split frontend and backend: the business layer is
  already in `service.ts`, so it can move to a Hono or Fastify API with the
  frontend becoming a separate app — no business-code rewrite.

## Not added here

ISR, `use cache`, fetch cache, Edge runtime, serverless deployment, the
default client data layer (TanStack Query, Redux, Zustand) — see not-adding.md
for reasons and reconsider triggers.

## Sources

- Next.js self-hosting guide (multi-instance, version skew): https://nextjs.org/docs/app/guides/self-hosting
- "Failed to find Server Action": https://nextjs.org/docs/messages/failed-to-find-server-action
- Issue #99165 (Server Action bypasses skew detection): https://github.com/vercel/next.js/issues/99165
- start-server (SIGTERM handling): https://github.com/vercel/next.js/blob/canary/packages/next/src/server/lib/start-server.ts
- Next.js 16.3: https://nextjs.org/blog/next-16-3
- React2Shell (CVE-2025-55182 / CVE-2025-66478): https://www.oligo.security/blog/critical-react-next-js-rce-vulnerability-cve-2025-55182-cve-2025-66478-what-you-need-to-know
- Node.js release schedule change: https://nodejs.org/en/blog/announcements/evolving-the-nodejs-release-schedule
