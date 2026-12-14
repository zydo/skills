import { sql } from "drizzle-orm";
import { fromDrizzle } from "pg-boss";

// VIOLATION: schedule() with a db option (R3).
export async function registerJobs(boss: { schedule: Function }) {
  await boss.schedule("a.digest", "0 6 * * 1", {}, { db: fromDrizzle(tx, sql) });
}

const tx: unknown = null;
