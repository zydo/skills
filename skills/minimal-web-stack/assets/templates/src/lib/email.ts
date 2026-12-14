import { z } from "zod";
import { enqueue, type Tx } from "./queue";

// R13: ALL email goes through the email.send queue. Never call Resend
// directly from a request path.

export const EMAIL_QUEUE = "email.send";

export const EmailPayload = z.object({
  to: z.string().email(),
  subject: z.string().min(1),
  html: z.string(),
  /** Idempotency/business key so retries do not double-send (R3). */
  dedupeKey: z.string().min(1).max(256),
});

export type EmailInput = z.input<typeof EmailPayload>;

/** Enqueue an email in the caller's transaction. */
export function sendEmail(tx: Tx, email: EmailInput): Promise<string | null> {
  return enqueue(tx, EMAIL_QUEUE, EmailPayload.parse(email));
}

/**
 * Job handler, registered in src/worker.ts.
 *
 * Rate-limit facts (R13 / §9.15): Resend allows ~10 req/s PER TEAM, shared
 * across all API keys, in a strict 1-second window. Queue concurrency is set
 * to match; on 429 retry using the `retry-after` header. Bulk sends use the
 * batch endpoint POST /emails/batch (max 100 emails = 1 request).
 */
export async function handleEmailJob(payload: unknown): Promise<void> {
  const email = EmailPayload.parse(payload);

  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      "Idempotency-Key": email.dedupeKey,
      Authorization: `Bearer ${process.env.RESEND_API_KEY}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM, // dedicated sending subdomain (R13)
      to: email.to,
      subject: email.subject,
      html: email.html,
    }),
  });

  if (res.status === 429) {
    const retryAfter = Number(res.headers.get("retry-after") ?? "1");
    throw new RetryAfterError(retryAfter);
  }
  if (!res.ok) {
    throw new Error(`Resend send failed: ${res.status} ${await res.text()}`);
  }
}

export class RetryAfterError extends Error {
  constructor(public readonly retryAfterSeconds: number) {
    super(`rate limited; retry after ${retryAfterSeconds}s`);
  }
}
