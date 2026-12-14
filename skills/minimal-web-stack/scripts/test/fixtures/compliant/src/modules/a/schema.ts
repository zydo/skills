import { bigint, pgTable, text, timestamp, uuid } from "drizzle-orm/pg-core";

// Compliant schema: timestamptz everywhere, bigint money (R19).
export const things = pgTable("things", {
  id: uuid("id").defaultRandom().primaryKey(),
  orgId: uuid("org_id").notNull(),
  title: text("title").notNull(),
  priceMinor: bigint("price_minor", { mode: "number" }).notNull(),
  currency: text("currency").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true })
    .notNull()
    .defaultNow(),
});
