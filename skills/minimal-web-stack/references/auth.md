# Authentication: Better Auth

Home doc for rule **R14** and layers **§9.13, §9.22**. Load this doc when
adding or changing login methods, 2FA, captcha, rate limiting, sessions,
organizations or SSO.

## Decision

Better Auth, embedded in the app, with users and sessions stored in your own
Postgres. Primary identity: the email address. Login methods: email OTP or
magic link, passkey, OAuth. 2FA: TOTP plus backup codes. Rate limiting uses
Better Auth's built-in limiter with `storage: "database"` (auth endpoints
only). When public sign-up opens: the Better Auth captcha plugin with
Cloudflare Turnstile (`provider: "cloudflare-turnstile"`). No SMS codes (see
not-adding.md).

Verified import paths (Better Auth 1.7, checked 2026-10-08):
`organization()`, `admin()`, `twoFactor()`, `magicLink()`, `emailOTP()` and
`captcha()` come from `better-auth/plugins`; `passkey()` from
`@better-auth/passkey`; `sso()` from `@better-auth/sso`; `scim()` from
`@better-auth/scim`. Database rate limiting adds a `rateLimit` table —
treat enabling it as a schema migration (R2).

## Rules

### R14 Authentication

**Rule**

- The account's primary identity is the email address.
- Login methods: email OTP or magic link, passkey, OAuth (choose Google,
  GitHub etc. by target audience).
- An email outage makes email OTP login unavailable, so passkey and OAuth
  remain available as alternative entry points at all times.
- 2FA is TOTP with backup codes.
- When public sign-up opens, enable the Better Auth captcha plugin +
  Cloudflare Turnstile, covering registration, login and password reset.
- No SMS verification codes — reasons in not-adding.md (§7).

**Acceptance**

- Registration and login requests without a captcha token are rejected.

## Templates

- `assets/templates/src/lib/env.ts` — Turnstile keys via Zod
- `assets/templates/render.yaml` — `BETTER_AUTH_SECRET` generated on the web service when adding authentication
- `assets/templates/AGENTS.md` — R7/R14 reminders for coding agents

## Known traps

- Email OTP login dies with the email provider — keep passkey and OAuth
  enabled as fallback entry points (R14).
- Rate limiting with `storage: "database"` writes the database once per
  limited request — watch for it becoming a hotspot (§9.22).

## Limits and scale path

### §9.13 Authentication: Better Auth

- **Limits**: self-hosting means you own security patches, session management
  and account-security incidents. Version upgrades can bring database changes.
  A self-service SSO configuration UI for customers is extra development.
- **Bottleneck signals**: enterprise customers demanding SAML SSO, SCIM user
  sync, or self-service SSO configuration. Compliance audit reports required.
- **Do this first**: cover SSO and user sync with Better Auth's official SSO
  plugin (OIDC, SAML 2.0) and SCIM plugin. Treat upgrades as schema migrations
  (R2).
- **Evolution candidates**: WorkOS as the enterprise identity layer
  (self-service SSO portal, directory sync) — user tables stay in your
  database.

### §9.22 Rate limiting and abuse

- **Limits**: Better Auth rate limiting with `storage: "database"` writes the
  database once per limited request. There is no general rate limiting beyond
  auth endpoints.
- **Bottleneck signals**: abusive traffic on non-auth endpoints. Rate-limit
  writes becoming a database hotspot.
- **Do this first**: (no additional mitigation beyond moving storage — treat
  this layer's in-place measures as monitoring the hotspot.)
- **Evolution candidates**: Render Key Value as the rate-limit store (Better
  Auth supports secondary storage). Cloudflare WAF edge rate-limiting rules.

## Not added here

SMS verification codes and SMS MFA (four reasons: SMS pumping cost fraud; A2P
10DLC compliance; SIM-swap and number-recycling risk; email OTP + passkey +
TOTP already cover it — reconsider triggers in not-adding.md). Standalone
identity services (Clerk, Auth0, Supabase Auth) — see decisions.md §3.9.
Status pages, Secrets managers — see not-adding.md.

## Sources

- Better Auth SSO plugin: https://better-auth.com/docs/plugins/sso
- Better Auth captcha plugin: https://better-auth.com/docs/plugins/captcha
- Better Auth 1.7 upgrade guide: https://better-auth.com/docs/guides/1-7-upgrade-guide
- Auth.js joins Better Auth: https://better-auth.com/blog/authjs-joins-better-auth
