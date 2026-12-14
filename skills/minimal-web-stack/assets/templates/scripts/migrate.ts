import { drizzle } from "drizzle-orm/node-postgres";
import { migrate } from "drizzle-orm/node-postgres/migrator";
import { Pool } from "pg";
// if jobs
import { PgBoss } from "pg-boss";

import { QUEUE_SPECS } from "../src/modules/_example/jobs.js";
// if email
import { EMAIL_QUEUE } from "../src/lib/email.js";
// endif
import { ensureQueues, defineQueue } from "../src/lib/queue.js";

// endif
// R2: the ONE migration entry. Built to dist/migrate.mjs and run as the
// preDeployCommand on BOTH services; the advisory lock makes the concurrent
// run wait and then do nothing.

const LOCK_ID = 742_032_812; // any fixed bigint; keep stable across releases

async function main(): Promise<void> {
  const connectionString = process.env.DATABASE_URL;
  if (!connectionString) throw new Error("DATABASE_URL is required");

  // Step 1: session-level advisory lock on ONE dedicated connection.
  const lockPool = new Pool({ connectionString, max: 1 });
  const client = await lockPool.connect();
  await client.query("SELECT pg_advisory_lock($1)", [LOCK_ID]);

  try {
    // Step 2: Drizzle migrate(). Drizzle has no concurrency protection of its
    // own (drizzle-orm#874) - the lock above is what makes this safe.
    const adminPool = new Pool({ connectionString, max: 2 });
    try {
      await migrate(drizzle(adminPool), { migrationsFolder: "drizzle" });
    } finally {
      await adminPool.end();
    }

// if jobs
    // Step 3: pg-boss migrates its own schema, then stops.
    const bossOnce = new PgBoss({
      connectionString,
      max: 1,
      migrate: true,
      supervise: false,
      schedule: false,
    });
    await bossOnce.start();
    await bossOnce.stop();

    // Step 4: create missing queues / update existing ones.
    const bossQueues = new PgBoss({
      connectionString,
      max: 1,
      migrate: false,
      supervise: false,
      schedule: false,
    });
    await bossQueues.start();
    try {
      await ensureQueues(bossQueues, [
        ...QUEUE_SPECS,
// if email
        defineQueue(EMAIL_QUEUE, { expireInSeconds: 3600 }),
// endif
        // R8 heartbeat queue (worker subscribes to it)
        defineQueue("worker-heartbeat", { expireInSeconds: 55 }),
      ]);
    } finally {
      await bossQueues.stop();
    }
// endif
  } finally {
    // Step 5: release the lock.
    await client.query("SELECT pg_advisory_unlock($1)", [LOCK_ID]);
    client.release();
    await lockPool.end();
  }
}

main()
  .then(() => process.exit(0))
  .catch((err) => {
    console.error(err);
    process.exit(1);
  });
