# Deployment: Render, Docker image, release pipeline, supply chain

Home doc for rules **R1, R12** and layers **§4 (topology), §9.4, §9.20**. Load
this doc for anything about the Dockerfile, render.yaml, the release order,
local development setup, scaling on Render, CI/CD, environments, pnpm
configuration or Dependabot.

## Decision

Use one Dockerfile for the web role and any background worker. Database
services run the bundled migration before deploying. Apply worker-specific
sections only when jobs are enabled. Use frozen lockfiles in CI and Docker.

## Rules

### R1 Image artifacts

**Rule**

- Include the standalone output, the migration bundle and drizzle/ for database
  apps, and dist/worker.mjs when jobs are enabled.
- `worker.mjs` and `migrate.mjs` are bundled by esbuild:
  `--bundle --platform=node --format=esm --external:pg-native`.
- Add a `createRequire` banner to the bundles so CJS dynamic `require` does not
  break inside the ESM bundle.
- Note: Node 25+ no longer bundles corepack, so the Dockerfile installs the
  pinned pnpm directly (`npm install -g pnpm@{{PNPM_VERSION}}`, matching
  `packageManager`).

**Acceptance**

- After CI builds the image, `node dist/worker.mjs` runs in a clean container,
  connects to CI's Postgres, and starts up.

### R12 Supply chain

**Rule**

- pnpm, exact version pinned by `packageManager` in `package.json`. CI and
  Docker always use `--frozen-lockfile`.
- Keep the explicit `minimumReleaseAge`, aligned with Dependabot. Dependencies
  that need build scripts must be explicitly listed in `allowBuilds` — esbuild verifies its platform binary.
- For an urgent security hotfix add the exact package version to `minimumReleaseAgeExclude` and remove it after merging.
  This keeps R7's patch SLA achievable.
- Dependabot has a cooldown aligned with `minimumReleaseAge`; next and react
  are grouped.

**Acceptance**

- Every change to `allowBuilds` or `minimumReleaseAgeExclude` shows up in a
  PR diff, with the reason written in the PR description.

## Templates

- `assets/templates/render.yaml` — §4.1 (web + worker + database)
- `assets/templates/Dockerfile` — §4.2
- `assets/templates/package.json` fragment + `assets/templates/pnpm-workspace.yaml`
- `assets/templates/.github/dependabot.yml`
- `assets/templates/.github/workflows/ci.yml` — including the R1 image smoke test

## Known traps

- `drizzle-kit` is missing from the standalone image — it is a dev-only tool;
  production runs the pre-built `dist/migrate.mjs` (R1).
- Node 25+ ships without corepack — install pnpm explicitly in the Dockerfile.
- `preDeployCommand` works only on paid Render plans.
- `minimumReleaseAge` conflicts with R7's patch SLA unless urgent versions go
  through `minimumReleaseAgeExclude` (R12).
- Render builds each service independently — two builds per release (§3.4).
- Render autoscaling ignores queue depth; drive worker scaling from queue
  depth yourself (§9.4).

## Deployment topology (§4)

### §4.1 render.yaml

Select a common region and review paid plan requirements. Configure service
variables directly. Manual values use `sync: false` on individual services.
The database denies external access by default. Set a stable `actions.key`
secret file for web builds before deployment. Both roles use the same
Dockerfile. Supply the file to both builds when both receive RENDER_GIT_COMMIT.
Generate with `openssl rand -base64 32` and store it in a secret manager.
The mount avoids exposing the key via ARG or ENV. Next.js embeds the key in
server output, so restrict image access. Clear build caches when rotating it
and test old clients during rollout. See [compatibility.md](compatibility.md).

### §4.3 Release order

1. Push to the main branch.
2. All GitHub Actions checks pass.
3. Render builds the web and worker images separately.
4. For database apps, each service runs its `preDeployCommand` migration. The
   advisory lock serializes them (R2).
5. New instances join traffic (web) after passing the health check, or start
   consuming jobs (worker).
6. Old instances receive SIGTERM and shut down gracefully.

Services deploy independently. Check both deployments and test mixed versions.

### §4.4 Local development

- With jobs enabled, run two processes. `next dev` and `pnpm dev:worker`
  (`tsx watch --conditions=react-server src/worker.ts`).
- Database projects run one pgvector container at the pinned Postgres major.
- The local topology matches production: web and worker are two processes.
  Do not emulate Render locally.

## Limits and scale path

### §9.4 Compute platform: Render

- **Limits**: single-region deployment. Autoscaling reads only CPU and memory,
  never queue depth or request queuing. Autoscaling needs a Professional or
  higher workspace. Check current instance limits and plan-specific quotas before sizing.
- **Bottleneck signals**: cross-continent user latency hurting conversion.
  Queue backlog with low CPU (I/O-bound LLM jobs) that autoscaling never
  triggers on. Build plus deploy exceeding 15 minutes. Compliance requirements
  appearing: VPC peering, private networks, data residency.
- **Do this first**: for I/O-bound jobs, raise the worker's concurrency
  parameters (`batchSize`, `localConcurrency`) before adding instances. Drive
  scaling from queue depth: a scheduled job reads the pg-boss backlog and
  adjusts the worker instance count through the Render API.
- **Evolution candidates**: eliminate double builds — CI builds the image once
  into a registry; Render switches to image-deploy. Multi-region or compliance
  needs → AWS ECS Fargate or GCP Cloud Run with RDS or Cloud SQL; the image
  does not change. Long, multi-step durable orchestration → Render Workflows
  or the §9.8 candidates.

### §9.20 CI/CD and environments

- **Limits**: no staging environment — validation happens only in CI and
  production. Render builds each service independently.
- **Bottleneck signals**: multiple people need UI review. A high-risk
  migration must run. Build time exceeds 10 minutes.
- **Do this first**: rehearse high-risk migrations on a database restored per
  R9. Cache the pnpm store and the Next build cache in CI.
- **Evolution candidates**: Render Preview Environments (a service set plus
  database per PR; cost grows with PR count). CI builds the image once;
  Render switches to image-deploy (see §9.4).

## Not added here

Kubernetes/Helm/Terraform clusters, Vercel/serverless hosting, multi-region,
Preview Environments — see not-adding.md and decisions.md (§11) for the
conditions under which each is reconsidered.

## Sources

- Render Blueprint spec: https://render.com/docs/blueprint-spec
- Render scaling: https://render.com/docs/scaling
- Node.js release schedule change: https://nodejs.org/en/blog/announcements/evolving-the-nodejs-release-schedule
- [pnpm settings](https://pnpm.io/settings)
