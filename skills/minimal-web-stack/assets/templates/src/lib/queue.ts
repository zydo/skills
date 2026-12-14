import { sql } from "drizzle-orm";
import type { ExtractTablesWithRelations } from "drizzle-orm";
import type { NodePgQueryResultHKT } from "drizzle-orm/node-postgres";
import type { PgTransaction } from "drizzle-orm/pg-core";
import { PgBoss, fromDrizzle } from "pg-boss";

// R3: the web process's PgBoss only sends. The worker's instance supervises
// and runs schedules. Nobody migrates here - pg-boss schema migration happens
// in scripts/migrate.ts (R2).
//
// R5 boss pools: web send pool max 2; worker boss pool max 5 (APP_ROLE is set
// by src/worker.ts before importing this module).
let instance: Promise<PgBoss> | undefined;

export async function getBoss(): Promise<PgBoss> {
  if (!instance) {
    const worker = process.env.APP_ROLE === "worker";
    const boss = new PgBoss({
      connectionString: process.env.DATABASE_URL,
      max: worker ? 5 : 2,
      migrate: false,
      supervise: worker,
      schedule: worker,
    });
    instance = boss
      .start()
      .then(() => boss)
      .catch((err) => {
        instance = undefined;
        throw err;
      });
  }
  return instance;
}

/** Transaction type accepted by enqueue: an open transaction. */
export type Tx = PgTransaction<
  NodePgQueryResultHKT,
  Record<string, never>,
  ExtractTablesWithRelations<Record<string, never>>
>;

/**
 * R3: enqueue inside the SAME transaction as the business write, via the
 * pg-boss Drizzle adapter. If the transaction rolls back, the job never
 * existed.
 */
export async function enqueue<T extends object>(
  tx: Tx,
  name: string,
  data: T,
): Promise<string | null> {
  const boss = await getBoss();
  return boss.send(name, data, { db: fromDrizzle(tx, sql) });
}

export interface QueueSpec {
  name: string;
  options: {
    retryLimit: number;
    retryBackoff: boolean;
    heartbeatSeconds: number;
    expireInSeconds: number;
    deadLetter: string;
  };
}

/**
 * A queue spec with every option explicit (R3). heartbeatSeconds:
 * default 30 (pg-boss minimum is 10). expireInSeconds: set to the job's REAL
 * upper bound - the library default is 15 minutes.
 */
export function defineQueue(
  name: string,
  options: Partial<QueueSpec["options"]> = {},
): QueueSpec {
  return {
    name,
    options: {
      retryLimit: 3,
      retryBackoff: true,
      heartbeatSeconds: 30,
      expireInSeconds: 900,
      deadLetter: `${name}.dlq`,
      ...options,
    },
  };
}

/**
 * R2 step 4: create missing queues, update existing ones.
 *
 * pg-boss 12 semantics (verified against the installed types and a live
 * database): `getQueue` returns null for a missing queue; `createQueue`
 * validates that a queue's `deadLetter` target already exists; and
 * `updateQueue` cannot change `heartbeatSeconds` or `deadLetter`. So: create
 * DLQs first, create-or-update the rest.
 */
export async function ensureQueues(
  boss: PgBoss,
  specs: QueueSpec[],
): Promise<void> {
  const deadLetters = new Set(specs.map((s) => s.options.deadLetter));
  for (const dlq of deadLetters) {
    if (await boss.getQueue(dlq)) continue;
    await boss.createQueue(dlq, {
      retryLimit: 0,
      retryBackoff: false,
      heartbeatSeconds: 30,
      expireInSeconds: 86_400, // pg-boss max (24 h); archive DLQs from here
      // no deadLetter of its own: dead letters terminate here
    });
  }

  for (const spec of specs) {
    if (await boss.getQueue(spec.name)) {
      const {
        heartbeatSeconds: _h,
        deadLetter: _d,
        ...updatable
      } = spec.options;
      await boss.updateQueue(spec.name, updatable);
    } else {
      await boss.createQueue(spec.name, spec.options);
    }
  }
}
