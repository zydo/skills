import { doublePrecision, pgTable, timestamp, uuid } from "drizzle-orm/pg-core";

// VIOLATIONS: timestamp without withTimezone (R19); float money column (R19).
export const invoices = pgTable("invoices", {
  id: uuid("id").defaultRandom().primaryKey(),
  totalAmount: doublePrecision("total_amount").notNull(),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});
