# Compatibility and release checks

[versions.json](versions.json) contains the selected runtime and exact package
pins. The generator and audit read that file. Optional audit parsers have an
independent npm lockfile. Keep shared parser versions aligned.

- **Pinned** is the selected baseline. **Verified** means a specified scenario
  passed the integration suite. **Latest** is an upstream candidate.
- Run `node scripts/check-versions.mjs` weekly and before scaffolding. It reads
  public npm tags and Node LTS releases. Check [Render database support](https://render.com/docs/postgresql-creating-connecting)
  and [framework advisories](https://github.com/vercel/next.js/security/advisories)
  separately. Review security alerts continuously and hosting limits quarterly.
- Update related pins together, inspect migration and lockfile diffs and rerun
  `bash scripts/verify.sh`. Check the target app's lockfile with `pnpm audit`.
  The release-age policy may delay adoption of a newly published version.

## Verified locally on 2026-12-29

Lite, Lite with jobs, Standard and Production with queued email passed installation, type
checks, lint, tests, standalone builds and Docker builds. Blueprint validation
used Render's public JSON schema. No hosted deployment, payment processing or
live email delivery is implied. Better Auth is an optional integration pin.
ESLint 10 needs `eslint-config-next` 16.4 or later. Its React, import and
jsx-a11y plugins still declare ESLint 9 as their newest peer, so pnpm reports
an unmet peer although their rules run. Review that warning and the deprecated
transitive Drizzle build dependencies on upgrades.

## Compatibility constraints

- [Next.js #99165](https://github.com/vercel/next.js/issues/99165) closed when
  [#102634](https://github.com/vercel/next.js/pull/102634) merged into canary.
  The selected stable build still excludes Server Actions in the relevant
  response-header branch. Remove the fallback only after verifying a stable
  release with mixed-version action and redirect tests.
- [pg-boss #945](https://github.com/timgit/pg-boss/issues/945) was fixed.
  Keep cron configuration separate from transactional business events.
- [Postgres image layout](https://hub.docker.com/_/postgres) changed in major
  18. The current volume targets /var/lib/postgresql. Older clusters need an
  explicit data migration. Changing the mount alone does not upgrade data.
- [Render Docker secrets](https://render.com/docs/docker-secrets) use a secret
  mount during builds. [Blueprint settings](https://render.com/docs/blueprint-spec)
  allow manual sync on service variables only. Changing a secret file alone
  may leave a cached build layer. Rebuild and test during rotation.
- [Resend idempotency](https://resend.com/docs/dashboard/emails/idempotency-keys)
  lasts 24 hours. Persist a business delivery record for longer retry windows.
