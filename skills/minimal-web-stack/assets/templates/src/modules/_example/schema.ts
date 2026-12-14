import { bigint, pgTable, text, timestamp, uuid } from "drizzle-orm/pg-core";

// Example module schema (R10: every table belongs to exactly one module).
// Column idioms to copy everywhere:
//   - timestamps: `timestamp(.., { withTimezone: true })`, stored UTC (R19)
//   - money: bigint minor units + a currency column, never floats (R19)
//   - B2B tenancy: org_id on every business table (R16)
//   - audit tables are append-only and owned by their module (R17)

export const exampleThings = pgTable("example_things", {
  id: uuid("id").defaultRandom().primaryKey(),
  orgId: uuid("org_id").notNull(),
  title: text("title").notNull(),
  /** Money in the smallest currency unit (R19). */
  priceMinor: bigint("price_minor", { mode: "number" }).notNull(),
  currency: text("currency").notNull(),
  createdAt: timestamp("created_at", { withTimezone: true })
    .notNull()
    .defaultNow(),
});

export type ExampleThing = typeof exampleThings.$inferSelect;

export const receipts = pgTable("example_receipts", {
  key: text("key").primaryKey(),
  thingId: uuid("thing_id").notNull(),
});
