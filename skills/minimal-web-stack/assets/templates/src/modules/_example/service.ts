import "server-only";

import { eq } from "drizzle-orm";
import { z } from "zod";

import { db } from "@/lib/db";
// if jobs
import { enqueue } from "@/lib/queue";
// endif
import { exampleThings } from "./schema";

// R10: service.ts is this module's ONLY public entry point.
// R7: authorization happens here, with the tenant context as a parameter.
// R16: every signature takes the tenant context - never trust a bare id.

export interface TenantContext {
  orgId: string;
  userId: string;
  role: "member" | "admin";
}

export const CreateThingInput = z.object({
  title: z.string().min(1),
  priceMinor: z.number().int().nonnegative(),
  currency: z.string().length(3),
});

export async function createThing(
  ctx: TenantContext,
  input: unknown,
): Promise<{ id: string }> {
  const data = CreateThingInput.parse(input); // Zod first (R7)

  // Business write + enqueue in ONE transaction (R3).
  return db.transaction(async (tx) => {
    const [row] = await tx
      .insert(exampleThings)
      .values({ orgId: ctx.orgId, ...data })
      .returning({ id: exampleThings.id });

// if jobs
    await enqueue(tx, "example.thing_created", {
      thingId: row.id,
      orgId: ctx.orgId,
    });

// endif
    return row;
  });
}

export async function getThing(
  ctx: TenantContext,
  thingId: string,
): Promise<{ id: string; orgId: string } | undefined> {
  const [row] = await db
    .select({ id: exampleThings.id, orgId: exampleThings.orgId })
    .from(exampleThings)
    .where(eq(exampleThings.id, thingId))
    .limit(1);

  // R16: cross-tenant reads fail. Add Postgres RLS as a second line when an
  // enterprise customer appears (R16).
  if (!row || row.orgId !== ctx.orgId) return undefined;
  return row;
}
