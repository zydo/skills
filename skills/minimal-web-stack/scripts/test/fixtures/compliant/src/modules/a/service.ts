import "server-only";

import { eq } from "drizzle-orm";

import { db } from "@/lib/db";
import { enqueue } from "@/lib/queue";
import { things } from "./schema";
import { billingService } from "@/modules/b/service";

// Cross-module calls go through the other module's service.ts (R10).
export async function getThing(ctx: { orgId: string }, id: string) {
  const [row] = await db.select().from(things).where(eq(things.id, id));
  if (!row || row.orgId !== ctx.orgId) return undefined;
  return row;
}

export async function buyThing(tx: unknown, id: string) {
  await billingService.charge(tx, id); // allowed: via service.ts
  return enqueue(tx as never, "a.thing_bought", { id });
}
