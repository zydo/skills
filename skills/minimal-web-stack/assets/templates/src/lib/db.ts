import "server-only";

import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";

// R5: ONE application pool, shared by Drizzle AND Better Auth.
// Web instances: 10. Worker instances: 5. Budget (1 web + 1 worker):
//   2 x [ W x (10 + 2 + 1) + K x (5 + 5) ] + 4 <= 0.8 x max_connections
// The caps live here in code; never rely on a platform pooler for correctness.
const DB_POOL_MAX = Number(process.env.DB_POOL_MAX ?? 10);

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: DB_POOL_MAX,
  connectionTimeoutMillis: 1000,
});

export const db = drizzle(pool);

export async function closePool(): Promise<void> {
  await pool.end();
}
