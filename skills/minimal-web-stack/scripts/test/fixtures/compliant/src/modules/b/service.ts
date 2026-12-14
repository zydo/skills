import "server-only";

import { sql } from "drizzle-orm";
import PgBoss, { fromDrizzle } from "pg-boss";

// Compliant: schedule() never receives a db option (R3).
export const billingService = {
  async charge(tx: unknown, id: string) {
    void tx;
    void id;
  },
};

export async function registerCron(boss: PgBoss) {
  await boss.schedule("billing.rollup", "0 3 * * *", {});
  void fromDrizzle;
  void sql;
}
