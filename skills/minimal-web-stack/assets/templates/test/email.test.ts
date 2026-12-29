import { randomUUID } from "node:crypto";
import { afterAll, afterEach, beforeEach, it, expect, vi } from "vitest";
import {
  claimEmailSlot,
  EMAIL_QUEUE,
  handleEmailJob,
  retrySeconds,
} from "@/lib/email";
import { pool } from "@/lib/db";
import { getBoss } from "@/lib/queue";

const email = {
  to: "test@example.com",
  html: "test",
  subject: "test",
  dedupeKey: randomUUID(),
};
const job = {
  id: randomUUID(),
  retryCount: 1,
  retryLimit: 3,
  signal: new AbortController().signal,
};
const reset = async () => {
  await pool.query("DELETE FROM email_throttle WHERE team='resend'");
  await pool.query(
    "DELETE FROM pgboss.job WHERE name=$1 AND data->>'dedupeKey'=$2",
    [EMAIL_QUEUE, email.dedupeKey],
  );
};
beforeEach(reset);
afterEach(async () => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  await reset();
});
afterAll(async () => {
  await (await getBoss()).stop();
  await pool.end();
});

it("spaces concurrent claims across connections", async () => {
  expect(await claimEmailSlot()).toBe(0);
  await pool.query(
    "UPDATE email_throttle SET next_at=clock_timestamp()+interval '1 hour' WHERE team='resend'",
  );
  const slots = await Promise.all([claimEmailSlot(), claimEmailSlot()]);
  for (const wait of slots) expect(wait).toBeGreaterThan(0);
});

it("honors an HTTP date and defaults invalid delays conservatively", () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-01-01T00:00:00Z"));
  expect(retrySeconds("Thu, 01 Jan 2026 00:03:00 GMT")).toBe(180);
  expect(retrySeconds("bad")).toBe(1);
});

it("delays the same message on 429 and shares the cooldown", async () => {
  const send = vi.fn(
    async () =>
      new Response(null, { status: 429, headers: { "Retry-After": "180" } }),
  );
  vi.stubGlobal("fetch", send);
  const boss = await getBoss();
  await boss.send(EMAIL_QUEUE, email, { id: job.id });
  await pool.query(
    "UPDATE pgboss.job SET state='active', retry_count=$1 WHERE name=$2 AND id=$3",
    [job.retryCount, EMAIL_QUEUE, job.id],
  );
  await handleEmailJob(email, job);
  // Repeat delivery of a settled attempt while the cooldown is active.
  await handleEmailJob(email, job);
  const result = await pool.query(
    "SELECT data, retry_limit, extract(epoch FROM start_after-created_on)::float8 AS delay FROM pgboss.job WHERE state='created' AND name=$1 AND data->>'dedupeKey'=$2",
    [EMAIL_QUEUE, email.dedupeKey],
  );
  expect(result.rowCount).toBe(1);
  expect(result.rows[0].data).toEqual(email);
  expect(result.rows[0].retry_limit).toBe(1);
  expect(result.rows[0].delay).toBeGreaterThanOrEqual(179);
  expect(await claimEmailSlot()).toBeGreaterThan(0);
  expect((await boss.findJobs(EMAIL_QUEUE, { id: job.id }))[0].state).toBe(
    "completed",
  );
  expect(send).toHaveBeenCalledTimes(1);
});

it("stops rescheduling after the retry budget is exhausted", async () => {
  vi.stubGlobal("fetch", async () => new Response(null, { status: 429 }));
  await expect(
    handleEmailJob(email, { ...job, retryCount: 3 }),
  ).rejects.toThrow("429");
  const { rowCount } = await pool.query(
    "SELECT id FROM pgboss.job WHERE name=$1 AND data->>'dedupeKey'=$2",
    [EMAIL_QUEUE, email.dedupeKey],
  );
  expect(rowCount).toBe(0);
});

it("reuses the provider idempotency key on retry", async () => {
  const send = vi.fn(async (_url: string, init: RequestInit) =>
    new Headers(init.headers).get("Idempotency-Key") === email.dedupeKey
      ? new Response()
      : new Response(null, { status: 400 }),
  );
  vi.stubGlobal("fetch", send);
  for (let i = 0; i < 2; i++) await handleEmailJob(email, job);
  expect(send).toHaveBeenCalledTimes(2);
});
