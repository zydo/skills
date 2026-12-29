# LLM integration

Home doc for rule **R20** and layer **§9.17**. Load this doc when adding AI
features, LLM calls, agent tooling, or LLM cost controls.

## Decision

Vercel AI SDK (the `ai` package) server-side; call a provider's own SDK
directly only for provider-specific features. Every call goes through
`lib/llm.ts` and is logged to `llm_calls`: model, token counts, cost, latency,
owning user or organization, prompt version. Long or multi-step tool calls run
in pg-boss with progress surfaced over SSE. No LLM gateway and no LLM
observability platform (see not-adding.md).

## Rules

### R20 LLM integration layer (when there are AI features)

**Rule**

- Server side uses the Vercel AI SDK (`ai`). When a model provider's
  proprietary feature is needed, call that provider's SDK directly.
- All calls go through `lib/llm.ts` and are recorded into `llm_calls`: model,
  token counts, cost, latency, the owning user or organization, prompt
  version.
- Calls that need multi-turn tool use, or may exceed a dozen-plus seconds, go
  to pg-boss for background execution; the frontend watches progress over SSE.
- Check each user's or organization's budget before making a call.
- Prompts are versioned in the repository. A PR that changes a prompt must
  attach the results of running the `evals/` regression set.
- Tool-using agents: tools are authorized in the service layer and execute
  with the current user's permissions. LLM output is always treated as
  untrusted input.

**Acceptance**

- Every LLM call has a record in `llm_calls`.
- Calls exceeding budget are rejected.

## Templates

- `assets/templates/src/lib/llm.ts` — skeleton, not generated into projects.
  Implement the budget check, cost and `llm_calls` insert before use
- `assets/templates/src/modules/_example/jobs.ts` — long LLM work as jobs

[2026-10-08 re-verification: the `ai` package is on major 7 and the docs no
longer phrase R20's "call the provider's SDK directly" escape hatch verbatim;
the documented equivalents are raw response access (`finalStep.response`),
`providerOptions`, and custom/OpenAI-compatible providers. R20 stands as
written.]

## Known traps

- LLM output is untrusted input: never let it pick tools or data scopes
  without service-layer authorization (R20).
- Long LLM calls inside a web request hit Render's request model and the
  worker's shutdown semantics — route them through pg-boss + SSE (R20).

## Limits and scale path

### §9.17 LLM integration layer

- **Limits**: the Vercel AI SDK is an abstraction; provider innovations can
  lag. A single provider's rate limits and outages hit features directly.
  `llm_calls` grows fast under high call frequency.
- **Bottleneck signals**: provider 429s or outages affecting core features.
  Cross-provider automatic failover needed. `llm_calls` becoming one of the
  database's largest tables. Multi-step agent debugging needing fine-grained
  traces.
- **Do this first**: retry with backoff per provider inside the worker.
  Partition `llm_calls` by month; store prompt and response full text in R2,
  keeping only references in the table.
- **Evolution candidates**: LLM gateway — LiteLLM (self-hosted), OpenRouter,
  Cloudflare AI Gateway. An LLM observability platform such as Langfuse.
  Durable multi-step agent execution on DBOS or Temporal (see jobs.md §9.8).

## Not added here

LLM gateways (LiteLLM, OpenRouter), LLM observability platforms — the
`lib/llm.ts` + `llm_calls` pair already covers logging, budgets and cost; see
not-adding.md for the reconsider trigger.
