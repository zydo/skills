# Payments: Stripe

Home doc for rule **R15** and layer **§9.16**. Load this doc when adding
payments, subscriptions, usage billing or tax handling.

## Decision

Stripe Checkout + Customer Portal; no self-built checkout or subscription
management UI. Entitlements are state in your own database, updated by
webhooks — the request path never calls the Stripe API to check permissions.
For digital products sold globally without self-handled sales tax / VAT:
enable Managed Payments on the Checkout Session (Stripe as Merchant of Record,
about 3.5% extra). Money is stored per R19: `bigint` minor units plus a
currency column.

## Rules

### R15 Payments

**Rule**

- Use Stripe Checkout + Customer Portal; do not build checkout or subscription
  management UIs.
- When selling digital products globally without wanting to handle sales tax
  and VAT, enable Managed Payments on the Checkout Session — Stripe becomes
  the Merchant of Record for an extra fee of about 3.5%.
  - Managed Payments only supports Checkout and Payment Links. As long as you
    stick to Checkout, this choice stays a parameter, never a migration.
- Webhook processing flow:
  1. Verify the signature;
  2. write `event.id` as the unique key into `stripe_events`; if it already
     exists, return 200 immediately;
  3. in the same transaction, enqueue the follow-up processing;
  4. return 200.
- Entitlements are state in your own database, updated by webhooks. The
  request path never calls the Stripe API to decide permissions.
- Amounts are stored as integers in the smallest currency unit (R19).

**Acceptance**

- Replaying the same webhook event twice with the Stripe CLI changes
  entitlements exactly once.

## Templates

- `assets/templates/test/stripe-webhook-replay.test.ts` — pending test to implement against the real webhook
- `assets/templates/src/modules/_example/jobs.ts` — webhook follow-up as a job

## Known traps

- Webhook handlers that process before deduplicating double-apply entitlements
  — the `stripe_events` unique key must gate everything (R15).
- Entitlement checks that call the Stripe API on the request path turn a
  Stripe incident into your outage — entitlements come from your database (R15).

## Limits and scale path

### §9.16 Payments: Stripe

- **Limits**: acting as your own Merchant of Record means tax compliance is
  yours. Managed Payments only supports Checkout and Payment Links and costs
  extra. Checkout's UI customization is limited.
- **Bottleneck signals**: usage-based pricing, or "seats + usage" hybrid
  pricing needed. Enterprise customers requiring invoices, bank transfer,
  annual contracts. Regionally common payment methods missing.
- **Do this first**: usage-based billing via Stripe Billing meters. Invoicing
  for enterprise customers via Stripe Invoicing.
- **Evolution candidates**: when billing logic outgrows Checkout, add a
  dedicated usage-billing platform — entitlement state still lives in your
  database (R15).

## Not added here

Status pages for SLA-facing enterprise customers, tax engines, dedicated
billing services — see not-adding.md; the §9.16 evolution path comes first.

## Sources

- Stripe Sessions 2026 announcements (Managed Payments): https://stripe.com/blog/everything-we-announced-at-sessions-2026
