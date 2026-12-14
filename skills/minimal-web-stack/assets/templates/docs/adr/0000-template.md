# ADR-NNNN: <short decision title>

Date: YYYY-MM-DD
Owner: <person or team accountable for revisiting this>

## Context

What problem, at what scale, and which rule or §9 layer it touches.

## Measured evidence

The data that satisfied gate condition 1 (scaling-gate.md): dashboards,
slow-query logs, Sentry traces, user feedback. Numbers, links, dates.

## In-place fixes tried

Everything already attempted inside the current components, per the relevant
§9 layer's "do this first" list, and what each achieved.

## Candidates

The options considered, including the fixed escalation order's next steps
(optimize queries → tune concurrency → scale vertically → add instances /
split queues → read replicas → new kind of system).

## Decision

What was chosen and why, including which of the three §8 gate conditions
hold.

## Rollback

How to undo the introduction without data loss.

## Owner

Who maintains it and when to re-evaluate.
