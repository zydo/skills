import { generateText } from "ai";
import type { Tx } from "./queue";

// R20: every server-side LLM call goes through this file and is logged to
// llm_calls (model, tokens, cost, latency, owner, prompt version). The
// llm_calls TABLE belongs to whichever module owns the AI feature (R10) -
// import its schema here, this skeleton writes via the passed transaction.

export interface LlmCallOptions {
  /** The business transaction that also records the call (same commit). */
  tx: Tx;
  /** R20: budget is checked BEFORE the call. */
  orgId?: string;
  userId?: string;
  promptVersion: string;
  model: string;
  prompt: string;
  maxCostUsdCents: number;
}

export async function llmCall(opts: LlmCallOptions): Promise<string> {
  await assertBudget(opts); // reject over-budget calls (R20 acceptance)

  const started = Date.now();
  const result = await generateText({ model: opts.model, prompt: opts.prompt });
  const latencyMs = Date.now() - started;

  await recordCall(opts, {
    inputTokens: result.usage.inputTokens,
    outputTokens: result.usage.outputTokens,
    latencyMs,
    // Compute cost from the provider's price sheet; store integer micro-USD.
    costUsdCents: 0,
  });

  return result.text;
}

async function assertBudget(_opts: LlmCallOptions): Promise<void> {
  // SELECT sum(cost) FROM llm_calls WHERE owner ... >= budget -> throw.
  // Implement against the owning module's schema.
}

async function recordCall(
  opts: LlmCallOptions,
  usage: Record<string, unknown>,
): Promise<void> {
  // INSERT INTO llm_calls (model, prompt_version, owner, usage, latency, cost)
  // via opts.tx. Partition by month before volume grows (§9.17).
  void usage;
}

// Prompts are versioned in the repo (R20). A PR that changes a prompt must
// attach results of running the evals/ regression set.
