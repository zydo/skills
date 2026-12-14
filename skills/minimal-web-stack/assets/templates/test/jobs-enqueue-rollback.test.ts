// R3 acceptance 1: enqueue inside a transaction, then roll back - the job
// must not exist. Runs against a real Postgres (docker-compose / CI service).
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { Pool } from "pg";
import { drizzle } from "drizzle-orm/node-postgres";

import { getBoss, enqueue } from "@/lib/queue";

let pool: Pool;
const JOB_NAME = "test.rollback_check";

beforeAll(async () => {
  pool = new Pool({ connectionString: process.env.DATABASE_URL });
  await (await getBoss()).createQueue(JOB_NAME);
});

afterAll(async () => {
  await (await getBoss()).stop();
  await pool.end();
});

describe("R3: transactional enqueue", () => {
  it("rolls the job back together with the business write", async () => {
    const db = drizzle(pool);
    await expect(
      db.transaction(async (tx) => {
        expect(await enqueue(tx, JOB_NAME, { probe: true })).toBeTruthy();
        throw new Error("force rollback");
      }),
    ).rejects.toThrow("force rollback");

    const { rows } = await pool.query(
      "SELECT count(*)::int AS n FROM pgboss.job WHERE name = $1",
      [JOB_NAME],
    );
    expect(rows[0].n).toBe(0);
  });
});
