import { setTimeout as sleep } from "node:timers/promises";
import { sql } from "drizzle-orm";
import { fromDrizzle, type JobWithMetadata } from "pg-boss";
import { z } from "zod";
import { db, pool } from "./db";
import { enqueue, getBoss, type Tx } from "./queue";

export const EMAIL_QUEUE = "email.send";

export const EmailPayload = z.object({
  to: z.string().email(),
  subject: z.string().min(1),
  html: z.string(),
  dedupeKey: z.string().min(1).max(256),
});

export type EmailInput = z.input<typeof EmailPayload>;

export function sendEmail(tx: Tx, email: EmailInput): Promise<string | null> {
  return enqueue(tx, EMAIL_QUEUE, EmailPayload.parse(email));
}

// R13. Workers sharing this database pace requests against one team budget.
// Only the winner of the conditional update may send. Never hold a database
// connection during the provider request or a wait.
export async function claimEmailSlot(): Promise<number> {
  const claim = await pool.query(
    "INSERT INTO email_throttle AS gate (team, next_at) " +
      "VALUES ('resend', clock_timestamp() + interval '100 milliseconds') " +
      "ON CONFLICT (team) DO UPDATE SET next_at = clock_timestamp() + interval '100 milliseconds' " +
      "WHERE gate.next_at <= clock_timestamp() RETURNING team",
  );
  if (claim.rowCount) return 0;
  const wait = await pool.query<{ ms: number }>(
    "SELECT ceil(extract(epoch FROM next_at - clock_timestamp()) * 1000)::float8 AS ms " +
      "FROM email_throttle WHERE team = 'resend'",
  );
  return Math.max(1, wait.rows[0].ms);
}

export function retrySeconds(header: string | null): number {
  const value = header?.trim() || "1";
  const seconds = /^\d+$/.test(value)
    ? Number(value)
    : (Date.parse(value) - Date.now()) / 1000;
  return Number.isFinite(seconds) ? Math.max(1, Math.ceil(seconds)) : 1;
}

type Attempt = Pick<
  JobWithMetadata,
  "id" | "retryCount" | "retryLimit" | "signal"
>;

export async function handleEmailJob(
  payload: unknown,
  job: Attempt,
): Promise<void> {
  const email = EmailPayload.parse(payload);
  const remaining = job.retryLimit - job.retryCount;
  async function defer(seconds: number, retryLimit: number) {
    // Settle only this attempt, in the same transaction as its replacement.
    // A stale worker or duplicate completion must never fork the retry chain.
    const boss = await getBoss();
    await db.transaction(async (tx) => {
      const connection = fromDrizzle(tx, sql);
      const settled = await boss.complete(
        EMAIL_QUEUE,
        { id: job.id, retryCount: job.retryCount },
        null,
        { db: connection },
      );
      if (!settled.affected) return;
      const id = await boss.send(EMAIL_QUEUE, email, {
        db: connection,
        startAfter: seconds,
        retryLimit,
      });
      if (!id) throw Error("Failed to schedule email retry");
    });
  }

  for (;;) {
    job.signal.throwIfAborted();
    const wait = await claimEmailSlot();
    if (!wait) break;
    // Long cooldowns belong in the queue. Waiting for a slot costs no retry.
    if (wait > 500) return defer(Math.ceil(wait / 1000), remaining);
    await sleep(wait, undefined, { signal: job.signal });
  }

  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    signal: AbortSignal.any([job.signal, AbortSignal.timeout(30_000)]),
    headers: {
      "Idempotency-Key": email.dedupeKey,
      Authorization: `Bearer ${process.env.RESEND_API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM,
      to: email.to,
      subject: email.subject,
      html: email.html,
    }),
  });

  if (res.status === 429) {
    const seconds = retrySeconds(res.headers.get("retry-after"));
    await pool.query(
      "UPDATE email_throttle SET next_at = greatest(next_at, clock_timestamp() + $1 * interval '1 second') " +
        "WHERE team = 'resend'",
      [seconds],
    );
    // Preserve the retry budget and provider key across replacement jobs.
    if (remaining > 0) return defer(seconds, remaining - 1);
  }
  if (!res.ok) throw Error(`Resend send failed: ${res.status}`);
}
