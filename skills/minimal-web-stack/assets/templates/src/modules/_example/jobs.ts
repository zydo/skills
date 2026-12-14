import {db} from "@/lib/db";
import {receipts} from "./schema";
import { createHash } from "node:crypto";
import { z } from "zod";

import { defineQueue, type QueueSpec } from "@/lib/queue";

// R10: jobs.ts holds this module's queue definitions (names, payload schemas,
// queue options) and its handlers. src/worker.ts imports from here.

export const EXAMPLE_QUEUE = "example.thing_created";

export const QUEUE_SPECS: QueueSpec[] = [
  defineQueue(EXAMPLE_QUEUE, {
    retryLimit: 3,
    retryBackoff: true,
    heartbeatSeconds: 30, // default; pg-boss minimum is 10
    expireInSeconds: 300, // the job's REAL upper bound (library default: 15 min)
    deadLetter: `${EXAMPLE_QUEUE}.dlq`,
  }),
  // dead-letter queues need no options of their own
];

export const ExampleJobPayload = z.object({
  thingId: z.string().uuid(),
  orgId: z.string().uuid(),
});

/**
 * R3: handlers MUST be idempotent. This one keys side effects on a hash of
 * the payload; a duplicate delivery produces the same result as the first.
 */
export async function handleExampleJob(payload: unknown): Promise<void> {
  const job = ExampleJobPayload.parse(payload);
  const idempotencyKey = createHash("sha256")
    .update(`${job.orgId}:${job.thingId}`)
    .digest("hex");

  // Real work goes in internal/ (R10): cross-module side effects belong in
  // the OTHER module's service, called within a transaction; anything
  // module-private goes in ./internal/.
  await db.insert(receipts).values({key:idempotencyKey,thingId:job.thingId}).onConflictDoNothing();
}
