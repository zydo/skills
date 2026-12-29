# Email and DNS: Resend + Cloudflare

Home doc for rule **R13** and layers **§9.15, §9.21**. Load this doc when
adding email sending, deliverability setup, DNS, or edge protection.

## Decision

Resend for transactional email, called only through the thin `lib/email.ts`
wrapper, always via the `email.send` queue (R13). DNS hosted on Cloudflare,
resolution only — no proxy by default. Sending domain on a dedicated subdomain
(e.g. `mail.example.com`) with SPF, DKIM and staged DMARC.

## Rules

### R13 DNS and email sending

**Rule**

- DNS is hosted on Cloudflare, resolution only, proxy off by default. When a
  WAF or edge cache is needed, enable it under the conditions in §9.21.
- Send from a dedicated subdomain (e.g. `mail.example.com`) to isolate sending
  reputation.
- Configure SPF and DKIM for the Resend sending domain. Start DMARC at
  `p=none` to collect reports; move to `quarantine` once stable.
- All email goes through the `email.send` queue:
  - use a stable business key for the Idempotency-Key header on every retry;
  - persist delivery state if retries can exceed the 24-hour provider window;
  - rate-limit requests across workers. Concurrency alone cannot enforce a team quota;
  - on 429, retry after `retry-after`;
  - bulk sends use the batch API.
- Receive Resend's bounce and complaint webhooks (`email.bounced`,
  `email.complained`) into a suppression table; never send to those addresses
  again. [2026-10-08 re-verification: Resend also maintains its own
  suppression list automatically on hard bounce or spam complaint and emits
  `suppression.added` / `suppression.removed` webhooks — your table mirrors
  Resend's, it is not the only mechanism.]

**Acceptance**

- Send a test email to Gmail: SPF, DKIM and DMARC all show `pass` in the
  original message headers.
- Enqueue more than the rate limit's worth of email at once: everything is
  eventually delivered, nothing enters the dead letter.

## Templates

- `assets/templates/src/lib/email.ts` paces workers sharing one database with
  a single `email_throttle` row. Adjust the 100 ms spacing to the team's
  actual budget, accounting for senders outside this database. A 429 sets
  a shared cooldown and schedules a delayed job with the same provider key
  and one fewer remaining retry. Exhausted retries use the dead-letter queue.
- `assets/templates/render.yaml` — `RESEND_API_KEY` on the worker service only with --email

## Known traps

- The Resend rate limit is **per team and shared across all API keys** —
  adding keys does not add capacity (§9.15).
- DMARC at `p=reject` before reports look stable produces silent delivery
  failures — stage it (`p=none` → `quarantine`) (R13).

## Limits and scale path

### §9.15 Email: Resend

- **Limits**: the API's default rate limit is about 10 requests per second
  per team, shared by all API keys. Sending quotas are per plan. A single
  provider's outage directly breaks email-OTP login.
- **Bottleneck signals**: sustained 429 responses. Email delays hurting login
  or signup conversion. Marketing-email requirements appearing.
- **Do this first**: send everything through the queue (R13); the batch API
  takes up to 100 emails per request and counts once. Request a limit increase
  from Resend. Keep passkey and OAuth as alternative login paths (R14).
- **Evolution candidates**: a second sending provider (Postmark or AWS SES)
  with failover inside `lib/email.ts`. Marketing email moves to its own
  subdomain and provider, isolating sending reputation from transactional
  email.

### §9.21 DNS and edge: Cloudflare (resolution only)

- **Limits**: no WAF, no edge cache.
- **Bottleneck signals**: sustained credential stuffing or malicious crawler
  traffic. Slow static-asset loads for cross-continent users.
- **Do this first**: (no app-level fix — the mitigation is enabling
  the proxy when triggered.)
- **Evolution candidates**: enable Cloudflare proxy with WAF rules, rate-limit
  rules and cache rules. Before enabling, confirm TLS compatibility with the
  Render custom-domain setup.

## Not added here

SMS codes and SMS MFA (auth.md / not-adding.md), status-page services,
marketing-automation platforms — see not-adding.md.

## Sources

- Resend quotas and limits: https://resend.com/docs/knowledge-base/account-quotas-and-limits
